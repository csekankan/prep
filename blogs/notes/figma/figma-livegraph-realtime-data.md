# Figma LiveGraph series — Real-time “live queries” and the 100x re-architecture — Explained

> **Concept:** 04-streaming-cdc-and-queues
> **Source:** [GraphQL, meet LiveGraph: a real-time data system at scale](https://www.figma.com/blog/livegraph-real-time-data-fetching-at-figma/) · Figma · Oct 14, 2021 · [Keeping it 100(x) with real-time data at scale](https://www.figma.com/blog/livegraph-real-time-data-at-scale/) · Figma · May 17, 2024
> **Related sources used:** none
> **Access notes:** Both parts were read from the locally cached source text in `/Users/kjana/Downloads/blogs/sources/cache/` (images/animations not captured). Diagrams below are recreated from the text and section headings.
> **Reading time:** ~65 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

### Part 1 (2021) — “GraphQL, meet LiveGraph”

📄 From the source: Figma’s product experience depends on real-time collaboration feeling effortless. That implies the UI’s *data views* must also be real-time. Example: if you’re looking at a project’s file list and a coworker adds a new file, it should appear right away without refreshing.

📄 From the source: Pre-LiveGraph (circa 2016), Figma’s React frontend fetched data from Ruby HTTP endpoints. Pages initially loaded “all data in one big request” and stored it in Redux. Real-time updates were bolted on by having product engineers manually craft event messages at every backend write, sending them to relevant clients, and having the frontend subscribe over WebSockets and patch global state.

📄 From the source: This worked for a long time, but eventually became hard to reason about:
- As per-user usage grew, page loads got heavier, so the frontend started **incremental loading**. That made it unclear whether data was always in memory, who “owned” fetching shared data, and when a piece of state was guaranteed to exist.
- Some “events” were straightforward (a new file was created). Others were complex (permission changes can have large downstream effects on visibility).
- Real-time messages could not be guaranteed to be **sent/received in the same order** as the corresponding DB writes, causing consistency bugs where client state diverged from the intended subset of server state.

📄 From the source: They wanted a general framework where product developers could *declaratively define* data subscriptions. GraphQL was a natural interface for that.

📄 From the source: They built LiveGraph in-house (instead of adopting off-the-shelf systems) because:
- LiveGraph needed to be a **query engine on top of existing Postgres**, not a new persistence layer (so migrating to “real-time databases” like Firebase or RethinkDB wasn’t viable).
- GraphQL terminology is confusing: “GraphQL subscriptions” are often used as “subscribe to an event stream,” similar to the old hand-crafted events. Instead, they wanted **“Live Queries”**: subscribe to a query result and keep it live-updated.
- They wanted to avoid **polling** because it multiplies DB load and forces app developers to pick polling frequencies per query.

📄 From the source: High-level claim: LiveGraph is a data-fetching layer on top of Postgres that:
- accepts GraphQL-like real-time subscriptions,
- issues DB queries directly,
- and provides live updates with latency “on the order of milliseconds” by reading the Postgres replication stream.

📄 From the source: From a product developer’s perspective:
- LiveGraph has a schema describing entities/relations (object graph) and “views” that query a subset of the graph.
- Product engineers call a custom React hook `useSubscription(view, args)`.
- The client receives the result as a **series of JSON messages** and reconstructs the result (a JSON tree) + follow-up updates.
- Updates are guaranteed to be delivered **in order** and **exactly once**.
- If the client disconnects, the library reconnects and refetches the view.
- LiveGraph can generate TypeScript bindings.
- LiveGraph supports **access control rules** on objects/relations, and those permission checks can depend on subscribed subviews (so permissions can update in real time).
- LiveGraph supports **optimistic updates**: the frontend can show “shadow state” immediately, then LiveGraph can detect when the subscription reflects the write and remove the redundant optimistic update.

📄 From the source: From the backend’s perspective, the hard part is routing DB changes to the right clients without increasing DB load too much. Their approach:
- Subscribe to the Postgres replication stream (WAL), and distribute it across servers via Kafka.
- For each view subscription, do bookkeeping by decomposing the view into a **tree of more granular subqueries**.
- Each subquery fetches one object type and compiles into SQL of the form `SELECT columns FROM table WHERE condition` without joins.
- LiveGraph maintains an in-memory “live view tree” where each node is a subquery.
- LiveGraph maintains an index of active subqueries per object type keyed by the filter condition, so a new replication-stream entry can update the cached result for the affected subqueries, which updates the live view tree(s).
- This decomposition also enables deduplication: thousands of users may share identical subqueries, and since subscribing implies keeping the result set in memory, later subscriptions reuse the latest result.

📄 From the source: Implementation: LiveGraph uses Node.js and Go.
- JavaScript exists to share code with the client: the client is “isomorphic” with the server and uses the same live view tree bookkeeping for incremental updates.
- Go is used for lower-level, performance-intensive backend code (multithreading, speed).

📄 From the source: Present/future work (as of 2021) focuses on production scaling and adoption:
- At the time, each instance can process the entire DB replication stream, on the order of **10,000 writes/second**. In a sharded DB world, updates come from multiple streams and affect consistency guarantees.
- Eventually LiveGraph itself must be sharded, so each shard only reads a subset of streams.
- They must handle fleet spikes (e.g., large views) and especially **thundering herd**: mass reconnections after deploys cause many views to resubscribe simultaneously.
- Adoption work includes schema evolution/versioning tools, React best practices for subscribed data, and implementing pagination for real-time unbounded views.

### Part 2 (2024) — “Keeping it 100(x) with real-time data at scale” (LiveGraph 100x)

📄 From the source: By 2024, they’d been “playing catch-up” with growth and needed to fundamentally rethink LiveGraph’s architecture.

📄 From the source: Context recap: LiveGraph is Figma’s real-time data-fetching service. Clients subscribe to GraphQL-like queries and get a JSON tree; a custom React hook re-renders on updates.

📄 From the source: Growth + infra shifts:
- The number of sessions has **tripled since 2021**.
- View requests grew **5× in the last year**.
- The DB under LiveGraph changed from a single Postgres instance to many vertical and horizontal shards.

📄 From the source: Requirements for “building for the future”:
- Keep Figma fast: uphold SLOs around initial load and updates.
- Enable database scale: support more vertical and horizontal shards.
- Multiple scaling levers: scale different system parts depending on whether reads or updates are growing.
- Migrate safely and transparently: incremental improvements without impacting LiveGraph users.

📄 From the source: They launched “LiveGraph 100x” to scale LiveGraph’s read load and database-update load by **100×**.

📄 From the source: The 2024 post describes the “original architecture” as a single server with an in-memory query cache that tailed the Postgres replication stream from one Postgres instance. The cache was **mutation-based**: every row mutation directly modified (patched) the corresponding query result in cache. Because LiveGraph re-used the replication stream, all LiveGraph queries hit the **primary** DB.

📄 From the source: The old design relied on a **globally ordered stream of updates** (reasonable with one primary DB). With vertical sharding, global ordering was no longer guaranteed: many shards produced updates concurrently “in no particular order.”

📄 From the source: Stopgap: to preserve the global ordering assumption baked into LiveGraph, they artificially combined all replication streams into one.

📄 From the source: This stopgap surfaced five fundamental limitations:
1. **Excessive fan-out:** as sessions grew they needed more servers, but mutations were sent to every server. Bandwidth would become the limiting resource.
2. **Excessive fan-in:** as shard count and updates grew, each server processed more events; eventually too big to process “in one place,” putting LiveGraph in the blocking path for DB scaling.
3. **Tight coupling of reads and updates:** only one scaling lever (fleet size) worsened both fan-in and fan-out; no independent scaling for reads vs updates.
4. **Fragmented caches:** same views could land on different servers, lowering hit rate as fleet scaled; deploys blew away caches, creating ever-growing thundering herds.
5. **Large product blast radius:** optimistic updates depended on all shards participating; if any shard blipped, optimistic updates stalled (example: “no comments could be made”), even if only a fraction of users should have been affected.

📄 From the source: They define thundering herd (in this context) as: on every LiveGraph deploy, all clients reconnect, hit an empty cache, and overwhelm the DB.

📄 From the source: Data-driven engineering: they considered moving the query cache into its own service and sharding it the same way as the DB. They rejected it because LiveGraph would need to know DB topology to route queries (duplicating another internal service called `dbproxy`), and LiveGraph would then be implicated in every DB resharding operation.

📄 From the source: Two observations (“insights”) drove the final design.

📄 From the source (Insight 1 — reads dominate): Traffic was driven primarily by **initial reads** rather than live updates; most query results never change after initial load. That suggested optimizing for read traffic and allowing the update path to be slightly suboptimal without hurting UX. Specifically: an **invalidation-based** cache could work because invalidations on active queries are infrequent. They instrumented their mutation-based cache to estimate the invalidation-based cache behavior and found that most updates invalidate only a few queries (limited fan-out).

📄 From the source: Historical reason for mutation-based cache: with a single primary Postgres, the DB was extremely sensitive to spikes; too many queries at once could topple it, so mutation-based cache avoided re-queries. With DB scaling, capacity became less “precious.”

📄 From the source: Invalidation-based cache also simplified the system: caches only need “possibility of changes,” not exact changes; re-querying on invalidation yields the newest result, so ordering is “insignificant” and the singular stream could be broken up; optimistic updates become simpler (invalidate + re-query).

📄 From the source (Insight 2 — invalidations are (mostly) computable): Most LiveGraph queries are “easy to invalidate.” They built a schema inspection tool to analyze query structures and frequencies and found that given a row mutation it’s “straightforward” to compute which queries should be refetched. Therefore invalidators can be **stateless** (not track actively subscribed queries) as long as they know the possible “query shapes.”

📄 From the source: LiveGraph 100x architecture (written in Go) has three services:
- **Edge:** handles view requests, expands to multiple queries, reconstructs loaded views, subscribes to cache queries, and re-fetches on invalidation.
- **Read-through cache:** stores DB query results; sharded by query hash; agnostic to DB topology; consumes invalidations in its hash range; on invalidation evicts entries, then forwards invalidations to edge using a probabilistic filter; can keep hot replicas and deploy separately from edge to avoid thundering herd.
- **Invalidator:** sharded like physical DBs; tails a replication stream; only service that knows DB topology; generates invalidations and sends to relevant cache shards.

📄 From the source: They list benefits: no excessive fan-in/out (with clever sharding + probabilistic filters), native DB sharding support without extra resharding complexity, non-fragmented global cache, resilience to transient failures (optimistic updates more robust).

📄 From the source: They shipped incrementally, first targeting the least scalable component of the old stack: the cache and downstream dependencies. The migration had two central challenges (described next): invalidation generation + consistency under concurrent reads/invalidations.

📄 From the source: “Invalidations: easy or not?” explains the key trick: queries are derived from the schema object graph, which evolves on human timescales; services can be given query information ahead of time so invalidations can be generated when needed.

📄 From the source: They treat the cache as essentially serving SQL queries by converting schema edges into SQL filters. Example schema edge:

```typescript
type File {
  id: String!
  name: String!
  updatedAt: Date!
  comments: [Comment] @filter("Comment.fileId=id AND Comment.deletedAt=null")
}
```

📄 From the source: That edge yields:

```sql
SELECT * FROM comments WHERE file_id = $1  AND  deleted_at = NULL
```

📄 From the source: Each un-parameterized query is a “query shape” with a unique ID. A cache key is (shape ID + arguments). If we name the shape `file_comments`, then `file_comments("live-graph-love")` refers to the parameterized query with `file_id = "live-graph-love"`.

📄 From the source: On a DB mutation, they can run substitution “in reverse”: inspect all query shapes and invalidate any concrete queries obtained by substituting values from the pre- and post-image into the shape. This requires knowing only shapes, not the set of active queries.

📄 From the source: They show a mutation example with pre/post images:

```json
{
  "table": "comments",
  "preImage": {
    "id": "123",
    "created_at": "January 1, 2000",
    "deleted_at": null,
    "file_id": "live-graph-love"
  },
  "postImage": {
    "id": "123",
    "created_at": "January 1, 2000",
    "deleted_at": "October 3, 2004",
    "file_id": "live-graph-love"
  }
}
```

📄 From the source: “Hard queries” section: not all cases are easy. Range-like predicates would require invalidating infinitely many parameter choices. Example:

```sql
SELECT * FROM comments WHERE file_id = $1  AND  created_at > $2
```

📄 From the source: They define “hard” as the space of queries with possibly infinite fan-out on an update. They break filters into **easy** and **hard** expressions (in this example, `created_at > ?` is the hard part). Hard queries are rare: **only 11 out of ~700** queries.

📄 From the source: They require all queries to normalize into `(easy-expr) AND (hard-expr)` and require that to remain true. This allows invalidations to mention only easy expressions.

📄 From the source: Their caching trick for hard queries:
- shard caches by `hash(easy-expr)` (not `hash(query)`), co-locating all hard queries with the same easy expression on one cache instance,
- cache hard queries in two layers: `{easy-expr}` stores a `nonce`, and `{easy-expr}-{nonce}-{hard-expr}` stores DB results,
- on easy invalidation, delete `{easy-expr}` which effectively evicts all hard queries sharing that easy expression,
- invalidations specify easy expressions until reaching the edge, where matching hard queries are re-queried; since edge holds sessions, only active queries are re-queried, avoiding infinite fan-out,
- TTL cleans up old cache entries.

📄 From the source: Tradeoff: stateless invalidator + fast invalidations at cost of over-invalidating hard queries and a more restrictive schema. Over-invalidation is acceptable given the “active queries rarely get invalidated” insight.

📄 From the source: “Keeping it consistent” section: LiveGraph’s fundamental API contract is to keep queries up to date, and because it tails replication streams (not polling), it **cannot skip invalidations** anywhere. That yields the “read-invalidation rendezvous” problem: if invalidation arrives during an in-progress read, you can’t tell whether the read result is from before or after invalidation. To ensure eventual consistency, LiveGraph must re-fetch either way.

📄 From the source: Their solution has steps:
- edges start listening for invalidations on a query **before** asking the cache for it,
- a layer above the in-memory cache synchronizes reads/invalidations and enforces:
  1) operations of the same type can coalesce (capacity), but reads must not coalesce to already-invalidated readers,
  2) during an inflight read, invalidations mark the read invalidated and wait for cache-set operations to finish (prevents new readers coalescing into stale readers),
  3) during an inflight invalidation, incoming reads are marked invalidated and must not set cache (avoid racing to set stale data).

