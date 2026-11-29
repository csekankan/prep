# Revamping Confluence Cloud Search — Explained
> **Source:** [Revamping Confluence Cloud Search](https://www.atlassian.com/blog/atlassian-engineering/revamping-confluence-cloud-search) · Atlassian · July 21, 2021
> **Concept:** 01-search-and-autocomplete
> **Related sources used:** none
> **Access notes:** Used the locally cached source text at `sources/cache/atlassian-confluence-search.md` (images not captured). Diagrams below are recreated from the text.
> **Reading time:** ~55 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)
Atlassian rebuilt Confluence Cloud search onto a new “cross-product” search platform and switched Confluence to it in August 2020. 📄 From the source: This was a key part of their “10K goal” (10,000 users per tenant) rollout that went live on August 17, 2020.

They moved because the old setup was becoming too hard to run, too expensive, and too limiting for product improvement:
- 📄 From the source: **Operational reliability**: engineers had to babysit the cluster during incidents, nodes would leave the cluster, CPU would spike, and debugging data wasn’t easy to access.
- 📄 From the source: **Scaling**: the legacy system was tuned for many small tenants, but needed special custom config for large tenants.
- 📄 From the source: **Disaster recovery**: backups and traffic switching were manual, and there was no automatic cross-region replication or latency-based routing.
- 📄 From the source: **Cost/security**: self-managed operational overhead and a paid security plugin (“Shield”) increased costs.
- 📄 From the source: **Product velocity**: query/index logic lived in monolithic Confluence code, making indexing/querying complex, and relevance experimentation hard.

The “previous search infrastructure” was an Atlassian-managed Elasticsearch cluster. Confluence itself was responsible for producing search documents (including permissions) and sending them to Elasticsearch for indexing; the Confluence backend then queried Elasticsearch directly. 📄 From the source: This old platform was in maintenance mode and was stuck on an old Elasticsearch version. It also lacked rate limiting, which meant expensive queries could overwhelm the cluster and cause outages.

The “new search platform” is intended to be reusable across Atlassian products—“a one-stop shop for everything search related.” Confluence now integrates with that platform instead of owning everything end-to-end.

📄 From the source: The new platform’s primary requirements were:
1. Move to **AWS-managed Elasticsearch**.
2. Decompose monolithic Confluence search logic into **microservices**.
3. Support **multi-region, real-time search**.
4. Gain control over traffic patterns with **circuit breakers, rate limiting**, and similar protections.

### What the new system does (high level)
Indexing (when content changes) is async in the background:
1. 📄 From the source: A user creates a Confluence page. The page is saved to the database, then Confluence sends a JSON payload containing searchable fields + permissions to a Confluence microservice. The page is published immediately; indexing happens in the background.
2. 📄 From the source: That microservice validates the payload and publishes it to a **Kinesis-based streaming service**.
3. 📄 From the source: A **cross-product indexer** consumes those events and indexes them into AWS-managed Elasticsearch.

Searching (when a user types a query) goes through a shared front door:
1. 📄 From the source: The request hits a search API gateway.
2. 📄 From the source: Content search is routed to a cross-product content search service.
3. 📄 From the source: The service validates the user’s permissions and fetches results from the Elasticsearch index.
4. 📄 From the source: The service consults a relevance system to rerank results (example: using “recently viewed” history to boost items).

### Interesting challenges they highlight
They call out four big areas where the new platform improved things.

#### 1) Multi-region availability + “active-active” copies of the index
Previously, replication existed only within a region. If a region needed maintenance, they copied data to another region—taking a couple of hours—and routed traffic temporarily. 📄 From the source: There was no automatic region failover, and disaster recovery was slow.

Now they keep replicas of the index in multiple data-residency-compliant regions “at all times,” so an active backup is always ready. 📄 From the source: They multiplex events so Confluence can publish to a single stream, while the platform fans out consumption in multiple regions via SQS queues.

📄 From the source: Impact:
- **Zero downtime failover**: if a region is down, traffic is automatically routed to another region.
- **Lower latency for traveling users**: latency-based routing can send users to a nearer region that already has the index copy.

#### 2) Efficient sharding for multi-tenant scale
📄 From the source: They now route tenants to one shard vs multiple shards based on tenant size, so small tenants are clustered efficiently and large tenants can span shards without needing their own special-case index configuration.

📄 From the source: Impact:
- Better scalability for large-tier customers
- Better noisy-neighbor handling via distribution
- Lower cost (less custom config for large tenants; better packing of small tenants)
- Less operational complexity (less special-casing)

#### 3) Permission checks that don’t melt the cluster
Confluence permissions are hierarchical: a page is accessible only if you can access its parent pages and the containing space. Access can be granted via groups or directly to a user. 📄 From the source: Permission logic is complex and grows with product features; this isn’t unique to Confluence.

Previously they evaluated permissions inside Elasticsearch using a Java plugin that did a linear scan over each matching document. 📄 From the source: For each candidate document, they checked the user and their groups against hierarchical permissions. The permission field was a single string field that could be up to 32 KB, and repeatedly bringing those fields into memory caused incidents and unexpected behavior.

They changed the representation: 📄 From the source: they transform the permission logic from an **AND of ORs** to an **OR of ANDs**. That can explode in size, so they use set theory simplifications (remove redundant terms, subsume sets, remove impossible combinations). The result is stored as an Elasticsearch **keyword array**, where each bracketed expression becomes one item. Elasticsearch can then query this array internally with logarithmic access time.

📄 From the source: Impact:
- Faster permission filtering (linear → logarithmic time complexity)
- Lower memory footprint (don’t load each document’s permission field into memory)
- Better scalability (store all permissions without hitting field size limits)

#### 4) Relevance improvements via experimentation + centralized “relevance stores”
Their teams struggled to improve relevance in the old system:
- 📄 From the source: Hard to change queries without touching monolithic code.
- 📄 From the source: Queries became too complex; boosting was hacky.
- 📄 From the source: Post-ranking experimentation was hard; they had to overfetch and still had poor recall.

