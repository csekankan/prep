# Elasticsearch Optimizations at Lyft — Explained
> **Source:** [Elasticsearch Optimizations at Lyft](https://eng.lyft.com/elasticsearch-optimizations-at-lyft-b555dc020932) · Lyft Engineering (Medium) · Feb 23, 2021
> **Concept:** 01-search-and-autocomplete
> **Related sources used:** none
> **Access notes:** Web tooling was disabled (it hangs in this environment). This note was written from the full cached source text in `/Users/kjana/Downloads/blogs/sources/cache/lyft-elasticsearch-optimizations.md`. Images were not fetched; diagrams/charts are recreated from the text.
> **Reading time:** ~45 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

📄 From the source: Lyft has an in-house **Feature Service** that stores ML features and serves them in two modes:
- **Offline** [used for training, typically batch access over historical data]
- **Online** [used for inference, low-latency reads for live decisions]

📄 From the source: They replicate these features into **Elasticsearch** so they can run “advanced queries”.
For their Growth org, those queries power internal tools like a **Customer Data Platform** (CDP) that lets teams define **cohorts** [sets of users that match a predicate, like “SF riders with ≥5 rides and no Lyft Pink”].

📄 From the source: A cohort definition becomes an Elasticsearch query, and that query is then used to:
- Target **millions of customers** in marketing campaigns (you need to *fetch* the matching user IDs).
- Check whether a particular user is “in” a cohort for **real-time decision making** (you need a *yes/no* quickly).

📄 From the source: In 2020, Lyft saw many new use cases (Health & Safety and other real-time initiatives).
Their previous Elasticsearch **SLAs** became hard to maintain:
- They “quickly outgrew” the existing cluster.
- **Latency increased**.
- **AWS costs soared**.

📄 From the source: The rest of the post is about what they did to reduce both latency and cost by:
- Measuring the kinds of requests they were making.
- Tuning those requests (and how they hit the cluster).
- Validating changes with performance testing (Apache JMeter) on a sandbox cluster mirroring production.

📄 From the source: Their cluster model is important context:
- One **long-lived index** (not frequently recreated).
- ~**300 million documents** in that one index.
- A mapping with close to **4000 fields**.
- One document per Lyft user:
  - Document `_id` equals `user_id`.
  - Fields are feature-name → feature-value (examples in the blog: ride count, current region, incentive credit, etc.).

📄 From the source: They focused on two APIs because they dominated their traffic patterns:
1. **Scroll API**: used to paginate through all users in a cohort (marketing campaigns).
2. **Count API**: used “thousands of times every second” to check cohort membership and cohort sizes.

### What they changed for Scroll API (campaign execution)

📄 From the source: A scroll request returns pages of documents (and by default you can sort by relevance and you can return full documents).

📄 From the source: For their campaign use case they did **not** need:
- Sorting by relevance.
- Returning the full document and all its fields.

📄 From the source: In JMeter, they ran a sample cohort query (unactivated riders, expiring incentive, not Lyft Pink) and measured:
- Baseline average latency: **~2.7s**.

📄 From the source: They then changed what the response returns:
- Set `"_source": false` (don’t return the whole document source).
  - Observed latency: **~1.2s**.

📄 From the source: They also changed sorting:
- Sort by `"_doc"` (a fast “index order” iteration mode that avoids relevance scoring/sorting work).
- Combined with `"_source": false`.
  - Observed latency: **307ms**.

📄 From the source: When rolled into production:
- Scroll latency improved from **>1s** to **100–300ms** on average.

🧠 Engineering knowledge: The key idea is that for “export IDs of everyone who matches”, the expensive parts aren’t only query execution.
Often the painful part is the **fetch phase** and **response size**:
- Fetching `_source` means loading (potentially large) stored JSON for each hit.
- When you have large documents and return many hits per page, assembling and serializing responses dominates latency and memory pressure.

### What they changed for Count API (real-time membership checks)

📄 From the source: Their Count API query is essentially the cohort query plus a `match_phrase` on `"_id": "<USER_ID>"`.
Because there is one document per user, results are always:
- `0` (user not in cohort), or
- `1` (user in cohort).

📄 From the source: Default Count behavior broadcasts across shards:
- Their index had **20 primary shards**.
- A single count request becomes **20 search operations** (one per primary shard).

📄 From the source: They observed that given they know the document ID before indexing, there’s “no reason to run the query on all shards”.
Instead:
- Route the query to the single shard that contains that user document.

📄 From the source: Two levers they recommend “when possible”:
1. Use **`_routing`** so a query is resolved to one shard.
2. Use **`terminate_after`** so query execution stops early after enough matches are found.

📄 From the source: In JMeter, `_routing` did not noticeably change the latency of a *single* query.
But after rollout to production:
- Search rate dropped (because each request hits 1 shard instead of 20).
- CPU utilization improved “noticeably”.

### Their summary

📄 From the source: Their final advice is simple:
- For Scroll: fetch only needed fields and sort by `"_doc"` when you can.
- For Count: use `_routing` and `terminate_after` when you can.

📄 From the source: They also emphasize performance depends on many factors (document size, search rate, document structure, index size).
So you should measure with tools like JMeter and tune based on your needs.

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| Feature Service | Lyft’s in-house system to store and serve ML features in offline and online modes. |
| Feature | A model input value (e.g., ride count, region). Typically stored per user, used for training/inference. |
| Offline features | Historical feature access for training or analytics, often batch and higher latency. |
| Online features | Low-latency feature access used at inference time in production. |
| Replication | Copying feature data into another store (Elasticsearch) for different query capabilities. |
| Elasticsearch (ES) | A distributed search and analytics engine used here as a feature-backed query system. |
| Index | A logical collection of documents in ES, split into shards and queried as a unit. |
| Long-lived index | An index kept around for long periods, updated in-place rather than rebuilt frequently. |
| Document | A JSON-like record stored in ES; here, “one document per user”. |
| `_id` | The document identifier in ES; Lyft sets it equal to the user’s ID. |
| Mapping | The schema-ish definition of fields and their types in an ES index. |
| Field | A named attribute in a document (e.g., `rides_in_28d`, `has_lyft_pink`). |
| `_source` | The stored original JSON document; returning it can be expensive for large documents. |
| `stored_fields` | A way to fetch only selected stored fields rather than the entire `_source`. |
| Scroll API | ES API to iterate through many matching documents in pages for batch-style extraction. |
| Scroll context | Server-side state ES maintains so subsequent scroll pages are consistent. |
| Count API | ES API to count how many documents match a query; used here for membership checks. |
| Cohort | A group of users matching a predicate, expressed as an ES query. |
| Customer Data Platform (CDP) | Internal tool for defining and using cohorts in Growth workflows. |
| Marketing campaign execution | The process of fetching IDs of users in a cohort and targeting them. |
| SLA | A latency/availability target the system must maintain. |
| Latency | Time per request; the blog reports averages and p95-style charts. |
| p95 | 95th percentile latency, a common SLO/SLA metric for “tail latency”. |
| AWS costs | Cloud spend; increases when you need more instances, IO, and CPU due to inefficiency. |
| Sandbox cluster | A test cluster configured to mirror production for performance experiments. |
| Production cluster | The live ES cluster serving real traffic and SLAs. |
| Apache JMeter | Load testing tool used to generate requests and measure latency/throughput. |
| Bool query | ES query composition with `must` and `must_not` clauses. |
| `must` | Query clauses that must all match (logical AND). |
| `must_not` | Query clauses that must not match (logical NOT). |
| `range` query | Query on numeric/date values with bounds (e.g., `credit_expires_at <= now-1m`). |
| `match_phrase` | A text query; in the blog it’s used like an exact-ish match on fields. |
| Shard | A partition of an index; each shard is queried separately and results are merged. |
| Primary shard | The main shard copy that owns writes; searches can run on primaries or replicas. |
| Search operation | One shard-level execution of a query (coordinator fans out to shards). |
| Broadcast (fan-out) | The coordinator sending the query to all shards and then merging results. |
| `_routing` | A routing key used to decide which shard holds a document and which shards to search. |
| `terminate_after` | A query option to stop collecting after N hits per shard to save work. |
| Sort by `"_doc"` | A fast scan order optimized for scrolling, avoiding relevance scoring and sorting. |
| Relevance | Scoring-based ordering of search results; not needed when exporting all matches. |
| Response size | The amount of data ES returns; large responses increase time and memory usage. |
| Search rate | Aggregate query volume at the shard level; rises when each request fans out widely. |
| CPU utilization | How busy ES nodes are; often correlates with query fan-out and heavy fetch phases. |

## TL;DR (5 bullets max)

- **Scroll**: If you only need user IDs (not full documents), set `"_source": false` and sort by `"_doc"`; Lyft saw ~**2.7s → 307ms** in testing, and **>1s → 100–300ms** average in prod. 📄
- **Count**: If a query targets a single user document, use **`_routing`** so it hits only one shard; Lyft cut shard-level work **20×** (20 primaries → 1) and reduced cluster load. 📄
- **Tail lat & cost**: Many ES “performance” wins are actually **response-size and fan-out** wins, not micro-optimizing query clauses. 🧠
- **Measure like production**: Use a sandbox that mirrors prod (mapping size, doc size, shard count) and load-test with tools like **JMeter**. 📄
- **Know your access pattern**: Designing “one doc per user” makes membership checks and routing strategies possible, but mapping/doc growth becomes a core risk. 🧠

## 1. Prerequisites — concepts you need first

### Elasticsearch index, document, and mapping

**What it is:** An ES **index** stores many **documents** (JSON-ish records). A **mapping** defines field names and field types so ES can index and query them.  
**Why it matters here:** Lyft’s index has ~300M documents and ~4000 mapped fields, so document size and mapping complexity directly impact latency and cost. 📄  
**How it works (tiny example):** Suppose each user doc is:
```json
{ "user_id": "u123", "rides_in_28d": 2, "has_lyft_pink": false }
```
A mapping says `rides_in_28d` is a number and `has_lyft_pink` is a boolean, which affects how range queries and filters execute. 🧠

### Shards and why queries “fan out”

**What it is:** An index is split into **shards** (partitions). For most searches/counts, ES runs the query on each shard and merges results.  
**Why it matters here:** Lyft had **20 primary shards**; a Count request becomes ~20 shard-level executions by default. 📄  
**How it works (tiny example):** With 4 shards, a coordinator does:
1. Send query to shard 0,1,2,3
2. Each shard computes matches
3. Coordinator merges counts → total  
That is great for “find all matches anywhere”, but wasteful for “tell me about one specific `_id`”. 🧠

### Scroll API vs “normal search”

**What it is:** Scroll is a way to iterate through large result sets in consistent pages, using a server-side scroll context.  
**Why it matters here:** Marketing needs *all* matching user IDs for a cohort. That’s an export-like workload, not interactive search. 📄  
**How it works (tiny example):**
1. Initial `_search?scroll=1m` returns page 1 + a `scroll_id`
2. Client calls `/_search/scroll` repeatedly with `scroll_id` to get more pages  
If you return huge `_source` docs, you pay that cost on every page. 🧠

### `_source` and why response size dominates

**What it is:** `_source` is the original stored JSON document. Returning it means reading it, decompressing/assembling it, and serializing it into the response.  
**Why it matters here:** Lyft’s documents have many fields; returning them for a campaign export bloats response size and latency. 📄  
**How it works (tiny example):** If each doc is 5KB and you return 300 docs per page, that’s 1.5MB per page (plus overhead). Dropping `_source` can cut both server work and network time. 🧠

### Routing and the `_routing` key

**What it is:** Routing decides which shard stores a document. If you provide the same routing key at query time, ES can direct the query to that shard only.  
**Why it matters here:** Lyft can avoid broadcasting Count queries to all shards by routing to the shard holding that user document. 📄  
**How it works (tiny example):** If routing key is `"u123"`, ES computes `shard = hash("u123") mod 20`. Search with `routing=u123` hits only that shard. 🧠

### `terminate_after` for “I only need one match”

**What it is:** `terminate_after` stops collecting results after N matches per shard to reduce work.  
**Why it matters here:** Membership queries are effectively “does at least one doc match?” so stopping early can reduce CPU. 📄  
**How it works (tiny example):** If you set `terminate_after: 1`, the shard can stop once it finds one hit, rather than scanning/collecting more. 🧠

## 2. The problem

📄 From the source: Lyft used Elasticsearch as a replicated store for feature-based cohort queries that drive:
- Large batch-like exports (marketing campaigns via Scroll).
- High-QPS membership checks (Count “thousands of times every second”).

📄 From the source: In 2020, new initiatives created rapid growth in use cases, leading to:
- Difficulty maintaining existing SLAs.
- Increased latency.
- Increased AWS costs.

🧠 Engineering knowledge: This is a classic “search engine used as a decisioning/query engine” pattern.
The two workloads stress different ES subsystems:
- Scroll stresses **fetch + response assembly + heap pressure + network**.
- High-QPS count stresses **coordination fan-out + per-shard query execution + CPU**.

## 3. The solution at a glance

```mermaid
flowchart LR
  FS["Feature Service<br/>(batch + streaming features)"] -->|replicate features| ES["Elasticsearch cluster<br/>1 long-lived index, ~300M docs"]

  CDP["Customer Data Platform<br/>(cohort definitions)"] --> QB["Query builder<br/>(translates cohorts to ES queries)"]
  QB --> ES

  MC["Marketing campaigns<br/>(export cohort users)"] -->|Scroll API| ES
  RT["Real-time product decisions<br/>(is user in cohort?)"] -->|Count API| ES

  ES -->|"IDs only (no _source), sort _doc"| MC
  ES -->|"Count 0/1 with routing + terminate_after"| RT
```

One paragraph: Lyft kept the same data model (one user document with thousands of feature fields) but changed *how they query*.
For Scroll, they removed expensive response payload work by not returning `_source` and scanning in `"_doc"` order.
For Count, they reduced cluster-wide fan-out by routing queries to a single shard and stopping early when possible. 📄

## 4. How it works — step by step

We’ll use one running example cohort:
> “Unactivated riders with an expiring incentive, active users, and not Lyft Pink.”

### 4.1 Running example: the cohort query (from the source)

📄 From the source (sample used for load tests):
```json
POST /my-index/_search?scroll=1m
{
  "size": 300,
  "query": {
    "bool": {
      "must": [
        { "range": { "rides_in_28d": { "from": "0", "to": null } } },
        { "range": { "credit_expires_at": { "from": null, "to": "now-1m" } } },
        { "match_phrase": { "is_user_active": { "query": "true" } } }
      ],
      "must_not": [
        { "match_phrase": { "has_lyft_pink": { "query": "true" } } }
      ]
    }
  }
}
```

🧠 Engineering knowledge: In ES, this kind of query is typically best expressed with **filters** (for cacheability) and typed fields (boolean/date/number).
The blog’s key point is not the exact DSL, but what they changed around response size and shard fan-out.

### 4.2 Campaign execution flow (Scroll)

Numbered flow:
1. CDP / campaign system constructs the cohort query.
2. It runs `_search?scroll=1m` with `size=300` to fetch the first page.
3. ES returns a page of results plus a scroll ID.
4. The system repeats requesting the next page until exhausted.
5. Each page yields a list of user IDs to target.

Optimization idea:
- Instead of returning all feature fields, return only what you need (ideally just IDs).
- If order does not matter, avoid relevance sorting by sorting with `"_doc"`. 📄

### 4.3 Real-time membership check flow (Count)

Numbered flow:
1. The product experience wants to know whether a user is in a cohort “right now”.
2. It submits a Count query that includes `"_id": "<USER_ID>"` plus the cohort predicate.
3. ES computes whether there is a match.
4. The system interprets `count == 1` as “in cohort”.

Optimization idea:
- If the query is about a single known user document, don’t broadcast to all shards.
- Route to the shard that holds that document and stop after the first match. 📄

### 4.4 Request sequence diagram (both paths)

```mermaid
sequenceDiagram
  participant App as Cohort system (CDP / Campaign / Runtime)
  participant ESCoord as ES coordinator node
  participant ShardA as Shard (one primary)
  participant ShardB as Shard (another primary)

  rect rgb(245,245,245)
    App->>ESCoord: Scroll search (size=300)
    ESCoord->>ShardA: Query + fetch
    ESCoord->>ShardB: Query + fetch
    ShardA-->>ESCoord: Hits (docs)
    ShardB-->>ESCoord: Hits (docs)
    ESCoord-->>App: Page results + scroll_id
  end

  rect rgb(245,245,245)
    App->>ESCoord: Count membership (user_id + cohort)
    ESCoord->>ShardA: Query (broadcast by default)
    ESCoord->>ShardB: Query (broadcast by default)
    ShardA-->>ESCoord: Count partial
    ShardB-->>ESCoord: Count partial
    ESCoord-->>App: Total count (0/1)
  end
```

🧠 Engineering knowledge: Lyft’s optimizations change what happens inside those “Query + fetch” boxes:
- Scroll: less fetch/serialization work and simpler sorting.
- Count: avoid sending to ShardB at all by routing to the one shard that can possibly contain the user doc.

## 5. Deep dive — internals

### 5.1 Data model: “one document per user” with thousands of fields

In simple terms: Lyft stored each user’s feature vector as one ES document keyed by user ID, which makes user-centric queries easy but makes documents and mappings large. 📄

📄 From the source:
- ~300M docs in one index.
- Close to 4000 fields in the mapping.
- `_id == user_id`.

Why this matters technically (and where cost comes from):
- **Large mappings** increase cluster state size and can slow mapping updates and field lookups. 🧠
- **Wide documents** increase `_source` size, making fetch and response serialization expensive. 🧠
- **Long-lived index** means “everything keeps accumulating” unless you actively manage mapping growth and storage. 🧠

Concrete mental model (simplified):
```text
Index: users_v1
  doc _id = 123
    rides_in_28d = 2
    credit_expires_at = 2026-11-28T...
    is_user_active = true
    has_lyft_pink = false
    ... ~3996 more fields ...
```

### 5.2 Scroll optimization #1: sort by `"_doc"` when order doesn’t matter

In simple terms: Sorting by `"_doc"` makes scrolling behave like scanning documents in shard order, avoiding extra work to compute and merge relevance ordering. 📄

📄 From the source: “If document order does not matter, sort by `_doc`.”

Why sorting can be expensive:
- Default search sorts by relevance (score).
- Computing scores and ordering requires work and sometimes additional data access. 🧠
- When you just need “all matching IDs”, any stable order is fine.

Recreated “before vs after” (conceptual):
```text
Before (relevance sort):
  shard results -> compute scores -> global merge sort -> return top N -> scroll

After (sort _doc):
  shard scan order -> minimal sorting/merge overhead -> return next N -> scroll
```

### 5.3 Scroll optimization #2: omit `_source` (or fetch only needed fields)

In simple terms: If you don’t need the full document, don’t ask ES to return it; response assembly time often dominates. 📄

📄 From the source: “When possible, omit `_source` entirely or return only required fields with `stored_fields`.”

📄 From the source (measured impact in JMeter on their sample cohort query):
- Baseline average latency: **~2.7s**
- With `"_source": false`: **~1.2s**
- With `"_source": false` + `sort: ["_doc"]`: **307ms**

Why this is such a big win (internals):
- ES query has phases (simplified):  
  1) identify matching doc IDs (query phase)  
  2) load requested fields / `_source` (fetch phase)  
  3) build JSON response (serialization)  