📄 From the source: “Stress-testing the rendezvous” section: it was tricky to satisfy all possible operation sequences. They use multiple validation methods:
- chaos test: many threads run reads and invalidations against a small set of keys to maximize concurrency,
- online cache verification: sample queries and compare cache vs primary DB, report whether invalidation was seen or skipped,
- convergence checker: compare old query engine vs LiveGraph 100x results during incremental migration; it required tuning because the old system is often **seconds slower** than the new.

📄 From the source: “Lessons and future work”: LiveGraph is now several services that scale independently: invalidator scales with shard count; edge + cache scale with user traffic and active queries; scaling one service doesn’t disproportionately increase fan-in/out network messages. Future projects: automatic invalidator resharding, resolving queries from non-Postgres sources in cache, and server-side computation like permissions. They list the broader team involved.

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| LiveGraph | Figma’s real-time data-fetching layer on top of Postgres, exposing GraphQL-like “live queries” that stay updated from the DB change stream. |
| Live query | Subscribe to a query result and keep it updated as data changes, rather than periodically polling or subscribing to arbitrary event streams. |
| GraphQL-like | A GraphQL-shaped interface (schema, fields, relations) used as the query language, without necessarily adopting GraphQL’s full ecosystem. |
| GraphQL subscription (industry term) | Often used to mean “subscribe to events,” which Part 1 contrasts with “live queries” (subscribe to query results). |
| Polling | Periodically rerunning a query; the sources argue it multiplies DB load and forces per-query polling-frequency choices. |
| React | Frontend framework used at Figma since 2016, where LiveGraph integrates via a custom hook. |
| Redux | Global state store used in the pre-LiveGraph frontend architecture described in Part 1. |
| WebSocket | Persistent client-server connection used for real-time notifications (old system) and for LiveGraph subscriptions. |
| Incremental loading | Loading data in smaller pieces over time (vs one big page load), which made ad hoc client-state approaches harder (Part 1). |
| WAL (write-ahead log) | Postgres’s durable append-only log of changes; the replication stream is derived from it. |
| Replication stream | The ordered stream of row mutations (pre/post image + sequence position) used to drive LiveGraph updates/invalidations. |
| CDC (change data capture) | Using a DB’s log/stream of changes (here: WAL/replication stream) as input to downstream systems. |
| Kafka | Used in Part 1 to distribute replication-stream updates across LiveGraph servers. |
| View | A named query over a subset of the object graph, used by product developers (Part 1/2). |
| Object graph schema | The schema of entities and relations that views query (like a graph of types). |
| JSON tree | The nested JSON result shape returned to clients, reconstructed from a series of JSON messages (Part 1) or from composed query results (Part 2). |
| `useSubscription` | The Part 1 custom React hook used to request a subscription and trigger re-render on updates. |
| In-order, exactly-once delivery | Part 1’s client-facing guarantee that notifications arrive once and ordered; reconnect triggers refetch. |
| Access control rules | Permission checks defined on objects/relations, supported within LiveGraph and updated in real time (Part 1). |
| Optimistic update / shadow state | Client shows tentative state immediately, then removes it once the subscription reflects the persisted change (Part 1/2). |
| View decomposition | Part 1 approach: represent a view as a tree of subqueries, each fetching a single object type. |
| Subquery | A granular `SELECT ... FROM table WHERE condition` query without joins, used as the atomic cached unit in Part 1. |
| Live view tree | The in-memory tree representation of a view subscription in Part 1, whose nodes are subqueries. |
| Deduplication (subqueries) | Part 1: identical subqueries can be shared across many subscriptions, acting like a caching layer. |
| Node.js + Go split | Part 1: JS for isomorphic client/server bookkeeping; Go for performance-intensive backend code. |
| Thundering herd | Mass reconnect/resubscribe after deploy overwhelms downstream systems (Part 1 and explicitly defined in Part 2). |
| Vertical shard | Splitting the DB into multiple “verticals” (e.g., table groups/domains), creating multiple update streams (Part 2). |
| Horizontal shard | Splitting by key/range/hash for scale, increasing shard count and complexity (Part 2). |
| Mutation-based cache | Cache approach that patches cached query results on every DB row mutation (Part 2 old design). |
| Invalidation-based cache | Cache approach that deletes/marks keys on changes and forces re-reads to refresh (Part 2 new design). |
| Fan-in / fan-out | Many inputs to one processor / one event to many receivers; Part 2’s stopgap hit both scaling limits. |
| Edge (service) | Part 2 tier that owns client sessions, expands views into queries, reconstructs results, and refetches on invalidation. |
| Read-through cache | Part 2 tier that stores query results, reads from DB on cache misses, and evicts/forwards on invalidation. |
| Invalidator | Part 2 tier that tails shard-local replication streams and generates invalidations; the only tier that knows DB topology. |
| DB topology | The mapping of which shard holds which data; Part 2 isolates this knowledge to invalidators. |
| `dbproxy` | A Figma service mentioned in Part 2 that already handles topology-aware query routing; LiveGraph avoided duplicating it. |
| Query shape | Part 2: an un-parameterized query template with a unique ID; cache keys are (shape ID, args). |
| Pre-image / post-image | The row values before/after mutation used to substitute into query shapes to compute invalidations (Part 2). |
| Easy expression | The “finite invalidation” part of a normalized query predicate; invalidations target only easy expressions (Part 2). |
| Hard expression / hard query | Predicates like ranges that imply infinite invalidation fan-out; handled via easy/hard normalization + nonce trick (Part 2). |
| Nonce indirection | Cache key trick: `{easy}` stores a nonce and `{easy}-{nonce}-{hard}` stores results, so deleting `{easy}` invalidates all hard variants (Part 2). |
| Read-invalidation rendezvous | Part 2 concurrency problem/solution coordinating reads and invalidations to avoid skipped invalidations and stale cache writes. |
| Coalescing | Combining concurrent operations of the same type (e.g., multiple reads for one key) to reduce redundant work (Part 2). |
| Online cache verification | Part 2 checker sampling queries and comparing cache vs primary DB, reporting whether invalidations were seen/skipped. |
| Convergence checker | Part 2 migration tool comparing old vs new engine results; tuned because the old system can be seconds slower. |
| LunaDB | A system thanked in Part 1 (Asana consulting) during LiveGraph’s development; details not elaborated in the source. |