Now the platform puts experimentation “in one place” close to query formulation:
- 📄 From the source: Integrated with centralized relevance stores that generate features via analytics + processing jobs; features can be customized per user and reused across products.
- 📄 From the source: Added an experimentation framework: requests can run in shadow mode or A/B tests; direct query access enables controlled boosting and custom queries.
- 📄 From the source: Added APIs and data flows so data scientists can run queries directly against the index and evaluate results with no customer impact in early iterations.

📄 From the source: Impact and a reported metric:
- They ran an experiment adding “space affinity” and “principal boosting”.
- This improved **MRR** for result sets of 10 by **3.3%** at **95% CI [2.5, 4.0]**, over a baseline MRR of **0.132**.
- 📄 From the source: They interpret MRR as capturing not just “did you find it” but also quality of results and number of query attempts.

### Operational / delivery learnings from the migration
📄 From the source: A few process lessons they highlight:
- **Co-location** (same time zone) helped communication, planning, debugging across services. In remote mode, they used a dedicated Slack channel.
- **Co-contribution model**: Confluence engineers contributed to the platform for Confluence-specific needs; this sped up delivery and improved knowledge sharing.
- **Reuse prior work**: the Search platform previously shipped a GDPR-compliant cross-product user search for mentions/user pickers across products; they reused libraries and expertise for event processing and indexing.
- **Rollout strategy**: feature flags + incremental rollout + shadow mode + comparators + resiliency to avoid losing events; they recommend even more incremental rollout/soak time next time.
- **Blitz testing**: they did a blitz test with two teams and wish they had included all stakeholders for edge cases.

### What’s new (what Confluence got out of the platform)
📄 From the source: They list new capabilities:
1. Better relevance-based ranking using signals like recency.
2. Services that scale for heavy traffic.
3. Data residency compliance for the search index.
4. Cursor-based pagination for search results.
5. New advanced-search filters like searching by ancestor and searching only by title.

### Bottom-line results they claim
📄 From the source: They saw major performance improvement, especially for the top-right search box and advanced search:
- Before: ~**1800 ms @ p95** end-to-end latency
- After: ~**900 ms @ p95** end-to-end latency

📄 From the source: They also emphasize:
- Zero downtime failover via multiple active indices
- Continued relevance improvements via the platform (space affinity, principal boosting, recency, future recall/popularity signals)
- Lower cost by moving from self-hosted to AWS-managed Elasticsearch plus better sharding
- A reusable platform for multiple Atlassian products

📄 From the source: Next, they plan to keep leveraging the platform to improve search across Confluence and other products, through rapid experimentation, new signals, and ongoing compliance/reliability work.

## 📖 Keywords used in this note
| Term | Gist (what it means here) |
|---|---|
| Confluence Cloud | Atlassian’s hosted Confluence product where search is used across UI, macros, and APIs. |
| Tenant | A customer “site” / instance (a set of users + content) isolated from other customers in a multi-tenant SaaS. |
| 10K goal | 📄 Atlassian’s Confluence initiative to support ~10,000 users per tenant. |
| Elasticsearch | A distributed search engine used for indexing documents and running text queries (inverted index + ranking). |
| AWS-managed Elasticsearch | 📄 Atlassian’s move from self-hosted clusters to an AWS-managed service (operational burden shifts to the provider). |
| Index | A logical collection of documents in Elasticsearch. |
| Document | A unit of indexed content (e.g., a Confluence page), stored with fields for search and filtering. |
| Field | A named attribute on a document (title, body, space ID, permissions tokens, etc.). |
| API gateway | 📄 The “front door” that receives search requests and routes them to the right backend service. |
| Microservice | 📄 A separately deployed service that owns a slice of functionality (indexing validation, content search, etc.). |
| Kinesis | 📄 AWS streaming service used as the event stream for indexing payloads. |
| Event | A record representing a content change to be indexed (create/update/delete), carried through the indexing pipeline. |
| Multiplexing (events) | 📄 Publishing once to a single stream, then fanning out consumption in multiple regions. |
| SQS | 📄 AWS queue used so multiple regions can subscribe to the same indexing events. |
| Multi-region | Running the search stack in more than one AWS region, with data replicated across regions. |
| Data residency | 📄 Keeping a customer’s data (including search index) in specific compliant geographic regions. |
| Latency-based routing | 📄 Sending a user’s search requests to the region that yields lower latency (and has an index copy). |
| Disaster recovery (DR) | The ability to keep serving when a region is down, and recover quickly with minimal data loss. |
| Active index replicas | 📄 Keeping multiple “ready to serve” copies of the index across regions to enable fast failover. |
| Circuit breaker | 📄 A protective mechanism that blocks/limits downstream calls when a dependency is unhealthy. |
| Rate limiting | 📄 Controlling request volume so expensive queries can’t overload the search platform. |
| Shard | A partition of an Elasticsearch index; shards spread data and query load across nodes. |
| Routing strategy | 📄 Choosing which shards to query based on tenant size, to reduce cost and avoid hot shards. |
| Noisy neighbor problem | When one tenant’s heavy usage hurts other tenants sharing the same infrastructure. |
| Permission checks | Filtering search results so users only see content they’re allowed to access. |
| Hierarchical permissions | 📄 Access depends on permissions on the page, its ancestors, and its containing space. |
| AND of ORs | 📄 A boolean expression form for permissions, like \((A \lor B) \land (C \lor D)\). |
| OR of ANDs | 📄 Equivalent boolean form, like \((A \land C) \lor (A \land D) \lor (B \land C) \lor (B \land D)\). |
| Set theory simplification | 📄 Removing redundant/impossible permission combinations so the stored boolean form doesn’t explode. |
| Keyword array | 📄 Elasticsearch field type used to store an array of exact tokens; each element is indexed separately. |
| Linear vs logarithmic time | 📄 Old permission checks scaled with number of candidate docs; new approach uses indexed lookups that scale much better. |
| Relevance system | 📄 A component that reranks results using signals/features beyond basic text match. |
| Signal (relevance) | An input feature used to rank results (recency, user history, affinity, etc.). |
| Relevance store | 📄 Centralized storage + pipelines to compute and serve ranking features for query boosting/ML. |
| Query boosting | Adjusting ranking to promote certain results (e.g., pages in frequently used spaces). |
| Experimentation framework | 📄 Mechanism to run shadow or A/B tests on queries/ranking safely and measure impact. |
| Shadow mode | 📄 Running an experimental path in parallel for measurement without affecting what users see. |
| A/B test | 📄 Randomly splitting traffic to compare a variant vs baseline and measure outcome differences. |
| Feature flag | 📄 Toggle used for incremental rollout and safe migration. |
| Cursor-based pagination | 📄 Returning a “cursor” token to fetch the next page of results, instead of offset-based pagination. |
| MRR (Mean Reciprocal Rank) | 📄 Ranking metric: average of \(1 / \text{rank of first relevant result}\) across queries. |
| p95 E2E latency | 📄 95th percentile end-to-end response time, including all major stages in the request path. |
| Space affinity | 📄 Boosting content from spaces a user interacts with most. |
| Principal boosting | 📄 Boosting content a user contributed to or interacted with (the “principal” = user identity). |
| Overfetch | Fetching more candidates than needed so later reranking can choose the best subset. |
| Recall | Fraction of truly relevant documents that were retrieved as candidates before reranking. |
| Shield plugin | 📄 A paid Elasticsearch plugin Atlassian used for authentication in the old setup. |
| Cross Product User Search | 📄 Earlier Atlassian search service powering mentions/user pickers across multiple products; reused for learnings/libraries. |
| Comparator | 📄 A rollout technique: compare old vs new results/behavior to detect regressions during migration. |

