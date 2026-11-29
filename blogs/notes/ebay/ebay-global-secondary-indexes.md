# eBay’s Global Secondary Indexes — Explained

> **Source:** [eBay’s Global Secondary Indexes](https://innovation.ebayinc.com/stories/ebays-global-secondary-indexes/) · eBay · Nov 30, 2021
> **Concept:** 05-databases-storage-and-caching
> **Related sources used:** none (the post links references, but they were not fetched)
> **Access notes:** Source was provided as local text at `sources/cache/ebay-global-secondary-indexes.md`. Original images were not captured, so diagrams below are recreated from the text.
> **Reading time:** ~45 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

📄 From the source: eBay has an in-house, cloud-native distributed database platform called **NuData** that has been in production for ~4 years (at the time of writing), stores **petabytes** of critical eBay data (items, orders, payments), and spans multiple data centers.

📄 From the source: This post explains how eBay built a **Global Secondary Index (GSI)** service for NuData that is **real-time**, **distributed**, **performant**, and (for the use cases discussed) **consistent**.

📄 From the source: The authors list the GSI system’s “full-fledged features” as:
- High scalability via a horizontally scalable architecture that does not limit index volume.
- Fault tolerance via replicas in local and remote geo locations, using eBay’s open-source **NuRaft** (a production Raft implementation).
- High performance by serving reads from replicas and using eBay’s storage engine **Jungle** to optimize storage performance.
- Flexible resource management to support dynamically changing customer requirements (adding/removing capacity).
- A self-served GSI schema design tool that helps application teams define and deploy GSIs.

📄 From the source: They motivate GSI with a concrete use case: a “Listing Draft” service. When a seller starts a listing but doesn’t finish, they can save an incomplete listing as a **draft** and return later.

📄 From the source: Suppose a seller (user) wants to find their drafts with **start price** in a range (example range: \($6\)–\($10\), and later \($6\)–\($7\)). We can think of each draft as a **document**.

📄 From the source: The query sounds simple until you consider how the database stores documents at scale. NuData partitions data into many **shards**. The same user’s documents are typically spread across many shards because the shard assignment is based on the **hash of the primary key** (listing ID), not user ID.

📄 From the source: They intentionally avoid using user ID for sharding because of “Power Sellers” who can update many listings in a single request—if sharded by user ID, that could overwhelm a shard (hot partition).

📄 From the source: With this primary-key hashing, a query like “user = U, start_price in [6, 7]” would require visiting **all shards** (a scatter-gather query). An exhaustive search across all shards would be unacceptable latency.

📄 From the source: A traditional optimization is a **Local Secondary Index (LSI)**—an index per shard, sorted by relevant fields (here, a composite sort by (User ID, Start Price)). That speeds the search *within a shard*, but you still must query every shard because each shard holds only a slice of the user’s documents.

📄 From the source: Even if you query shards in parallel, some query types still require expensive central post-processing. Example: if the query requires sorting results (“sort by”), a central entity must collect matches from all shards and sort them. When users have many documents, this makes meeting a strict response-time SLA hard.

📄 From the source: eBay’s approach is to build a **Global Secondary Index**: an index that is *separate* from the base listing shards, but structured so that finding “a user’s entries” yields **coverage for the whole system** for that user and query shape.

📄 From the source: A key claimed benefit is that scanning the GSI avoids visiting the listing data shards. After scanning GSI:
- If the query only needs fields present in the GSI (example given: “get quantity for (user ID, start price)”), GSI can answer directly.
- If the query needs other fields (example given: created date), then the system fetches original data by the **Primary Key (Listing ID)** from the one specific shard that owns it—this is cheaper than searching every shard.
- If the query frequently needs additional fields, you can create another GSI that includes those fields, potentially eliminating base-shard fetches.

📄 From the source: Although GSI is not a new idea, the authors state only a few companies provide GSI at the scale eBay needs. They present the system’s challenges and solutions, focusing on scalability first.

📄 From the source: A big reality is that production apps often need **multiple** GSIs per dataset, and in some cases **total GSI storage can exceed base data storage**. That pushes them toward a separate sharded environment for GSIs.

📄 From the source: Their scalable design groups multiple GSIs by a shared **sharding key** (chosen from fields in the GSI key). Index entries with the same sharding key—across different GSIs—are placed in the same GSI shard. This requires careful schema design.

📄 From the source: They highlight a crucial schema-design pitfall: if “all entries with the same sharding key” are too large to fit in one shard, then a query by that sharding key again requires visiting multiple shards, undermining GSI’s main benefit.

📄 From the source: Their guideline is to choose **high-cardinality fields** as sharding keys. Because good design requires both application knowledge (document structure and query patterns) and platform knowledge (storage and query behavior), they built a **GSI schema definition** and a self-serve workflow where NuData educates customers and customers can register and deploy GSIs themselves.

📄 From the source: For fault tolerance, they replicate across local and remote zones to survive server outages and natural disasters.

📄 From the source: Their core replication component is **NuRaft**, based on the **Raft** consensus protocol. In each replication group, one node is leader and takes writes/updates; followers replicate and can serve reads. Leaders can change automatically on failure or manually for operational needs.

📄 From the source: For performance, the storage engine matters because it must efficiently support:
- Search by **key** (to find GSI entries).
- Search by **sequence number** (to support Raft log replication and snapshotting).

📄 From the source: They use eBay’s open-source storage engine **Jungle** for both: storing GSI entries and storing replicated logs.

📄 From the source: Requirements change frequently. In their horizontally scalable architecture, they can add/remove shards/replicas. At the time of writing they support **increasing capacity by splitting a shard into two**, and are working on “finer” scaling up and down.

📄 From the source: In the end-to-end architecture: customer apps send read/write requests to a **service node**, which is fault tolerant. The service node talks to both base **data shards** and **GSI shards**. Writes land on data shards first; then an **extractor** produces GSI entries per customer-defined schema and routes them to the correct GSI shard by sharding key. Reads: if the query fields are covered by a schema, a proxy forwards the query to the GSI shard rather than the data shard.

📄 From the source: What’s next includes (1) better capacity management and (2) adding **synchronous and unique GSI** (planned early 2022). The current GSI in this article is updated **eventually consistently**.

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| NuData | 📄 From the source: eBay’s in-house, cloud-native distributed database platform storing critical eBay data across multiple data centers. |
| document | 📄 From the source: a “Listing Draft” record; used as a generic name for an application’s stored object. |
| listing ID | 📄 From the source: the primary identifier used to shard base listing data (hash(listing_id) decides shard). |
| user ID | 📄 From the source: seller identifier; deliberately *not* used as the base shard key to avoid hot partitions for power sellers. |
| shard | A partition of the dataset stored/served by a subset of nodes, used to scale storage and throughput horizontally. |
| partitioning / sharding | The act of splitting a dataset into shards so each shard holds a subset of records. |
| primary key | The key that uniquely identifies a record and determines its home shard in hash-sharded systems. |
| hash-based sharding | Mapping records to shards by hashing a key (here listing ID) so load spreads evenly across shards. |
| hot partition (hot shard) | When one shard receives disproportionate traffic or data due to skew in the shard key (e.g., sharding by user ID for very active users). |
| scatter-gather query | Query strategy that fans out to many/all shards, then merges results, often with high tail latency. |
| SLA | A target response time / availability objective the system must meet reliably, including during traffic spikes and failures. |
| secondary index | A data structure that lets you query by fields other than the primary key (e.g., by (user_id, start_price)). |
| Local Secondary Index (LSI) | 📄 From the source: per-shard secondary index that speeds searching inside one shard but does not avoid querying many shards. |
| Global Secondary Index (GSI) | 📄 From the source: a secondary index stored in a separate sharded environment, designed so a query can hit one relevant index shard instead of all base shards. |
| index entry | A smaller record stored in the index, typically containing key fields (and optionally some projected fields) plus a pointer (primary key) to the base record. |
| composite key | A key made from multiple fields, like (user_id, start_price), enabling queries by prefix and range over suffix. |
| sort key | Fields that define how index entries are ordered within an index; controls which range queries are efficient. |
| range query | Query like start_price in [6, 7] that relies on ordered keys to scan a contiguous key range efficiently. |
| sharding key (for GSI) | 📄 From the source: the field(s) used to choose *which GSI shard* holds a given index entry (and thus which shard a query should hit). |
| cardinality | Number of distinct values a field can take; high-cardinality shard keys reduce the risk that one key maps to too much data. |
| schema (GSI schema) | 📄 From the source: a customer-defined specification describing which fields become keys/attributes in the GSI and how sharding is done. |
| schema design tool | 📄 From the source: self-served tool/process that helps customers collaborate with NuData and deploy GSI schemas efficiently. |
| replica | A copy of the same shard’s state on another node/zone so the service remains available during failures and can serve reads. |
| availability zone / geo replica | Replicas placed locally and in remote geographies to survive both small failures (server outage) and large ones (disaster). |
| NuRaft | 📄 From the source: eBay’s open-source Raft-based replication library used for leader election, membership changes, and log replication. |
| Raft | A consensus protocol that replicates a log of commands across nodes with a leader/follower model to keep replicas consistent. |
| leader | The single node in a Raft group that accepts writes/updates and drives replication to followers. |
| follower | Nodes that replicate the leader’s log; in this system they can also serve read requests. |
| log replication | Raft’s mechanism for copying an ordered sequence of updates from leader to followers so state converges. |
| sequence number | 📄 From the source: an ordered identifier used to retrieve entries by order, needed for Raft log replication and snapshotting. |
| snapshot (Raft snapshot) | A compact checkpoint of state that lets replicas catch up without replaying the entire history of logs. |
| storage engine | The component that persists data on disk and provides efficient read/write primitives (key lookups, range scans, etc.). |
| Jungle | 📄 From the source: eBay’s open-source storage engine used for storing GSI entries and replicated logs, optimized for key and sequence-number access. |
| extractor | 📄 From the source: component that derives GSI entries from newly written base documents according to the schema. |
| proxy (query proxy) | 📄 From the source: logic that routes read requests to either data shards or GSI shards depending on which fields the query uses and what schemas exist. |
| eventual consistency | Updates propagate asynchronously so reads may temporarily see stale index state (the current GSI behavior described). |
| synchronous GSI | 📄 From the source: planned feature where index updates are applied in-line with writes so the index reflects writes immediately. |
| unique GSI | 📄 From the source: planned feature where the index enforces uniqueness constraints on indexed keys. |
| shard split | 📄 From the source: current capacity-increase method that splits one shard into two to store more documents and increase throughput. |

## TL;DR (5 bullets max)

- **GSI is how NuData avoids scatter-gather:** instead of querying every base shard (even with LSIs), NuData can route many queries to a single relevant **GSI shard**.
- **The hard part is the key design:** pick a **high-cardinality GSI sharding key** so “all entries for that key” fit in one shard, preserving GSI’s one-shard lookup benefit.
- **Availability comes from Raft replication:** each shard is replicated with **NuRaft (Raft)**—one leader takes writes, followers replicate and can serve reads.
- **Performance depends on the storage engine:** eBay uses **Jungle** to support both key lookups (index reads) and sequence-number reads (Raft logs/snapshots).
- **Today it’s eventually consistent:** synchronous and unique GSIs were stated as upcoming features beyond the system described in the article.

## 1. Prerequisites — concepts you need first

### Hash-based sharding (and why it forces scatter-gather)
**What it is:** A way to pick a shard by computing `shard = hash(primary_key) % N`.
**Why it matters here:** NuData shards by `listing_id`, so a single user’s listings are spread across many shards.
**How it works (tiny example):** Suppose 4 shards and `hash(listing_id)` maps IDs {L1,L5}→0, {L2}→1, {L3,L7}→2, {L4,L6}→3. A user U owns {L1..L7}. To find “U’s drafts with price in [6,7]”, you must ask all 4 shards because U’s docs are everywhere.

### Secondary indexes: turning “filter” into “lookup + scan”
**What it is:** An auxiliary structure sorted by a key derived from non-primary fields, enabling fast lookup and range scans.
**Why it matters here:** The query is by (user_id, start_price), not by listing_id.
**How it works (tiny example):** Store index keys like `(user_id, start_price, listing_id)`. To find prices 6–7 for user U, you do one seek to `(U,6,...)` then sequentially scan until `(U,7,...)` ends.

### Local vs global indexes in a sharded database
**What it is:** An **LSI** lives on each base shard; a **GSI** lives in its own sharded system.
**Why it matters here:** LSIs speed per-shard scans but don’t reduce the number of shards you must query.
**How it works (tiny example):** With 100 base shards, LSI means 100 fast scans plus a merge. With well-designed GSI, a query can hit 1 index shard (plus optional targeted base fetches).

### Composite keys: prefix lookup + suffix range
**What it is:** Ordering keys lexicographically by multiple fields.
**Why it matters here:** `(user_id, start_price)` supports “all entries for user U” and “U within a price range”.
**How it works (tiny example):** Sorted keys: (U,5.99), (U,6.00), (U,6.50), (U,7.00), (V,1.00). A range scan for U in [6,7] touches the contiguous block between (U,6.00) and (U,7.00).

### High cardinality sharding keys (avoiding ‘too-big per key’)
**What it is:** Choosing shard keys with many distinct values so each key’s total data stays small.
**Why it matters here:** 📄 From the source: if “all entries with the same sharding key” don’t fit in one shard, your GSI query again needs multiple shards.
**How it works (tiny example):** If sharding by `user_id` and one user has 50M entries, that key’s data might exceed one shard. If sharding by `(user_id, listing_category)` (hypothetical) and the user’s entries are spread across many categories, each shard-key bucket is smaller.

### Raft replication (NuRaft): why one leader matters
**What it is:** A consensus protocol where a leader orders updates in a log and replicates them to followers.
**Why it matters here:** 📄 From the source: GSI shards are replicated locally and remotely; leader takes writes, followers replicate and can serve reads.
**How it works (tiny example):** Client sends `Put(index_key→value)` to leader. Leader appends entry at seq=101, sends AppendEntries to followers, waits for replication quorum, then commits seq=101 and replies success.

### Eventual vs synchronous index maintenance
**What it is:** Eventual consistency applies index updates asynchronously; synchronous updates index in the write path.
**Why it matters here:** 📄 From the source: current GSI is eventually consistent; synchronous/unique GSI is future work.
**How it works (tiny example):** If base write happens at t=0 and index update arrives at t=50ms, a read at t=20ms may miss the new index entry. Synchronous GSI would update index before acknowledging the write.

## 2. The problem

📄 From the source: NuData needs to support fast queries over massive datasets split across shards, where user-owned documents are distributed across shards due to primary-key hashing.

- **Functional requirements** (implied by the use case):
  - Query documents by a non-primary field: `(user_id, start_price)` with range predicates.
  - Support different query shapes: filtering, “sort by”, fetching projected fields, counts/quantities.

- **Non-functional requirements** (stated and implied):
  - **Low latency with an SLA** even when a user’s data spans many shards.
  - **High availability** across server outages and geo disasters.
  - **High scalability**: multiple GSIs, potentially total GSI storage > base storage.
  - **Operational agility**: users’ requirements change; system must scale capacity.

📄 From the source: The previous pattern (LSI per base shard) still forces scatter-gather and sometimes centralized processing (merge/sort), which makes worst-case latency hard to bound.

## 3. The solution at a glance

📄 From the source: Build a separate, horizontally scalable **GSI service** where index entries are partitioned by a carefully chosen **GSI sharding key**, replicated via **NuRaft**, and stored in **Jungle**.

```mermaid
flowchart LR
  A["Customer application"] -->|"read/write"| S["Service node (stateless, fault-tolerant)"]

  subgraph DATA["Base data plane (NuData)"]
    D1["Data shard 1"]
    D2["Data shard 2"]
    Dn["Data shard N"]
  end

  subgraph GSI["Index plane (GSI service)"]
    P["Query proxy / router"]
    E["Extractor (creates index entries)"]

    subgraph GSH["GSI shards (replicated)"]
      G1["GSI shard 1"]
      G2["GSI shard 2"]
      Gn["GSI shard M"]
    end
  end

  S -->|"write base doc"| DATA
  S -->|"if schema matches, emit index entry"| E
  E -->|"route by GSI sharding key"| GSH

  S -->|"read query"| P
  P -->|"if query covered by schema"| GSH
  P -->|"else"| DATA

  GSH -->|"optional: return listing_ids"| S
  S -->|"optional: fetch base docs by listing_id"| DATA
```

One-paragraph intuition: Instead of asking every base shard “do you have any of user U’s listings in [6,7]?”, NuData maintains a dedicated index partitioning where “all of U’s index entries” can be reached by visiting one **relevant** GSI shard (assuming a good sharding key), so reads become targeted and predictable.

## 4. How it works — step by step

### Running example (concrete data)
We’ll follow the blog’s Listing Draft use case.

💭 Assumption / hypothetical: A user `U42` has drafts with listing IDs `{L1, L2, L3, L4, L5}` and start prices:
- `L1: $5.00`
- `L2: $6.25`
- `L3: $9.99`
- `L4: $7.00`
- `L5: $12.50`

Query: “Find drafts for `U42` with `start_price` in \([6, 10]\).”

### Step-by-step flow

1. **Write path: base write lands first**
   - 📄 From the source: app sends a write for a new document to a service node.
   - Service node routes the write to the base **data shard** determined by `hash(listing_id)`.

2. **Extractor derives index entry**
   - 📄 From the source: if the document is covered by a deployed GSI schema, an **extractor** generates a GSI entry.
   - Example index key (from the blog’s conceptual design): `(user_id, start_price)` plus the primary key `listing_id`.

3. **Route index entry to the correct GSI shard**
   - 📄 From the source: the GSI shard is determined by a **sharding key** defined by the schema.
   - The chosen sharding key should ensure that the set of entries for that key fits in one GSI shard.

4. **Read path: route query to GSI if covered**
   - 📄 From the source: if the read query includes fields covered by the schema, a proxy forwards it to the relevant GSI shard.
   - The GSI shard performs an ordered lookup + range scan and returns matching entries.

5. **Optional: fetch full documents by primary key**
   - 📄 From the source: if the query needs fields not in GSI, the service node fetches original documents by `listing_id` from the specific owning data shard(s) (targeted reads, not scatter-gather).

### Sequence diagram (read query)

```mermaid
sequenceDiagram
  participant App as Customer app
  participant SN as Service node
  participant PX as GSI proxy/router
  participant GS as Relevant GSI shard
  participant DS as Data shard (by listing_id)

  App->>SN: ReadQuery(user_id=U42, start_price in [6,10])
  SN->>PX: Route(query)
  PX->>GS: RangeScan(sharding_key=..., key_prefix=(U42), range=[6,10])
  GS-->>PX: IndexHits[(listing_id, start_price, ...projected...)]
  PX-->>SN: IndexHits
  SN->>DS: Get(listing_id=L2)
  SN->>DS: Get(listing_id=L3)
  SN->>DS: Get(listing_id=L4)
  DS-->>SN: Documents
  SN-->>App: Results
```

## 5. Deep dive — internals

### 5.1 Why LSI still can’t give predictable latency

In simple terms: **LSI makes each shard fast, but the system still has to ask every shard**, and the slowest shard (tail latency) dominates.

📄 From the source: LSI is an index per base shard sorted by fields like (user ID, start price). It speeds searching within a shard but still requires visiting all shards.

Worked example (fanout):
- 💭 Assumption / hypothetical: 200 base shards, per-shard LSI range scan is usually 2 ms but p99 is 20 ms.
- Parallel scatter-gather latency is roughly the **max** of shard latencies + merge overhead.
- Even if 199 shards answer in 2 ms, one shard at 20 ms sets the end-to-end time to ~20 ms (plus coordination).

ASCII sketch (scatter-gather + merge):

```
Query(U42, price 6..10)
  |-> shard 1 (LSI scan) -> hits
  |-> shard 2 (LSI scan) -> hits
  |-> ...
  |-> shard N (LSI scan) -> hits
        |
        v
  coordinator merges/sorts/limits
```

📄 From the source: If the query requires “sort by”, the coordinator must sort results collected from all shards, which can be expensive if there are many hits.

### 5.2 What “global” really means in GSI

In simple terms: **GSI reorganizes index entries so one targeted index shard covers the whole system for the query’s partition key** (the sharding key), avoiding “visit all base shards”.

📄 From the source: Conceptually, if you find a user’s entries in GSI (orange rows in their figure), you cover all of that user’s documents in the system.

Recreated “Figure 4” idea (conceptual):

```mermaid
flowchart TB
  subgraph Base["Base data shards (sharded by hash(listing_id))"]
    B1["Shard A: ... L1(U42,$5), L9(U7,$3) ..."]
    B2["Shard B: ... L2(U42,$6.25) ..."]
    B3["Shard C: ... L4(U42,$7.00) ..."]
    B4["Shard D: ... L3(U42,$9.99) ..."]
  end

  subgraph Index["GSI entries (sharded by GSI sharding key)"]
    I1["GSI shard X: (U42,$5)->L1, (U42,$6.25)->L2, (U42,$7)->L4, (U42,$9.99)->L3"]
    I2["GSI shard Y: other users..."]
  end

  Base -->|"extract subset of fields"| Index
```

Important nuance (from the blog): GSI avoids base shard scans, but **it may still need base shard point-gets** to fetch fields not stored in the index.

### 5.3 Designing a scalable multi-GSI architecture

In simple terms: **you’ll need many GSIs**, so you shard GSIs too, and you co-locate related index entries across GSIs by a shared sharding key.

📄 From the source: A single GSI can’t cover all query types because the sort key structure dictates which queries are efficient (e.g., an index sorted by (user_id, start_price) doesn’t help “find all documents created on date D across all users”).

📄 From the source: Some production apps needed more storage for GSI than for original documents, motivating a separate sharded GSI environment.

Recreated “Figure 5” idea (multiple GSIs share a sharding key):

```mermaid
flowchart LR
  subgraph G["GSI service"]
    subgraph S1["GSI shard 1 (sharding_key bucket = K1)"]
      A1["GSI_A entries for K1"]
      B1["GSI_B entries for K1"]
      C1["GSI_C entries for K1"]
    end
    subgraph S2["GSI shard 2 (bucket = K2)"]
      A2["GSI_A entries for K2"]
      B2["GSI_B entries for K2"]
      C2["GSI_C entries for K2"]
    end
  end

  Q["Query with sharding_key=K1"] --> S1
```

🧠 Engineering knowledge: Co-locating by sharding key reduces multi-index fanout: if a request needs to consult multiple GSIs for the same key, it can do so within one shard/service boundary.

### 5.4 The biggest foot-gun: choosing the wrong GSI sharding key

In simple terms: **GSI only stays ‘global’ if the data for one sharding key fits in one shard**.

📄 From the source: They illustrate two cases: (a) entries with the same sharding key fit in one shard (good), (b) they overflow and must span multiple shards (bad), undermining the “visit only one shard” benefit.

Recreated “Figure 6” idea (good vs bad):

```mermaid
flowchart TB
  subgraph Good["Good sharding key (high cardinality)"]
    G1["Bucket K1 (small) -> shard A"]
    G2["Bucket K2 (small) -> shard B"]
    G3["Bucket K3 (small) -> shard C"]
  end

  subgraph Bad["Bad sharding key (low cardinality or heavy skew)"]
    B1["Bucket Kbig (too large)"] --> BA["shard A"]
    B1 --> BB["shard B"]
    B1 --> BC["shard C"]
  end
```

Practical design checklist (grounded in the blog’s guidance):
- 📄 From the source: Prefer **high-cardinality** fields as sharding key.
- 🧠 Engineering knowledge: Check both **data cardinality** and **traffic cardinality**. A key may be high-cardinality in data but low-cardinality in queries (hot keys).
- 🧠 Engineering knowledge: Estimate “bytes per sharding key” and ensure it fits under shard capacity with headroom.

### 5.5 Schema workflow: why self-serve matters

In simple terms: **index design is a product**, not just a data structure—teams need a clear schema language and deployment path.

📄 From the source: Customers understand their document structure and query patterns; the NuData team understands storage requirements and query behavior. To make this collaboration scalable, they built a **schema definition** and educated customers so customers can register and deploy their own GSIs.

Worked example schema (illustrative, not from the post):

```text
GSI ListingDraftByUserPrice
  sharding_key: user_id
  sort_key: (user_id, start_price)
  projected_fields: (listing_id, start_price, quantity)
```

💭 Assumption / hypothetical: If a team later needs `created_date` frequently, they might add another GSI with `projected_fields += created_date` (or a new index with different sort keys), trading more index storage for fewer base fetches.

### 5.6 Fault tolerance: replication with NuRaft

In simple terms: **each shard is a replicated state machine**—one leader orders writes, followers replicate, and failover replaces leaders.

📄 From the source: NuRaft is based on Raft and supports leader election, membership management, and log replication, plus production-focused features.

Recreated “Figure 7” idea (leader replicates; followers can read):

```mermaid
flowchart LR
  C["Client/service node"] -->|"writes"| L["Leader"]
  L -->|"replicate log"| F1["Follower 1"]
  L -->|"replicate log"| F2["Follower 2"]
  L -->|"replicate log"| F3["Follower 3 (remote geo)"]

  C -->|"reads"| F1
  C -->|"reads"| F2
```

🧠 Engineering knowledge: Serving reads from followers improves read scalability and availability, but you must define what “read consistency” means (leader-read, quorum-read, or follower-read with possible staleness). The blog claims “extremely fast and consistent” GSIs, while later stating the current design is “eventually consistent”; in practice, those can both be true depending on whether “consistent” refers to per-shard replication consistency vs cross-system freshness.

### 5.7 Storage engine: why key + sequence-number access matters

In simple terms: **GSI storage must act like a fast key-value store and like a log**.

📄 From the source: Two access patterns are required:
- Search by key: find a GSI entry given a key.
- Search by sequence number: support Raft log replication and snapshot.

📄 From the source: eBay uses **Jungle** as the storage engine for both GSI entries and replicated logs.

Table: operations implied by the post

| Operation | Needed for | Storage primitive |
|---|---|---|
| `Get(key)` | point lookup of an index entry | key lookup |
| `RangeScan(prefix, lo..hi)` | range queries like (user_id, start_price range) | ordered iteration |
| `GetBySeq(seq)` | follower catch-up / log replay | sequence-number lookup |
| `IterateSeq(from..to)` | snapshot building / replication | sequential reads by seq |

💭 Assumption / hypothetical: Many storage engines can do key lookups; fewer provide efficient “by sequence” access without additional indexing or log-structuring. That is likely why Jungle is emphasized.

### 5.8 Resource management: shard splits and beyond

In simple terms: **you scale the index service by changing shard boundaries and replica counts**, but doing it safely is hard.

📄 From the source: They support scaling by **splitting a shard into two** to increase capacity. They’re working on finer-grained scale-up/scale-down to manage resources efficiently.

🧠 Engineering knowledge: A shard split usually requires:
- Re-partitioning key ranges (or re-hashing), moving a subset of keys to a new shard.
- Updating routing metadata so proxies send reads/writes to the new shard.
- Ensuring replication groups are created and caught up before cutover.

Recreated shard-split flow (illustrative):

```mermaid
flowchart TD
  A["Shard S nearing capacity"] --> B["Provision new shard S2 (create NuRaft group, storage)"]
  B --> C["Choose new partitioning (ranges or buckets)"]
  C --> D["Move/copy the affected keyspace to S2"]
  D --> E["Catch up replication, verify checksums"]
  E --> F["Update routing metadata in proxies"]
  F --> G["Shift traffic (canary -> full)"]
  G --> H["Finalize: cleanup old placement"]
```

Tiny worked example (range split):
- 💭 Assumption / hypothetical: a GSI shard stores keys in the range `[0, 100)`.
- Split point at `50` yields shard S keeps `[0, 50)` and shard S2 serves `[50, 100)`.
- After routing metadata updates, queries whose key hashes fall in `[50, 100)` go directly to S2.

## 6. Scaling & performance math

(These calculations are illustrative and labeled as hypothetical; the post does not provide exact performance numbers.)

### Scatter-gather vs targeted GSI read

💭 Assumption / hypothetical:
- Base has 500 shards.
- Per-shard LSI scan p50 = 2 ms, p99 = 25 ms.
- Coordinator merge cost = 3 ms.

**LSI scatter-gather (parallel):** end-to-end ≈ max(shard latency) + merge ≈ 25 + 3 = **28 ms** p99.

**GSI targeted:**
- One GSI shard range scan p99 = 5 ms.
- Optional base fetches: say 20 listing_ids, each point-get p99 = 2 ms, done in parallel → ~2 ms.
- Total ≈ 5 + 2 = **7 ms** p99.

🧠 Engineering knowledge: The biggest win is removing fanout and therefore removing “max of many shards” tail latency.

### Storage overhead of projecting more fields into GSI

💭 Assumption / hypothetical:
- Base document size avg 2 KB.
- Index entry with minimal fields (user_id, start_price, listing_id) avg 64 B.
- Projecting 5 extra fields adds 100 B.

Then per document:
- Minimal index overhead ≈ 64 B (3.2% of base).
- With projections ≈ 164 B (8.2% of base).

📄 From the source: Some apps needed more total GSI storage than base storage because they maintained multiple GSIs; the multiplicative factor can dominate.

### What changes at 10× / 100× scale

- **10× more documents**: Fanout hurts more (more shards, more tail). GSI benefit increases if sharding key remains well-distributed.
- **100× more queries**: Read scaling can come from serving reads from **replicas** (followers) as stated, but write throughput still bottlenecks at leaders for each shard unless you increase shard count.
- **Index count explosion**: As the number of GSIs grows, schema governance and capacity management become the bottleneck as much as raw storage.

## 7. Design decisions & alternatives

### Why a separate GSI plane?

📄 From the source: Multiple GSIs can require massive storage, sometimes more than base. A separate sharded index environment makes that feasible.

🧠 Engineering knowledge: Separating “index plane” from “data plane” also isolates workloads: range scans and index maintenance can be tuned independently from base document storage.

### Alternatives (general, not specific to eBay)

| Approach | Pros | Cons | When it’s a good fit |
|---|---|---|---|
| LSI + scatter-gather | Simple; index close to data | Tail latency from fanout; expensive merges/sorts | Small shard count, small per-user data, weak SLA |
| Denormalized “query table” per access pattern | Predictable reads | High write amplification; complex consistency | A few stable query patterns |
| External search system (e.g., inverted index) | Powerful queries, ranking | Operationally heavy; consistency lag; different semantics | Full-text / complex search, not strict DB semantics |
| Built-in GSI (like in some NoSQL DBs) | Developer convenience | Limits, cost, and features depend on product | When a managed DB meets requirements |
| Materialized view pipeline | Flexible; can precompute | Complexity; lag; recovery required | Analytics-like queries or eventual consistency acceptable |

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| Leader node crash in a GSI shard group | Raft leader heartbeat timeout; leadership election | Writes stall briefly; reads may continue from followers | NuRaft elects new leader; clients retry | Run 3–5 replicas; automate retries and leader discovery |
| Network partition between replicas (local or geo) | Raft can’t reach quorum; elevated replication lag | Reduced availability for writes; possible stale follower reads | Heal network; rejoin members; snapshot catch-up | Multi-path networking; health-based routing; quorum placement |
| Extractor lag / backlog | Queue depth metrics; index freshness SLO | Index becomes stale (eventual consistency window grows) | Scale extractor workers; backpressure; replay | Capacity planning; bounded queues; idempotent indexing |
| Bad GSI sharding key causes “multi-shard per key” | Hot shards; large per-key buckets; increased fanout | GSI loses latency advantage; SLA risk | Redesign schema; reindex; reshard | Enforce design review; cardinality estimates; sampling |
| Shard split failure during rebalancing | Split job errors; routing mismatches | Partial unavailability; inconsistent routing | Rollback split; retry; rebuild metadata | Safe migration playbooks; canary splits; strong validation |
| Disk IO saturation in Jungle | Latency spikes; IO metrics; compaction stalls | Higher p99; timeouts; replication lag | Add capacity; throttle; move shards | IO isolation; per-shard limits; autoscaling |

## 9. Critical evaluation

- **Strengths**:
  - 📄 From the source: Clear focus on *predictable query latency* by avoiding base scatter-gather.
  - 📄 From the source: Strong availability story using Raft-based replication with local + geo replicas.
  - 📄 From the source: Operational focus: schema tooling, monitoring/alerting, auto-remediation (mentioned for NuData overall).

- **Weaknesses / open questions** (not answered in the post):
  - 🧠 Engineering knowledge: How is **index freshness** measured and bounded for eventual consistency? What are the guarantees for follower reads?
  - 🧠 Engineering knowledge: What is the **reindexing** story when schema changes? How expensive is backfill?
  - 🧠 Engineering knowledge: How are **multi-GSI writes** batched/ordered to avoid partial index updates?

- **Improvements you’d consider** (hypothetical):
  - Add explicit “staleness” options on queries (read-your-write, bounded-staleness, etc.).
  - Automate shard-key “fit in one shard” validation using sampled data and query logs.

## 10. Interview angle (Staff / Principal)

### How to present this design

Explain it as: “We moved from per-shard indexing (LSI) to a dedicated index service (GSI) to remove fanout and tail latency, with Raft replication for durability/availability, and a schema-driven routing layer so application teams can define which queries can be answered by the index.”

### Follow-up questions (with model answers)

1) **Why not shard base data by user ID so queries hit one shard?**