## TL;DR (5 bullets max)

- **Part 1 (2021)**: LiveGraph made “real-time by default” feasible by exposing GraphQL-like **live queries**, decomposing each view into cached **subqueries**, and routing Postgres **replication-stream** mutations (via Kafka) to update “live view trees.”
- **Part 2 (2024)**: DB sharding broke the “globally ordered update stream” assumption and made “broadcast mutations to every server” explode in **fan-in/fan-out**, so LiveGraph was rebuilt into **edge + sharded read-through cache + sharded invalidator**.
- The key design pivot for scale is **mutation-based caching → invalidation-based caching**, because reads dominate and invalidations on active queries are infrequent (per their measurements).
- **Stateless invalidators** become possible because most queries are “easy to invalidate” using schema-derived **query shapes** plus mutation **pre/post images**.
- Correctness at scale depends on handling **hard queries** (easy/hard normalization + nonce indirection) and the **read-invalidation rendezvous** race (plus chaos/online/convergence testing).

## 1. Prerequisites — concepts you need first

### Live queries vs event streams vs polling

**What it is:**
- Polling: rerun a query every N seconds.
- Event stream subscription: subscribe to “events” and update state yourself.
- Live query: subscribe to a query result; the system keeps it updated.

**Why it matters here:** Part 1 explicitly says LiveGraph wanted “Live Queries,” not event streams, and wanted to avoid polling due to DB load.

**How it works (tiny example):**

```text
Goal: show non-deleted comments for file live-graph-love

Polling: every 2s run SELECT ... WHERE file_id='live-graph-love' AND deleted_at IS NULL
Event stream: receive events (comment_deleted, comment_created) and patch client list
Live query: subscribe once; system watches DB changes and pushes updated result
```

🧠 Engineering knowledge: A good mental model is **who owns the “diff” and state correctness**.
- Polling: the DB recomputes the whole answer repeatedly and the UI just re-renders.
- Event streams: product code owns correctness, it must interpret every event and apply it in the right order to the right local state.
- Live queries: the data system owns correctness, it detects when the query result changed and pushes an incremental update.

💭 Assumption / hypothetical: If 10,000 users poll the same query every 2 seconds, that is ~5,000 QPS of identical reads. Live queries aim to turn that into one shared computation plus incremental updates.