## TL;DR (5 bullets max)
- **Atlassian moved Confluence Cloud search** from a self-managed Elasticsearch cluster + monolithic Confluence code to a **cross-product search platform** on **AWS-managed Elasticsearch**, in production since **Aug 2020**.
- **Reliability and operability** improved via multi-region active indices, automated failover, and traffic controls (rate limiting, circuit breakers).
- **Scale and cost** improved with tenant-size-based sharding/routing to reduce fragmentation and noisy-neighbor risk.
- **Permission filtering** moved from a linear-scan plugin approach with huge fields to an indexed keyword-array approach (linear → logarithmic behavior), avoiding 32 KB field pain.
- **Relevance iteration** became practical via centralized feature stores + built-in experimentation; one experiment reported **+3.3% MRR@10** (95% CI [2.5, 4.0]) over baseline 0.132.

## 1. Prerequisites — concepts you need first

### Elasticsearch indexing + querying (inverted index)
**What it is:** Elasticsearch builds an inverted index mapping terms → documents, so queries can retrieve matching documents quickly.
**Why it matters here:** Confluence search performance and permission filtering depend on what’s indexed and how filters are executed.
**How it works (tiny example):** If docs are `D1: "project plan"` and `D2: "plan review"`, the inverted index includes `plan → {D1, D2}`. A query `"plan"` hits that posting list, then ranking decides order.

### Multi-tenant sharding and the noisy-neighbor problem
**What it is:** In multi-tenant SaaS, you “pack” many tenants onto shared infrastructure. One tenant can dominate resources.
**Why it matters here:** 📄 The blog’s sharding change is specifically about routing tenants to shards by size to reduce fragmentation and noisy-neighbor risk.
**How it works (tiny example):** If 10,000 small tenants each need 1/1000th of a shard, you pack them together; if one giant tenant uses 3 shards worth of content, you spread it across multiple shards to avoid a single hot shard.

### Streaming-based indexing (write path is async)
**What it is:** Changes are published as events to a stream, then consumed by indexers asynchronously.
**Why it matters here:** 📄 Confluence publishes quickly (user sees the page immediately) while indexing happens in the background via Kinesis and consumers.
**How it works (tiny example):** A “page created” event `{pageId: 42, title: "...", perms: ...}` is appended to the stream; an indexer reads it later and updates the search index.

### Boolean permission logic, normal forms, and why representation matters
**What it is:** Permissions are a boolean condition over user/group memberships. You can represent it as AND-of-ORs or OR-of-ANDs.
**Why it matters here:** 📄 Atlassian changed permission representation to make permission filtering work with Elasticsearch’s indexed keyword arrays (instead of scanning).
**How it works (tiny example):** \((A \lor B) \land (C \lor D)\) is equivalent to \((A \land C) \lor (A \land D) \lor (B \land C) \lor (B \land D)\). The second form can blow up, so you simplify it.

### Ranking metrics: MRR (Mean Reciprocal Rank)
**What it is:** For each query, find the rank \(r\) of the first relevant result, score \(1/r\), then average over queries.
**Why it matters here:** 📄 The blog reports relevance lift using MRR@10.
**How it works (tiny example):** If relevant results appear at ranks 1, 2, 5 for three queries, MRR \(=(1/1 + 1/2 + 1/5)/3 \approx 0.566\).

### Online experimentation: shadow mode and A/B tests
**What it is:** Controlled mechanisms to compare a new query/ranker against baseline safely.
**Why it matters here:** 📄 The platform bakes experimentation in, enabling faster iteration on relevance without risky monolith changes.
**How it works (tiny example):** Shadow: compute variant results but don’t serve them; log metrics. A/B: route 50% traffic to variant, measure difference in MRR or click-through.

### Cursor-based pagination (vs offset)
**What it is:** The server returns an opaque “cursor” token representing where to continue scanning, rather than `offset=N`.
**Why it matters here:** 📄 Atlassian says they switched to cursor-based pagination for search results.
**How it works (tiny example):** First page returns items 1–10 plus cursor `"c=abc123"`. Next request sends `"c=abc123"` to fetch items 11–20 efficiently without deep offsets.