📄 From the source: power sellers can update many listings in one request, which could overload a user-id shard.

🧠 Engineering knowledge: It’s a classic trade: user-based sharding optimizes per-user queries but risks hot partitions; hash-by-primary-key spreads load but forces scatter-gather for user queries.

2) **What makes a GSI “global” in a distributed system?**

📄 From the source: for a given sharding key, the relevant shard contains all entries for that key across the system.

🧠 Engineering knowledge: You must ensure the index partitioning aligns with query partitioning and that per-key data stays within a shard boundary.

3) **What’s the most important schema decision?**

📄 From the source: picking a sharding key so entries with the same key fit in one shard; choose high-cardinality fields.

4) **How do you keep the index highly available?**

📄 From the source: replicate shards locally and geo remotely using NuRaft (Raft), with a leader taking writes and followers replicating and serving reads.

5) **How do you reason about eventual consistency for an index?**

📄 From the source: current GSI updates are eventually consistent.

🧠 Engineering knowledge: Define the staleness window, measure lag, and decide if reads can tolerate missing recent writes. For strict correctness you’d need synchronous maintenance or read-your-writes mechanisms.

6) **What operational bottleneck shows up first at scale?**

📄 From the source: multiple GSIs and changing requirements demand flexible resource management.

🧠 Engineering knowledge: Capacity changes (splits/reshards), schema governance, and backfills often dominate once the core read path is fast.

