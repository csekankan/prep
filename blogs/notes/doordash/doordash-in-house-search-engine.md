# Introducing DoorDash’s in-house search engine — Explained

> **Source:** [Introducing DoorDash’s in-house search engine](https://careersatdoordash.com/blog/introducing-doordashs-in-house-search-engine/) · DoorDash · 2024-02-27  
> **Related sources used:** [Optimizing DoorDash’s in-house search engine platform](https://careersatdoordash.com/blog/doordash-optimizing-in-house-search-engine-platform/) · [Lucene index internals (segments, postings, doc values, points)](https://lucene.apache.org/core/8_11_4/core/org/apache/lucene/index/package-summary.html) · [Lucene BM25Similarity](https://lucene.apache.org/core/10_5_1/core/org/apache/lucene/search/similarities/BM25Similarity.html) · [Lucene block-join (ToParentBlockJoinQuery)](https://lucene.apache.org/core/9_11_1/join/org/apache/lucene/search/join/ToParentBlockJoinQuery.html) · [Lucene KNN vectors / HNSW](https://lucene.apache.org/core/9_12_3/core/org/apache/lucene/document/KnnFloatVectorField.html)  
> **Access notes:** Fully accessible via WebFetch. Inline figures were referenced in the post but not captured as images; content described and re-diagrammed below.  
> **Reading time:** ~55 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

DoorDash’s search team explains why they replaced Elasticsearch with a **Lucene-based in-house search engine** and how they designed it so DoorDash (and other internal teams) could scale search as the product shifted from **store-only** search to a **hybrid item-and-store** experience.

The post (Feb 2024, by **Konstantin Shulgin**, **Anish Walawalkar**, **Satish Saley**) is both an architectural “why” and a “how we built it” walkthrough. The key idea is: **separate indexing from serving and replicate immutable Lucene segments**, not per-document writes.

1. **The trigger: an early-2022 architecture review predicted a near-term scaling wall.**  
   In early **2022** they reviewed global search and concluded that, within **~3 years**, the existing approach wouldn’t scale efficiently — especially as search expanded to include both items and stores.

2. **What they identified as Elasticsearch’s bottlenecks.**
   - **Document replication**: replicas have to do indexing work too, so indexing load and query load compete.  
   - **Poor fit for complex document relationships**: they needed richer parent/child-like relations across document types for item+store search.  
   - **No built-in “hooks” for query understanding and ranking**: they wanted a first-class place for query rewrite/planning and ranking logic.

3. **The decision: build a homegrown engine on Apache Lucene.**  
   Lucene gives the primitives (inverted index, doc values, etc.). DoorDash built the opinionated services around Lucene to make it horizontally scalable and easy for many teams to use.

4. **The core scaling model: segment replication + split indexer/searcher.**
   - They adopted **segment replication**: build Lucene **segments** once, then replicate the segments.  
   - They split responsibilities into two services:
     - **Indexer (non-replicated)**: handles indexing traffic and uploads newly created segments to **S3**.  
     - **Searcher (replicated)**: downloads segments from S3 and serves queries.  
   This decouples serving from indexing: the searcher scales with query traffic and isn’t directly impacted by indexing volume.

5. **How they kept indexing scalable: prioritize updates.**
   - Scaling the indexer horizontally would require increasing the number of **index shards** (expensive).  
   - So they split indexing into:
     - **high-priority updates** applied immediately, and
     - **bulk updates** applied on the next full index build cycle, usually every **six hours**.

6. **How queries work: Broker + Query Understanding/Planning.**
   - With multiple shards, they needed an aggregation layer:
     - **Broker** fans out a query to the relevant shards and merges results.  
   - They also added a **query understanding and planning service** that rewrites raw client queries into an index-aware plan. The goal is to keep clients simple and keep query-building logic in one place.

7. **Making it “general purpose”: declarative schema + computed fields + SQL-like API.**
   They wanted the engine to serve many teams, not just global search, so they separated core search from business logic:
   - A declarative **index schema** defines strongly typed document “namespaces” and relationships between them.  
   - **Indexed fields**: written into Lucene in some form.  
   - **Computed fields**: evaluated at query time; used to express ranking functions (e.g., **BM25** scoring or an ML model) and business rules.  
   - **Query planning pipelines**: reusable logic that turns raw requests into the final query plan (e.g., geo constraints) without every client re-implementing it.  
   - An **SQL-like API** exposes a standard set of operators (keyword groups, filters, sorting, returned fields) plus **join** and **dedupe** operators.

8. **How they represent relationships: local-join vs block-join.**
   - **Local-join**: parent/child namespaces where a child exists in a shard only if referenced by a parent; enables independent updates but can require sequential querying.  
   - **Block-join / nested**: parent + children indexed together as one block; faster queries but changing any part may require reindexing the whole block.

9. **Multi-tenancy: “search stacks” and a control plane for safe mutation.**
   - They define a **search stack** as the collection of services dedicated to one index, giving tenant isolation (noisy-neighbor protection).  
   - They built a **control plane** that deploys stacks as versioned **generations**. A generation bundles a fixed Docker image version, schema, and fleet config; components can only talk within the same generation (e.g., a searcher consumes an index built by the same-generation indexer).  
   - They describe a default cadence: deploy a new stack generation every **six hours** (configurable). Deployment starts with the indexer building a full index from scratch, then catching up high-priority updates, then gradually shifting traffic to the new generation.

10. **Outcomes they report (numbers).**
   - After migrating to the in-house engine, they saw **50% p99.9 latency reduction** and **75% hardware cost decrease**.  
   - In 2023, after migrating global store search (first half of the year), they report a **2× reduction** in store retrieval latency and a **4× reduction** in fleet cost.  
   - In the second half of 2023 they added join queries, query planning, and ML-ranking support; they say these improved item-search **precision and recall** by enabling item search without first querying the store index and by moving query understanding from clients into the platform layer.

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| DoorDash | The company building and operating the search platform described. |
| Global search | DoorDash’s primary search experience across stores and items. |
| Store-only search | Earlier search mode that primarily retrieved stores/merchants. |
| Hybrid item-and-store search | Newer mode where queries can retrieve both items and stores, increasing complexity. |
| Elasticsearch | The prior search engine DoorDash used; its replication and document model were bottlenecks. |
| Bottleneck | The limiting factor preventing cost-effective scaling (replication + relationships + query hooks). |
| Apache Lucene | The underlying search library DoorDash built on to implement a custom engine. |
| In-house search engine | DoorDash’s homegrown system built on Lucene rather than a packaged distributed engine. |
| Segment | Immutable Lucene index unit; updates create new segments and merges rewrite them. |
| Segment replication | Replication model where replicas download already-built segments rather than replaying writes. |
| Document replication | Replication model where replicas replay write operations and do indexing work too. |
| Indexer | DoorDash service that handles indexing traffic and produces Lucene segments. |
| Searcher | DoorDash service that serves queries using segments downloaded from storage; scales with query traffic. |
| S3 | AWS object storage used as the distribution channel for index segments and builds. |
| Index shard | Partition of an index; scaling the indexer horizontally implies more shards (costly). |
| Bulk updates | Lower-priority indexing changes applied during scheduled full index builds (typically every 6 hours). |
| High-priority updates | Urgent changes applied immediately between full rebuilds. |
| Full index build cycle | Periodic rebuild “from scratch” used to incorporate bulk updates and reset state. |
| Broker | Aggregation layer that fans out queries to shards and merges results. |
| Fan-out / merge | Distributed-query pattern: query multiple shards then combine partial results. |
| Query understanding | Interpreting raw user text into structured intent/constraints before retrieval/ranking. |
| Query planning | Turning a raw request into an index-aware plan/pipeline so clients stay simple. |
| Query rewrite | Modifying the incoming query (adding geo constraints, normalization, etc.) before execution. |
| Declarative configuration | Defining behavior via config (schema/pipelines) so teams can change logic with minimal code. |
| Index schema | Definition of document types, fields, and relationships used by the engine. |
| Namespace | DoorDash term for a strongly typed document type within an index schema. |
| Indexed fields | Fields that the indexer writes into Lucene structures like the inverted index/doc values/points. |
| Inverted index | Core Lucene structure mapping terms to documents (postings lists) for text retrieval. |
| Doc values | Lucene columnar values used for sorting/faceting and ranking features. |
| Dimensional points | Lucene structure for numeric/geo/range queries (e.g., BKD trees). |
| KNN vectors | Vector fields used for approximate nearest-neighbor retrieval in some search workloads. |
| Computed fields | Fields evaluated at query time, used to express ranking functions and business logic. |
| BM25 | A common lexical relevance scoring function; cited as an example computed field. |
| ML ranking | Using machine-learned scoring in ranking; supported via computed fields in their platform. |
| Query planning pipeline | Named reusable pipeline that encapsulates complex query-building logic (e.g., geo constraints). |
| SQL-like API | Their search query interface that supports filters, sorting, selected fields, and operators. |
| Join operator | Operator that uses relationships between namespaces to return related documents. |
| Dedupe operator | Operator that removes duplicates according to configured keys/logic. |
| Relationship | Schema-defined linkage between namespaces to support join-style queries. |
| Local-join | Relationship type allowing independent updates but potentially sequential query execution. |
| Block-join / nested relationship | Relationship where parent+children are indexed as a block, enabling faster queries. |
| Reindexing a block | Cost of nested/block models: changing a child may require rebuilding the whole block. |
| General-purpose search engine | A platform intended for multiple teams and domains, not a single product feature. |
| Tenant isolation | Ensuring one team/index doesn’t impact another (noisy-neighbor protection). |
| Search stack | Collection of services dedicated to one index/tenant for isolation and accounting. |
| Control plane | Orchestration service that deploys/updates stacks and manages versioned rollouts. |
| Generation | A versioned deployment unit with fixed code, schema, and fleet configuration. |
| Docker image | Container image version pinned per generation to ensure compatibility. |
| Fleet configuration | Capacity/instance settings for the deployed search services within a generation. |
| Migration | Moving production traffic from Elasticsearch to the new in-house engine over 2023. |
| p99.9 latency | Very-high percentile tail latency metric; DoorDash reports a 50% reduction post-migration. |
| Hardware cost decrease | DoorDash reports a 75% reduction in hardware cost after the migration. |
| Precision / recall | Standard IR metrics for quality; DoorDash says join+planning+ML improved item-search precision/recall. |

## TL;DR (5 bullets max)

- **DoorDash replaced Elasticsearch with a Lucene-based in-house search engine** because Elasticsearch replication + document model became a scaling bottleneck and they needed richer document relationships and built-in query understanding/ranking hooks. 📄
- **They adopted “segment replication”**: a single **Indexer** writes Lucene segments and uploads them to S3; many **Searchers** download segments and serve queries, fully decoupling indexing load from serving. 📄
- **They added a Broker and Query Planning layer**: the Broker fans out to shards and merges results; Query Planning rewrites raw client queries into an index-aware plan so clients stay simple. 📄
- **They built a general-purpose, multi-tenant engine** with declarative schemas (namespaces + relationships), computed fields, and an SQL-like query API (join/dedupe). 📄
- **They operate it like a platform**: tenant-isolated “search stacks” and a Control Plane that deploys versioned “generations”; later, they tuned JVM GC + upgraded Lucene to reduce variance and p99.9 spikes. 📄

## 1. Prerequisites — concepts you need first

- **Inverted index (Lucene)**
  - Lucene stores text as postings lists (term → docs). It also stores:
    - **Stored fields** (retrieve original values)
    - **DocValues** (columnar values for sorting/faceting)
    - **Points** (BKD trees for numeric/geo/range queries)
  - Lucene’s index is a set of immutable **segments**; updates create new segments; merges rewrite docids. 📄([Lucene index internals](https://lucene.apache.org/core/8_11_4/core/org/apache/lucene/index/package-summary.html))
- **Replication models (document replication vs segment replication)**
  - Document replication: replicate per-write operations/logs; replicas do indexing work too.
  - Segment replication: replicate already-built immutable segments; replicas mostly download and serve.
- **BM25**
  - Default lexical scoring in many Lucene-based systems; in Lucene BM25Similarity exposes parameters \(k_1, b\) and length normalization. 📄([BM25Similarity](https://lucene.apache.org/core/10_5_1/core/org/apache/lucene/search/similarities/BM25Similarity.html))
- **Join / nested documents in Lucene**
  - Lucene supports “index-time joins” via **block-join**: index children then parent in a single block, and query using `ToParentBlockJoinQuery`. 📄([ToParentBlockJoinQuery](https://lucene.apache.org/core/9_11_1/join/org/apache/lucene/search/join/ToParentBlockJoinQuery.html))
- **HNSW vector search**
  - Lucene supports dense float vectors with approximate KNN using HNSW. 📄([KnnFloatVectorField](https://lucene.apache.org/core/9_12_3/core/org/apache/lucene/document/KnnFloatVectorField.html))

## 2. The problem

### Context and requirements (functional + non-functional)

📄 From the source:

- DoorDash’s global search shifted from **store-only** to **hybrid item-and-store search**, increasing complexity and scale requirements.
- By early 2022, they projected that within ~3 years they couldn’t scale efficiently with the existing architecture.

Functional requirements:

- **Support multiple document types and relationships** (stores, items, menus, etc.) with join/dedupe.
- **Centralize query understanding and ranking hooks**, rather than pushing complexity to each client team.
- **Serve both indexing and query workloads at high scale**, with predictable tail latency.

Non-functional requirements:

- **Horizontal scalability**: scale search traffic by adding replicas.
- **Tenant isolation**: many internal teams use the same engine without noisy-neighbor effects. 📄
- **Operational stability**: safe rollouts, versioning, and rollback.

### Previous architecture and why it broke

📄 From the source: Elasticsearch was the primary bottleneck due to:

- **Document replication mechanism** (replicas are busy doing indexing work).
- **Lack of support for complex document relationships** (harder joins / nested relations).
- Missing internal capabilities for query understanding and ranking (forcing custom logic elsewhere).

### Why the new solution is necessary

📄 From the source: They moved to a “homegrown” search engine built on **Apache Lucene**, using **segment replication** and separating indexing vs searching traffic, enabling:

- Independent scaling of indexing vs searching
- More control over index structure and query flow
- Platform features for multiple teams

## 3. The solution at a glance

### One high-level diagram

```mermaid
flowchart LR
  C["Clients (search callers)"] --> B["Broker"]
  B --> QP["Query planning + understanding"]
  B --> S1["Searcher (shard 1)"]
  B --> S2["Searcher (shard 2)"]
  B --> SN["Searcher (shard N)"]

  I["Indexer"] -->|upload segments| S3["S3 (segment store)"]
  S3 -->|download segments| S1
  S3 -->|download segments| S2
  S3 -->|download segments| SN

  CP["Control plane (generations)"] --> I
  CP --> B
  CP --> S1
  CP --> S2
  CP --> SN
```

### One-paragraph explanation

📄 From the source: DoorDash split the system into an **Indexer** service that builds Lucene segments and uploads them to S3, and replicated **Searchers** that download those segments and serve queries. A **Broker** fans out queries to the right shards and merges results. A **Query Planning** layer rewrites raw client queries using index- and domain-specific logic. A **Control Plane** deploys each tenant’s “search stack” (Indexer + Searchers + Broker) as versioned generations, ensuring isolation and safe schema/config changes.

## 4. How it works — step by step

### Running example introduced here

We’ll trace a hybrid “store + item” search query:

- Query: **“vegan chicken sandwich near me”** 💭

And we’ll assume the index stores:

- **Store documents** (parent): store id, geo, status, delivery constraints  
- **Item documents** (child): item name, dietary tags, price, store id  

### Document journey: indexing pipeline

📄 From the source:

1. **Documents arrive** as indexing traffic (updates + bulk builds).
2. **Indexer builds segments** using Lucene primitives.
3. **Indexer uploads newly created segments to S3**.
4. **Searchers download segments from S3** and serve queries.

Additionally:

- **Bulk updates** are applied on the next full index build cycle (usually every 6 hours). 📄
- **High-priority updates** are applied immediately. 📄

🧠 Engineering knowledge: why this architecture works

- Lucene segments are immutable; that makes them ideal replication units.
- Searchers can keep a locally mounted index directory and atomically “switch” to a new segment set once downloaded and validated (checksum).

### Query journey: query path

📄 From the source:

1. Client calls the **Broker** with a raw query.
2. Broker invokes **Query Planning** to rewrite and plan the query (index-specific + domain logic).
3. Broker fans out to **relevant shards** (Searchers).
4. Searchers execute Lucene queries on their local index.
5. Broker merges results and returns them.

### Sequence diagram (request flow)

```mermaid
sequenceDiagram
  participant Client as Client
  participant Broker as Broker
  participant QP as Query planning
  participant S as Searcher(s)
  participant S3 as S3 (segments)

  Client->>Broker: Search request (raw query, context)
  Broker->>QP: Rewrite/plan query
  QP-->>Broker: Planned query (filters, joins, ranking fields)
  par fan-out
    Broker->>S: Execute planned query on shard A
    Broker->>S: Execute planned query on shard B
    Broker->>S: Execute planned query on shard N
  end
  S-->>Broker: TopK results + scores
  Broker-->>Client: Merged results

  Note over S,S3: Searchers periodically refresh local index\nby downloading new segments from S3
  S3-->>S: Segment files (async/background)
```

## 5. Deep dive — internals

### 5.1 Why segment replication beats document replication (for their workload)

📄 From the source: Elasticsearch replication was a bottleneck; DoorDash chose segment replication.

🧠 Engineering knowledge: what’s happening under the hood

- **Document replication** means:
  - Replicas receive a stream of document mutations.
  - Each replica performs indexing: analysis/tokenization, postings updates, merges, refreshes.
  - Indexing competes with search for CPU/cache/IO → tail latency spikes.
- **Segment replication** means:
  - Only the Indexer pays indexing/merge cost.
  - Searchers do mostly IO + read-only query execution.
  - Scaling serving becomes “add more searchers”.

This is especially compelling when you have:

- High search QPS and strict tail-latency SLOs
- High indexing throughput that would otherwise steal cycles from replicas

### 5.2 Lucene internals that matter for a platform search engine

📄 From Lucene docs:

- Index = many **segments**, each a complete searchable mini-index. Segments are immutable; merges create new segments; docids are internal and change on merge. 📄([Lucene index internals](https://lucene.apache.org/core/8_11_4/core/org/apache/lucene/index/package-summary.html))
- Field types:
  - **Postings**: inverted index for text terms.
  - **DocValues**: columnar storage for fast sort/facet.
  - **Points**: BKD trees for numeric/geo queries.

🧠 Engineering knowledge: how DoorDash likely maps this to product needs

- **Text fields**: name/description → postings + BM25.
- **Filters**: dietary tags, availability, store status → keyword fields / doc values.
- **Geo constraints**: delivery radius / polygons → points.
- **Join**: store ↔ item relationship → block-join or two-phase “local join”.
- **Embeddings**: optional KNN vectors for semantic matching. (DoorDash explicitly says they support KNN vectors as indexed fields.) 📄

### 5.3 “Namespaces” + relationships: modeling multiple document types

📄 From the source: DoorDash’s schema is declarative and supports:

- **Namespaces**: strongly typed document types.
- **Relationships between namespaces**: `local-join` and `block-join` (nested).

#### Local-join vs nested/block-join

📄 From the source:

- **Local-join**: parent references child; child indexed only if referenced; updates independently; but queries must execute sequentially.
- **Nested/block-join**: parent + children indexed together as a block; faster queries; but updates require reindexing the whole block.

📄 From Lucene join docs: Block-join requires indexing child documents first and parent last via `IndexWriter.addDocuments()`, then using `ToParentBlockJoinQuery` to map child matches to parent space. 📄([ToParentBlockJoinQuery](https://lucene.apache.org/core/9_11_1/join/org/apache/lucene/search/join/ToParentBlockJoinQuery.html))

🧠 Engineering knowledge: choosing between them

- Choose **block-join** when:
  - Parent and child change together
  - You need fast query-time joins
- Choose **local-join** when:
  - Children update frequently and independently
  - You can tolerate sequential query phases (e.g., find stores → then items)

### 5.4 Query planning pipelines + computed fields

📄 From the source:

- Query planning pipelines encapsulate business/domain logic (geo constraints, intent routing).
- Computed fields are calculated at query time and can implement BM25 or an ML model.

🧠 Engineering knowledge: why “query planning” is a platform superpower

- Keeps clients thin: “send user text + location + pipeline name”.
- Enables consistent behavior across clients (mobile/web/partners).
- Allows safe migration: you can roll out a new pipeline version in the control plane.

### 5.5 SQL-like API: why it exists

📄 From the source: DoorDash built an SQL-like API to express:

- keyword groups
- filters
- sorting
- returned fields
- join and dedupe operators

🧠 Engineering knowledge: tradeoffs

- Pros: declarative, stable, easier to integrate across many teams.
- Cons: you still need escape hatches for specialized ranking or query operators.

### 5.6 Multi-tenant isolation: “search stacks” + “generations”

📄 From the source:

- A **search stack** is a set of services dedicated to one particular index (tenant isolation).
- A **control plane** deploys a new **generation** gradually, with fixed versions of:
  - Docker image
  - index schema
  - fleet configuration
- Components within a generation communicate only with that generation.
- Searchers consume only indexes produced by the indexer of the same generation; brokers query only searchers of the same generation. 📄

🧠 Engineering knowledge: this is basically “blue/green per tenant”

- You avoid schema backward-compat headaches by versioning everything.
- You pay cost in deployment complexity and doubled resources during rollout.

### 5.7 Production optimization story: GC barriers + Lucene hot loops

📄 From the related source (2025 post): DoorDash later saw **CPU variance** and **sporadic latency spikes** in Searcher pods. They profiled “good” vs “bad” pods and found a hot Lucene method `org.apache.lucene.util.bkd.DocIdsWriter.readInts24` dominating CPU, and observed Shenandoah GC barriers inserted into hot JIT code. Switching Searcher GC from **Shenandoah → G1GC** reduced CPU overhead and improved latency; upgrading **Lucene 9 → 10.2** also helped. They report:

- p99.9 latency improved up to ~30% in production.
- CPU utilization dropped ~35–40% vs Shenandoah.
- Variance across replicas collapsed (more reliable autoscaling + canaries). 📄([Optimizing the platform](https://careersatdoordash.com/blog/doordash-optimizing-in-house-search-engine-platform/))

🧠 Engineering knowledge: key lesson

Tail latency issues in search engines often come from “close to the metal” effects:

- GC barrier costs
- branch mispredicts in tight loops
- memory locality in postings/points traversal

## 6. Scaling & performance math

📄 From the source: they report **50% p99.9 latency reduction** and **75% hardware cost decrease** after migrating.

💭 Assumption / hypothetical: Suppose:

- Search QPS peak = **50k QPS**
- p99.9 budget = **250 ms**
- Shards = **N** (chosen by index size and throughput)

### Why decoupling indexing matters for tail latency

If indexing consumes \(x\%\) CPU on replicas during peak, then a tail request that lands on a replica doing merges can blow p99.9. Segment replication makes serving replicas “mostly read-only”.

### Replica scaling is straightforward

- Add more Searchers to reduce per-node QPS.
- Broker fan-out cost grows with shard count; so you want:
  - enough shards for index size / indexing parallelism
  - but not so many that broker overhead dominates.

### Segment replication bandwidth check

💭 Suppose each shard produces 5 GB of new segments per 6-hour rebuild, and you have 20 searcher replicas:

- Data to distribute per rebuild = \(5\text{ GB} \times 20 = 100\text{ GB}\) per shard per cycle.
- If you rebuild every 6 hours, average bandwidth per shard = \(100\text{ GB} / 21600\text{ s} \approx 4.6\text{ MB/s}\).

This is often acceptable, especially if you:

- download in the background
- use delta fetches / only changed segment files
- compress and leverage CDN-like caching

## 7. Design decisions & alternatives

| Option | Pros | Cons |
| --- | --- | --- |
| **Stay on Elasticsearch** | Mature, managed options | Document replication + limited relationships; less control over internals (their pain points) 📄 |
| **Solr / OpenSearch** | Familiar Lucene ecosystem | Similar replication/indexing coupling depending on architecture |
| **Build on Lucene (DoorDash choice)** | Maximum control; can implement segment replication + custom joins + platform semantics | Significant engineering + ops burden |

📄 From the source: they chose Lucene because it provides primitives; they built opinionated services on top.

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
| --- | --- | --- | --- | --- |
| **Indexer down** | Missing new segment uploads; control plane alerts | Freshness degrades | Fail over to last good generation; restart indexer | HA for ingestion pipelines; backpressure |
| **S3 outage / throttling** | Download failures; increased refresh lag | Searchers can’t refresh | Keep serving old segments; retry with backoff | Multi-region buckets; caching; staged rollouts |
| **Searcher serves corrupt/incomplete segments** | Checksum mismatch; open index failure | Query errors/crashes | Roll back to previous snapshot | Atomic publish: download→verify→swap |
| **Broker fan-out overload** | Broker CPU/latency monitors | Higher p99.9 | Scale brokers; reduce shards queried | Query routing; caching; partial results policies |
| **Generation mismatch** | Control plane invariants violated | Wrong results / failures | Block cross-generation traffic | Hard routing by generation id (as described) 📄 |
| **Hot shards / skew** | Uneven shard latency | Tail latency | Re-shard; rebalance | Choose shard keys carefully; monitor cardinality |
| **GC/JIT regressions** | Replica variance; perf profiles | p99.9 spikes | Change GC/config; upgrade Lucene | Perf canaries; profile in prod-like workloads 📄 |

## 9. Critical evaluation

- **Strengths**
  - 📄 Clear separation of concerns (indexing vs serving) → predictable scaling.
  - 📄 Control plane + generations reduce schema-compat friction for a multi-tenant platform.
  - 🧠 Segment replication exploits Lucene’s immutable segments in a “systems-friendly” way.

- **Weaknesses / risks**
  - 🧠 Operational complexity moves in-house: S3 distribution, consistency, rollouts, debugging Lucene internals.
  - 🧠 Broker can become a bottleneck at high shard counts.
  - 🧠 Join semantics are costly; careful modeling is needed to avoid slow queries.

- **Potential improvements**
  - 🧠 Use adaptive query fan-out: query only shards likely to match (routing indexes).
  - 🧠 Add per-tenant SLO enforcement and admission control.
  - 🧠 Provide “explain” tooling for query planning pipelines and computed fields.

## 10. Interview angle (Staff / Principal)

### How to present this design in an interview

- **Start with the scaling constraint**: indexing traffic was interfering with serving (tail latency + cost).
- **Explain segment replication** as the key architectural pivot.
- **Walk through one query** end-to-end with Broker + Query Planning + shard fan-out + merge.
- **Call out platform concerns**: multi-tenancy, isolation, deployment generations, rollbacks.
- **Finish with “close-to-metal” ops**: profiling JIT/GC and upgrading Lucene to eliminate replica variance.

### Follow-up questions with model answers

- **Q: Why does segment replication help p99.9?**  
  **A:** Because serving replicas stop doing heavy indexing/merges; they mostly read and search immutable segments, so CPU and GC variance drops. 📄/🧠

- **Q: How do you support “store + item” relationships?**  
  **A:** Either (a) block-join/nested indexing (Lucene `ToParentBlockJoinQuery`) for faster queries, or (b) local-join with sequential queries to allow independent updates. DoorDash supports both. 📄

- **Q: Why add query planning instead of leaving it to clients?**  
  **A:** Centralizing keeps behavior consistent, reduces duplicated business logic across teams, and lets the platform evolve query semantics without breaking every client. 📄/🧠

### Common mistakes

- **Ignoring broker scalability** (fan-out cost).
- **Treating docids as stable identifiers** (Lucene docids change on merge). 📄
- **Underestimating operations**: generation rollouts, segment distribution, and failure recovery.

## 11. Key insights & reusable patterns

- **Exploit immutable artifacts for replication** (segments, SSTables, snapshots).
- **Decouple write-path and read-path scaling** for better tail latency.
- **Version everything (“generations”)** to make schema/config changes safe at scale.

## 12. Common misconceptions

- **“Lucene = Elasticsearch”**  
  Elasticsearch is a distributed product built on Lucene; Lucene is the library. Using Lucene directly gives control but requires building distributed systems around it. 🧠

- **“Joins are free in search engines.”**  
  Joins often require careful indexing layout (block-join) or multiple phases; they can dominate latency if misused. 🧠📄

## 13. Revision cheat sheet

- **Core components**: Indexer (build segments) → S3 (replicate) → Searchers (serve) + Broker (fan-out/merge) + Query Planning (rewrite) + Control Plane (generations).
- **Key idea**: segment replication decouples indexing from search scaling.
- **Schema model**: namespaces + relationships + computed fields + planning pipelines.
- **Ops lesson**: tail latency can be GC/JIT + Lucene hot-loop driven.

## 14. Self-test questions

<details><summary>What are Lucene “segments” and why are they good replication units?</summary>
Segments are immutable sub-indexes that Lucene writes and later merges. Because they don’t change in-place, you can replicate them by copying files (e.g., via S3) and atomically switching searchers to a new segment set after verification. 📄/🧠
</details>

<details><summary>What’s the difference between document replication and segment replication?</summary>
Document replication replicates write operations; every replica performs indexing work. Segment replication replicates already-built segment files; search replicas focus on query serving and refresh by downloading immutable segments. 📄/🧠
</details>

<details><summary>When would you prefer block-join over a local-join relationship?</summary>
Prefer block-join when you need faster query-time joins and can tolerate reindexing the whole parent+children block on updates. Prefer local-join when you need independent updates but can accept sequential query execution. 📄/🧠
</details>

<details><summary>Why did DoorDash switch Searcher GC from Shenandoah to G1GC in one stack?</summary>
They observed hot Lucene code spending significant cycles on Shenandoah’s load/store barriers (needed for concurrent evacuation). G1GC had higher pause times but reduced barrier overhead, improving CPU utilization and tail latency for their workload. 📄
</details>

## References

- DoorDash — [Introducing DoorDash’s in-house search engine](https://careersatdoordash.com/blog/introducing-doordashs-in-house-search-engine/)
- DoorDash — [Optimizing DoorDash’s in-house search engine platform](https://careersatdoordash.com/blog/doordash-optimizing-in-house-search-engine-platform/)
- Apache Lucene — [Index internals (segments, postings, doc values, points)](https://lucene.apache.org/core/8_11_4/core/org/apache/lucene/index/package-summary.html)
- Apache Lucene — [BM25Similarity](https://lucene.apache.org/core/10_5_1/core/org/apache/lucene/search/similarities/BM25Similarity.html)
- Apache Lucene — [ToParentBlockJoinQuery](https://lucene.apache.org/core/9_11_1/join/org/apache/lucene/search/join/ToParentBlockJoinQuery.html)
- Apache Lucene — [KnnFloatVectorField (HNSW)](https://lucene.apache.org/core/9_12_3/core/org/apache/lucene/document/KnnFloatVectorField.html)