## 2. The problem
- **Context:** Search is “everywhere” in Confluence: UI search, macros, and REST APIs. 📄 From the source: Confluence users rely on search to navigate content.
- **Previous architecture:** 📄 From the source: Confluence produced search documents and sent them to an Atlassian-managed Elasticsearch cluster. Confluence then queried the same cluster directly using Elasticsearch queries.
- **Why it broke (operational):**
  - 📄 From the source: Incidents with nodes leaving the cluster and high CPU spikes.
  - 📄 From the source: Engineers needed to spend time nursing clusters back to health and lacked accessible debugging data.
  - 📄 From the source: Backups and region traffic switching were manual; no automatic replication or latency-based routing.
  - 📄 From the source: No rate limiting, so unbounded expensive queries could take clusters down.
- **Why it broke (scale/cost):**
  - 📄 From the source: Legacy implementation was optimized for many small tenants but required custom tuning for large tenants.
  - 📄 From the source: Operational overhead and extra security licensing increased costs, especially for large tenants.
- **Why it broke (product velocity):**
  - 📄 From the source: Query/index logic embedded in monolithic code made relevance experimentation hard and the code complex.
- **Why a new design was needed:** Atlassian wanted reliability, faster iteration on relevance, and headroom for projected customer growth—plus cross-product reuse of search expertise and infrastructure. 📄 From the source: The platform is intended to serve all Atlassian products.

## 3. The solution at a glance

```mermaid
flowchart LR
  U["User"] -->|"create/update page"| CFE["Confluence backend"]
  CFE -->|"save"| DB["Confluence DB"]
  CFE -->|"JSON payload (fields + permissions)"| CIMS["Confluence indexing microservice"]
  CIMS -->|"validate + publish"| KIN["Kinesis stream"]

  subgraph SearchPlatform["Cross-Product Search Platform"]
    IDX["Cross-product indexer"] -->|"index documents"| ES1["AWS-managed Elasticsearch (region A)"]
    IDX -->|"index documents"| ES2["AWS-managed Elasticsearch (region B)"]
    CS["Content Search service"] -->|"query + filters"| ES1
    CS -->|"query + filters"| ES2
    REL["Relevance system + feature store"] -->|"signals for rerank/boost"| CS
  end

  CIMS -->|"multiplexed events"| SQS1["SQS queue (region A)"]
  CIMS -->|"multiplexed events"| SQS2["SQS queue (region B)"]
  SQS1 --> IDX
  SQS2 --> IDX

  U -->|"search query"| GW["Search API gateway"]
  GW --> CS
```

📄 From the source: Confluence publishes content immediately, and indexing happens asynchronously. Search requests go through an API gateway into a cross-product content search service that enforces permissions and consults a relevance system, while multi-region copies of the index enable failover and latency-based routing.

## 4. How it works — step by step
We’ll trace one concrete example end-to-end.

**Running example (concrete data):**
- Tenant: `acme-co` (a large tenant).
- User: `alice` (groups: `eng`, `okrs`).
- Content: Page `P42` titled “Q4 OKR Draft”, under space `S7` (“Engineering”) and parent page `P10` (“OKR Index”).
- Permissions (simplified): Alice must have access to space `S7` AND parent `P10` AND the page `P42`. (Real Confluence rules are more complex; this is just enough for the flow.)

### Indexing flow (async)
1. Alice creates page `P42`. Confluence writes it to the primary DB.
2. 📄 Confluence builds a JSON payload containing fields to index (title/body/space/page IDs) plus permission data.
3. 📄 Confluence sends that payload to a Confluence indexing microservice.
4. 📄 The microservice validates required fields (schema + sanity checks).
5. 📄 It publishes the event to a Kinesis-based streaming service.
6. 📄 A cross-product indexer consumes the event and writes/updates the document in AWS-managed Elasticsearch.
7. 📄 The platform also replicates the index to multiple regions (via multiplexed events + regional SQS subscription).

### Search flow (sync)
1. Alice searches for `"okr q4 draft"` from the top-right search box.
2. 📄 The request hits the search API gateway, then routes to the cross-product content search service.
3. 📄 The service validates Alice’s permissions and sends a query to Elasticsearch (including tenant routing/shard strategy).
4. 📄 Elasticsearch returns candidate documents (including `P42`) filtered by the permission tokens stored on each document.
5. 📄 The service consults the relevance system for per-user signals (e.g., “recently viewed”, “space affinity”).
6. 📄 It reranks/boosts results and returns the first page with a cursor for pagination.

```mermaid
sequenceDiagram
  participant U as User (Alice)
  participant C as Confluence
  participant IMS as Indexing microservice
  participant K as Kinesis stream
  participant Q1 as SQS (region A)
  participant IDX as Cross-product indexer
  participant ES as Elasticsearch (region A)
  participant GW as Search API gateway
  participant CS as Content Search service
  participant R as Relevance system

  U->>C: Create page P42
  C->>C: Save page to DB
  C->>IMS: Send JSON payload (fields, permissions)
  IMS->>K: Publish indexing event
  K->>Q1: Fan-out to region queue
  Q1->>IDX: Deliver event
  IDX->>ES: Index document P42

  U->>GW: Search query "okr q4 draft"
  GW->>CS: Route request
  CS->>R: Fetch signals (recent views, affinities)
  CS->>ES: Query + permission filters
  ES-->>CS: Candidate hits
  CS-->>GW: Reranked results + cursor
  GW-->>U: Results
```

## 5. Deep dive — internals

### Old vs new architecture: what changed and why
In simple terms: Atlassian moved from “Confluence owns everything” to “Confluence publishes events and calls a shared search platform” so they can scale, operate, and iterate on relevance centrally.