### CDC from Postgres WAL (replication stream)

**What it is:** A change data capture feed derived from Postgres’s WAL, delivering row mutations with ordering per stream.

**Why it matters here:** Both parts depend on “tail the replication stream” for low-latency updates instead of polling.

**How it works (tiny example):**

```text
WAL says:
- UPDATE comments SET deleted_at=... WHERE id=123 (pre/post image)
Consumer says:
- the cached key file_comments(live-graph-love) might have changed
```

🧠 Engineering knowledge: CDC records typically include (1) table, (2) primary key, (3) before/after image or changed columns, and (4) an ordering token within that stream (LSN/sequence). That’s enough to answer: “which derived results could have changed,” and either patch them (Part 1) or invalidate them (Part 2).

### Why joins are avoided in Part 1’s subqueries

**What it is:** Instead of one big join-heavy query for a nested view, Part 1 decomposes a view into multiple single-type subqueries.

**Why it matters here:** It makes reuse/deduplication possible: many subscriptions share the same subqueries and get updated together.

**How it works (tiny example):**

```text
View: FileWithComments(fileKey)
Subqueries (no joins):
- file(fileKey)
- comments(fileKey AND deleted_at IS NULL)
- users(userId IN comment.userIds)
```

🧠 Engineering knowledge: Caching joins makes incremental maintenance hard because one mutation in any joined table can affect many joined rows. By caching “one table + one predicate” subqueries, Part 1 can (a) route updates by object type, (b) share identical subqueries across many subscribers, and (c) update many views by updating a shared subquery node.

💭 Assumption / hypothetical: If 1,000 subscribers watch comments for the same file, you want one shared cached `comments(fileKey)` subquery, not 1,000 duplicated join caches.

### Mutation-based vs invalidation-based caches

**What it is:**
- Mutation-based: apply each row mutation to cached results.
- Invalidation-based: delete/mark keys as stale and re-read from DB on demand.

**Why it matters here:** Part 2’s 100x redesign hinges on invalidation-based caching so ordering is “insignificant” and shard streams don’t have to be merged.

**How it works (tiny example):**

```text
cached key: file_comments(live-graph-love) -> [c1, c2]
row mutation: delete c2

Mutation-based: patch cached list -> [c1]
Invalidation-based: delete key; next read recomputes from DB -> [c1]
```

🧠 Engineering knowledge: Mutation-based caching tries to keep cached results continuously correct by applying every DB mutation to every impacted cached result. That usually implies either (a) a lot of bookkeeping (dependency tracking, incremental maintenance) or (b) bespoke patch logic per query shape.

Invalidation-based caching keeps the cache “eventually correct” by deleting keys quickly and letting the DB recompute the latest truth on demand. This is especially attractive when (as Part 2 measured) most queries are read once and rarely invalidated.

📄 From the source (Part 2): A key benefit is that ordering becomes less important because a refetch always returns the latest state.

### Fan-in and fan-out as scaling failure modes

**What it is:**
- Fan-out: one update sent to many receivers.
- Fan-in: many inputs processed at one node.

**Why it matters here:** Part 2’s stopgap has both: mutations broadcast to all servers (fan-out) and each server processes the combined update stream (fan-in).

**How it works (tiny example):**

💭 Assumption / hypothetical: If mutations/sec is U and servers is S, broadcast deliveries/sec is roughly U×S.

### Concurrency race: read vs invalidation (“rendezvous”)

**What it is:** An invalidation can arrive while a cache read is in flight; you can’t know whether the read result reflects before or after invalidation.

**Why it matters here:** Part 2 says LiveGraph “cannot skip invalidations,” so it must handle this race safely.

**How it works (tiny example):**

```text
t0: read starts
 t1: DB row changes
 t2: invalidation arrives
 t3: read completes

Safe rule: treat this read as suspect, force a refetch to converge.
```

🧠 Engineering knowledge: The subtlety is that “read finished after invalidation arrived” does not tell you whether the returned value is **before** or **after** the change, because the DB read and the invalidation are asynchronous.

You must assume either ordering is possible:
- Case A: the read snapshot was taken before the row mutation, so the read is stale.
- Case B: the read snapshot was taken after the row mutation, so the read is fresh.

Since you can’t distinguish A vs B reliably from timing alone, the safe pattern (which Part 2 describes) is: if an invalidation was observed during an inflight read, mark the read “invalidated” and force a refetch, while preventing the stale read from populating the cache.

💭 Assumption / hypothetical (versioned mental model): Let the “true” DB state for a key progress from v1 → v2 at time t1. If your read returns v1 but you already saw the invalidation that corresponds to v2, you must not cache v1 and you must re-read until you observe v2.

## 2. The problem

📄 From the source (Part 1): The “hand-crafted event messages + Redux” approach made correctness and ownership hard under incremental loading, complex updates (permissions), and message ordering differences from DB write order.

📄 From the source (Part 1): They needed a general abstraction so product engineers could write subscriptions declaratively and avoid per-feature event streams.

📄 From the source (Part 2): The first-generation LiveGraph architecture assumed a globally ordered update stream (natural with one primary DB). DB sharding broke that assumption.

📄 From the source (Part 2): The vertical-sharding stopgap (combine streams) kept the illusion of global order but introduced fundamental scalability and reliability problems: broadcast fan-out, combined-stream fan-in, single scaling lever, fragmented caches + deploy herds, and large optimistic-update blast radius.

## 3. The solution at a glance

📄 From the source: LiveGraph’s “job” stays constant across both parts: expose GraphQL-like subscriptions that stay up to date using the DB replication stream. What changes is the scaling architecture.

```mermaid
flowchart TD
  subgraph P1["Part 1 (2021) - live view trees and shared subqueries"]
    C1[Client] -->|"useSubscription(view,args)"| LG1[LiveGraph server]
    LG1 -->|subqueries| DB1[(Postgres)]
    DB1 -->|replication stream| K1[Kafka]
    K1 -->|row mutations| LG1
    LG1 -->|"incremental JSON messages"| C1
  end

  subgraph P2["Part 2 (2024) - edge, cache, invalidator"]
    C2[Client] -->|subscribe view| Edge[Edge]
    Edge <-->|"read-through"| Cache[Cache shards]
    Cache -->|SQL| DB2[(Postgres shards)]
    DB2 -->|replication stream| Inv[Invalidators]
    Inv -->|invalidations| Cache
    Cache -->|forward invalidations| Edge
    Edge -->|updated JSON tree| C2
  end
```

The core evolution: Part 1 distributes the update stream and maintains per-subquery caches and “live view trees”; Part 2 rebuilds around invalidations and splits responsibilities into independently scalable services.

## 4. How it works — step by step

We’ll trace one running example through both designs.

### Running example: “comments on a file” for `fileKey = "live-graph-love"`

📄 From the source (Part 1): Example schema + query (condensed from the code samples):

```typescript
type File {
  key: string
  name: string
  comments: [Comment] @filter("Comment.key=File.key AND Comment.deletedAt=null")
}

type Comment {
  id: bigint
  message: string
  userId: bigint
  author: User @filter("User.id=Comment.userId")
}

query FileWithComments($fileKey: String!) {
  file(fileKey: $fileKey) {
    name
    comments {
      id
      message
      author { id name }
    }
  }
}
```

📄 From the source (Part 2): The same idea becomes a query shape like `file_comments("live-graph-love")` backing SQL:

```sql
SELECT * FROM comments WHERE file_id = $1 AND deleted_at = NULL
```

### Part 1 flow (2021): view decomposition + streaming updates