- If `_source` is large, phases (2) and (3) dominate. 🧠

Worked example (hypothetical numbers):
- 💭 Assumption / hypothetical: Average `_source` size = 4KB per user (wide feature set).
- Page size = 300 docs (from the source).
- Returned payload ≈ \( 300 \times 4\text{KB} = 1200\text{KB} \) plus overhead.
- Dropping `_source` reduces this toward “IDs only” (tens of KB), cutting:
  - disk reads / decompression,
  - heap allocations,
  - network transfer time. 🧠

Recreated chart from the blog’s text (Scroll latency):

| Scroll query variant | Avg latency (from source) |
|---|---:|
| Baseline (returns `_source`, default sort) | ~2.7 s |
| `"_source": false` | ~1.2 s |
| `"_source": false` + `sort: ["_doc"]` | 307 ms |

And their production outcome (from source):

| Environment | Before | After |
|---|---:|---:|
| Production average scroll latency | > 1 s | 100–300 ms |

### 5.4 Count API baseline: shard broadcast multiplies work

In simple terms: Count queries run per shard; if you have 20 primary shards and broadcast to all of them, you pay ~20× shard-level work per request. 📄

📄 From the source:
- They do Count “thousands of times every second” for membership checks.
- The index had **20 primary shards**.
- One Count request → query broadcast across shards → **20 search operations**.