| Area | Old (legacy) | New (cross-product platform) |
|---|---|---|
| Cluster ownership | 📄 Atlassian-managed Elasticsearch cluster | 📄 AWS-managed Elasticsearch |
| Where logic lived | 📄 Monolithic Confluence code for indexing + querying | 📄 Microservices: indexing service, indexer, content search, relevance integration |
| Resiliency controls | 📄 No rate limiting, expensive requests could take cluster down | 📄 Traffic controls (rate limiting, circuit breakers) |
| Multi-region | 📄 No automatic failover, slow DR | 📄 Active multi-region replication + automatic failover + latency routing |
| Permissions | 📄 Plugin + linear scans + huge permission fields | 📄 Keyword-array representation enabling indexed filtering |
| Relevance iteration | 📄 Hard to change/experiment | 📄 Experimentation framework + centralized relevance stores |

🧠 Engineering knowledge: This kind of decomposition usually reduces the “blast radius” of failures (search failures are handled by search services), and makes it easier to run specialized on-call rotations with domain expertise.

### Indexing pipeline: why use an event stream?
In simple terms: indexing via a stream decouples “user writes content” from “search index updates,” keeping the product fast while letting indexers scale independently.

**What runs where (based on the blog):**
- 📄 Confluence: handles page writes and produces an indexing payload.
- 📄 Confluence indexing microservice: validates payloads and publishes to the stream.
- 📄 Cross-product indexer: consumes events and writes to Elasticsearch.

**Worked example payload (simplified):**

```json
{
  "tenantId": "acme-co",
  "contentId": "P42",
  "contentType": "page",
  "spaceId": "S7",
  "parentId": "P10",
  "title": "Q4 OKR Draft",
  "body": "…",
  "permissionTokens": ["(eng AND okrs AND space:S7 AND parent:P10)"]
}
```

💭 Assumption / hypothetical: Real payloads likely include many more fields (timestamps, labels, authors, extracted text, etc.). The blog does not enumerate them; the key point is “searchable fields + permissions in JSON.”

### Multi-region replication via event multiplexing
In simple terms: publish once, consume many times—each region builds/maintains its own serving index from the same event stream.

📄 From the source: Confluence sends events to a single stream; multiple regions subscribe via SQS queues. Keeping index replicas “always on” enables both DR and latency routing.

```mermaid
flowchart TD
  CIMS["Confluence indexing microservice"] -->|"publish event"| KIN["Kinesis stream"]
  KIN -->|"fan-out"| QRA["SQS queue (region A)"]
  KIN -->|"fan-out"| QRB["SQS queue (region B)"]
  QRA --> IDXa["Indexer (region A)"]
  QRB --> IDXb["Indexer (region B)"]
  IDXa --> ESa["ES index (region A)"]
  IDXb --> ESb["ES index (region B)"]
```

🧠 Engineering knowledge: This pattern is a form of “log-based replication.” It’s attractive because the replicated state (the index) can be rebuilt by replaying the log, and each region can scale consumption independently.

### Tenant routing + efficient sharding
In simple terms: small tenants share shards efficiently, while large tenants can be spread across multiple shards so one tenant doesn’t overload a single shard or require bespoke per-tenant indexes.

📄 From the source: They route tenants to “either one or many shards on the same index” based on tenant size.

**A concrete mental model (hypothetical):**
- Small tenant: `tenantId=small-123` routes to shard 7 only.
- Large tenant: `tenantId=acme-co` routes to shards 12–15 (still within the same index), and queries fan out only to that tenant’s shard set.

```text
Shard set mapping (hypothetical):
  small-123  -> {7}
  med-555    -> {2,3}
  acme-co    -> {12,13,14,15}

Query for tenant acme-co:
  only touch shards {12..15}, not the whole cluster
```

🧠 Engineering knowledge: This helps two ways:
- **Performance:** fewer shards scanned for small tenants; large tenants avoid single-shard hot spots.
- **Cost:** better packing reduces wasted shard overhead (metadata, caching, background merges).

### Permission filtering: from linear scan to indexed token matching
In simple terms: instead of loading large permission blobs for every candidate result and scanning them, precompute permission “tokens” and let Elasticsearch’s index do the filtering.

📄 From the source: Old approach:
- Permission logic evaluated via an Elasticsearch Java plugin.
- Linear scan across every document that matches the query.
- Permission field brought into memory for every check; could be up to 32 KB as a single string.

📄 From the source: New approach:
- Convert permission logic from **AND-of-ORs** to **OR-of-ANDs**.
- Simplify via set theory (remove redundant/subsumed/impossible combos).
- Store each OR-term as an element in a **keyword array**.
- Query against this array uses Elasticsearch’s internal structures with logarithmic access time.

**Worked example (small):**
Suppose a page is accessible if:
- You are in group `eng` or `okrs`, AND
- You are in group `admin` or you are user `alice`

That’s \((eng \lor okrs) \land (admin \lor user:alice)\).

Expanding to OR-of-ANDs:
- \((eng \land admin)\) OR
- \((eng \land user:alice)\) OR
- \((okrs \land admin)\) OR
- \((okrs \land user:alice)\)

Those four bracketed expressions can be stored as a keyword array:
`["eng&admin", "eng&user:alice", "okrs&admin", "okrs&user:alice"]`

At query time, you build a token representing the requester’s identity (or multiple tokens) and filter with indexed term lookups rather than scanning every doc’s full permission string.

💭 Assumption / hypothetical: The exact token encoding is not described in the blog (the “keyword array of bracketed expressions” is). The key point is the shift from “scan large strings per doc” to “use indexed keyword terms.”

### Relevance: experimentation close to the query
In simple terms: make it easy to try ranking changes by (a) centralizing features/signals and (b) routing requests through a controlled experiment framework.

📄 From the source: The platform integrates with centralized relevance stores (features from analytics/data processing jobs, customizable per user). Experiments can run as shadow or A/B tests. Data scientists can run queries directly against the index for evaluation, with no customer impact in early iterations.

**Worked example: adding “space affinity”**
- Baseline: rank by text match + generic signals.
- Variant: boost results from spaces where the user frequently reads/edits pages.