### Common mistakes

- Treating GSI as “just an index” and ignoring that it is a **distributed service** with routing, replication, schema lifecycle, and capacity management.
- Picking a low-cardinality sharding key that breaks the “one shard per key” property.
- Forgetting that projecting more fields into GSI trades read performance for write amplification and storage.

## 11. Key insights & reusable patterns

- **Avoiding fanout is the main latency lever**: turning scatter-gather into targeted reads reduces tail latency dramatically.
- **Index design is workload design**: keys must reflect both query patterns and data distribution.
- **Replication is part of the index**: a global index at scale must be treated as durable state with consensus and operational controls.
- **Self-serve schemas scale the platform team**: tooling and education can be as important as core algorithms.

## 12. Common misconceptions

- **“LSI + parallelism is enough”**: parallel fanout still suffers from max-of-N tail and merge costs.
- **“GSI eliminates base reads”**: it eliminates base *search*, but may still require base point-gets for non-projected fields.
- **“Consistency is one word”**: replication consistency (Raft) and index freshness (eventual vs synchronous maintenance) are different axes.

## 13. Revision cheat sheet

- **LSI**: per-shard index → still scatter-gather.
- **GSI**: separate sharded index plane → targeted read to one index shard (if sharding key fits).
- **Key property**: “all entries for one sharding key live in one shard”.
- **Replication**: NuRaft (Raft) leader/follower per shard.
- **Storage**: Jungle supports key lookups + sequence-number access.
- **Consistency**: current GSI is eventual; synchronous + unique planned.