Recreated “fan-out” diagram:
```mermaid
flowchart LR
  App["Caller"] --> Coord["Coordinator node"]
  Coord --> S0["Primary shard 0"]
  Coord --> S1["Primary shard 1"]
  Coord --> S2["Primary shard 2"]
  Coord --> S3["..."]
  Coord --> S19["Primary shard 19"]
  S0 --> Coord
  S1 --> Coord
  S2 --> Coord
  S19 --> Coord
  Coord --> App
```

🧠 Engineering knowledge: Even if each shard does a small amount of work, at high QPS the coordinator overhead, threadpool scheduling, and per-shard query execution add up quickly and show up as CPU and queueing latency.

### 5.5 Count optimization #1: route to one shard with `_routing`

In simple terms: If the query is about a single user document, and you know the routing key, you can send the query only to the shard that could contain that document. 📄

📄 From the source: “Given our query above is only interested in a single document, there’s no reason to run the query on all shards.”

What must be true for routing to be correct:
- The document was indexed with a routing strategy you can reproduce at query time.
- The routing key used for the query matches the routing key used at index time. 🧠

How it looks in the request (conceptual):
```text
GET /my-index/_count?routing=<USER_ID>
{ "query": { ... includes _id = <USER_ID> ... } }
```

🧠 Engineering knowledge: The big win is not (necessarily) lower latency for one request.
It’s lower *aggregate* work:
- Fewer shard-level searches.
- Fewer CPU cycles cluster-wide.
- Lower queueing and better tail latency under load.