If Alice frequently works in space `S7`, pages in `S7` get a boost, so “Q4 OKR Draft” is more likely to appear at rank 1.

📄 From the source (reported outcome): space affinity + principal boosting lifted MRR@10 by 3.3% (95% CI [2.5, 4.0]) over baseline 0.132.

### Traffic controls: rate limiting and circuit breakers (why they matter for search)
In simple terms: search can be “expensive by default,” so you need guardrails to prevent a few bad requests from hurting everyone.

📄 From the source: The old platform had no rate limiting and could be taken down by uncontrolled traffic. The new platform explicitly calls out circuit breakers and rate limiting as a primary requirement.

```text
Example control policy (hypothetical):
- Per-tenant QPS limit at the gateway
- Per-user burst limit for UI search
- Circuit-break queries to ES if error rate > threshold
- Fallback behavior: return partial results or a friendly error
```

💭 Assumption / hypothetical: The blog doesn’t specify the exact policy or fallback. The point is “control traffic patterns” to protect cluster health and reduce incidents.

### Cursor-based pagination: why search prefers cursors
In simple terms: deep offset pagination (`from=10000`) gets slow; cursors let you continue from a known point efficiently and consistently.

📄 From the source: They transitioned to cursor-based pagination for search results.

**Tiny example:**
1. Request page 1: returns `[doc1..doc10]` plus cursor `c1`.
2. Request page 2 with `c1`: returns `[doc11..doc20]` plus cursor `c2`.

🧠 Engineering knowledge: Cursor pagination also avoids “shifting pages” when new documents are indexed between requests, because the cursor can encode a stable sort key (e.g., (score, docId)).

## 6. Scaling & performance math
📄 From the source: p95 end-to-end latency improved from ~1800 ms to ~900 ms.

Let’s break down where that ~900 ms could come from. (This is not Atlassian’s breakdown; it’s an explanatory model.)

💭 Assumption / hypothetical: A typical search request might include:
- Gateway routing + auth: 50 ms
- Elasticsearch query + filtering: 400 ms
- Permission validation overhead: included in ES filtering (or minimal post-filtering)
- Relevance feature fetch + rerank: 150 ms
- Serialization + network: 100 ms
- Tail effects (queueing, GC, retries): 200 ms
Total: ~900 ms p95

**Why the new design plausibly improves p95**
- 📄 Multi-region + latency-based routing: reduces network RTT and removes “DR switchover time” during regional issues.
- 📄 Shard routing by tenant size: fewer shards scanned for most tenants; large tenants distributed to avoid hot shards.
- 📄 Permission tokenization + keyword array: avoids linear scans over large fields and reduces memory pressure.
- 📄 Managed Elasticsearch: removes some operational toil that can manifest as performance instability (node churn, misconfig, slow recoveries).

**10x / 100x thought experiment**
- 💭 If query volume rises 10x, a system without rate limiting can saturate ES threads and cause timeouts, which can amplify load (retries). Rate limiting and circuit breakers prevent “retry storms.”
- 💭 If tenant sizes skew heavier (more 10k-user tenants), routing large tenants across multiple shards prevents single-shard hotspots; otherwise p95 spikes from queueing at the hot shard.

## 7. Design decisions & alternatives
| Decision in the blog | Why it’s attractive | Plausible alternatives (tradeoffs) |
|---|---|---|
| 📄 Move to AWS-managed Elasticsearch | Less operational burden, standardized upgrades, built-in managed ops | Self-managed ES (more control but higher on-call burden); different search engine (high migration cost) |
| 📄 Async indexing via Kinesis stream | Decouples writes from indexing; scales consumers independently | Kafka (more control/portability but more ops); synchronous indexing (bad UX/latency) |
| 📄 Fan-out to regions via SQS queues | Simple regional consumption, isolates region failures | Cross-region replication of the stream itself; per-region independent producers (harder consistency) |
| 📄 Tenant-size-based shard routing | Better packing + avoids hot shards; reduces special-casing | Per-tenant index (isolation but expensive/operationally heavy); static sharding (risk fragmentation) |
| 📄 Permission tokens in keyword arrays | Uses ES indexes for filtering; avoids big fields | Post-filter in app (more compute + memory); plugin linear scan (what they had, incident-prone) |
| 📄 Experimentation framework in search service | Safe, repeatable relevance iteration | Ad-hoc experiments in monolith (slow); offline-only evaluation (misses online effects) |

🧠 Engineering knowledge: For search systems, the “architecture decision” is often less about a single component and more about where you put the iteration loop (experiments close to query) and how you keep multi-tenant costs predictable (routing, limits, isolation).

## 8. Failure scenarios & operations
| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| Region outage | Health checks, elevated error rates | Search traffic must fail over | 📄 Automatic routing to another active region index | 📄 Maintain active indices in multiple regions; game days |
| Indexer falls behind (lag) | Stream lag metrics, queue depth | Newly created pages not searchable quickly | Scale consumers; replay from stream | Backpressure, autoscaling, alerts |
| Lost events / missed updates | Comparator checks, reconciliation jobs | Stale or missing documents in index | Reindex by replaying events | 📄 Shadow mode + comparators; idempotent indexing |
| Hot shard due to tenant growth | Shard-level latency/QPS metrics | Elevated p95, timeouts for that tenant | Rebalance routing; split tenant across shards | 📄 Tenant-size-based shard routing; capacity planning |
| Expensive queries overload ES | Latency spikes, CPU saturation | Cluster instability, broad impact | Rate limit; circuit-break; shed load | 📄 Rate limiting + circuit breakers; query guardrails |
| Permission token explosion | Index size growth, query slowdown | Higher cost, latency regressions | Simplify token generation; reindex | 📄 Set theory simplification (subsumption, redundancy removal) |
| Relevance regression from new signals | Online metrics degrade | Users can’t find content | Roll back experiment | 📄 A/B tests, shadow mode, feature flags |