1. **Client subscribes:** `useSubscription(FileWithComments, { fileKey: "live-graph-love" })`.
2. **Server decomposes:** LiveGraph builds a live view tree of subqueries (each subquery fetches one object type, no joins).
3. **Initial read:** LiveGraph runs each subquery against Postgres and caches the result.
4. **Dedup happens:** other subscribers can reuse the same subquery results.
5. **DB write occurs:** someone deletes a comment (sets `deletedAt`).
6. **CDC ingest:** LiveGraph consumes the replication stream via Kafka.
7. **Route + update:** LiveGraph uses its per-object-type index of active subqueries to find which subqueries are affected by that mutation and updates the cached results + live view tree.
8. **Push to client:** LiveGraph sends incremental JSON messages; client library applies them to the reconstructed JSON tree and React re-renders.

### Part 2 flow (2024): invalidations + 3-tier architecture

1. **Client subscribes:** to a view for `fileKey="live-graph-love"`.
2. **Edge expands view:** figure out which query shapes/keys are needed (including `file_comments("live-graph-love")`).
3. **Cache read-through:** cache shard returns results, or queries the DB on miss and stores them.
4. **DB write occurs:** comment row mutates on the relevant shard.
5. **Invalidator generates invalidations:** using query shapes and pre/post images, compute that `file_comments("live-graph-love")` is affected.
6. **Cache evicts + forwards:** cache evicts entries in its hash range and forwards invalidations upstream using a probabilistic filter.
7. **Edge refetches + pushes:** edge re-fetches invalidated queries and pushes updated JSON to the client.

### Sequence diagram: “delete comment” end-to-end in both generations

```mermaid
sequenceDiagram
  participant Client as Client
  participant LG as Part1 LiveGraph
  participant DB as Postgres
  participant Kafka as Kafka
  participant Edge as Part2 Edge
  participant Cache as Part2 Cache
  participant Inv as Part2 Invalidator

  Client->>LG: useSubscription(FileWithComments, fileKey=live-graph-love)
  LG->>DB: initial subquery reads
  DB-->>LG: rows
  LG-->>Client: JSON messages (initial)

  DB-->>Kafka: replication stream mutation
  Kafka-->>LG: row mutation
  LG-->>Client: incremental JSON update

  Client->>Edge: subscribe view (fileKey=live-graph-love)
  Edge->>Cache: read file_comments(live-graph-love)
  alt cache miss
    Cache->>DB: SELECT comments for live-graph-love
    DB-->>Cache: rows
  end
  Cache-->>Edge: rows
  Edge-->>Client: JSON tree (initial)

  DB-->>Inv: WAL mutation (pre/post image)
  Inv->>Cache: invalidate file_comments(live-graph-love)
  Cache-->>Edge: forward invalidation
  Edge->>Cache: re-read file_comments(live-graph-love)
  Cache->>DB: re-query on miss
  DB-->>Cache: fresh rows
  Cache-->>Edge: fresh rows
  Edge-->>Client: updated JSON tree
```

## 5. Deep dive — internals

### Part 1 — LiveGraph frontend API and update delivery

In simple terms: product engineers write a GraphQL-like view and call `useSubscription`; the LiveGraph client library keeps a JSON tree updated by applying incremental JSON messages.

Recreated request/response shape:

```mermaid
flowchart LR
  UI[React component] -->|"useSubscription(view,args)"| ClientLib[Client library]
  ClientLib -->|subscribe| Server[LiveGraph server]
  Server -->|"JSON messages (initial + deltas)"| ClientLib
  ClientLib -->|new tree refs| UI
```

📄 From the source (Part 1): The client reconstructs “a new tree made of in-memory references” and triggers React re-render.

📄 From the source (Part 1): Delivery guarantees: updates are in order and exactly once; reconnect triggers a refetch.

### Part 1 — Backend: view decomposition, routing, and caching

In simple terms: LiveGraph turns a view into many small subqueries, caches them, and routes replication-stream row mutations to the affected subqueries.

Recreated internal model:

```mermaid
flowchart TD
  Sub[View subscription] --> Tree[Live view tree]
  Tree --> Q1["Subquery: file(fileKey)"]
  Tree --> Q2["Subquery: comments(fileKey, not deleted)"]
  Tree --> Q3["Subquery: users(userId in ...)"]

  WAL[Replication stream] --> Route["Index: active subqueries per object type"]
  Route -->|update cached result| Q2
  Q2 -->|updates| Tree
```

📄 From the source (Part 1): Subqueries compile to `SELECT ... WHERE condition` with no joins; conditions come from schema relations.

📄 From the source (Part 1): Dedup/caching: subscribing implies keeping the result set in memory; later subscribers reuse it.

### Part 1 — Streaming updates at scale (and why sharding was looming)

In simple terms: if every server must consume the full replication stream to keep caches updated, then distributing stream processing and scaling shards becomes a first-class challenge.

Worked example using the only number they give:

📄 From the source (Part 1): “each instance can process the entire database replication stream … on the order of **10,000 writes/second**.”

🧠 Engineering knowledge: If you have multiple DB shards (multiple streams) and a large fleet, you either (a) make every server process every stream (expensive), or (b) shard LiveGraph so each LiveGraph shard processes a subset of streams (more complex correctness and routing).

### Part 2 — Why invalidation-based caching changes what’s scalable

In simple terms: mutation-based caching needs you to apply each row mutation correctly to cached results, which gets brittle with multiple unordered shard streams; invalidation-based caching converts “update processing” into “delete key(s) and re-read.”

Small worked example:

💭 Assumption / hypothetical: cached list of comment IDs.

```text
cache: file_comments(live-graph-love) = [123, 124]
DB mutation: comment 124 deleted

Mutation-based: patch list -> [123]
Invalidation-based: delete key; next read returns [123]
```

📄 From the source (Part 2): With invalidation-based cache, “ordering of updates is insignificant” because re-query yields the newest result.

### Part 2 — Query shapes and stateless invalidators

In simple terms: the invalidator doesn’t store “all active query keys.” It stores “all possible query shapes,” and uses mutation row images to compute which concrete keys might be affected.

Visualizing “shape → key”:

```mermaid
flowchart LR
  Shape["Query shape: file_comments(id)"] --> Key["Cache key: (shapeId=file_comments, arg=live-graph-love)"]
  Key --> SQL["SQL: SELECT ... WHERE file_id = live-graph-love AND deleted_at IS NULL"]
```

📄 From the source (Part 2): Reverse substitution uses pre/post images to create concrete keys to invalidate.

Worked example (concrete):

- Shape: `file_comments(file_id)`
- Mutation pre/post: `file_id = "live-graph-love"`
- Therefore invalidate `file_comments("live-graph-love")`.

### Part 2 — Hard queries: bounding infinite invalidation fan-out

In simple terms: if a predicate is range-like (e.g., `created_at > $2`), then one row mutation could affect infinitely many possible parameter choices. LiveGraph 100x avoids that by invalidating only the “easy” grouping key and versioning the hard part via a nonce.

Recreated easy/hard normalization:

```text
normalized query = (easy-expr) AND (hard-expr)
- easy-expr: finite invalidation target (group)
- hard-expr: potentially infinite parameter space (range)
```

📄 From the source (Part 2): Hard queries are rare (**11 out of ~700**) but fundamental.

Recreated cache key structure:

```mermaid
flowchart TD
  E["Key: {easy-expr}"] --> N["Value: nonce"]
  N --> K1["Key: {easy}-{nonce}-{hardA} -> results"]
  N --> K2["Key: {easy}-{nonce}-{hardB} -> results"]
  E -->|delete E on invalidation| Evict[Old hard results unreachable]
```

📄 From the source (Part 2): They shard by `hash(easy-expr)` so all hard queries sharing the easy expression co-locate.

🧠 Engineering knowledge: This is a “versioned namespace” trick: you invalidate a family of keys by bumping/deleting a version pointer rather than enumerating all keys.