📄 From the source: They didn’t see “immediate latency improvement” in a single query in JMeter,
but production load reduced: search rate dropped and CPU utilization improved.

Recreated “after routing” diagram:
```mermaid
flowchart LR
  App["Caller"] --> Coord["Coordinator node"]
  Coord -->|"routing=user_id"| S7["Only the routed shard"]
  S7 --> Coord
  Coord --> App
```

### 5.6 Count optimization #2: stop early with `terminate_after`

In simple terms: If you only care whether at least one match exists, you can stop after finding one match instead of doing more work. 📄

📄 From the source: “Use terminate_after so query execution stops early when you’ve accumulated enough documents you’re interested in.”

How it might look for membership checks (conceptual):
```json
GET /my-index/_count?routing=<USER_ID>
{
  "terminate_after": 1,
  "query": {
    "bool": {
      "must": [
        { "match_phrase": { "_id": "<USER_ID>" } },
        { "range": { "rides_in_28d": { "from": "0", "to": null } } }
      ]
    }
  }
}
```

🧠 Engineering knowledge: On a routed membership query, `terminate_after` is mainly insurance:
- It limits work if the query could match multiple documents (not expected here).
- It can reduce work inside a shard if the query is not strictly selective early on.

### 5.7 Why these changes reduce AWS cost

