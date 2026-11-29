# Caching JQL search in Jira Cloud — Explained

> **Source:** [Caching JQL search in Jira Cloud](https://www.atlassian.com/blog/atlassian-engineering/reducing-jql-database-load-with-caches) · Atlassian · 2021-02-02
> **Concept:** 05-databases-storage-and-caching
> **Related sources used:** none
> **Access notes:** Web access disabled in this environment, so this note was written from the locally saved source text at `sources/cache/atlassian-jql-cache.md`. The original post contained images (queue screenshot, flowchart) that weren’t captured; diagrams below are recreated from the text.
> **Reading time:** ~55 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

📄 From the source: Jira Cloud has a database-scaling problem that is different from the typical “just add more app servers” story. Atlassian can horizontally scale many services, but the per-customer database (Postgres on AWS RDS) is harder: some large customers are already on the maximum provisionable RDS instance size, which makes “scale up” a dead end.

📄 From the source: Many of Jira’s database queries are repetitive and look “cacheable”, but historically weren’t cached in a way that worked for Jira’s constraints (permissions, user-scoped functions, time-dependent fields, etc). Atlassian is also cautious about introducing eventual consistency because Jira’s legacy code (especially inside a large monolith) often expects strong consistency.

📄 From the source: Atlassian considered options like read replicas, but at Jira Cloud scale (many tenants, large datasets, high load) replicas can be expensive. Their preferred direction, where possible, is to **reduce database load** rather than keep scaling the database.

📄 From the source: A major contributor to DB load is **JQL** (Jira Query Language), Jira’s SQL-like query language for issues. JQL is used directly by power users, but it also backs core UI experiences like:

- Jira Software boards and backlogs
- Jira Service Management queues
- Dashboards
- Even “surprising” places like loading an issue

📄 From the source: The key “why it’s expensive” detail is that a single JQL often expands into a very large SQL query. In an example JQL that looks small, Jira generates ~100 lines of SQL joining across 26 tables to support Jira’s flexibility (custom fields, workflows, permissions, etc).

📄 From the source: Importantly, the SQL isn’t necessarily slow per execution. For one production customer, that big SQL takes **33 ms**. The real cost comes from **where and how frequently** it runs.

📄 From the source: Jira Service Management queue screens poll JQL every few seconds to keep counts and issue lists fresh. Polling a query that’s “only tens of milliseconds” turns into huge aggregate DB load at scale, and can also make the UI feel slow when DB contention grows.

📄 From the source: Atlassian describes a multi-iteration journey toward a cache that is actually correct for JQL. The end result is the **JQL Subscription Service (JQS)**, described as an “intelligent JQL cache” that can dramatically reduce DB load and improve response times, at the cost of some eventual consistency.

### Iteration 1: basic read-through cache (and why it fails)

📄 From the source: The first idea is the classic **read-through cache**: on first query execution, store results in an external cache layer (e.g., AWS ElastiCache Memcached/Redis). Subsequent identical queries return from cache until invalidated.

📄 From the source: Because queues need results to be fresh “within ~10 seconds” (not minutes or hours), Atlassian prefers invalidation driven by **issue-change and project-configuration events**, with a backup **TTL** (because event streams can be unreliable).

📄 From the source: This strategy is attractive because it’s simple, familiar, and can be “close to strong consistency” with event invalidation.

📄 From the source: But it doesn’t work for JQL as-is because JQL is not a pure function of “query string → result set”.

📄 From the source: Three big blockers:

- **Per-user**: JQL can include user functions/fields like `currentUser()`, and results depend on the user’s permissions. If two users run the same JQL text, they may legitimately see different issues.
- **Temporal**: JQL can depend on time (`now()`) or time-like fields such as `sla` compared to `created`. The same query at different times can yield different results.
- **Equivalence**: Users can express the same meaning in multiple syntaxes (e.g., `project = FOO` vs `project = 123`, or `assignee = matthew` vs `assignee in (matthew)`), hurting cache hit rate.

### Iteration 2: “JQL splitting” read-through cache

📄 From the source: Atlassian next tries to address the above by parsing JQL, normalizing it, and **splitting** it into two stages:

- **Stage 1**: the “stable” part. Clauses that are not dynamic (not temporal, not user-dependent, not permission-dependent) are kept. Dynamic clauses are removed; sometimes replaced with a placeholder to keep some filtering (e.g., `assignee = currentUser()` becomes `assignee is not EMPTY`). Stage 1 results are cached.
- **Stage 2**: the “dynamic” part. It contains the removed user/temporal clauses and the ordering (because ordering can be dynamic, like `ORDER BY sla`). Stage 2 is executed per request by taking cached Stage 1 results and running a narrower query like `key IN (stage1_results) AND <stage2_clauses>`.

📄 From the source: This resolves a lot:

- User-specific parts apply only at request time, for the correct user
- Temporal parts are evaluated “now”, not when the cache was populated
- Normalization improves cache hit rates

📄 From the source: Permissions are the tricky part. Atlassian highlights two permission-shaped problems:

- Users can see different sets of issues.
- Some users can query data that others cannot.

📄 From the source: They resolve the first by running Stage 1 **without permissions** and always enforcing permissions in Stage 2 (per user), so Stage 1 can safely over-include issues as long as Stage 2 filters.

📄 From the source: The second problem is narrow: **comment-level permissions**. Comments can be visible to some users (e.g., internal agents) but not others (e.g., customers). This can affect whether a JQL clause that searches comments matches. Their fix is to treat “comment-search fields” as Stage 2, so it’s always evaluated with correct user permissions.

### Iteration 3: stale-read cache (stale-while-revalidate) to survive real-world traffic

📄 From the source: Even with splitting, a naive read-through cache is still not effective in practice. New shortcomings appear:

- **Events are spammy**: invalidations can happen more often than reads because issues change frequently, and bulk updates produce lots of events.
- **Stage 1 cache population on miss can be slow**: one customer has a Stage 1 JQL that takes **30 seconds**.
- **Misses are slow for users** because population blocks the caller.
- **Events can arrive during population**, instantly invalidating fresh data.

📄 From the source: To reduce the “thundering herd” DB load on miss, they introduce a **per-JQL distributed lock** so only one node populates a given key at a time, and other callers wait.

📄 From the source: But waiting is bad for user experience when population can take tens of seconds. So they go further: refresh the cache **asynchronously**, and serve **stale cached results** while refresh runs. This increases eventual consistency, but avoids timeouts and improves perceived performance. It also returns waiting request threads back to the pool, and allows refresh work to be balanced across nodes via **Amazon SQS**.

📄 From the source: This architecture also “fixes” spammy invalidations by decoupling invalidation from refresh:

- When an event arrives, set a “stale” flag in cache for that JQL.
- On the next user read, if the flag is set, trigger an async refresh and clear the flag when refresh completes (if no new events arrived).

📄 From the source: Net effect: events still mark data as stale, but refresh happens only when someone actually reads (and can be batched/coalesced).

### Iteration 4: JQL Subscription Service (JQS)

📄 From the source: After iteration 3, there are still “small” but important problems:

- Stage 2 queries can still be expensive, and high polling frequency means lots of Stage 2 executions.
- JQL can return huge result sets. One example returns **~40k issues** for a production customer.
- How do you match incoming events to “the right JQLs” when Jira has thousands of fields and field types?
- What about JQLs that are “Stage 2 only” (no stable clauses)?

📄 From the source: Their first fix is ironic but practical: add a **short-lived per-user cache for Stage 2 results**, invalidated by events and a short TTL. They chose **5 seconds** as a balance between consistency and load. This per-user cache is layered on top of the longer-lived Stage 1 cache.

📄 From the source: Next, they observe that many polling requests aren’t interested in the full results. A queue poll is often just checking “did anything change since last time”. Because JQS knows when Stage 1 or Stage 2 likely changed (events, invalidation logic, TTL), the system can expose a new API that returns a **version** for a JQL subscription. If the version didn’t change, the poller can skip executing Stage 2 (and possibly skip data hydration), reducing needless DB work.

📄 From the source: The “too many issues” problem is about both cache size and query size. JDBC limits the number of values in a Postgres `IN (...)` clause to **32767** values (`Short.MAX_VALUE`). For Stage 1 results exceeding that, you either implement hacks or cap the size. Atlassian chooses a **maximum value cap**, to avoid hacks and to progressively test larger scales.

📄 From the source: To reduce cache size, they cache **issue IDs only**, and let another Jira service “hydrate” (fetch full issue data) if needed.

📄 From the source: Event matching is handled by simplifying what they match on. During parse/normalize/splitting they also extract metadata for fields that are frequently present in JQL (examples given: `project`, `issueType`, `sprint`, `status`). They subscribe to a subset of Jira events. When an event arrives, if the affected issue matches one of these metadata subsets for a subscription, they treat the subscription as changed. This over-invalidates (more updates than needed), but avoids having to understand every field, every change type, and every event.

📄 From the source: They still rely on a backup staleness TTL to eventually repair missed matches.

📄 From the source: Queries can be Stage 2 only. They can’t be Stage 1 only, because Stage 2 always includes the `key in (stage1_results)` when Stage 1 exists. For Stage 2 only queries, they just run Stage 2 without prepending `key in (...)`.

📄 From the source: JQS is backed by **Redis**. Atlassian lists reasons:

- Expiry is first-class: every key stored has an expiry, which helps limit staleness, makes it safer to ship changes (old cache eventually disappears), and allows self-recovery (e.g., cache poisoning).
- Redis supports complex types like **sets**, which makes list operations (contains/add/remove) efficient without fetching the whole list.

📄 From the source: A JQL’s cached values (issue IDs + metadata + flags) are referred to as a **subscription**.

### How Atlassian measured success

📄 From the source: To ensure each iteration improved the right thing, they needed a DB-load metric for “a single JQL across users”. AWS RDS metrics exist, but aren’t as useful at that granularity.

📄 From the source: They found an approximation based on **time to execute the DB query** (as measured in the calling code) was effective. It’s imperfect (noisy neighbors can skew time), but JQL is a major contributor to that noise, so it’s still incentivizing the right optimizations.

📄 From the source: They define **DBLoadPerUser** to incorporate the user dimension and avoid “averages that hide pain” (e.g., one user improves a lot while another regresses).

### Results and rollout

📄 From the source: The first rollout target is Jira Service Management Queues (still in progress at the time of writing). They bucket customers into groups by DB load, rolling out within cohorts of similar tenants.

📄 From the source: For the first five groups plus internal and staging customers:

- **76.6% reduction** in DBLoadPerUser within the Queues experience (when staging and internal are included).
- **81% improvement** in p90 API performance for the REST APIs backing queues, which was about **~4 seconds**.
- Peaks in load become “lower than previous troughs”.
- No regressions overall from enabling the service, though improvements vary per customer.

### What’s next

📄 From the source: Atlassian wants to onboard more experiences (e.g., Jira Software Boards), support cases where only a subset of JQLs are polled (e.g., search), and potentially support a **push-based model** rather than polling.

📄 From the source: They also call out iterative refinement opportunities like expanding event matching to more fields and events. That could improve correctness, but might increase DB load by causing more invalidations.

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| Jira Cloud | Atlassian’s hosted, multi-tenant Jira product, where each customer has its own DB and the platform must scale across many tenants. |
| Jira monolith | The large legacy codebase that still contains core Jira functionality, alongside newer microservices. |
| AWS RDS | Amazon’s managed relational database service. Atlassian uses it to run Postgres for Jira Cloud tenants. |
| Vertical scaling | Making one DB bigger (larger instance). The post says some tenants hit the max provisionable RDS size. |
| Read replica | A copy of a DB used to serve reads. Considered, but described as costly at Jira Cloud scale. |
| Postgres | The underlying relational DB used for tenants in this post. |
| JQL | Jira Query Language, similar to SQL WHERE and ORDER BY for querying issues. |
| Issue | Jira’s core work item (ticket). JQL returns lists of issues. |
| Jira Service Management (JSM) queue | A UI view backed by a JQL query that is polled frequently to update counts and lists. |
| Polling | Re-running a query every few seconds to check for changes. This is what amplifies DB load. |
| Strong consistency | Reads observe the latest write immediately (typical “read-after-write” expectation). |
| Eventual consistency | Reads may lag behind writes; caches often introduce this, and JQS explicitly trades some of it for scale. |
| Read-through cache | A caching pattern where the first read populates cache, and later reads hit cache until invalidated or expired. |
| Cache invalidation | The mechanism that removes or marks cached data stale when underlying data changes. |
| TTL | Time-to-live. A backup “expire after X time” invalidation method when events are missing or unreliable. |
| Event-driven invalidation | Using change events (issue/config changes) to mark cache entries stale quickly. |
| `currentUser()` | A JQL function whose value depends on the user executing the query, making naive caching incorrect. |
| Atlassian Connect app | A 3rd-party app model in Jira; the post notes JQL may be executed “on a user’s behalf”, complicating `currentUser()`. |
| Temporal JQL | JQL that depends on time or time-like fields (`now()`, `sla`), so results change over time without data changes. |
| `now()` | A time-dependent function in JQL, representing “current time”. |
| `sla` field | A time-like field with user-defined calendars, making “predict next invalidation time” hard. |
| JQL normalization | Transforming equivalent JQL forms into a canonical representation to improve cache hit rate. |
| JQL splitting | The technique of dividing a JQL into Stage 1 (stable) and Stage 2 (dynamic) parts. |
| Stage 1 query | The stable part of JQL that can be cached broadly (often permissionless), returning candidate issue IDs. |
| Stage 2 query | The dynamic, user-scoped, temporal, ordered part executed per request, typically filtering `key IN (stage1_ids)`. |
| Placeholder substitution | Replacing a dynamic clause with a weaker stable filter (e.g., `assignee = currentUser()` → `assignee is not EMPTY`). |
| Comment-level permissions | A narrow permission feature that can change query results at clause level (e.g., searching comments). |
| Stale read | Serving previously cached results even after changes, while a refresh is in progress. |
| Stale-while-revalidate | A cache strategy that serves stale data immediately, triggers async refresh, and updates cache when ready. |
| Distributed lock (per-JQL lock) | A coordination mechanism so only one node refreshes/populates a given JQL cache key at a time. |
| Thread pool exhaustion | If many requests block waiting on refresh, app threads can be tied up; async refresh avoids this by returning threads quickly. |
| Amazon SQS | A queue service used here to distribute async cache refresh work across nodes. |
| Per-user cache (Stage 2 cache) | A short-lived cache of Stage 2 results, scoped to a specific user, used to reduce repeated expensive Stage 2 executions. |
| Version API | A new API that returns a “version” representing current subscription state so pollers can skip full queries if nothing changed. |
| JDBC `IN` limit | The post cites a limit of 32767 values in an `IN (...)` clause due to JDBC using `short` length. |
| `Short.MAX_VALUE` | Java’s maximum `short` value (32767), used in the post to explain the `IN (...)` value limit. |
| Hydration | Fetching full issue data after retrieving only issue IDs from cache, done by another Jira service. |
| Redis | The cache datastore backing JQS, chosen for expiries and set operations. |
| Redis sets | A Redis datatype supporting efficient membership and add/remove operations, useful for issue ID lists. |
| Subscription | Atlassian’s term for “all cached values for a given JQL” (IDs, metadata, flags, expiries). |
| DBLoadPerUser | Atlassian’s metric approximating DB load as query execution time, adjusted to reflect per-user impact. |
| p90 | 90th percentile latency. The post reports p90 improvements in REST APIs backing queues. |
| Cache poisoning | Incorrect or harmful cache contents. The post motivates expiries partly to enable self-recovery from this. |

## TL;DR (5 bullets max)

- **JQL is expensive at scale mostly because of polling**, not necessarily because each query is slow.
- **Naive JQL caching fails** because results depend on user, time, permissions, and equivalent syntax.
- **JQL Splitting (Stage 1 cached, Stage 2 per-request)** makes caching feasible while keeping correctness.
- **Stale-while-revalidate + per-JQL distributed locks** avoids cache-miss storms and thread pool exhaustion.
- **JQL Subscription Service adds per-user caching + versioning**, cutting DBLoadPerUser by **~76.6%** in early JSM Queue rollouts and improving p90 by **~4s**.

## 1. Prerequisites — concepts you need first

### Strong vs eventual consistency (and why caches force a tradeoff)

**What it is:** Strong consistency means “read sees the latest write”. Eventual consistency means “read might lag; it will converge later”.

**Why it matters here:** JQL results power UI elements that feel broken if they lag too long. Atlassian targets freshness “within ~10 seconds”, and uses TTLs and events to bound staleness.

**How it works (tiny example):** Suppose issue `FOO-7` transitions to `Done` at 12:00:00. A strong read at 12:00:01 must include it in `status = Done`. With a cache, you may serve a cached list until an event arrives or TTL expires, so a read at 12:00:03 might still omit it. Designing JQS is about controlling how often and how long that happens.

### Read-through caching and invalidation (TTL vs events)

**What it is:** In read-through caching, on cache miss you compute the answer, store it, then serve future reads from cache. Invalidation decides when stored answers are no longer correct.

**Why it matters here:** Queue polling makes repeated queries “look cacheable”, but only if you can invalidate quickly and safely.

**How it works (tiny example):** Cache key could be `normalized_jql:project=FOO,status=Done`. A write to issue `FOO-7` emits an event “issue updated”, which marks this key stale. A backup TTL (say 60s) ensures eventual correction even if an event is missed.

### Query normalization (canonicalization) to avoid “equivalent query” misses

**What it is:** Two different strings can mean the same query. Normalization rewrites them into a canonical form.

**Why it matters here:** Without normalization, cache hit rate collapses because user input varies.

**How it works (tiny example):** Normalize `assignee in (matthew)` → `assignee = matthew`. Normalize `project = 123` → `project = FOO` (after mapping ID↔key). Then both map to the same cache key.

### Permission filtering (issue-level vs clause-level permissions)

**What it is:** Permissions decide which issues and which fields within an issue a user can see. Some permissions affect “which issues exist to you”, others affect whether a clause matches (e.g., searching restricted comments).

**Why it matters here:** If you cache results computed under one user’s permissions and serve them to another user, you can leak data.

**How it works (tiny example):** Stage 1 can return IDs for issues you might not see. Stage 2 enforces “visible to user U” before returning. For comment-search clauses, Stage 2 must also control whether comments are readable; otherwise you might match on text a user must not see.

### Stale-while-revalidate (serving stale safely)

**What it is:** Serve the last known cached value immediately, while triggering an async refresh in the background.

**Why it matters here:** Stage 1 cache population can take ~30 seconds for some customers. Blocking user requests that long causes timeouts and ties up threads.

**How it works (tiny example):** If cached Stage 1 list is version 12 and marked stale, return version 12 immediately to pollers, enqueue refresh, then later update cache to version 13 when refresh completes.

### Distributed locking (avoiding cache-miss stampedes)

**What it is:** A lock shared across nodes (not just in-process) so only one node performs an expensive refresh for a given cache key.

**Why it matters here:** Without a lock, 100 pollers could all miss the same key and all execute the same expensive Stage 1 SQL, multiplying DB load.

**How it works (tiny example):** Lock key `lock:stage1:<normalized_stage1>` has TTL. Node A acquires it, refreshes cache, releases. Node B sees lock and skips refreshing, serving stale instead.

## 2. The problem

📄 From the source: Jira Cloud’s core data lives in tenant Postgres databases. Jira Cloud can horizontally scale many services, but DB scaling remains bounded by vertical scaling limits (max AWS RDS size for some tenants).

📄 From the source: JQL is a major driver of DB load. It’s pervasive in Jira UX, and can expand to large SQL (e.g., ~100 lines, 26-table joins).

📄 From the source: JQL-heavy experiences like JSM queues poll every few seconds, turning “fast” single-query times (e.g., 33 ms) into heavy cumulative DB usage.

📄 From the source: A cache seems obvious, but naive caching breaks because:

- Results are user- and permission-dependent
- Results can be time-dependent
- Equivalent syntax lowers cache hit rates
- Event invalidation can become “spammy” under high change rates
- Cache-miss population can be very slow (30 seconds), and misses block callers

Requirement summary (derived from the post’s constraints):

- **Correctness**: never leak issues or comment content across users
- **Freshness**: keep results sufficiently up to date for interactive UI (target: within ~10 seconds)
- **Scale**: reduce DB load significantly, especially from polling
- **Resilience**: tolerate missed/unreliable events, and recover from bad cache state
- **Compatibility**: integrate with a large legacy monolith that expects near-strong consistency

## 3. The solution at a glance

```mermaid
flowchart LR
  U["User or poller (Queues, Boards, etc)"] -->|request JQL| JQS["JQL Subscription Service (JQS)"]

  subgraph R["Redis (subscription store)"]
    S1["Stage 1 cache: issue ID set + metadata + stale flag + expiry"]
    S2["Stage 2 per-user cache: short TTL results + expiry"]
    V["Subscription version (monotonic or hash)"]
    L["Per-JQL lock (distributed)"]
  end

  JQS -->|read/write| R
  JQS -->|Stage 2 SQL when needed| DB["Tenant Postgres (RDS)"]
  JQS -->|enqueue refresh job| Q["Amazon SQS (refresh queue)"]
  W["Refresh workers (any node)"] -->|consume jobs| Q
  W -->|Stage 1 SQL refresh| DB
  W -->|update subscription in Redis| R
  JQS -->|hydrate issue IDs if needed| H["Issue hydration service"]
```

In one paragraph: JQS parses and normalizes JQL, splits it into a cacheable Stage 1 and a dynamic Stage 2, stores Stage 1 results as issue IDs in Redis with metadata and expiries, uses events to mark subscriptions stale, serves stale results while asynchronously refreshing Stage 1 behind a per-JQL distributed lock via SQS, adds a short TTL per-user Stage 2 cache, and exposes a version API so pollers can often skip re-executing expensive queries when nothing changed.

## 4. How it works — step by step

We’ll trace one running example end-to-end.

### Running example JQL

💭 Assumption / hypothetical: A queue is backed by this user-facing JQL:

```
project = FOO AND assignee = currentUser() AND status = Done ORDER BY sla ASC
```

This includes:

- A stable project and status filter
- A user-dependent clause (`currentUser()`)
- A potentially temporal/dynamic ordering (ordering by `sla`)

### Step-by-step flow

1. **Parse + normalize** the JQL so equivalent forms map to the same representation (e.g., normalize spacing, canonicalize field names, normalize `assignee in (...)` forms).
2. **Split** into Stage 1 (stable) and Stage 2 (dynamic):
   - Stage 1 (cached): `project = FOO AND status = Done AND assignee is not EMPTY`
   - Stage 2 (per-request): `assignee = currentUser() ORDER BY sla ASC`
3. **Lookup subscription in Redis** using a key derived from normalized Stage 1.
4. If subscription exists:
   - Return the cached Stage 1 issue ID set (maybe stale) immediately.
   - If the subscription is flagged stale, **trigger async refresh** (but do not block the caller).
5. **Compute Stage 2** for the requesting user:
   - First check per-user Stage 2 cache (TTL ~5 seconds in the post).
   - If miss, execute Stage 2 SQL in the user context:
     - If Stage 1 exists: run `key IN (stage1_ids) AND <stage2_clauses>`
     - If Stage 2 only: run `<stage2_clauses>` alone
6. **For pollers**, optionally call a **version API**:
   - If version unchanged since last poll, skip Stage 2 and/or hydration entirely.
7. **Hydrate** issue IDs into full issue rows only if the caller needs them (not always needed for “did it change” polling).

### Sequence diagram (queue polling path)

```mermaid
sequenceDiagram
  participant P as Poller
  participant J as JQS
  participant R as Redis
  participant Q as SQS
  participant W as Worker
  participant D as Postgres

  P->>J: GetVersion(normalized JQL)
  J->>R: Read subscription version
  R-->>J: version=12
  J-->>P: version=12

  P->>J: If version changed, GetIssues(JQL, user)
  J->>R: Read Stage 1 IDs, stale flag
  R-->>J: IDs(set), stale=true
  alt stale flagged
    J->>R: Try acquire lock
    R-->>J: lock acquired
    J->>Q: Enqueue refresh job
  end
  J->>R: Read per-user Stage 2 cache
  R-->>J: miss
  J->>D: Execute Stage 2 with key IN (Stage1 IDs)
  D-->>J: filtered IDs ordered
  J->>R: Store per-user Stage 2 cache (TTL 5s)
  J-->>P: Issue IDs (and maybe hydrated fields)

  W->>Q: Dequeue refresh job
  W->>D: Execute Stage 1 SQL refresh
  D-->>W: refreshed ID set
  W->>R: Update subscription IDs, metadata, version=13, stale=false
```

## 5. Deep dive — internals

### 5.1 JQL parsing, normalization, and splitting

In simple terms: JQS turns a user’s JQL into a canonical form, then splits it into “safe to cache broadly” vs “must be evaluated per user and time”.

📄 From the source: The key idea is Stage 1 contains non-dynamic clauses; Stage 2 contains user/temporal clauses and ordering.

One way to think about the split (conceptual rules):

| JQL element | Goes to | Why |
|---|---|---|
| `project = FOO` | Stage 1 | Stable and not user/time dependent. |
| `status = Done` | Stage 1 | Stable. |
| `assignee = currentUser()` | Stage 2 | User-dependent. |
| `created >= now() - 5m` | Stage 2 | Time-dependent. |
| `ORDER BY sla` | Stage 2 | Ordering can be dynamic, and `sla` uses calendars. |
| `text ~ "error"` | depends | If it implies comment/search fields with clause-level permissions, prefer Stage 2. |

📄 From the source: Placeholder substitution improves filtering on Stage 1. Example given:

- `assignee = currentUser()` → `assignee is not EMPTY`

This is “weaker” but still cuts down candidates while remaining stable.

### 5.2 Permissions: why Stage 1 can be permissionless, and why comments are special

In simple terms: Stage 1 can over-return issue IDs because Stage 2 re-checks permissions for the specific user, but some fields (comments) require clause-level permission checks too.

📄 From the source: Two permission problems:

- Users can see different issue sets (issue-level visibility).
- Users can query things others cannot (narrowly, comment-level permissions affect matches).

Recreated model:

- **Issue-level permission**: “Is issue `FOO-7` visible to user U”. Stage 2 filters the Stage 1 candidate set by this.
- **Clause-level permission**: “Does clause `comment ~ "refund"` match for user U”. Even if issue is visible, the clause may match only for users who can see the relevant comments.

📄 From the source: Their fix: treat comment-search fields as Stage 2 so it is always evaluated under the user’s permissions.

Worked example (why this is safe, and where it isn’t):

| Item | Reality | If we cached full results | Stage 1 permissionless + Stage 2 per-user |
|---|---|---|---|
| Issue visibility | User A can see `{FOO-1, FOO-2}`, user B can only see `{FOO-2}` | Risk: serving A’s cached list to B leaks `FOO-1` | Stage 1 may return `{FOO-1, FOO-2}`, but Stage 2 filters to B’s visible set `{FOO-2}` |
| Comment clause | `FOO-2` has an internal comment containing “refund” visible only to agents | Risk: caching under an agent and serving to a helpseeker makes the clause match when it must not | Keep comment-search in Stage 2 so the match is computed with the request user’s comment permissions |

### 5.3 Subscription data model in Redis (what gets stored)

In simple terms: Redis stores a “subscription” per normalized JQL, containing issue IDs plus enough metadata to decide when it might have changed.

📄 From the source: “All JQL metadata and flags are stored alongside the issue IDs in Redis”, and each key has an expiry.

💭 Assumption / hypothetical: A subscription might look like this (conceptually, not Redis syntax):

| Field | Example | Purpose |
|---|---|---|
| `stage1_ids` | `{FOO-1, FOO-2, ...}` | Candidate issue IDs. Stored as a Redis set for efficient membership changes. |
| `metadata.project` | `FOO` | Used for coarse event matching. |
| `metadata.status` | `Done` | Used for coarse event matching. |
| `metadata.issueType` | `Bug` | Used for coarse event matching. |
| `stale_flag` | `true` | Set when an event suggests results may have changed. |
| `version` | `13` | Changes when subscription updates, used by pollers. |
| `expiry` | `T+N` | Ensures self-recovery and bounded staleness. |

### 5.4 Event handling: from “spammy invalidations” to “stale flags”

In simple terms: instead of invalidating (deleting) cache entries on every event, JQS marks them stale and refreshes only when there is demand.

📄 From the source: Invalidations could happen more often than reads. They fix this by decoupling invalidation from refresh:

1. On event: set a “flag” for the subscription.
2. On read: if flag present, refresh asynchronously, clearing the flag when done if no newer events arrived.

This coalesces many events into fewer refreshes.

### 5.5 Distributed lock + async refresh with SQS (how it avoids stampedes and timeouts)

In simple terms: only one refresh per JQL runs at a time, and refresh work is offloaded so user requests don’t block.

📄 From the source: They add a per-JQL lock that works in a distributed environment (horizontal scaling).

📄 From the source: They refresh asynchronously and serve stale results, which:

- Prevents user-facing timeouts during slow refresh
- Returns waiting threads to the pool
- Allows refresh to be processed on other nodes
- Allows balancing refresh load using SQS

Recreated flowchart (based on the post’s described behavior):

```mermaid
flowchart TD
  A["Incoming read: normalized JQL"] --> B["Read subscription from Redis"]
  B -->|subscription missing| C["Create subscription placeholder + mark stale"]
  B -->|subscription present| D["Serve cached Stage 1 IDs (possibly stale)"]
  C --> E["Attempt acquire per-JQL lock"]
  D --> E
  E -->|lock acquired| F["Enqueue Stage 1 refresh job to SQS"]
  E -->|lock not acquired| G["Do not refresh now (someone else is doing it)"]
  F --> H["Return response immediately (stale allowed)"]
  G --> H
  I["Worker consumes SQS job"] --> J["Run Stage 1 SQL on Postgres"]
  J --> K["Update Redis: stage1_ids + metadata + version++ + stale=false + expiry"]
```

### 5.6 Stage 2 per-user cache (short TTL layer)

In simple terms: Stage 2 is still expensive sometimes, so JQS caches it briefly per user to absorb tight polling loops.

📄 From the source: Stage 2 queries are user-scoped and temporal, so caching them long-term is hard, but caching for a short time is still valuable.

📄 From the source: Atlassian chose a TTL of **5 seconds**, invalidated by events and TTL, layered over Stage 1.

This helps when polls are frequent and changes are rare.

Concrete cache-shape example (one user, one JQL):

| Cache key (conceptual) | Value | TTL | Invalidated by |
|---|---|---|---|
| `stage2:<subscriptionId>:user:<userId>` | ordered list of issue IDs after applying user/temporal clauses | 5s (📄) | issue/config events that mark the subscription stale (📄) + TTL expiry |

💭 Assumption / hypothetical: If a UI polls every 2 seconds, a 5-second TTL turns 3 polls into 1 Stage 2 DB execution in the steady state (2 polls hit cache), while still bounding staleness tightly.

### 5.7 Version API: avoiding needless Stage 2 work for pollers

In simple terms: pollers often want “did it change” more than “what is it”. A version lets them skip work when nothing changed.

📄 From the source: JQS can report a “version” representing the state of the cache. When matching results change, the version changes, and pollers don’t need to execute Stage 2 just to learn “no changes”.

💭 Assumption / hypothetical: A poller can store `(subscriptionId, lastVersion)`:

- Poll: call `GetVersion(subscriptionId)`
- If unchanged: stop
- If changed: call `GetIssues(subscriptionId, user)` (and hydrate only if needed)

Worked timeline example:

| Time | Actual changes? | JQS version | Poller action |
|---|---|---|---|
| 12:00:00 | none | 12 | store version 12 |
| 12:00:05 | none | 12 | skip `GetIssues` entirely |
| 12:00:10 | issue updated affects subscription | 13 | call `GetIssues`, update UI, store 13 |
| 12:00:15 | none | 13 | skip `GetIssues` again |

### 5.8 Large result sets and the `IN (...)` limit (why they cap Stage 1)

In simple terms: even if you can cache 40k issue IDs, you cannot always pass them back into Postgres in a single `IN (...)` clause due to driver limits.

📄 From the source: JDBC limits values in an `IN` clause to **32767** (`Short.MAX_VALUE`).

📄 From the source: Atlassian chose to cap the maximum Stage 1 IDs rather than implement hacks, and ramp up over time as confidence grows.

📄 From the source: They store only issue IDs, using another service for hydration, to reduce cache footprint.

Worked numbers example (why a cap is needed):

- 📄 From the source: Example JQL returns ~40k issues.
- 📄 From the source: `IN (...)` limit is 32767.

So if Stage 1 produces 40,000 IDs, then `key IN (40,000 ids)` is not representable via JDBC in one query. A simple cap (e.g., keep only the first 30,000 candidate IDs in Stage 1) avoids driver hacks, but it creates a clear engineering obligation: you must measure and handle “truncated candidate sets” so you don’t silently drop issues without the product knowing.

## 6. Scaling & performance math

This section is intentionally back-of-envelope. Numbers not in the source are labelled.

### Why polling explodes DB load

📄 From the source: Queues poll every few seconds.

💭 Assumption / hypothetical:

- A queue polls every 5 seconds (\(0.2\) polls per second).
- 200 agents have that queue open during a busy period.
- The Stage 2 query costs 30 ms of DB time per execution (the post gives one 33 ms example for a big SQL; Stage 2 could be similar or smaller).

Then DB time per second just for polling this one queue is:

\[
200 \times 0.2 \times 30\text{ ms} = 1200\text{ ms DB time per second}
\]

That’s already “more than a full CPU-second of DB time every second” just for one queue on one tenant. Multiply by multiple queues, multiple screens, and multiple tenants and you get why the database becomes the limiting factor.

### What JQS changes in the equation

JQS removes work in three main ways:

- **Higher cache hit rate** (normalization + Stage 1 caching) lowers full query executions.
- **Coalesced refresh** (stale flags + per-JQL lock) reduces redundant refreshes.
- **Version API** turns many polling calls into “cheap checks” rather than DB queries.

💭 Assumption / hypothetical: If 90% of polls see no change, and the version check is served from Redis, then 90% of the Stage 2 DB executions disappear. In the example above, DB time per second becomes:

\[
(200 \times 0.2 \times 0.1) \times 30\text{ ms} = 120\text{ ms DB time per second}
\]

That’s a 10× reduction for that workload pattern. This is the qualitative shape that matches the post’s reported **76.6% DBLoadPerUser reduction**, though the real system has many more factors.

### The real bottleneck JQS targets

📄 From the source: Atlassian’s primary goal is DB load reduction, measured by DBLoadPerUser.

In practice, JQS targets two bottlenecks:

- **DB CPU and IO used by repeated expensive queries** (especially under polling).
- **Application thread pools** that would otherwise block on long cache population (30s) or lock waits.

### What changes at 10× / 100× scale

- **10× more pollers**: without versioning, DB load scales linearly with polls. With versioning, the number of “change checks” can rise 10× while DB executions stay closer to “number of actual changes”.
- **100× more events** (bulk updates): invalidation-only caches thrash; stale-flag + refresh-on-read prevents refresh storms.
- **Bigger tenants** (40k+ results): storage and query limits (32767 `IN`) become dominant constraints, forcing caps, pagination, or alternative query strategies.

## 7. Design decisions & alternatives

### Why not just add read replicas

📄 From the source: Read replicas were considered but described as costly to run at scale for large datasets with high load.

Also, replicas don’t remove query CPU cost, they copy it to replica compute. They help with read scaling, not necessarily with “expensive query amplification by polling”.

### Why Redis (vs Memcached or a DB table)

📄 From the source: Redis was chosen because expiry is first-class and because set operations are useful for issue lists.

Comparison (engineering perspective):

| Option | Pros | Cons | When to choose |
|---|---|---|---|
| Redis | Expiries, sets, atomic ops, widely used tooling. | Operational complexity, memory cost, needs sizing and eviction planning. | When you need richer ops than key-value strings and want expiries everywhere. |
| Memcached | Simpler, often cheaper, fast. | No rich data structures, weaker atomic semantics. | When you just need blob caching with TTLs. |
| DB table as cache | Strong durability, easy backups. | Adds DB load, can become its own bottleneck. | When you need persistence and can afford DB work. |

### Why Stage 1 + Stage 2 splitting (vs caching full results per user)

| Approach | Pros | Cons |
|---|---|---|
| Cache full JQL results per user | Correctness is simpler (user scoped). | Cache size explodes, invalidation harder, low reuse across users. |
| Stage 1 shared + Stage 2 per user | High reuse, less cache size, correctness via per-user Stage 2. | More complexity, needs careful split rules and permission handling. |

### Alternatives to polling

📄 From the source: Atlassian wants to consider a push-based model.

General alternatives:

- **Push updates (pub/sub)**: UI subscribes to changes and server pushes diffs. Lowest repeated query load, but higher engineering complexity and state management.
- **Materialized views / precomputed indices**: keep “queue result sets” maintained incrementally. Hard with arbitrary JQL, but feasible for common subsets.
- **Search index (e.g., Elasticsearch)**: offload query to an index, but introduces its own eventual consistency and operational burden.

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| Missed change events | Staleness TTL expires, user reports outdated queues | Users see stale queue counts or lists | TTL-driven refresh rebuilds cache; targeted reindex/refresh | Backup TTL (📄), monitoring event pipeline lag and drop rate |
| Event storm (bulk updates) | Spikes in stale flags, refresh queue depth | Potential Redis churn, refresh backlog | Coalescing via stale flags and refresh-on-read (📄) | Rate limits, batching, prioritizing hot subscriptions |
| Cache refresh stampede | DB load spike on misses | DB overload, user timeouts | Per-JQL distributed lock (📄) | Lock TTLs, backoff, serve stale while refresh |
| Lock stuck / leaked | Lock key persists beyond expected | Subscriptions stop refreshing | Lock expiry (TTL), manual invalidation | Use lock TTL and heartbeats, alert on long-held locks |
| Redis outage | Redis errors, cache hit rate drops to 0 | Falls back to DB, load spike | Fail open to DB temporarily, degrade features | Multi-AZ Redis, circuit breakers, per-tenant rate limits |
| SQS backlog | Queue depth and age increases | Stale persists longer | Scale workers, prioritize jobs | Autoscaling on queue depth, job dedupe |
| Permission bug in splitting | Security incidents, anomalous access logs | Data leak risk | Rollback, disable JQS for affected clauses | Treat comment-search as Stage 2 (📄), defense-in-depth permission checks |
| Stage 1 ID cap too low | Version changes but results incomplete | Incorrectly missing issues | Tune cap, pagination or alternative query strategy | Progressive ramp-up (📄), metrics on truncation rate |
| `IN (...)` limit hit | DB errors or forced truncation | Stage 2 fails or degrades | Cap Stage 1 size (📄) | Enforce cap, monitor near-limit subscriptions |
| Cache poisoning | Weird/unexpected results | Incorrect lists until expiry | Expiry-driven recovery (📄) | Validate cache writes, expiries everywhere, canary rollouts |

## 9. Critical evaluation

Strengths:

- **Targets the real amplification mechanism** (polling) by adding versioning and short per-user caching.
- **Security-first split**: Stage 2 runs per user and handles tricky comment-level permissions explicitly.
- **Operationally safer than “delete-on-event”**: stale flags and expiries make behavior more stable under event storms.
- **Clear measurement discipline** with DBLoadPerUser and per-cohort rollout.

Weaknesses / hidden assumptions:

- **Complexity tax**: correct splitting, normalization, metadata extraction, and event matching is subtle and easy to get wrong.
- **Over-invalidation**: matching only on a subset of fields/events trades simplicity for extra refresh work (the post acknowledges more updates than needed).
- **Event reliance remains**: TTL is a safety net, but correctness within “~10 seconds” still depends on event pipeline health.
- **Large result sets**: capping Stage 1 IDs is pragmatic, but can create correctness edge cases that need careful UX and metrics.

Potential improvements (engineering knowledge):

- Add **diff-aware refresh** to update sets incrementally when possible, reducing full recomputation cost.
- Use **per-subscription “change vectors”** (field-level version counters) instead of coarse metadata matching, if feasible.
- Consider **push notifications** to queue UIs to eliminate polling loops entirely, as the post hints.

## 10. Interview angle (Staff / Principal)

### How to present this in an interview

Frame it as “turning an unscalable polling workload into a mostly-cache-resident change-detection problem”, with explicit correctness constraints (permissions + temporal semantics) and a deliberate eventual-consistency budget (~10 seconds target).

### Follow-up questions (with model answers)

1. **Why does caching JQL differ from caching a normal SQL query?**
   <details><summary>Answer</summary>Because JQL results depend on user identity and permissions, time-dependent functions (`now()`), dynamic ordering, and syntactic equivalence. A naive cache keyed by query string can be incorrect (data leak) and inefficient (low hit rate). JQS addresses this by normalizing and splitting into a shared Stage 1 and per-user Stage 2.</details>

2. **Why serve stale data instead of blocking until refresh completes?**
   <details><summary>Answer</summary>The post reports Stage 1 cache population can take ~30 seconds for some customers. Blocking that long causes timeouts and ties up request threads. Stale-while-revalidate returns a fast response while refresh runs asynchronously, improving perceived performance and protecting thread pools.</details>

3. **How do you prevent a cache-miss stampede in a horizontally scaled service?**
   <details><summary>Answer</summary>Use a per-key distributed lock so only one node performs the expensive refresh for a given JQL. Everyone else serves stale data or waits briefly. The post uses a per-JQL lock designed for distributed environments.</details>

4. **What’s the main tradeoff Atlassian makes?**
   <details><summary>Answer</summary>They trade some strong consistency for DB scalability and latency improvements. They control this with event-driven staleness marking, short TTLs (5s for per-user Stage 2 cache), and expiries everywhere to bound staleness and allow recovery.</details>

5. **How does the “version API” reduce load beyond caching results?**
   <details><summary>Answer</summary>Polling UIs often only need to know whether anything changed. Returning a version lets clients avoid executing Stage 2 queries and hydration when the subscription state is unchanged, eliminating many unnecessary DB queries in steady state.</details>

6. **How would you validate this system in production?**
   <details><summary>Answer</summary>Track DBLoadPerUser (as the post does), cache hit/miss rates per stage, stale-flag frequency, refresh job queue depth, staleness age distributions, and permission-safety invariants. Roll out by tenant cohorts and watch for regressions and tail latency changes.</details>

Common mistakes to call out:

- Forgetting clause-level permissions (comments) when splitting queries
- Treating TTL alone as “good enough” and missing the need for event-driven freshness
- Deleting cache entries on every event (thrash) instead of marking stale and refreshing on demand
- Not protecting refresh with distributed locks (stampedes)

## 11. Key insights & reusable patterns

- **Split dynamic vs stable computation** to share cached work across users while preserving correctness.
- **Normalize inputs aggressively** when humans author the query language.
- **Replace invalidation storms with staleness marking** and refresh-on-read.
- **Serve stale to protect latency and capacity**, especially when refresh is slow.
- **Expose “change tokens” (versions)** so pollers can be cheap when nothing changes.

## 12. Common misconceptions

- “If a query is fast (33 ms), it can’t be a scaling problem.”  
  It can, because polling multiplies that cost by large factors.
- “A cache key is just the query string.”  
  Not when the language includes user and time functions and equivalent representations.
- “Event-driven invalidation always reduces load.”  
  Not if events are more frequent than reads; you can thrash.
- “Serving stale means the system is wrong.”  
  It means you’ve defined and bounded staleness to keep the system available and performant.

## 13. Revision cheat sheet

- **Problem**: JQL expands to complex SQL and is polled frequently, DB can’t scale vertically forever.
- **Iteration 1**: Read-through cache + event invalidation + TTL, fails due to per-user, temporal, equivalence.
- **Iteration 2**: JQL splitting (Stage 1 cached stable, Stage 2 per-user dynamic), handle comment permissions.
- **Iteration 3**: Stale-while-revalidate + per-JQL lock + async refresh via SQS, decouple invalidation and refresh.
- **Iteration 4 (JQS)**: Add per-user Stage 2 cache (TTL 5s) + version API + cap huge ID sets + coarse event matching via metadata.
- **Results**: 76.6% DBLoadPerUser reduction (queues) and ~4s p90 improvement.

## 14. Self-test questions

1. Why does JQL caching require user-aware design?
   <details><summary>Answer</summary>Because JQL can include user-dependent functions like `currentUser()` and must enforce per-user permissions. Two users can see different results for the same query text.</details>

2. What problem does normalization solve, and give one example from the post?
   <details><summary>Answer</summary>It improves cache hit rate by mapping equivalent queries to the same key. Example: `project = FOO` vs `project = 123`, or `assignee = matthew` vs `assignee in (matthew)`.</details>

3. What belongs in Stage 1 vs Stage 2, and why is ordering in Stage 2?
   <details><summary>Answer</summary>Stage 1 contains stable clauses. Stage 2 contains user and temporal clauses plus ordering because you can order by dynamic values (e.g., `ORDER BY sla`), so ordering must be evaluated per request.</details>

4. How does stale-while-revalidate change the user experience on a slow cache refresh?
   <details><summary>Answer</summary>Instead of blocking (and timing out) while a refresh takes ~30 seconds, the system returns the last cached result quickly and refreshes asynchronously.</details>

5. Why can “delete cache entry on event” be worse than marking stale?
   <details><summary>Answer</summary>If events are spammy, invalidation can happen more frequently than reads, causing churn and frequent expensive repopulation. Marking stale coalesces many events into fewer refreshes.</details>

6. What’s the purpose of the version API for pollers?
   <details><summary>Answer</summary>To let pollers detect whether results changed without executing Stage 2 queries or hydration work when nothing changed.</details>

7. What system limit forces JQS to cap Stage 1 result sizes?
   <details><summary>Answer</summary>The JDBC limit of 32767 values in a Postgres `IN (...)` clause (`Short.MAX_VALUE`).</details>

8. What metric did Atlassian use to measure DB load and why?
   <details><summary>Answer</summary>DBLoadPerUser, using query execution time as a proxy for DB load while incorporating per-user impact, to avoid averages hiding regressions for specific users.</details>

## ✅ Source coverage map

| Source section / point | What it says (1 line) | Where covered in this note |
|---|---|---|
| Intro | Jira Cloud DB scaling is hard, repetitive queries look cacheable but aren’t cached | 📰 intro; §2 |
| Intro | Horizontal scaling doesn’t extend to DB, some tenants at max AWS RDS size | 📰 intro; §2 |
| Intro | Options like read replicas exist but can be costly; prefer reducing DB load | 📰 intro; §7 |
| Context | Jira Cloud is mix of microservices + large monolith; each customer has Postgres DB | 📰 intro; §2 |
| Context | JQL backs boards, backlogs, queues, dashboards, and even issue load | 📰 intro |
| JQL recap | JQL similar to SQL WHERE and ORDER BY | 📰; Keywords `JQL` |
| JQL recap example | Example query with `currentUser()` and ordering by custom field | 📰; §4 running example (adapted) |
| JQL internals | Example becomes ~100 lines of SQL joining 26 tables | 📰 intro; §2 |
| JQL cost | For one customer, that JQL is 33 ms, cost is frequency and placement | 📰 intro; §2 |
| Queue polling | JSM queues poll every few seconds, creating high DB load and slowness | 📰; §6 |
| Consistency note | Jira and JQL mostly strongly consistent today; caches introduce eventual consistency | 📰; §1 prerequisite |
| Iteration 1 | Read-through cache with external cache layer, invalidation via TTL or events | 📰 iteration 1; §1 prerequisite |
| Iteration 1 | Prefer event-based invalidation + backup TTL due to event unreliability | 📰 iteration 1; §1 prerequisite |
| Iteration 1 benefits | Simple, familiar, explainable, close to strong consistency, safe fallback | 📰 iteration 1 |
| Iteration 1 blocker | JQL is per-user (currentUser, connect apps, permissions) | 📰 iteration 1; §5.2 |
| Iteration 1 blocker | JQL is temporal (`now()`, `sla`) | 📰 iteration 1; Keywords; §5.1 |
| Iteration 1 blocker | Equivalent JQL forms hurt cache hits | 📰 iteration 1; §1 normalization |
| Iteration 2 | “JQL Splitting” into Stage 1 (stable) and Stage 2 (dynamic + order) | 📰 iteration 2; §4; §5.1 |
| Iteration 2 details | Placeholder substitution, e.g. `currentUser()` → `assignee is not EMPTY` | 📰 iteration 2; §4 |
| Iteration 2 join | Stage 2 executes by prepending `key IN (stage1_results) AND ...` | 📰 iteration 2; §4 |
| Iteration 2 result | Fixes per-user, temporal, equivalence via parsing and normalization | 📰 iteration 2; §1; §5 |
| Permissions | Stage 1 without permissions, Stage 2 applies permissions per-user | 📰 iteration 2; §5.2 |
| Permissions edge | Comment-level permissions affect clause-level results, treat comment search in Stage 2 | 📰 iteration 2; §5.2 |
| Iteration 3 issue | Events spammy, invalidation sometimes higher than reads | 📰 iteration 3; §5.4 |
| Iteration 3 issue | Stage 1 miss population can be 30 seconds for a customer | 📰 iteration 3; §1 SWR; §5.5 |
| Iteration 3 issue | Cache miss blocks caller and is slow | 📰 iteration 3; §5.5 |
| Iteration 3 issue | Events can arrive during population and invalidate immediately | 📰 iteration 3; §5.4 |
| Iteration 3 fix | Per-JQL distributed lock to prevent multiple populations | 📰 iteration 3; §1 lock; §5.5 |
| Iteration 3 fix | Async refresh, serve stale to avoid timeouts and free threads | 📰 iteration 3; §5.5 |
| Iteration 3 fix | Use SQS to distribute/balance refresh load | 📰 iteration 3; diagram; §5.5 |
| Iteration 3 fix | Stale flag set by events, refresh triggered on next read | 📰 iteration 3; §5.4 |
| Iteration 4 issue | Stage 2 can still be expensive under high polling | 📰 iteration 4; §5.6 |
| Iteration 4 issue | JQL can return huge results, example ~40k issues | 📰 iteration 4; §5.8 |
| Iteration 4 issue | Need event matching across many fields and types | 📰 iteration 4; §5.4 |
| Iteration 4 issue | JQL can be Stage 2 only | 📰 iteration 4; §4; §5.6 |
| Stage 2 cache | Add per-user cache invalidated by events + short TTL, chose 5 seconds | 📰 iteration 4; §5.6 |
| Version API | Add API returning version representing current subscription state | 📰 iteration 4; §5.7 |
| `IN` limit | JDBC `IN` clause value limit is 32767 (`Short.MAX_VALUE`) | 📰 iteration 4; §5.8 |
| Cap decision | Choose a max Stage 1 size cap to avoid hacks and ramp scale gradually | 📰 iteration 4; §5.8 |
| Storage decision | Store issue IDs only, hydrate via other Jira service if needed | 📰 iteration 4; §5.8 |
| Event matching approach | Extract metadata (project, issueType, sprint, status), subscribe to subset of events, over-update but simpler | 📰 iteration 4; §5.4; §5.3 |
| Redis choice | Redis chosen for expiries and set operations | 📰 iteration 4; §7 |
| Subscription term | All cached values for a JQL are a “subscription” | 📰 iteration 4; Keywords |
| Measuring load | DB load measured via query execution time from calling code | 📰 measuring; §6 |
| Measuring caveat | Noisy neighbors can skew, but JQL is leading cause so metric still useful | 📰 measuring |
| Metric | DBLoadPerUser incorporates per-user impact | 📰 measuring; Keywords |
| Results | Rollout to JSM queues, cohort by DB load | 📰 results |
| Results number | 76.6% reduction in DBLoadPerUser (including staging/internal) | 📰 results; TL;DR |
| Results number | 81% p90 improvement, ~4 seconds, in REST APIs backing queues | 📰 results; TL;DR |
| Results claim | Peaks lower than previous troughs, no regressions overall | 📰 results |
| Next steps | Onboard boards, subset-polled experiences, consider push model, refine event matching | 📰 what’s next; §7 |

## References

- Atlassian Engineering blog: [Caching JQL search in Jira Cloud](https://www.atlassian.com/blog/atlassian-engineering/reducing-jql-database-load-with-caches)