### Part 2 — Read-invalidation rendezvous (the correctness corner)

In simple terms: an invalidation arriving during a read makes the read result untrustworthy. To avoid skipping invalidations or writing stale entries, they coordinate reads and invalidations with explicit rules.

Recreated race timeline:

```text
read starts -> invalidation arrives -> read finishes
You cannot know if read result includes the mutation.
So you must force a refetch to converge.
```

📄 From the source (Part 2): Two key protocol pieces:
- edge listens for invalidations before reading,
- cache layer synchronizes operations and enforces 3 rules (coalesce safely; mark inflight reads invalidated; block cache-set during inflight invalidation).

Recreated sequence for a single key K:

```mermaid
sequenceDiagram
  participant Edge as Edge
  participant Cache as Cache
  participant DB as Postgres

  Edge->>Cache: start listening for invalidations(K)
  Edge->>Cache: read(K)
  Cache->>DB: SELECT(K) (in-flight)
  Edge-->>Cache: invalidation(K)
  Cache-->>Cache: mark inflight read invalidated
  DB-->>Cache: rows
  Cache-->>Edge: rows (marked invalidated)
  Edge->>Cache: re-read(K) to converge
```

### Part 2 — Stress-testing and migration safety checks

In simple terms: because rendezvous correctness depends on rare interleavings, they validate with adversarial tests, online correctness checks, and old-vs-new convergence comparisons.

📄 From the source (Part 2):
- chaos test (many threads, few keys)
- online cache verification (cache vs primary DB + “seen vs skipped invalidation”)
- convergence checker (old engine can be **seconds slower**, required tuning)

Recreated “online cache verification” sketch:

```mermaid
flowchart LR
  Sampler[Sampler] --> Cache[Query cache]
  Sampler --> DB[Query primary DB]
  Cache --> Compare{Compare}
  DB --> Compare
  Compare -->|match| OK[OK]
  Compare -->|mismatch| Report[Report + whether invalidation was seen/skipped]
```

## 6. Scaling & performance math

This section uses only source-stated numbers; any additional math is explicitly hypothetical.

### What Part 1 implies about stream processing cost

📄 From the source (Part 1): One instance processing the entire replication stream is on the order of **10,000 writes/second**.

🧠 Engineering knowledge: If every instance must process the entire stream, scaling the fleet multiplies stream distribution + per-instance processing. This is often acceptable early (simplicity), but becomes painful with many shards and large fleets.

### Why Part 2’s stopgap hits fan-out and fan-in limits

📄 From the source (Part 2): In the vertical-sharding stopgap, mutations were sent to every server (fan-out), and each server processed a growing combined stream (fan-in).

💭 Assumption / hypothetical: If the system sees U row mutations/sec and has S LiveGraph servers, broadcast delivery is roughly U×S mutation deliveries/sec.

The point isn’t the exact number; it’s that scaling sessions by adding servers increases both read capacity *and* update distribution cost.

### Why the 100x design gets multiple scaling levers

📄 From the source (Part 2): Edge/cache/invalidator can be scaled independently: invalidator with shard count, edge+cache with user traffic and active queries.

💭 Assumption / hypothetical: If invalidations mostly affect a small number K of keys (as they measured), the invalidation workload is closer to U×K and can be sharded by hash ranges, rather than broadcasting every mutation to every node.

### 10× and 100× growth: what changes

📄 From the source: The explicit goal is **100×** scaling, but the mechanism is architectural (decoupling and sharding), not a single optimization.

🧠 Engineering knowledge: At 10× and 100×:
- anything “broadcast to all servers” becomes the bottleneck
- per-server in-process caches become fragmented and deploy-herd-prone
- separating cache from edge makes deploys and reconnections less catastrophic

## 7. Design decisions & alternatives

### Part 1: build vs buy

| Option | What it would look like | Why it didn’t fit (per Part 1) |
|---|---|---|
| Polling | Re-run view queries periodically | Multiplies DB load; per-query polling frequency decisions |
| Real-time DB (Firebase/RethinkDB) | Move persistence to a realtime system | LiveGraph needed to sit on existing Postgres |
| GraphQL stack with subscriptions (Hasura/Prisma/PostGraphile) | Adopt GraphQL ecosystem and subscription features | Subscription scalability not designed as the primary use case; sometimes advise against large concurrent subscriptions |
| In-house LiveGraph | Query engine on Postgres with live-query semantics | Fit to their scale + collaboration requirements |

### Part 2: key choices and their tradeoffs

| Choice | Benefit (source) | Cost / risk |
|---|---|---|
| Invalidation-based cache | Ordering becomes insignificant; simpler correctness; avoids per-mutation patch logic | More DB reads on invalidation bursts |
| Split edge/cache/invalidator | Multiple scaling levers; avoid fan-in/out extremes | More services and network hops |
| Stateless invalidator via query shapes | Avoid storing huge active query sets | Must maintain shape catalog + schema constraints |
| `(easy) AND (hard)` normalization | Bounds invalidation fan-out for hard predicates | Restrictive schema; over-invalidation |
| Shard by `hash(easy-expr)` for hard queries | Co-locates invalidation targets | Hot keys can cause hot shards (needs ops care) |

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| Deploy reconnect storm (Part 1/2) | spike in reconnects/resubscribe rate | DB thundering herd, high tail latency | rate-limit, stagger deploys | separate cache from edge, warm replicas, client backoff |
| Invalidator lagging replication stream | lag metrics (stream position drift), queue depth | delayed invalidations → staler views | scale invalidator, catch up from stream offsets | shard invalidator by DB topology, backpressure |
| Probabilistic filter too noisy | forwarded invalidations metric spikes | excess refetches, extra DB reads | tune filter, increase capacity | size filter appropriately, monitor false positives |
| Read-invalidation rendezvous bug | chaos tests fail, online verification divergence | stale cache entries or skipped invalidations | rollback, hotfix concurrency logic | invariant-based tests + online verification (as described) |
| Shard outage causes optimistic-update stall (old stopgap) | user reports + per-shard health | wide blast radius (Part 2 example) | isolate by design, avoid global dependency | avoid combined global stream; shard-local invalidation paths |

## 9. Critical evaluation

**Strengths (well supported by the sources):**
- 📄 From the source: The system is driven by measured usage (reads dominate, invalidations limited) rather than assumptions.
- 📄 From the source: Part 2 architecture isolates DB topology knowledge to one tier (invalidator) to avoid coupling LiveGraph to resharding operations.
- 📄 From the source: Correctness is treated as first-class with chaos testing, online verification, and convergence checking.

**Weaknesses / hidden assumptions to watch:**
- 💭 Assumption / hypothetical: A “probabilistic filter” must not silently drop required invalidations for correctness, or there must be a compensating mechanism. The post doesn’t specify exact properties.
- 🧠 Engineering knowledge: Over-invalidation can cause read spikes during write bursts; operations must ensure DB headroom or throttling.
- 📄 From the source: The `(easy) AND (hard)` normalization is a long-term schema constraint that could limit future query patterns.

**Potential improvements consistent with the design (hypothetical):**
- Add admission control / backpressure on refetch bursts to protect DB.
- Add hot-key detection and adaptive sharding for `hash(easy-expr)` hotspots.

## 10. Interview angle (Staff / Principal)

### How to present it

Tell it as a two-part scaling narrative:
- Part 1: make “real-time views” easy for product teams via live queries, decomposition, and replication-stream-driven updates.
- Part 2: explain which assumptions broke (global order, broadcast updates), and how the 100x redesign restores scalability (tier split + invalidations + stateless invalidators + correctness tooling).

### Follow-up questions (with model answers)

