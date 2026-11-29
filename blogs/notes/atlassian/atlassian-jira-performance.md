# How Atlassian Unlocked Performance at Scale with the Jira Platform — Explained

> **Source:** [How We Unlocked Performance at Scale with Jira Platform](https://www.atlassian.com/blog/how-we-build/how-we-unlocked-performance-at-scale-with-jira-platform) · Atlassian (Inside Atlassian) · December 15, 2025  
> **Related sources used:**  
> - DynamoDB conditional writes: [Working with items and attributes (conditional writes)](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/WorkingWithItems.html)  
> - DynamoDB Streams (CDC log): [Change data capture for DynamoDB Streams](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/Streams.html)  
> - Memcached CAS: [Memcached basic protocol (`gets` / `cas`)](https://docs.memcached.org/protocols/basic/)  
> - OpenSearch routing (custom routing → fewer shards searched): [Routing metadata field](https://docs.opensearch.org/latest/mappings/metadata-fields/routing/)  
> **Access notes:** Fully accessible via the source URL above.  
> **Reading time:** ~85 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

**Who and what.** Atlassian is rebuilding Jira Cloud’s backend into a **cloud-native, multi-tenant platform**. The goal isn’t just “run the old Jira server code in the cloud.” They want Jira Cloud to be **consistently fast for very large enterprise tenants**, have **very high reliability**, reduce cost, and make internal development faster.

**Why they had to change.** Jira Cloud started as “Studio / Unicorn”: it reused the Jira Server codebase and added cloud layers around it. That was the fastest way to launch, but it inherited several **server-era assumptions** that become liabilities at cloud scale:

- **Single-tenant database**: Jira Server was designed assuming “one customer → one database.” In Jira Cloud’s multi-tenant world, that model makes scaling, caching, and isolating failures much harder and more expensive.
- **Old persistence layer**: In 2005 Atlassian adopted the **OfBiz Entity Engine** (forked from Apache OFBiz) as Jira’s persistence layer. This led to a **highly relational, normalized schema** and lots of joins. That’s workable when you can keep most of one tenant’s working set in long-lived caches (typical on-prem), but it becomes misaligned for cloud multi-tenancy—especially because Jira is **read-heavy (about 10:1 reads:writes)**, so read amplification hurts.
- **Plugin-centric request flow**: Jira’s flexibility comes from plugins. But in the cloud, “serve a request” can mean calling many components and services, which makes it harder to guarantee **performance and reliability SLOs** (service-level objectives) at enterprise scale.

They also explicitly call out a broader cloud requirement: **replicate data** into specialized services using **reliable change data capture (CDC)**, so Jira can support newer platform features like a **Data Lake** and **Rovo Search**.

**The high-level strategy.** Atlassian’s solution is to extract Jira’s biggest “core domains” into dedicated services that:

- are **read-optimized** (because Jira is read-heavy),
- scale **horizontally** in a multi-tenant world,
- reduce dependency fan-out and tail latency,
- and establish consistent platform engineering patterns (sharding, caching, resilience).

The blog focuses on three new platform domains/services:

- **JIS (Jira Issue Service)**: the “issue domain” system of record for Jira issues in the cloud.
- **JSIS (Jira Scalable Issue Search)**: the new JQL (Jira Query Language) engine, built on **OpenSearch**.
- **JAS (Jira Authorization Service)**: centralized permissions/authorization for Jira behind one API.

**Platform-wide engineering practices.** The blog describes common patterns across these services:

- **Service sharding**: run many copies of a service; each shard owns a subset of tenants/customers. This spreads load, enables elastic scaling, and limits blast radius.
- **Multi-level caching**: hot in-memory caches plus external cache layers aiming for sub-millisecond cache retrieval on the critical path.
- **Resilience hardening**: bounded retries, circuit breakers, timeouts, idempotent operations to prevent cascading failures.

**JIS (Issue Domain): what it does and why it’s fast.**

- JIS stores and retrieves issue data and is designed as the source of truth for issue fields (assignee, summary, description, custom fields, comments, etc.).
- Compared to the old monolith’s normalized relational schema (lots of joins), JIS uses a **document store** approach and emphasizes **single lookups** (cache first; store on cache miss).
- JIS also does **hydration on read**: Jira’s “Get issue” APIs need more than just the issue document; they need referenced entities (like user, project). JIS resolves those references using cached data or service calls.
- Scale targets called out in the blog: **up to 1 billion issues per tenant** and **100 billion–1 trillion issues across Jira Cloud**.
- Performance and reliability targets called out: **< 15 ms read SLO** for read requests, and **99.999% API uptime**.

**Consistency model: fast reads but still “read your writes.”** Issues have a monotonically increasing **version**. JIS supports a `minVersion` read parameter:

- If the cached issue version is ≥ `minVersion`, it returns quickly.
- If not, it reads from the document store.
- The store read can be **eventually consistent** by default for cost/performance, but JIS can switch to a **strongly consistent read on retry** to guarantee **read-after-write** for clients that need to see their update immediately.

**Writes: high throughput without transactions.** JIS stores issue documents as:

- a **data attribute** (issue data in **protobuf**, compressed),
- plus a **version attribute** (for version control).

To handle item-size limits (they cite DynamoDB item size limits as an example constraint), JIS splits one issue into an **Issue Root Node** plus **Sibling Nodes**. Writes can add Sibling Nodes and then conditionally update the Root Node. They use a conditional update on the `version` field; if it fails, JIS returns explicit errors: `ERR_VERSION_TOO_NEW` or `ERR_VERSION_TOO_OLD`. The client can reload the latest issue and reapply changes.

The key design claim: they achieve consistency across nodes for the same issue **without transactions**, enabling higher throughput.

**At-least-once post-processing via storage streams.** After writes, JIS:

- refreshes the issue cache (with a version check to avoid overwriting newer values),
- emits an issue update event downstream (for indexing, analytics, etc.).

This is “best effort” in the webserver nodes, and if done it records the operation in a cached record. For at-least-once delivery, JIS integrates with storage streams (they mention **DynamoDB Streams** as an example). Worker nodes re-process events from the stream, checking the cached record to skip work that the web tier already completed.

**Bulk backfills / migrations: Per Tenant Loop (PTL).** JIS supports high-throughput operations across entire tenant datasets (needed for data residency moves, reconciliation, bootstraps). It maintains an index on tenant/customer ID (they mention DynamoDB GSI as an example), chunking and processing in parallel. PTL orchestrates “one request per tenant,” controlling concurrency so each tenant is processed independently, then uses per-node thread pools for intra-tenant parallelism.

**JSIS (Issue Search Domain): JQL at scale.** Jira search is powered by JQL and drives major Jira experiences (boards/backlogs/queues/filters/dashboards/apps/automation). Atlassian builds JSIS on **OpenSearch** and decomposes it into:

- **JQL Service**: orchestrates JQL searches and matches.
- **Jinx**: the OpenSearch index (denormalized documents).
- **JQL Resolver**: parses user-facing JQL and resolves names/functions into **JIL** (Jira Intermediate Language) using entity IDs.
- **JQL Matcher**: checks if specific issues match a JQL (important for automation) by hydrating the issue from JIS and evaluating locally.
- **Ingestion Service**: buffers/filters/collapses writes before they hit OpenSearch. It tracks slim “diet_entities” to filter irrelevant updates; collapses multiple updates; can compute diffs if event payloads don’t contain them.

**Permission-aware search.** Each issue is a denormalized OpenSearch document and references its project document. Some permissions are “dynamic” (depend on issue fields like assignee). At query time, Jinx pulls dynamic permission grants from JAS and combines them with user group membership to build permission-aware queries. They shard the index by **tenant and project**, so issues from a project live together for efficient project-level searches.

**Handling eventual consistency: Drop-in Replacement (DIR).** In distributed systems, there’s lag between an issue update and it being searchable in OpenSearch (due to async ingestion + OpenSearch refresh). Atlassian adds **DIR**, a cache of recently updated issues. For a search request, JSIS applies the same query to both the main index and the DIR cache, then merges results. The index covers most results; DIR covers “just-updated” issues that are not yet indexed, improving perceived consistency.

**JAS (Authorization Domain): centralized permissions with strong ordering guarantees.**

- JAS centralizes permission checks behind one API.
- It targets **≤ 10 ms** permission evaluation.
- It uses multi-level caching with high hit rates; it does a quick pass to figure out required data, then bulk-fetches in parallel.
- Some permissions depend on issue fields, so JIS includes relevant issue fields when calling JAS (avoiding extra round trips).

They distinguish two consistency cases:

1. Permission configuration updates (schemes, group membership): a few seconds eventual consistency is acceptable; they minimize the window via event-stream-driven cache invalidation and background refresh.
2. Issue updates that affect issue-level permissions: they want a **total ordering** so permission checks apply immediately and later reads can’t leak data. They achieve this by making **JIS the Policy Enforcement Point (PEP)** and **JAS the Policy Decision Point (PDP)**, using the issue data served by JIS during the API request to make the permission decision.

For cache refresh ordering, they use an `updated_time` ordering field and **Memcached Compare-And-Swap (CAS)** to prevent stale writes to cache even with out-of-order events.

**Impact (numbers the blog reports).**

- **Speedups:** for Issue Navigator initial load, **p99** dropped from ~**4 s** to ~**300 ms** (~10×). Some large customers saw endpoint **p99** drop from ~**14.4 s** to ~**486 ms** (up to ~30×).
- **Reliability:** fewer dependencies and consolidation into services with **99.99–99.999% SLO targets**.
- **Cost:** “millions in savings” by reducing the monolith load and serving more customers on the same infrastructure.
- **Throughput:** the new services scale horizontally and handle **billions of daily requests**.

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| **Jira Cloud** | Atlassian’s hosted SaaS version of Jira, where many customer tenants share infrastructure. |
| **Jira Server** | The on-premises Jira product that historically ran as one customer deployment with one database. |
| **Studio / Unicorn** | Atlassian’s early Jira Cloud architecture: reuse Jira Server codebase + cloud layers; fast to market but inherited server assumptions. |
| **Single-tenant database** | Database model where one customer has its own isolated DB; doesn’t map cleanly to a shared multi-tenant cloud product. |
| **Multi-tenant** | One system serves many customer tenants; tenant isolation, noisy neighbors, and cache economics become key challenges. |
| **OfBiz Entity Engine** | Minimal ORM/schema-definition layer (from Apache OFBiz) used by Jira historically, leading to a normalized relational schema. |
| **ORM** | Object-Relational Mapping layer that maps program objects to database tables; can hide join complexity but can also amplify queries. |
| **Normalized schema** | Relational design with many tables and joins to reduce duplication; can hurt read-heavy workloads via join fan-out. |
| **Read-heavy (10:1 read/write)** | Workload property reported by Atlassian: ~10 reads per write, so optimizing reads has outsized impact. |
| **SLO** | Service-Level Objective, like “99.99% success rate” or “p99 latency under 300 ms”. |
| **Tail latency (p90/p99)** | High-percentile latency; what users feel during “slow” moments even if average latency is fine. |
| **Shard (service sharding)** | Running many independent copies of a service, each responsible for a subset of tenants; scales horizontally and reduces blast radius. |
| **Blast radius** | How much of the fleet/tenant population is affected by a failure; sharding reduces it to a subset. |
| **Multi-level caching** | Layering JVM/in-memory caches with external caches (e.g., Memcached) to get fast hits while keeping memory bounded. |
| **Circuit breaker** | Resilience pattern that stops calling a failing dependency to prevent cascading failures and allow recovery. |
| **Bounded retries** | Retrying failures, but with limits and backoff so retries don’t become self-inflicted load. |
| **Timeouts** | Cutting off slow dependency calls; prevents request threads from piling up and creating overload. |
| **Idempotent operation** | Operation safe to retry because repeating it doesn’t create duplicates or inconsistent outcomes. |
| **CDC (Change Data Capture)** | Capturing DB changes as a stream so other services can replicate and build derived views. |
| **JIS (Jira Issue Service)** | The new issue-domain service: stores/retrieves issue data, hydrates reads, and emits update streams. |
| **Hydration** | Enriching a base issue document by resolving references (like user/project IDs) into full objects needed for the API response. |
| **Command Pattern (hydration)** | Approach described in the blog: resolve many fields via parallel bulk fetches, calling each dependency once per bulk request. |
| **Document store / document model** | Store each issue as a single “document” (denormalized blob + metadata) to avoid multi-table joins. |
| **Protobuf** | Binary serialization format used for issue data; helps compact storage and speed serialization. |
| **Compression** | Shrinking stored data size to reduce storage cost and IO. |
| **Item size limit** | Upper bound on how big one stored item/document can be (e.g., in DynamoDB), requiring splitting large issues. |
| **Issue Root Node / Sibling Nodes** | JIS’s split-document design for large issues: root contains the “main record” and siblings store overflow segments. |
| **Monotonically increasing version** | Version number that only goes up; used to detect staleness and enforce write ordering. |
| **Conditional write** | DynamoDB pattern: update succeeds only if a condition holds (e.g., version matches), enabling optimistic concurrency control. |
| **Optimistic concurrency control** | Concurrency control where conflicts are detected at commit time via version checks, rather than locking early. |
| **Eventual consistency** | Reads may briefly return stale results; often used to improve throughput/cost, especially in distributed stores. |
| **Strongly consistent read** | Read mode that guarantees latest committed data; often higher latency/cost but needed for read-after-write. |
| **Read-after-write consistency** | Guarantee that a client that writes then reads sees its own write (important for UX). |
| **DynamoDB Streams** | DynamoDB’s built-in change stream used as a CDC log; provides ordered per-item modification sequence. |
| **At-least-once delivery** | Delivery guarantee where events are delivered one or more times; consumers must dedupe/idempotently process. |
| **Cached record (dedupe marker)** | Blog’s mechanism: web tier marks post-processing done; workers consult the marker to avoid double work. |
| **Bootstrap / backfill** | Large-scale rebuild of derived data (indexes, analytics) from the source of truth. |
| **GSI (Global Secondary Index)** | DynamoDB index mechanism (cited as an example) to query by a different key (e.g., tenant ID). |
| **PTL (Per Tenant Loop)** | JIS orchestrator: runs processing “per tenant” with controlled concurrency and parallelism. |
| **Thread pool executor** | Concurrency primitive (in JVM) used to run many tasks in parallel without unbounded threads. |
| **JSIS (Jira Scalable Issue Search)** | New JQL search domain built on OpenSearch, with an ingestion pipeline and consistency bridge (DIR). |
| **JQL (Jira Query Language)** | Jira’s query language used for searching issues (filters, boards, automation, apps). |
| **OpenSearch** | Search engine used by JSIS; stores denormalized issue documents and serves queries at scale. |
| **Denormalized document** | A single search document includes all fields needed for filtering/sorting to avoid join-like runtime fetches. |
| **Jinx** | Atlassian’s name for the OpenSearch index/architecture in JSIS. |
| **JQL Resolver** | JSIS component that translates human-friendly JQL into machine-friendly JIL using IDs and cached mappings. |
| **JIL (Jira Intermediate Language)** | Lower-level representation of JQL, using entity IDs instead of names, suitable for efficient execution. |
| **JQL Matcher** | JSIS component that evaluates whether specific issue IDs match a JQL query (common in automation). |
| **Ingestion pipeline** | Layer before the index that filters irrelevant updates, collapses multiple updates, and can compute diffs. |
| **diet_entities** | Slim entity representations used by the ingestion pipeline to reduce write amplification. |
| **Refresh cycle (OpenSearch)** | Indexing becomes searchable after refresh; can create lag between write and searchable visibility. |
| **DIR (Drop-in Replacement)** | JSIS component: cache of recently updated issues used to bridge index lag by merging results. |
| **JAS (Jira Authorization Service)** | Centralized authorization service; evaluates permissions fast with caching and bulk fetches. |
| **Permission scheme** | Jira configuration defining who can do what (view, edit, transition) for a project/issue. |
| **Dynamic permissions** | Permissions depending on issue fields (assignee/reporter/custom fields) and therefore issue state. |
| **PEP / PDP** | Policy Enforcement Point (enforces the decision) and Policy Decision Point (computes the decision); pattern used for strong ordering. |
| **Memcached CAS** | Compare-And-Swap: update cache entry only if CAS token matches, preventing stale overwrites under concurrency. |
| **LRU cache** | Eviction strategy: remove least recently used items when cache is full. |
| **TTL** | Time-to-live: expire cache entries after some time/inactivity to bound staleness and memory. |
| **CAP theorem** | Distributed systems principle: consistency, availability, partition tolerance tradeoffs; mentioned when discussing eventual consistency. |

## TL;DR (5 bullets max)

- **📄 Architecture shift:** Atlassian is extracting Jira Cloud’s core domains into dedicated services—**JIS (issues)**, **JSIS (search)**, **JAS (auth)**—to move from a server-era monolith to a **cloud-native multi-tenant platform**.
- **📄 Read-optimized by design:** Jira is **~10:1 read-heavy**, so they emphasize **single-lookups**, **denormalized documents**, and **multi-level caches**, aiming for tight read SLOs (e.g., JIS **< 15 ms** reads; JAS permission checks **≤ 10 ms**).
- **📄 Consistency without killing throughput:** JIS uses **monotonic versions + conditional writes** (no transactions) and supports **read-after-write** via `minVersion` + strong reads on retry; JSIS bridges search lag using **DIR**.
- **📄 Reliability through fewer dependencies:** Sharding, resilience patterns, and centralization reduce fan-out and tail risk, targeting **99.99–99.999%** SLOs across critical services.
- **📄 Reported impact:** Issue Navigator **p99 ~4 s → ~300 ms** (~10×) and some endpoints **p99 ~14.4 s → ~486 ms** (up to ~30×), plus “millions in savings” and “billions of daily requests.”

## 1. Prerequisites — concepts you need first

- **Multi-tenant vs single-tenant**
  - **🧠 Engineering knowledge:** In single-tenant, each customer has dedicated resources (DB, caches). In multi-tenant SaaS, many customers share a fleet, so you need explicit tenant isolation (shards/quotas), and caching must work when the working set is “many tenants,” not one.

- **Tail latency and dependency fan-out**
  - **🧠:** The slowest dependency often dominates p99. If one request calls 10 downstreams, your tail risk compounds; reducing calls is one of the biggest p99 wins.

- **Conditional writes (optimistic concurrency)**
  - **🧠:** A write includes “only update if version == X.” If someone else updated first, your write fails, and you retry after re-reading. This avoids locks/transactions while keeping correctness. ([DynamoDB conditional writes](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/WorkingWithItems.html))

- **Eventual consistency and “bridges”**
  - **🧠:** In distributed systems, writes propagate asynchronously. Users may observe lag unless you add techniques like “read your writes,” write-through caches, or side caches (like DIR) to mask lag.

## 2. The problem

- **Context and requirements**
  - **📄 From the source:** Jira Cloud is being rearchitected into a cloud-native, multi-tenant platform to improve **scale, speed, reliability, cost, and developer productivity**.
  - **📄:** Largest customers demand enterprise-grade performance; Atlassian is targeting internal SLOs **≥ 99.99%** and, for some APIs, up to **99.999%**.

- **Previous architecture and why it broke**
  - **📄:** Jira Cloud initially wrapped the Jira Server codebase (Studio/Unicorn), inheriting **single-tenant DB** assumptions.
  - **📄:** OfBiz Entity Engine (2005) led to a relational, normalized schema tightly coupled to a single RDBMS.
  - **📄:** Jira’s plugin-based model increased request complexity and dependency calls, making consistent SLOs difficult.

- **Why the new solution is necessary**
  - **📄:** Jira is read-heavy (**~10:1**) and multi-tenant caching isn’t as effective/cost-efficient when you can’t keep “most of the tenant in memory.”
  - **📄:** Atlassian wants reliable CDC-based replication for new cloud features (Data Lake, Rovo Search) and needs cleaner separations between data and logic.

## 3. The solution at a glance

```mermaid
flowchart LR
  subgraph Platform["Jira Platform (new core services)"]
    JIS["JIS (Issue Domain)\nsource of truth + hydration + update stream"]
    JSIS["JSIS (Issue Search)\nJQL on OpenSearch + ingestion + DIR"]
    JAS["JAS (Authorization)\ncentralized permission checks"]
  end

  subgraph Infra["Shared infra patterns"]
    Cache["Multi-level cache\n(JVM + external)"]
    Shard["Service sharding\n(tenants → shards)"]
    Stream["CDC / streams\n(durable change log)"]
  end

  Client["Jira clients / apps"] -->|Read issue / search| JIS
  Client -->|Search JQL| JSIS
  JIS -->|"permission check, issue fields included"| JAS
  JIS -->|issue update events| Stream --> JSIS
  Cache --- JIS
  Cache --- JAS
  Shard --- Platform
```

**One-paragraph explanation:** Atlassian is turning “Jira core” into a set of horizontally scalable platform services. JIS makes reads fast by turning join-heavy issue reads into cache/store lookups and controlled hydration; JAS centralizes permissions with aggressive caching and strong ordering via PEP/PDP; JSIS builds JQL search on OpenSearch but adds an ingestion pipeline to control writes and a DIR cache to reduce eventual-consistency lag. Across the platform, sharding + caching + resilience patterns aim to reduce tail latency and increase SLOs.

## 4. How it works — step by step

### Running example: “Open Issue Navigator and see my just-edited issue”

We’ll trace a user action that stresses everything:

- User edits an issue (write path).
- Immediately after, they open Issue Navigator (search path) and expect the updated issue to appear (read-after-write across both “issue read” and “search”).

### Step-by-step flow

1. **Write to JIS**
   - **📄 From the source:** JIS stores the updated issue document (possibly split into root/sibling nodes) and conditionally updates the `version`.
2. **Refresh cache + emit event**
   - **📄:** Web tier best-effort refreshes the issue cache (with version check) and emits an “issue updated” event.
3. **Durable post-processing via stream**
   - **📄:** Worker tier consumes storage streams (e.g., DynamoDB Streams) and ensures cache refresh + event emission happens at least once.
4. **Search indexing pipeline**
   - **📄:** JSIS ingestion buffers/collapses updates; filters irrelevant ones; writes to OpenSearch (Jinx).
5. **Bridge search lag with DIR**
   - **📄:** Until OpenSearch refresh catches up, DIR holds recently updated issues and JSIS merges DIR results with index results so the user sees up-to-date behavior.

```mermaid
sequenceDiagram
  autonumber
  participant U as User
  participant JIS as JIS (Issue Service)
  participant C as Cache (multi-level)
  participant S as Storage + Streams
  participant W as JIS workers
  participant JSIS as JSIS (JQL Service)
  participant IDX as Jinx (OpenSearch index)
  participant DIR as DIR cache

  U->>JIS: Update issue (write)
  JIS->>S: Write issue nodes (root/siblings) + conditional version update
  JIS->>C: Best-effort cache refresh (version-checked)
  JIS->>S: Best-effort emit update marker/event
  W->>S: Consume stream records (CDC)
  W->>C: Refresh cache if missing marker
  W->>JSIS: Emit issue update event (at-least-once)
  JSIS->>IDX: Index update (after ingestion filtering/collapse)
  U->>JSIS: Search (Issue Navigator / JQL)
  JSIS->>IDX: Query main index
  JSIS->>DIR: Query recently updated issues
  JSIS-->>U: Merge results, return updated view
```

## 5. Deep dive — internals

### 5.1 JIS read path: single lookup + hydration

**📄 From the source:** JIS optimizes reads by retrieving issue data via a single cache lookup (or a store lookup on cache miss), rather than joining many normalized tables.

**Hydration (why it exists).** Jira issue payloads reference other entities (projects, users, groups, configs). JIS “hydrates” fields by resolving IDs to entity values:

- **📄:** Project fields store only project ID in the issue document.
- **📄:** Hydration fetches entity values from cache (or dependent services on cache miss).

**Command Pattern hydration (parallel bulk).**

- **📄:** Hydration uses a command pattern where all fields are resolved via **parallel bulk requests**, calling each dependency once per bulk request.
- **🧠 Why it matters:** You want hydration to be \(O(services)\) not \(O(fields)\). Bulk + parallelism keeps latency bounded as issue schemas evolve (more custom fields).

### 5.2 JIS consistency: `minVersion` + eventually consistent reads

**📄 From the source:** Issues have a monotonically increasing version; the read API supports `minVersion`.

**What `minVersion` buys you.**

- **🧠:** If the client just wrote version 123, it can call `GET(issue, minVersion=123)`. If cache is behind, JIS can fetch from store; if eventual read returns stale, retry with strong consistency.
- **🧠:** This is a practical “read your writes” mechanism that avoids paying for strong reads on every request.

### 5.3 JIS write path: conditional updates without transactions

**📄 From the source:** JIS:

- stores issue data as protobuf + compression,
- splits documents into root + siblings when item size limit is exceeded,
- writes siblings in batches,
- then conditionally updates the root node using the `version` field,
- returning `ERR_VERSION_TOO_NEW` / `ERR_VERSION_TOO_OLD` on mismatch.

**🧠 How to interpret this design**

- It’s **optimistic concurrency control**: the “correct” write is “apply mutation if issue version is what I think it is.”
- It avoids multi-item transactions (expensive/limited at high scale) by making the root node the “ordering anchor.”

**📄 Related reference:** DynamoDB supports conditional writes by evaluating a condition expression against the latest item version; failed conditions return an error. ([Working with items and attributes — conditional writes](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/WorkingWithItems.html))

### 5.4 JIS post-processing: at-least-once cache refresh + event emission

**📄 From the source:** Web tier attempts (best effort):

- refresh cache (version-checked),
- send issue update event downstream,
- record the operation in a cached record.

Workers then use storage streams (e.g., DynamoDB Streams) to ensure **at least one delivery**:

- **📄:** Worker checks the cached record; only processes on cache miss.

**🧠 Subtlety:** “At least once” implies duplicates; the downstream consumers (indexing/analytics) must be idempotent or dedupe by event ID/version.

**📄 Related reference:** DynamoDB Streams is a time-ordered log of item modifications and guarantees per-item ordering; it enables CDC-style processing. ([DynamoDB Streams](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/Streams.html))

### 5.5 Bulk processing: PTL (Per Tenant Loop)

**📄 From the source:** JIS supports large-scale tenant operations (data residency moves, reconciliation, bootstrap). It indexes by tenant ID (e.g., DynamoDB GSI) to query tenant data, chunk it, and process in parallel.

**📄:** PTL orchestrates “one request per tenant,” with concurrency control, horizontal worker scaling, and intra-node thread pools.

**🧠 Why PTL is a strong pattern**

- It prevents a “monster tenant” from consuming all worker capacity.
- It provides a natural unit for fairness, rate limiting, and failure isolation.
- It makes retries and resumability simpler: progress can be tracked per tenant + chunk.

### 5.6 JSIS: denormalized search + ingestion guardrails

**📄 From the source:** JSIS is the new JQL engine built on OpenSearch, with multiple services:

- JQL Service (orchestrator)
- Jinx (index)
- JQL Resolver (JQL → JIL)
- JQL Matcher (evaluate a known issue set)
- Ingestion Service (filter/collapse/diff compute)

**Why denormalize for search.**

- **🧠:** Search engines are great at “query this document store,” but bad at “join 12 tables.” So you build documents that contain what you need for filtering/sorting.

**Ingestion Service: controlling write amplification.**

- **📄:** OpenSearch is less suited for extremely high write volumes, so they add a pipeline that:
  - filters irrelevant updates via `diet_entities`,
  - collapses multiple updates,
  - computes diffs when upstream doesn’t send them.

**🧠 Interpretation:** This is “index protection.” Without it, bursts of write traffic can melt your index cluster, which then harms search SLOs.

### 5.7 JSIS: permission-aware search + sharding strategy

**📄 From the source:** Each issue doc references its parent project doc; permissions can depend on issue fields (“dynamic permissions”).

**Query-time permission enforcement.**

- **📄:** Jinx fetches dynamic permission grants from JAS and combines them with user group membership to build permission-aware queries.

**Sharding by tenant and project.**

- **📄:** Issues from a project are stored in the same shard to optimize project-specific searches.
- **🧠:** This is the “route by tenant/project” idea: keep searches shard-local instead of scanning the entire index.

**📄 Related reference:** OpenSearch supports custom routing values so documents with the same routing value land in the same shard(s), reducing shards touched by a query. ([OpenSearch routing metadata field](https://docs.opensearch.org/latest/mappings/metadata-fields/routing/))

### 5.8 JSIS consistency bridge: DIR (Drop-in Replacement)

**📄 From the source:** JSIS can’t eliminate eventual consistency (async ingestion + OpenSearch refresh), so they implement DIR:

- cache recently updated issues,
- apply query both to index + DIR,
- merge results.

**🧠 Engineering insight:** DIR is effectively a “mini-index for the write-behind window.” It’s similar to designs where you keep a “recent writes” cache to make read-your-writes work even when your main index is asynchronous.

### 5.9 JAS: permission checks in ≤ 10 ms via cache + bulk fetch

**📄 From the source:** JAS:

- does a first pass to identify data needed,
- then performs bulk parallel fetching,
- aiming for extremely high cache hit rates.

**Preventing extra calls to JIS.**

- **📄:** Because some permission checks depend on issue fields, JIS includes those issue fields when calling JAS so JAS doesn’t need to call back out.

### 5.10 JAS correctness under out-of-order events: `updated_time` + Memcached CAS

**📄 From the source:** Cache refreshes can race with out-of-order events. JAS uses:

- `updated_time` for event ordering,
- Memcached **CAS**: compare incoming `updated_time` with cached; only update if newer.

**📄 Related reference:** Memcached CAS lets you read an item + CAS token (`gets`) and later update only if token matches (`cas`), preventing overwriting newer values. ([Memcached CAS](https://docs.memcached.org/protocols/basic/))

## 6. Scaling & performance math

### 6.1 Why “single lookup” dominates join-heavy reads

**💭 Assumption / hypothetical:** Suppose an issue “read” in the old monolith did:

- 1 base issue query, plus
- 12 joins/secondary queries (custom fields, permissions, comments, user lookups),
- each costing ~2 ms median with p99 at ~20 ms under load.

Even if only some calls land at p99, the probability of at least one slow dependency rises quickly with fan-out. A simplified bound:

- If each dependency has a 1% chance of being “slow,” and you do 12 of them, probability of at least one slow call is \(1 - 0.99^{12} \approx 11.3\%\).

**🧠 Connection to the blog:** JIS aims to turn this into “one lookup + controlled hydration with bulk calls,” shrinking the tail exposure.

### 6.2 Interpreting the reported p99 wins

**📄 From the source:** Issue Navigator initial load p99 ~4 s → ~300 ms.

That’s a reduction factor of:
\[
\frac{4.0}{0.3} \approx 13.3\times
\]

**🧠 What typically produces this size of improvement**

- Removing multi-join DB work from the critical path
- Dramatically increasing cache hit rates
- Reducing dependency fan-out (fewer services called per request)
- Better isolation (shards prevent noisy neighbors)

The blog attributes it broadly to architectural changes (domain extraction, push model, reduced dependencies).

### 6.3 Sharding and blast radius

**💭 Hypothetical:** If a single global deployment serves \(N\) tenants, any infra incident can affect nearly \(N\). If you shard into \(k\) deployments with uniform tenant assignment, expected impacted tenants per shard-level incident is ~\(N/k\).

**🧠 Connection to the blog:** Atlassian explicitly calls out sharding as both a scalability and reliability strategy.

## 7. Design decisions & alternatives

### 7.1 Read-optimized document model vs normalized relational model

| Choice | Pros | Cons |
|---|---|---|
| Normalized relational (legacy monolith) | Strong transactional semantics, easy ad-hoc queries | Join-heavy reads, hard to cache across multi-tenant, tail latency blowups |
| Document-style issue store (**📄 JIS**) | Single lookup reads, easy caching, schema evolution via protobuf | Harder ad-hoc querying; requires explicit consistency/versioning and careful write modeling |

### 7.2 Search indexing: “write directly to OpenSearch” vs ingestion guardrail layer

| Choice | Pros | Cons |
|---|---|---|
| Direct indexing | Simpler pipeline | Index cluster sees raw write bursts; expensive updates; more instability risk |
| Ingestion service (**📄 JSIS**) | Filters irrelevant updates, collapses bursts, computes diffs | More components; needs its own correctness/ops story |

### 7.3 Bridging eventual consistency: accept lag vs DIR

| Choice | Pros | Cons |
|---|---|---|
| Accept lag | Simpler | Bad UX for “I just updated, why can’t I find it” |
| DIR (**📄 JSIS**) | Better perceived consistency for sensitive paths | Complexity: query merge, cache size/eviction, correctness edge cases |

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| Cache stampede / low hit rates | Cache hit ratio drops; p95/p99 rises | Latency spike; higher store load | Add request coalescing, increase cache capacity, tune TTL | Multi-level cache; shard tenants to reduce working set per shard |
| Conditional write conflicts (`ERR_VERSION_TOO_*`) | Error rate + retries | Higher write latency; possible user-visible conflicts | Client reload + retry with latest state | Design mutations to be commutative where possible; minimize concurrent editors; backoff |
| Stream processing backlog | Stream lag metrics | Larger eventual consistency window | Scale workers; prioritize critical tenants | Capacity planning; per-tenant fairness (PTL); idempotent processing |
| OpenSearch indexing lag / refresh delay | “Recently updated not searchable” metrics | Stale search results | Use DIR results; monitor refresh/indexing | Ingestion collapse; DIR cache; shard by tenant/project |
| Authorization cache staleness (config changes) | Mismatch audits; cache invalidation lag | Wrong allow/deny decisions | Force refresh / invalidate; rollback config | Event-driven invalidation; ordered writes via `updated_time` + CAS |
| Cross-service cascade | Timeout/retry storms | Wider outage | Circuit-break downstreams; degrade features | Bounded retries; circuit breakers; timeouts; shard blast radius |

## 9. Critical evaluation

- **Strengths**
  - **📄** The rearchitecture is anchored on workload reality (read-heavy Jira) and tail-latency control (reduce joins and dependency fan-out).
  - **📄** They separate concerns clearly: issues (JIS) vs search (JSIS) vs auth (JAS), enabling independent scaling and ownership.
  - **📄** They explicitly address eventual consistency rather than ignoring it (DIR).

- **Risks / hidden assumptions**
  - **🧠** Document model correctness is hard: splitting root/siblings demands careful atomicity assumptions, compaction, and consistent reads.
  - **🧠** DIR can mask indexing issues; teams must still monitor “DIR reliance rate” to avoid permanently operating in “laggy index” mode.
  - **🧠** Permission-aware search is complexity-heavy: any mismatch between JIS fields, JAS grants, and indexed doc fields can cause either leakage or false negatives.

- **Potential improvements to probe (interview discussion)**
  - **🧠** Define explicit SLOs for “search freshness” (time-to-searchable) and “DIR coverage,” then tie it to operational alerts.
  - **🧠** Consider per-tenant quotas/limits in ingestion to prevent one tenant from dominating write/index capacity.

## 10. Interview angle (Staff / Principal)

### How to present this design in an interview

Frame it as a platform rearchitecture with explicit constraints:

- **Problem:** server-era monolith + normalized schema + plugin fan-out doesn’t meet enterprise p99/SLO expectations in multi-tenant cloud.
- **Workload reality:** read-heavy (10:1), tail-latency sensitive, strict permissions.
- **Design:** domain extraction into three core services (issue/search/auth), each with clear SLOs and scaling patterns (sharding, caching, stream-based replication).
- **Consistency:** combine conditional writes, minVersion, stream reprocessing, and DIR to manage eventual consistency without killing throughput.
- **Outcomes:** cite the reported p99 improvements and reliability targets.

### Follow-up questions with model answers

- **Q: Why does moving to a document model improve p99 so much?**  
  **A:** It reduces join fan-out and dependency count on the critical path. With caching + single-lookups, fewer components can become the p99 bottleneck.

- **Q: How do you guarantee correctness without transactions?**  
  **A:** Use monotonic versions + conditional writes for optimistic concurrency, make one record the ordering anchor (root node), and design consumers to be idempotent for at-least-once streams.

- **Q: Why is DIR needed if you already have an index?**  
  **A:** Because async indexing + refresh cycles create a “freshness gap.” DIR bridges that gap for UX-sensitive queries (“I just updated, I should find it”).

### Common mistakes

- Treating “search freshness” as an afterthought; users notice it immediately.
- Centralizing auth without defining ordering guarantees (can leak data).
- Sharding without also managing cache working sets and noisy-neighbor effects.

## 11. Key insights & reusable patterns

- **Read-heavy systems often need read-optimized data models** (documents, denormalization, caching), even if writes get more complex.
- **Versioned conditional writes** are a scalable alternative to transactions for many high-throughput workloads.
- **Streams + idempotent workers** give a durable backbone for post-processing and replication.
- **Consistency bridges (like DIR)** can make eventual consistency acceptable for user-facing UX.
- **Sharding is both scaling and reliability tooling**: it’s as much about blast radius as throughput.

## 12. Common misconceptions

- “If we shard services, performance automatically improves.”  
  **🧠** Sharding helps by reducing contention and blast radius, but performance depends on cache hit rates, per-shard hot spots, and query patterns.

- “Eventual consistency is fine if we just tell users to wait.”  
  **🧠** For core UX paths, users will perceive it as broken. You need explicit strategies (read-your-writes, DIR, UI affordances).

- “Centralized auth means fewer problems.”  
  **🧠** Centralization reduces duplication, but it increases the consequences of correctness bugs; strong ordering, caching correctness, and auditability become essential.

## 13. Revision cheat sheet

- **Why rearchitect:** old monolith + normalized schema + multi-tenant caching economics → bad p99 and hard SLOs.  
- **Core services:**  
  - **JIS:** issue source of truth, single-lookups, hydration, versioned writes, stream-based replication.  
  - **JSIS:** JQL on OpenSearch, ingestion guardrails, permission-aware search, DIR freshness bridge.  
  - **JAS:** centralized permissions, bulk parallel fetching, cache ordering with CAS, PEP/PDP for strong ordering.  
- **Reported outcomes:** p99 \(4s \to 300ms\), \(14.4s \to 486ms\), millions saved, 99.99–99.999 SLOs.

## 14. Self-test questions

Q1: Why is a normalized relational schema painful for a multi-tenant, read-heavy SaaS?
<details><summary>Answer</summary>
Because reads often require many joins and secondary lookups. In multi-tenant systems you can’t keep most of every tenant’s dataset in long-lived caches, so join-heavy reads amplify tail latency and cost. Read-heavy (10:1) workloads magnify that pain.
</details>

Q2: How does `minVersion` help provide read-after-write without always using strong reads?
<details><summary>Answer</summary>
The client supplies the minimum acceptable version (typically the version it just wrote). If cache is behind, JIS fetches from the store; if eventual reads are stale, it can retry with a strong read. This avoids paying strong-consistency cost for all reads.
</details>

Q3: What problem does DIR solve in the JSIS design?
<details><summary>Answer</summary>
It bridges the lag between an issue update and that update becoming searchable in OpenSearch (async ingestion + refresh). JSIS queries both the index and DIR (recent updates) and merges results to improve perceived consistency.
</details>

Q4: Why does at-least-once delivery require idempotent consumers?
<details><summary>Answer</summary>
Because the same event can be delivered more than once. If consumers apply side effects multiple times (e.g., duplicate index writes, duplicate notifications), state becomes incorrect unless they dedupe or make the operation safe to repeat.
</details>

## References

- Atlassian: [How We Unlocked Performance at Scale with Jira Platform](https://www.atlassian.com/blog/how-we-build/how-we-unlocked-performance-at-scale-with-jira-platform)  
- AWS DynamoDB: [Working with items and attributes (conditional writes)](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/WorkingWithItems.html)  
- AWS DynamoDB: [Change data capture for DynamoDB Streams](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/Streams.html)  
- Memcached: [Basic protocol (CAS / gets)](https://docs.memcached.org/protocols/basic/)  
- OpenSearch: [Routing metadata field (custom routing)](https://docs.opensearch.org/latest/mappings/metadata-fields/routing/)  