In simple terms: AWS cost drops because you’re doing less CPU work and moving less data per request, so you need fewer (or smaller) instances to hold SLAs. 🧠

Connecting source facts to cost mechanics:
- 📄 From the source: Latency improved substantially for Scroll after reducing response size and sorting by `_doc`.
  - That reduces heap churn, garbage collection pressure, and bandwidth, which often lets you reduce node count.
- 📄 From the source: Routing Count queries reduced search rate and CPU utilization.
  - That reduces the compute footprint needed to handle “thousands/sec”.

Recreated “cost levers” table (a concrete way to reason about where dollars go):

| Change | Primary resource saved | Why it saves money | Evidence from source |
|---|---|---|---|
| `"_source": false` on Scroll | Network + heap + CPU | Less data fetched/serialized and less bandwidth per page | ~2.7s → ~1.2s avg in tests 📄 |
| `sort: ["_doc"]` on Scroll | CPU + coordination | Avoids relevance sorting/merging work for export-style scans | ~1.2s → 307ms avg in tests 📄 |
| `_routing` on Count | CPU (cluster-wide) | Avoids shard fan-out, reducing shard-level searches and threadpool work | Search rate and CPU improved in prod 📄 |
| `terminate_after` on Count | CPU | Stops early after enough matches, limiting per-query work | Recommended as “when possible” 📄 |