**Q1: What’s the difference between LiveGraph’s “live queries” and event-stream subscriptions?**
<details><summary>Answer</summary>
Live queries keep a query result up to date automatically. Event-stream subscriptions push events and require clients (or feature-specific code) to interpret events and patch state. Part 1 explicitly says GraphQL “subscriptions” often mean event streams, while LiveGraph wanted “Live Queries.”
</details>

**Q2: Why does decomposing views into subqueries help?**
<details><summary>Answer</summary>
It makes the cached unit small and reusable. Many subscriptions share the same subqueries, so you can deduplicate initial reads and also route one DB mutation to update many view trees through shared subquery nodes.
</details>

**Q3: Why was the combined global stream a dead end at scale?**
<details><summary>Answer</summary>
Per Part 2, it required broadcasting mutations to every server (fan-out) and made each server process a growing combined stream (fan-in). It also fragmented caches and increased deploy-driven thundering herds, and created a large blast radius for optimistic updates when one shard blipped.
</details>

**Q4: Why does invalidation-based caching make ordering less important?**
<details><summary>Answer</summary>
Because invalidations delete/mark keys; the next read re-queries the DB and gets the newest truth. You don’t need to apply row mutations in strict order to maintain a correct cached derived value.
</details>

**Q5: How can invalidators be stateless if sessions are long-lived?**
<details><summary>Answer</summary>
Stateless means “does not store the set of active query keys.” The invalidator stores the catalog of query shapes (from the schema) and uses pre/post row images to compute which concrete keys to invalidate, without tracking which ones are currently subscribed.
</details>

**Q6: Explain the hard-query nonce trick in one minute.**
<details><summary>Answer</summary>
Hard predicates (like ranges) imply infinite invalidation fan-out. LiveGraph normalizes queries into easy and hard parts, shards by `hash(easy)`, and stores a nonce at `{easy}`. Hard results live at `{easy}-{nonce}-{hard}`. Deleting `{easy}` invalidates all hard variants at once; then the edge re-queries only active hard queries.
</details>

### Common mistakes

- Saying “GraphQL subscription scalability is solved” without distinguishing event subscriptions vs live queries.
- Ignoring the operational reality of deploy storms with persistent WebSockets.
- Treating invalidations as “obviously correct” without addressing the read-invalidation race and validation strategy.

## 11. Key insights & reusable patterns

- **Make real-time a query problem:** live queries reduce per-feature event logic.
- **Decompose to dedupe:** subqueries are a reusable caching unit across many subscriptions.
- **Let measurements drive redesign:** reads dominate, invalidations limited.
- **Isolate topology knowledge:** keep shard topology in one tier.
- **Bound unbounded predicates:** easy/hard normalization + versioned keys.
- **Prove correctness continuously:** chaos tests + online verification + convergence checking.

## 12. Common misconceptions

- “Real-time systems are mostly update traffic.”
  - 📄 From the source (Part 2): initial reads dominate for LiveGraph.

- “You can safely bolt real-time on via ad hoc events forever.”
  - 📄 From the source (Part 1): incremental loading + ordering issues caused consistency bugs and ownership confusion.

- “Hard queries are ignorable edge cases.”
  - 📄 From the source (Part 2): only 11 of ~700, but fundamental patterns that must work.

## 13. Revision cheat sheet

- **Part 1**: `useSubscription` live queries → view decomposition into subqueries (no joins) → cached subqueries + live view trees → replication stream via Kafka routes row mutations to affected subqueries → incremental JSON updates; exactly-once + ordered delivery.
- **Part 2**: sharding breaks global order → combined stream stopgap creates fan-in/out + cache fragmentation + blast radius → LiveGraph 100x splits into edge/cache/invalidator and uses invalidation-based caching + query shapes + hard-query nonce + rendezvous correctness tooling.

## 14. Self-test questions

1) Why did Figma want “live queries” instead of event streams?
<details><summary>Answer</summary>
Because event streams require feature-specific logic to interpret events and patch state, which became hard with incremental loading, complex permission effects, and ordering inconsistencies. Live queries keep query results updated automatically.
</details>

2) In Part 1, what’s the point of decomposing a view into subqueries without joins?
<details><summary>Answer</summary>
It enables subquery reuse across many subscriptions and lets the system route a row mutation to the specific cached subqueries affected, updating many view trees through shared nodes.
</details>

3) What assumption did the Part 2 “original architecture” rely on, and why did it break?
<details><summary>Answer</summary>
It relied on a globally ordered stream of updates. With vertical/horizontal sharding, updates arrive concurrently from multiple shards with no global order.
</details>

4) List the five limitations of the “combined stream” stopgap.
<details><summary>Answer</summary>
Fan-out (mutations to every server), fan-in (each server processes growing stream), tight coupling (one scaling lever), fragmented caches + deploy thundering herd, and large optimistic-update blast radius when a shard blipped.
</details>

5) How do query shapes enable stateless invalidators?
<details><summary>Answer</summary>
Shapes are unparameterized query templates with IDs. The invalidator can substitute values from mutation pre/post images into shapes to derive concrete keys to invalidate, without tracking which keys are active.
</details>

6) What makes a query “hard” and how does the nonce indirection fix it?
<details><summary>Answer</summary>
Hard queries would require invalidating infinitely many parameter choices (e.g., range thresholds). By normalizing queries into easy/hard parts and storing a nonce at `{easy}`, deleting `{easy}` invalidates all `{easy}-{nonce}-{hard}` results at once. Only active hard queries are re-queried at the edge.
</details>

7) What is the read-invalidation rendezvous, and what is the safe response to a race?
<details><summary>Answer</summary>
It is the race where invalidation arrives during an in-flight read. Since you can’t know if the read result includes the change, you must treat the read as invalidated and force a refetch to converge, while preventing stale cache-set and unsafe read coalescing.
</details>

## ✅ Source coverage map