## 14. Self-test questions

1) Why does hashing by listing ID spread a user’s documents across shards?

<details><summary>Answer</summary>
Because the shard is chosen by `hash(listing_id)`, and a user owns many listing IDs whose hashes map to many shards, so the user’s documents are distributed across the cluster.
</details>

2) What does LSI fix, and what does it not fix?

<details><summary>Answer</summary>
LSI speeds searching *within* a shard by ordering entries by query fields, but it does not remove the need to query many shards when the relevant documents are distributed across shards.
</details>

3) What is the core advantage of GSI over LSI in the blog’s design?

<details><summary>Answer</summary>
GSI lets the system route many queries to a single relevant index shard (based on a GSI sharding key), avoiding base shard scatter-gather and its tail latency.
</details>

4) Why is sharding-key cardinality central to GSI effectiveness?

<details><summary>Answer</summary>
If a sharding key has low cardinality or heavy skew, the data for one key may exceed one shard and spill across shards, forcing multi-shard reads and losing the one-shard benefit.
</details>

5) What role does NuRaft play in the architecture?

<details><summary>Answer</summary>
It replicates shard state using Raft: one leader accepts writes/updates, followers replicate logs and can serve reads, enabling availability and fault tolerance.
</details>

6) Why does the storage engine need sequence-number access?