📄 From the source: Atlassian emphasizes feature flags, incremental rollouts, shadow mode, resiliency, and monitoring during the migration.

## 9. Critical evaluation
- **Strength:** Cross-product platform concentrates expertise and makes multi-product improvements cheaper and faster.
- **Strength:** The permission-token approach aligns with how search engines want to filter (indexed terms), which can be a big win at scale.
- **Strength:** Multi-region “always on” replicas + routing is the right foundation for zero-downtime failover.
- **Risk / hidden cost:** OR-of-ANDs transformations can explode combinatorially. 📄 The blog acknowledges this and relies on simplification; the hard part is ensuring correctness for complex hierarchies.
- **Risk:** A central platform can become a bottleneck org-wise (roadmaps, priorities). Their co-contribution model is a mitigation.
- **Missing details (not in the blog):** Exactly-once vs at-least-once indexing semantics, backfill/reindex strategy, and how they handle permission changes over time (revocations) aren’t described; these are often the hardest parts in production.

## 10. Interview angle (Staff / Principal)
How to present this in an interview:
- Start with the constraints: multi-tenant, permission-heavy, cross-region DR, relevance iteration.
- Show the two loops: **indexing loop** (events → index) and **query loop** (gateway → search service → ES → rerank).
- Explain the hard scaling problem: permission filtering + multi-tenant routing + tail latency.
- Close with operability: rate limits, circuit breakers, rollout strategy, and metrics.

Follow-up questions (with model answers):

**Q1: Why does OR-of-ANDs help permissions in Elasticsearch?**  
Because it lets you represent permissions as a set of exact-match terms (keyword-array elements) that Elasticsearch can index and query efficiently, instead of evaluating complex permission logic by scanning per-document fields in code.

**Q2: What’s the failure mode if you don’t simplify the OR-of-ANDs expansion?**  
Combinatorial explosion: too many terms increases index size, slows queries, and can blow limits. You need simplifications like subsuming sets and removing redundancies, and you must prove correctness.

**Q3: Why pick cursor pagination for search?**  
Offset pagination becomes expensive at deep offsets and can be inconsistent when the index changes. Cursors let the backend resume from a stable point, improving performance and consistency.

**Q4: What makes search “expensive” and why do rate limiting/circuit breakers matter?**  
Search fans out across shards, does scoring, and can do heavy filters. Without controls, a few tenants/users can saturate the system and trigger a cascade of retries. Limits and breakers preserve stability.

**Q5: If you replicate indices across regions, how do you keep them consistent?**  
Use a shared event log (stream) and replay it in each region (log-based replication). Ensure idempotent indexing and track offsets/checkpoints. For catch-up, scale consumers and monitor lag.

**Q6: How would you measure relevance improvements safely?**  
Use offline evaluation to narrow candidates, then online shadow mode to validate safety, then A/B tests with clear success metrics (MRR, click-through, time-to-success). Roll out behind feature flags.

Common mistakes to avoid:
- Treating “managed Elasticsearch” as solving all reliability problems (it doesn’t; you still own query patterns, routing, limits).
- Ignoring permissions as a first-class performance problem.
- Rolling out without comparators/shadow mode when parity matters.

## 11. Key insights & reusable patterns
- **Log-based replication for derived state:** treat the index as a materialized view built from an event stream, replayable per region.
- **Precompute for query-time speed:** move expensive permission logic to indexing time, then leverage indexed filters.
- **Multi-tenant routing as a cost lever:** shard routing based on tenant size reduces waste and hot spots.
- **Bake experiments into the platform:** relevance iteration needs infrastructure (features, routing, measurement), not just “try a new boost.”
- **Guardrails are architecture:** rate limiting and circuit breakers aren’t “ops add-ons”; they’re part of making search reliable.

## 12. Common misconceptions
- “Search is just a query to Elasticsearch.” In practice, the system includes indexing pipelines, permission models, reranking, and operational controls.
- “Managed services remove the need for on-call.” You still need deep observability and guardrails; managed services mainly reduce a specific class of operational toil.
- “Permission checks are a simple filter.” Permission logic can dominate latency and memory if you evaluate it naively.
- “A/B testing is enough.” Shadow mode, comparators, and incremental rollout reduce risk before you expose variants to users.

## 13. Revision cheat sheet
- **Old → new:** self-managed ES + monolith → AWS-managed ES + cross-product microservices
- **Indexing:** DB write → JSON payload → validate → Kinesis → indexer → ES
- **Querying:** gateway → content search → permission filter + ES query → relevance rerank → cursor pagination
- **Multi-region:** active replicas via multiplexed events + regional queues → zero-downtime failover
- **Permissions:** linear scan + huge field → OR-of-ANDs tokens in keyword arrays → indexed filtering
- **Relevance:** centralized feature stores + experiments (shadow/A/B) close to query
- **Results:** ~1800ms p95 → ~900ms p95, plus reported MRR gains for specific experiments

## 14. Self-test questions
1) Why does decoupling indexing from writes improve user experience?  
<details><summary>Answer</summary>Because the user’s write path doesn’t wait for indexing; indexing can happen asynchronously and scale separately, so page creation stays fast even if the index is under load.</details>

2) What’s the operational downside of having no rate limiting in search?  
<details><summary>Answer</summary>Expensive requests can overwhelm the cluster, trigger timeouts and retries, and cause cascading failures that impact all tenants, not just the noisy one.</details>

3) In the blog, what’s the key difference between “replication within a region” and “multi-region active indices”?  
<details><summary>Answer</summary>Within-region replication doesn’t give you automatic cross-region failover or low-latency routing for traveling users. Active indices across regions mean you can fail over instantly and route to nearer regions.</details>

4) Why can converting AND-of-ORs to OR-of-ANDs make permission filtering faster?  
<details><summary>Answer</summary>It enables permission constraints to be represented as indexed tokens (keyword array items). Elasticsearch can then filter using indexed term lookups rather than scanning per-document permission blobs.</details>