| Source section / point | What it says (1 line) | Where covered in this note |
|---|---|---|
| **Part 1 — Share (intro example)** | Real-time collab implies real-time views (file list updates without refresh) | 📰 Part 1 intro |
| **Part 1 — Challenges, in real-time** | Old Ruby endpoints + Redux + manual events + WebSockets became confusing with incremental loading | 📰 Part 1; §2 |
| Part 1 — Ownership confusion | Shared data + incremental loads made it unclear who fetches what and when it’s in memory | 📰 Part 1 |
| Part 1 — Complex downstream effects | Permission-like changes can have large downstream visibility effects | 📰 Part 1 |
| Part 1 — Ordering bug source | Real-time messages not guaranteed ordered like DB writes caused consistency bugs | 📰 Part 1; Prereq live queries vs streams |
| **Part 1 — In-house vs out-of-the-box** | Needed declarative subscriptions; chose GraphQL interface; built in-house | 📰 Part 1; §7 |
| Part 1 — Query engine constraint | Must be query engine on Postgres, not a new persistence layer (Firebase/RethinkDB) | 📰 Part 1 |
| Part 1 — Terminology clarification | GraphQL “subscriptions” often mean event streams; they wanted “Live Queries” | 📰 Part 1; Keywords; Interview Q1 |
| Part 1 — Avoid polling | Polling multiplies DB load and forces per-query frequency decisions | 📰 Part 1; Prereq live queries vs polling |
| Part 1 — Tail replication log | Replication log provides millisecond latency vs polling; must distribute updates across shards | 📰 Part 1; Prereq WAL/CDC |
| **Part 1 — Frontend API description** | GraphQL-like query, JSON tree result, views over schema | 📰 Part 1; Keywords |
| Part 1 — Code sample (schema + query) | File/comments example query and schema | §4 running example |
| Part 1 — `useSubscription` sample | React hook usage example | 📰 Part 1; Keywords |
| Part 1 — Client library mechanics | Series of JSON messages reconstruct tree; triggers re-render | 📰 Part 1; §5 frontend deep dive |
| Part 1 — Delivery guarantees | In order, exactly once; reconnect refetch | 📰 Part 1; Keywords; Self-test Q2 |
| Part 1 — Access control rules | Permission checks on objects/relations, dependent subviews | 📰 Part 1; Keywords |
| Part 1 — Optimistic updates | Shadow state removed once subscription reflects write | 📰 Part 1; Keywords |
| **Part 1 — Backend section (routing updates)** | Need route DB changes to clients without DB load spikes | 📰 Part 1 backend |
| Part 1 — Kafka distribution | Replication stream distributed across servers via Kafka | 📰 Part 1 backend; Keywords |
| Part 1 — View decomposition | Decompose view into tree of subqueries (no joins) | 📰 Part 1 backend; §4; §5 backend deep dive |
| Part 1 — Live view tree | In-memory tree representation with subquery nodes | 📰 Part 1 backend; Keywords |
| Part 1 — Active subquery index | Index active subqueries per object type to route replication events | 📰 Part 1 backend; §5 backend deep dive |
| Part 1 — Deduplication example | Thousands share identical teams sidebar subquery; cache reuse | 📰 Part 1 backend; §5 backend deep dive |
| Part 1 — Node.js + Go | JS for isomorphic client code; Go for perf-intensive backend | 📰 Part 1 backend; Keywords |
| **Part 1 — Present and future work** | Need to scale for shards; instances process full stream (~10,000 writes/sec) | 📰 Part 1; §5 stream scaling; §6 |
| Part 1 — Multi-stream consistency | Multiple streams in sharded world affects consistency guarantees | 📰 Part 1; §5 stream scaling |
| Part 1 — LiveGraph sharding | Eventually shard LiveGraph so each shard reads subset of streams | 📰 Part 1; §5 stream scaling |
| Part 1 — Spike handling | Need handle spikes (large views) beyond steady state | 📰 Part 1 |
| Part 1 — Thundering herd | Deploy reconnections cause mass resubscriptions; can degrade service | 📰 Part 1; §8 |
| Part 1 — Adoption work | Schema evolution/versioning, React best practices, pagination | 📰 Part 1 conclusion |
| Part 1 — Pagination challenge | Pagination is hard with real-time unbounded views | 📰 Part 1 |
| Part 1 — LunaDB credit | Thanks Asana for consulting on LunaDB | Keywords; References |
| **Part 2 — Share + recap** | LiveGraph: GraphQL-like subscriptions → JSON tree; React hook rerenders | 📰 Part 2 intro |
| Part 2 — Link to Part 1 | Mentions earlier exploration and predicted next bottleneck | 📰 Part 2 intro |
| Part 2 — Growth numbers | Sessions tripled since 2021; view requests grew 5× last year | 📰 Part 2; §2 |
| Part 2 — Infra change | Single Postgres → many vertical/horizontal shards | 📰 Part 2; §2 |
| **Part 2 — Building for the future** | Requirements: SLOs, shard support, multiple levers, safe migration | 📰 Part 2 requirements; §2 |
| Part 2 — LiveGraph 100x goal | Long-term plan to scale reads + DB updates by 100× | 📰 Part 2; §6 |
| **Part 2 — LiveGraph’s growing pains** | WAL replication stream has pre/post images + monotonic sequence; all queries hit primary | 📰 Part 2; Keywords WAL/replication |
| Part 2 — Original architecture | One server, in-memory query cache, mutation-based cache | 📰 Part 2; §2; §3; §5 |
| Part 2 — Global ordering assumption | Globally ordered updates stream assumed with one primary | 📰 Part 2; §2 |
| **Part 2 — Vertical sharding woes** | Stopgap combined streams; lists 5 limitations | 📰 Part 2; §2; Interview Q3 |
| Part 2 — Thundering herd definition | Deploy reconnects hit empty cache, thundering DB | 📰 Part 2; Keywords thundering herd |
| Part 2 — Optimistic update blast radius | Shadow state depends on all shards; shard blip stalls all | 📰 Part 2; §8 |
| **Part 2 — Data-driven engineering** | Rejected topology-aware cache (duplicate dbproxy, implicate resharding) | 📰 Part 2; Keywords dbproxy |
| Part 2 — Insight 1 | Reads dominate; most results never change; invalidations infrequent | 📰 Part 2; §6 |
| Part 2 — Cache instrumentation | Most updates invalidate only a few queries | 📰 Part 2; §6 |
| Part 2 — Historical motive | Mutation cache avoided DB spike toppling single primary | 📰 Part 2 |
| Part 2 — Ordering insignificant | Re-query on invalidation yields newest; enables breaking singular stream | 📰 Part 2; §5 invalidation deep dive |
| Part 2 — Optimistic updates simplified | Invalidate + re-query instead of waiting for stream | 📰 Part 2 |
| Part 2 — Insight 2 | Most queries easy to invalidate; schema inspection tool | 📰 Part 2; §5 query shapes |
| Part 2 — Stateless invalidator | Can generate invalidations without tracking active queries | 📰 Part 2; §5 query shapes |
| **Part 2 — New architecture** | Edge + read-through cache + invalidator; cache forwards via probabilistic filter; hot replicas; separate deploy | 📰 Part 2; §3; §5 |
| Part 2 — Benefits list | No fan-in/out extremes; shard support; global cache; resilient failures | 📰 Part 2; §6; §8 |
| Part 2 — Incremental rollout | Targeted cache first; shipped incrementally | 📰 Part 2; §5 validation |
| **Part 2 — Invalidations: easy or not?** | Query shapes with IDs; key=(shape,args); reverse substitution via pre/post images | 📰 Part 2; §5 query shapes; §4 running example |
| Part 2 — Example schema + SQL | File.comments filter → SQL query; `file_comments("live-graph-love")` | 📰 Part 2; §4; §5 |
| Part 2 — Mutation JSON example | Pre/post image used to compute invalidation | 📰 Part 2; §5 query shapes |
| **Part 2 — Hard queries** | Range predicates cause infinite fan-out; define “hard”; 11/~700; normalize easy/hard | 📰 Part 2; §5 hard queries |
| Part 2 — Hash by easy | Shard caches by hash(easy-expr), not hash(query) | 📰 Part 2; §5 hard queries |
| Part 2 — Two-layer cache keys | `{easy}`→nonce, `{easy}-{nonce}-{hard}`→results; TTL cleanup | 📰 Part 2; §5 hard queries |
| Part 2 — Tradeoff | Over-invalidation + restrictive schema for stateless invalidator + fast invalidations | 📰 Part 2; §7 |
| **Part 2 — Keeping it consistent** | Cannot skip invalidations; read-invalidation rendezvous; must refetch either way | 📰 Part 2; §5 rendezvous |
| Part 2 — Steps + 3 rules | Edge listens before read; coalescing rules prevent stale cache writes/skipped invalidations | 📰 Part 2; §5 rendezvous; Prereq rendezvous |
| **Part 2 — Stress-testing the rendezvous** | Chaos test; online verification; convergence checker; old system seconds slower | 📰 Part 2; §5 validation |
| **Part 2 — Lessons and future work** | Independently scalable services; future: reshard invalidators, non-Postgres sources, server-side computation like permissions | 📰 Part 2 conclusion; §6; §11 |
| Part 2 — Team list | Mentions broader Web Platform team contributors | 📰 Part 2 conclusion |

## References

- Figma Blog: [GraphQL, meet LiveGraph: a real-time data system at scale](https://www.figma.com/blog/livegraph-real-time-data-fetching-at-figma/)
- Figma Blog: [Keeping it 100(x) with real-time data at scale](https://www.figma.com/blog/livegraph-real-time-data-at-scale/)