Mini back-of-envelope (why CPU drops even if single-request latency barely moves):
- 💭 Assumption / hypothetical: membership checks = 5,000 req/s and 20 primary shards (20 is from the source).
- Without routing: ~\( 5{,}000 \times 20 = 100{,}000 \) shard-level query executions per second.
- With routing: ~\( 5{,}000 \times 1 = 5{,}000 \) shard-level query executions per second.
That kind of reduction commonly translates into fewer cores needed to keep queueing and tail latency under control, which is where a lot of AWS cost lives. 🧠

## 6. Scaling & performance math

💭 Assumption / hypothetical: Count membership checks = 5,000 requests/sec (the blog says “thousands of times every second”, not an exact number).

📄 From the source: 20 primary shards.

### 6.1 Fan-out cost (before routing)

Each Count request broadcasts to 20 primary shards:
- Shard-level search operations per second:
  - \( 5{,}000 \text{ req/s} \times 20 \text{ shards} = 100{,}000 \) shard ops/sec

That’s a huge multiplier on:
- CPU
- query threadpool scheduling
- coordination overhead

### 6.2 Fan-out cost (after routing)

After routing, each Count request hits 1 shard:
- Shard-level search operations per second:
  - \( 5{,}000 \times 1 = 5{,}000 \) shard ops/sec

That’s a **20× reduction** in shard ops for this request class.
Even if per-shard work stays similar, cluster load falls dramatically. 🧠

### 6.3 Scroll payload math (why `_source` hurts)

📄 From the source: `size = 300` per scroll page.

💭 Assumption / hypothetical:
- Average `_source` size per user = 3KB (wide feature doc).
- Response includes 300 docs → 900KB payload + JSON overhead per page.

If a campaign exports 10 million users:
- Pages ≈ \( 10{,}000{,}000 / 300 \approx 33{,}334 \) pages
- Data transferred (with `_source`) ≈ \( 33{,}334 \times 900\text{KB} \approx 30\text{GB} \)  
Even if that assumption is off by 2×, the point holds: returning `_source` at scale costs real money and time. 🧠

If you instead return only IDs:
- Payload per page may drop by an order of magnitude (or more), reducing both server and network cost. 🧠

### 6.4 What happens at 10× / 100× scale

- **10× more membership checks**: without routing you quickly hit CPU limits because shard ops/sec scales with \(QPS \times \text{shards}\). With routing, it scales with QPS only. 🧠
- **10× larger documents**: scroll fetch/serialization overhead dominates even more, so `_source: false` becomes mandatory for SLAs. 🧠
- **100× more fields / mapping growth**: cluster state and mapping management become bottlenecks; you must invest in schema governance and field hygiene. 🧠

## 7. Design decisions & alternatives

### 7.1 Why “optimize queries” instead of “just add nodes”?

📄 From the source: Costs soared and latency rose; they needed changes that reduce both.

🧠 Engineering knowledge: Adding nodes can help temporarily, but:
- It scales cost linearly.
- It may not fix per-request inefficiencies (response bloat, fan-out).
- It can worsen coordination overhead at larger cluster sizes.

### 7.2 Alternatives and when they fit

| Approach | What it is | When it’s better | Tradeoffs |
|---|---|---|---|
| Return only IDs (`_source: false`) | Keep Scroll but reduce payload | You don’t need doc fields for downstream execution | Downstream may need additional lookups for details |
| `stored_fields` / selective fields | Return just needed fields | You need a small subset of fields | Requires careful mapping/storage choices |
| `search_after` + PIT | Modern alternative to Scroll for deep pagination | You can use point-in-time snapshots and stable sorting | More complex; requires sort keys and PIT management |
| Replace Count with `GET /index/_doc/<id>` + app-side checks | Fetch the one doc and evaluate predicate outside ES | Predicates are simple and you can cache features | App CPU increases; transfers doc payload; predicate logic duplicated |
| Precompute cohort membership | Store cohort IDs in a separate store (bitmaps/sets) | Cohorts are reused often and can tolerate some staleness | Requires batch/stream pipelines and consistency handling |
| Reduce shards | Fewer shards reduces fan-out | Index size and traffic allow it | Risk of large shards, slower recovery, less parallelism |

🧠 Engineering knowledge: Lyft’s chosen approach is appealing because it’s minimally invasive:
- No big re-architecture.
- Works with their existing data model and tooling.
- Delivers multiplicative wins (fan-out and payload).

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| Wrong routing key used at query time | Sudden drop in cohort membership “hits” for some users; A/B mismatch | False negatives (count returns 0) | Roll back routing usage; verify indexing and query routing keys match | Contract test routing: index doc with routing key, then count with routing must find it |
| Routing not applied to all callers | Increased search rate + CPU; higher p95 | Tail latency spikes under load | Roll out routing to all services; enforce client libraries | Centralize query building so routing is not optional |
| Scroll returns `_source` accidentally | Higher scroll latency and bandwidth | Campaign execution slows; ES heap pressure increases | Hotfix query templates to set `_source: false` | Add guardrails: reject scroll requests that ask for `_source` unless explicitly approved |
| Too many concurrent scrolls | ES keeps many scroll contexts; memory pressure | Cluster instability | Throttle scroll concurrency; reduce scroll TTL | Rate limit and enforce max TTL and max concurrent scroll contexts |
| Mapping/field explosion continues | Cluster state grows; indexing/search slows | Performance regression over time | Audit fields; remove unused; reindex if needed | Field governance and schema review for new features |
| `terminate_after` causes undercount | Unexpected count values (rare) | Wrong cohort size metrics | Disable terminate_after for size-sensitive paths | Only use terminate_after for membership (0/1) checks, not analytics counts |