<details><summary>Answer</summary>
Raft replication and snapshotting operate over an ordered log of updates, so the engine must efficiently retrieve entries by sequence order, not just by key.
</details>

7) In what case can a query be answered entirely from GSI?

<details><summary>Answer</summary>
When all fields needed by the query are present (projected) in the index entries for that GSI, so the service doesn’t need to fetch base documents.
</details>

8) What is the difference between “eventual” and “synchronous” GSI updates?

<details><summary>Answer</summary>
Eventual: index updates happen asynchronously after base writes, so reads may be stale briefly. Synchronous: index updates are applied as part of the write path before acknowledging success.
</details>

## ✅ Source coverage map

| Source section / point | What it says (1 line) | Where covered in this note |
|---|---|---|
| Title + subtitle | Real-time, distributed, performant index service for NuData | 📰 plain English; TL;DR |
| NuData overview | Cloud-native, distributed, scalable, 4 years in production, PBs, multiple DCs, ops capabilities | 📰 plain English opening paragraphs |
| Feature list | Scalability, fault tolerance (NuRaft), performance (replicas + Jungle), resource mgmt, schema tool | 📰 plain English feature bullets; Keywords; Deep dive |
| Use case intro | Listing Draft service, draft docs, query by price range | 📰 plain English; §4 running example |
| Sharding problem | User docs spread across shards due to hash(listing_id) | 📰 plain English; §1 Hash-based sharding; §2 |
| Why not user-id sharding | Power sellers can overwhelm a shard | 📰 plain English; §10 Q1 |
| Exhaustive search (Fig 2) | Visiting all shards is too slow | 📰 plain English; §5.1 ASCII sketch |
| LSI approach (Fig 3) | LSI per shard sorted by (user ID, start price) speeds per-shard search but still needs all shards | 📰 plain English; §1 Local vs global; §5.1 |
| Parallel still insufficient | Parallel shard calls still require central processing, e.g., sort-by | 📰 plain English; §5.1 |
| GSI idea (Fig 4) | Separate comprehensive index; finding a user’s entries covers all docs | 📰 plain English; §5.2 diagram |
| GSI benefit clarification | Scan GSI without visiting data shards; may fetch base by PK if fields missing; can create another GSI to avoid | 📰 plain English; §5.2; §4 step 5 |
| Few companies at scale | GSI is not new but rare at their scale | 📰 plain English |
| Challenge: large scale GSI | Multiple GSIs required; some apps need more GSI storage than base | 📰 plain English; §5.3; §6 |
| Multi-shard GSI design (Fig 5) | Multiple GSIs with same sharding key, co-located in shards | §5.3 diagram and explanation |
| Careful design need (Fig 6) | Bad sharding key makes one key span shards, losing benefit; choose high-cardinality | 📰 plain English; §5.4; §1 high-cardinality prerequisite |
| Faulty environment | Must tolerate server outages and disasters via geo replicas | 📰 plain English; Keywords; §8 failure table |
| NuRaft details | Raft-based, leader election, membership, log replication; leader takes writes; followers replicate and serve reads | 📰 plain English; §1 Raft prerequisite; §5.6 |
| Storage engine need | Efficient search by key and by sequence number for replication/snapshot | 📰 plain English; §5.7 |
| Jungle choice | Jungle stores GSI entries and replicated logs | 📰 plain English; Keywords; §5.7 |
| Changing requirements | Need add/remove shards/replicas; currently shard split into two; working on finer scaling | 📰 plain English; §5.8 |
| End-to-end architecture (Fig 8) | Service node, data shard first, extractor emits GSI by schema, proxy routes reads to GSI when covered | 📰 plain English; §3 architecture diagram; §4 steps |
| What’s next | Capacity mgmt improvements; synchronous and unique GSI; current is eventual | 📰 plain English; Keywords; §1 eventual vs synchronous; TL;DR |
| References list | NuData, NuRaft, Raft, ClickHouse meetup, Jungle | References section |

## References

- 📄 From the source: Jung-Sang Ahn and Dongho Kim, “eBay’s Global Secondary Indexes”, eBay Innovation, Nov 30, 2021.
- 📄 From the source (linked but not fetched): NuData [1], NuRaft [2], Raft paper [3], ClickHouse NuRaft meetup [4], Jungle [5].