5) What’s a “noisy neighbor” in a multi-tenant search system, and how does shard routing help?  
<details><summary>Answer</summary>A tenant whose heavy traffic or large dataset degrades others’ performance. Routing large tenants across multiple shards and packing small tenants efficiently reduces hotspots and isolates load.</details>

6) What did Atlassian report as the p95 E2E latency change after migration?  
<details><summary>Answer</summary>From ~1800 ms p95 end-to-end to ~900 ms p95 end-to-end.</details>

7) What does MRR measure, and what improvement did they report for one experiment?  
<details><summary>Answer</summary>MRR averages \(1/r\) where \(r\) is the rank of the first relevant result. They reported a 3.3% lift in MRR@10 at 95% CI [2.5, 4.0] over baseline 0.132 for an experiment adding space affinity and principal boosting.</details>

## ✅ Source coverage map
| Source section / point | What it says (1 line) | Where covered in this note |
|---|---|---|
| Announcement / timing | New Confluence Cloud Search platform in use since Aug 2020; supports 10K goal (Aug 17, 2020) | 📰 Plain English; TL;DR |
| Goal of platform | Cross-product “one-stop shop” for search across Atlassian products | 📰 Plain English; §2, §9 |
| Reasons to move | Stability, relevance/experimentation, scaling, reduce monolith complexity, central expertise | 📰 Plain English; §2 |
| Where search is used | Search is everywhere (REST API, macros, UI experiences) | §2 |
| Old infrastructure | Atlassian-managed Elasticsearch; Confluence built documents + queries | 📰 Plain English; §2; §5 (table) |
| Ops concerns | Cluster health toil; nodes leaving; CPU spikes; limited debugging data | 📰 Plain English; §2 |
| DR limitations | Cross-region copy took hours; no automatic failover | 📰 Plain English; §5 multi-region |
| Financial reasons | Overhead increased cost; Shield plugin licensing | 📰 Plain English; Keywords |
| Architectural complexity | Maintenance mode; old ES version; no rate limiting; complex backend indexing/query code | 📰 Plain English; §2; §5 traffic controls |
| New requirements | AWS-managed ES; microservices; multi-region real-time; circuit breakers/rate limiting | 📰 Plain English; §2; §5 traffic controls |
| Indexing step 1 | Save to DB; send searchable fields + permissions as JSON; background indexing | 📰 Plain English; §4; §5 indexing |
| Indexing step 2 | Microservice validates fields; sends to Kinesis stream | 📰 Plain English; §4; §5 indexing |
| Indexing step 3 | Cross-product indexer consumes and indexes into AWS-managed Elasticsearch | 📰 Plain English; §4 |
| Searching step 1 | Search request hits API gateway | 📰 Plain English; §4 sequence |
| Searching step 2 | Content search routed to cross-product content search service | 📰 Plain English; §4 |
| Searching step 3 | Validate permissions; fetch from ES index | 📰 Plain English; §5 permission filtering |
| Searching step 4 | Consult relevance system to rerank, e.g., recently viewed | 📰 Plain English; §4; §5 relevance |
| Multi-region problem | Previously only same-region replication; hours to copy; slow DR | 📰 Plain English; §5 multi-region |
| Multi-region solution | Replicate into multiple compliant regions at all times; multiplex events; SQS per region | §5 multi-region diagram |
| Multi-region impact | Zero downtime failover; low latency for traveling users | 📰 Plain English; §8 table |
| Efficient sharding solution | Route tenants by size to one vs many shards on same index | 📰 Plain English; §5 sharding |
| Sharding impact list | Scalability, noisy-neighbor handling, lower cost, less complexity | 📰 Plain English; §5 sharding |
| Permission model explanation | Permissions are hierarchical; groups or direct grants | 📰 Plain English; Keywords; §5 permission filtering |
| Old permission approach | ES Java plugin did linear scan; 32k string field loaded per check; incidents | 📰 Plain English; §5 permission filtering |
| New permission approach | AND-of-ORs → OR-of-ANDs; simplify with set theory; store as keyword array; logarithmic queries | 📰 Plain English; §1 boolean prerequisite; §5 permission filtering |
| Permission impact list | Faster, lower memory, scalable w/o field size limits | 📰 Plain English; §6 |
| Relevance problems | Hard to change queries; hacky boosts; post-ranking required overfetch and had poor recall | 📰 Plain English; Keywords |
| Relevance solution | Central relevance stores + experimentation framework + DS APIs for query evaluation | 📰 Plain English; §5 relevance |
| Reported relevance win | Space affinity + principal boosting improved MRR@10 by 3.3% with CI over baseline 0.132 | 📰 Plain English; §5; §14 |
| Learnings: co-location | Co-located teams improved collaboration; Slack channel helped remotely | 📰 Plain English |
| Learnings: co-contribution | Confluence engineers contributed to platform; faster turnaround; knowledge sharing | 📰 Plain English |
| Learnings: reuse user search | Reused libraries and expertise from GDPR user search service | 📰 Plain English; Keywords |
| Learnings: rollout strategies | Feature flags, shadow mode, comparators, resiliency, monitoring; wished for more incremental rollout | 📰 Plain English; §8; §10 |
| Learnings: blitz test | Blitz test with only two teams; wished all stakeholders participated | 📰 Plain English |
| What’s new list | Recency ranking; scalable services; data residency; cursor pagination; new filters | 📰 Plain English; Keywords; §5 cursor pagination |
| Summary results | p95 E2E latency improved ~1800ms → ~900ms; load tests support 10k tier | 📰 Plain English; §6 |
| Summary points | Zero downtime failover; reusable platform; lower costs via AWS-managed + sharding | 📰 Plain English; §7 |
| What’s next | Next year: rapid experimentation, new signals, compliance, reliability, expand to other products | 📰 Plain English; §11 |

## References
- Atlassian Engineering Blog — “Revamping Confluence Cloud Search” (Divya Ramesh, Swati Katta), July 21, 2021. (Primary source; locally cached.)