## 9. Critical evaluation

Strengths (why this works well):
- **Targets the real bottlenecks**: payload size for scroll, fan-out for count. 🧠
- **Leverages known IDs**: the “one doc per user” design enables precise routing. 📄
- **Low risk / incremental**: small query changes can be rolled out progressively. 🧠

Weaknesses / hidden assumptions:
- Assumes you can safely route membership checks without missing docs (routing correctness is subtle). 🧠
- If callers eventually need fields (not just IDs) for campaigns, `_source: false` forces additional fetch steps elsewhere. 🧠
- The blog doesn’t discuss mapping hygiene; with 4000 fields, operational discipline becomes a long-term necessity. 🧠

Improvements you might explore next (beyond the source):
- Replace `match_phrase` on booleans/ids with exact typed queries (filters / term queries) to improve cacheability. 🧠
- Use PIT + `search_after` for deep pagination where Scroll’s server-side context load is problematic. 🧠
- Add SLO-driven load shedding for scroll workloads (campaigns are often deferrable compared to real-time membership checks). 🧠

## 10. Interview angle (Staff / Principal)

How to present this design in an interview:
- Start with the two workloads (batch export vs real-time membership).
- Explain why generic “search tuning” advice fails unless you identify the true bottleneck (payload vs fan-out).
- Show the multiplicative math: routing turns \(QPS \times shards\) into \(QPS\).
- Call out correctness and operational risks (routing key mismatches, scroll context limits).

Follow-up questions (with model answers):

1) **Why does `"_source": false` speed up Scroll so much?**  
<details><summary>Answer</summary>
Because ES doesn’t have to fetch, assemble, and serialize large `_source` JSON documents for each hit. When documents are wide, fetch/serialization dominates latency and heap allocations, so removing `_source` removes a big chunk of work.
</details>

2) **If routing didn’t improve single-query latency in JMeter, why do it?**  
<details><summary>Answer</summary>
Because the win is reduced *cluster-wide* work. Without routing, each request runs on all shards. With routing, each request runs on one shard, reducing shard operations, CPU usage, and queueing, which improves tail latency and cost under real load.
</details>

3) **What could go wrong with `_routing`?**  
<details><summary>Answer</summary>
If the routing key at query time doesn’t match the routing key used during indexing, ES will query the wrong shard and miss the document, yielding incorrect results (false negatives). You need a strict contract and tests for routing behavior.
</details>

4) **When would you avoid Scroll entirely?**  
<details><summary>Answer</summary>
When you have many concurrent deep-pagination exports, scroll contexts can become operationally expensive. Alternatives include PIT + search_after, or precomputed cohort sets, depending on freshness requirements.
</details>

5) **What metrics would you watch to validate these changes?**  
<details><summary>Answer</summary>
Scroll p95 latency, response sizes, ES heap/GC, network egress, and scroll context counts for Scroll changes; and shard-level search rate, CPU utilization, and query threadpool queueing for routing changes.
</details>

Common mistakes candidates make:
- Talking about “Elasticsearch tuning” without separating query phase vs fetch/serialization.
- Missing the multiplier effect of shard fan-out.
- Proposing routing without mentioning correctness constraints and testing.

## 11. Key insights & reusable patterns

- **Optimize the shape of work** (payload size, fan-out) before tuning micro-details of query clauses.
- **Exploit known keys**: if your access pattern is “by entity ID”, use routing and data modeling to make it cheap.
- **Different workloads need different SLOs**: batch exports can be throttled; real-time checks often cannot.
- **Measure on a realistic sandbox**: shard count, mapping size, and doc width matter as much as query DSL.

## 12. Common misconceptions

- “Elasticsearch latency is mostly about fancy query scoring.”  
  Not always. For scroll/export workloads, the fetch/serialization and response payload can dominate.

- “Routing is only useful if it lowers per-request latency.”  
  Routing is often about lowering total cluster work and improving tail latency under load.

- “Count queries are cheap.”  
  They can be expensive at high QPS because they broadcast to shards and compete for CPU/threadpools.

## 13. Revision cheat sheet

- Scroll exports:
  - If you only need IDs: set `"_source": false`
  - If order doesn’t matter: sort by `"_doc"`
  - Keep scroll TTL reasonable; throttle concurrency
- Membership checks:
  - If query targets one known user: route to that shard (`routing=user_id`)
  - Stop early when appropriate (`terminate_after: 1`)
- Always validate with load tests that match production (docs, mapping, shards)

## 14. Self-test questions

1) What are the two ES APIs Lyft optimized, and what workloads do they represent?
<details><summary>Answer</summary>
Scroll API for exporting all users in a cohort (batch-like), and Count API for high-QPS cohort membership checks (real-time 0/1).
</details>

2) Why does sorting by `"_doc"` help scroll performance when order doesn’t matter?
<details><summary>Answer</summary>
It avoids relevance sorting and heavy merge/sort work, enabling a scan-like iteration order optimized for scrolling.
</details>

3) In the blog, what were the measured latency changes for the sample scroll query as they applied `_source: false` and then `_doc` sort?
<details><summary>Answer</summary>
~2.7s baseline, ~1.2s with `_source: false`, and 307ms with `_source: false` plus `_doc` sorting.
</details>

4) Why is default Count behavior expensive in a 20-primary-shard index?
<details><summary>Answer</summary>
Because the query is broadcast to all shards, so each request triggers ~20 shard-level search operations.
</details>

5) What is the main benefit of `_routing` for Count membership checks?
<details><summary>Answer</summary>
It reduces cluster-wide work by targeting only the shard that can contain the user document, cutting shard fan-out and CPU/search rate.
</details>

6) What operational risk do you introduce when you start relying on routing?
<details><summary>Answer</summary>
Incorrect routing keys can cause missed documents and wrong answers (e.g., returning 0 when the user should match).
</details>

7) What would you monitor in production to confirm the routing optimization worked?
<details><summary>Answer</summary>
Shard-level search rate (should drop), CPU utilization (should drop), and tail latency / queueing (should improve), especially during high QPS.
</details>

## ✅ Source coverage map

| Source section / point | What it says (1 line) | Where covered in this note |
|---|---|---|
| Title | “Elasticsearch Optimizations at Lyft” | Throughout; title + all sections |
| Author line | Stefan Zier, Feb 23, 2021, plus “By Stefan Zier and Vinay Kakade” | 📰 + header |
| Introduction (Feature Service) | In-house Feature Service stores batch/streaming ML features, offline+online access | 📰 + Keywords + §3 diagram |
| Introduction (replicate to ES) | Features replicated into ES to enable advanced queries | 📰 + §3 diagram + §2 |
| Introduction (Growth / CDP) | ES powers CDP for defining user cohorts based on features | 📰 + Keywords + §3/§4 |
| Introduction (campaign targeting) | Cohorts translate to ES queries targeting millions for marketing | 📰 + §4.2 |
| Introduction (real-time membership) | ES used for real-time cohort membership checks | 📰 + §4.3 |
| 2020 scale pain | New initiatives made SLAs hard, latency up, AWS costs up | 📰 + §2 |
| Query Optimizations (index model) | Long-lived index, known doc ID, 300M docs, ~4000 mapping fields, one doc per user | 📰 + §5.1 |
| Query types list | Scroll API and Count API are the two main request types | 📰 + §2 |
| Scroll tuning (need only IDs) | Didn’t require sorting; needed only document IDs, not full fields | 📰 + §4.2 + §5.2/§5.3 |
| Tooling | Used Apache JMeter on sandbox mirroring production | 📰 + Keywords + §1 prerequisites + §2 |
| Scroll learning #1 | Sort by `_doc` if order doesn’t matter | 📰 + §5.2 |
| Scroll learning #2 | Omit `_source` or return required fields with `stored_fields` | 📰 + §5.3 |
| Sample scroll query | Provided cohort query DSL | §4.1 |
| Baseline scroll latency | Average latency ~2.7s | 📰 + §5.3 table |
| `_source: false` result | Latency ~1.2s | 📰 + §5.3 table |
| `_doc` + no `_source` result | Latency 307ms | 📰 + §5.3 table |
| Production scroll impact | >1s down to 100–300ms average | 📰 + §5.3 table |
| Scroll note on large docs | Assembling many docs in memory takes time | §5.3 + §6.3 |
| Count section (QPS) | Count API used thousands/sec for membership checks | 📰 + §5.4 + §6 |
| Count query structure | Adds `match_phrase` on `_id` to cohort query | 📰 + §4.3 + §5.4 |
| Count results are 0/1 | One doc per user makes membership checks return 0 or 1 | 📰 + §4.3 |
| Shard broadcast explanation | Count query broadcast across shards | 📰 + §5.4 diagram |
| 20 primary shards detail | One count request runs 20 search ops | 📰 + §5.4 + §6.1 |
| Routing motivation | No reason to run on all shards when only 1 doc matters | 📰 + §5.5 |
| Recommendations list | Use `_routing` and `terminate_after` | 📰 + §5.5 + §5.6 |
| Routing test finding | No immediate single-query latency change in JMeter | 📰 + §5.5 |
| Production impact charts | Search rate dropped, CPU improved | 📰 + §5.5 + §6 |
| Summary bullets | Scroll: fetch only fields + `_doc`; Count: `_routing` + `terminate_after` | 📰 + TL;DR |
| Summary caveat | Performance depends on factors; test with JMeter | 📰 + §2 + §6 |
| Acknowledgments | Names thanked | Not technically relevant; omitted intentionally |

## References

- Elasticsearch Optimizations at Lyft (Lyft Engineering / Medium), Stefan Zier, Feb 23 2021: `https://eng.lyft.com/elasticsearch-optimizations-at-lyft-b555dc020932`
