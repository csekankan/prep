# Scaling Bitbucket’s Database — Explained

> **Source:** [Scaling Bitbucket’s Database](https://www.atlassian.com/blog/atlassian-engineering/scaling-bitbuckets-database) · Atlassian · 2020-10-08  
> **Concept:** 05-databases-storage-and-caching  
> **Related sources used:** none  
> **Access notes:** Source text was provided from a local cache (first line contained the URL). Blog images/figures weren’t captured in the cache, so diagrams below are recreated from the text description (not pixel-identical).  
> **Reading time:** ~55 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

📄 From the source: Bitbucket has two core services, `gu-bb` and `gu-api`. They serve the Bitbucket website and the public REST API. They’re built with Django and together handle **millions of requests per hour**.

📄 From the source: Each request triggers **10+ database queries on average**. That query volume puts sustained pressure on Bitbucket’s database architecture, so the team focused on making the database layer scale better.

📄 From the source: Bitbucket uses **PostgreSQL** with **one primary (read-write) database** and **N read-only replicas**. This setup is a solid baseline: replicas can offload reads and also serve as failover targets.

📄 From the source: But in Bitbucket’s current setup, most traffic from `gu-bb` and `gu-api` is routed to the **primary** anyway. Developers *can* force replica usage in specific code paths, but that’s rarely done and doesn’t scale as a strategy.

📄 From the source: Routing is done at the **service level**, which means the replicas mostly help for failover, not for steady-state read scaling.

📄 From the source: The primary is “protected” from the full blast of client connections by **connection pooling**, but under peak load it still degrades because clients start **waiting for a connection from the pool**.

📄 From the source: The experiment described in the post aims to **move 80% of the load** (specifically, 80% of the traffic currently hitting the primary) onto replicas.

📄 From the source: The core idea is to route **all reads in a request** to a **replica** until the request performs a **write**. After the first write, the request (and anything after it) must use the **primary**.

📄 From the source: Why? To avoid a race condition where a user might not see data they just wrote (the classic “read-your-writes” guarantee). If a request writes to the primary but then reads from a lagging replica, it could miss the new data.

📄 From the source: Production traffic analysis suggested that **80%** of the primary’s load could be shifted to replicas using this “read-from-replica-until-write” approach.

📄 From the source: Replica selection is the tricky part. Replication is fast but **not instantaneous**, so replicas can lag. If you pick the “wrong” replica for a user, they can see stale data across requests.

📄 From the source: Example problem: a user creates a pull request, then navigates to the pull request list and doesn’t see it because the chosen replica hasn’t replayed that write yet.

📄 From the source: PostgreSQL replication is driven by the **write-ahead log (WAL)**. Each WAL position has a **log sequence number (LSN)**.

📄 From the source: The system records an LSN when a user performs a write. On a later request by the same user, it chooses a replica that has replayed WAL at least up to that LSN (so that replica has “caught up” from the user’s perspective).

📄 From the source: The blog shows code that computes a request’s “current LSN” with a query that returns:
- if the server is in recovery (a replica), `pg_last_xlog_replay_location()`
- else (the primary), `pg_current_xlog_location()`

📄 From the source: The blog also shows code to evaluate whether a replica is caught up relative to a user’s saved LSN. It checks either:
- the replica is no longer in recovery (promoted to primary), OR
- the difference between `pg_last_xlog_replay_location()` and the user LSN is \( \ge 0 \)

📄 From the source: This logic runs at the **routing layer**. That’s important: developers don’t need to change code paths to “use a replica”. Existing and new code automatically benefits.

📄 From the source: Django middleware is used to:
- save LSNs at the **end** of a user request
- look up the saved LSN at the **beginning** of a user request

📄 From the source: LSNs are stored in **Redis**, keyed by the user’s **Atlassian ID**, so routing decisions are per-user.

📄 From the source: Initially they used an existing, shared Redis cluster in their datacenter. But configuration and load needs pushed them to **ElastiCache** (Amazon-hosted Redis).

📄 From the source: Even though LSN values don’t take much space, they’re updated frequently, so **sharding** helps spread write load. The services connect via an **Envoy** proxy that pools connections from the application to the Redis cluster.

📄 From the source: They also store a **blacklist of replicas** in Redis. If a replica has operational issues, it’s blacklisted for a configurable time and routing avoids it.

📄 From the source: Tradeoffs:
- Added complexity and extra dependencies (Redis/ElastiCache and Envoy).
- Added latency: they must query ElastiCache and replicas. Their tolerable margin for this added logic was roughly **10 ms**.

📄 From the source: Results:
- They shifted the majority of traffic to replicas, keeping added latency close to **10 ms**.
- Their before/after snapshots (not included in the cached text) show reads moving from primarily the primary database to being spread across replicas.
- On a busy Wednesday, primary “rows fetched” reduced from **over 800,000** to **400,000**.

📄 From the source: Future work:
- The middleware that looks up LSNs is currently used primarily for authentication. Bitbucket supports many auth methods (and anonymous users), and not all flows are covered yet, so some traffic doesn’t benefit from replica routing.
- Other services still use the primary without LSN-based routing. They plan to predict effectiveness and expand the router to those services.
- Goal: get as close as possible to a “stress-free” primary database.

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| Bitbucket | Atlassian’s Git hosting product whose traffic growth is stressing its database layer. |
| `gu-bb` | One of Bitbucket’s core Django services serving the Bitbucket website (UI). |
| `gu-api` | One of Bitbucket’s core Django services serving Bitbucket’s public REST API. |
| Django | Python web framework used by `gu-bb`/`gu-api`, providing middleware hooks around each request. |
| PostgreSQL primary | The single read-write database instance that accepts writes and is the authoritative source of truth. |
| Read replica | A PostgreSQL instance that replays WAL from the primary and serves read-only traffic. |
| Service-level routing | Routing decisions made by the application/service layer, not by a database proxy, so code needs a mechanism to choose primary vs replica. |
| Connection pool | A bounded pool of DB connections shared across threads/processes, preventing unbounded connections but causing waits under load. |
| Peak-hour pool wait | The symptom described: clients block waiting for a pooled connection to the primary, increasing latency. |
| Read-after-write (read-your-writes) | Consistency property where after a user writes data, subsequent reads by that user should see the write. |
| Race condition (stale read) | If reads go to a lagging replica after a write, the user might not see their own new data. |
| Replication lag | Delay between a write on the primary and that write being replayed on a replica. |
| WAL (Write-Ahead Log) | PostgreSQL’s sequential log of changes used for crash recovery and replication. |
| LSN (Log Sequence Number) | A pointer into WAL (a position). “Replica caught up” means its replay LSN has reached a target LSN. |
| `pg_is_in_recovery()` | PostgreSQL function that returns true on a replica (in recovery mode) and false on a primary. |
| `pg_current_xlog_location()` | Function used in the blog to get the primary’s current WAL write position (older function name). |
| `pg_last_xlog_replay_location()` | Function used in the blog to get a replica’s last replayed WAL position (older function name). |
| `pg_xlog_location_diff()` | Function used in the blog to compare two LSN positions by computing a difference. |
| Request-scoped routing | The rule “reads go to replica until the first write, then primary for the rest of the request.” |
| Per-user routing | Choosing a replica based on the user’s last-seen LSN, stored under their Atlassian ID. |
| Database router | The component that decides, for each DB operation, which connection (primary vs which replica) to use. |
| Middleware | Django hook that runs at request start/end, used here to read/write the user’s LSN in Redis. |
| Redis | In-memory key-value store used to store per-user LSN and a replica blacklist. |
| ElastiCache | Amazon-managed Redis used after a shared on-prem Redis cluster couldn’t meet needs. |
| Sharding (Redis) | Splitting Redis data across multiple nodes to distribute write load from frequent LSN updates. |
| Envoy | Proxy used to pool connections from application services to Redis, reducing connection overhead. |
| Replica blacklist | A Redis-stored list of replicas to avoid temporarily when they show operational errors. |
| Timeout (LSN query) | A protective limit around replica “caught up?” checks to prevent slow replicas from stalling routing. |
| Failover promotion | Case where a replica becomes primary; the code treats “not in recovery” as acceptable. |
| Rows fetched metric | A database metric the blog used to show reduced read load on the primary (800k → 400k). |

## TL;DR (5 bullets max)

- **Bitbucket’s primary Postgres was overloaded** because almost all reads from `gu-bb`/`gu-api` hit the primary, causing connection pool waits at peak.  
- **Atlassian routed reads to replicas “until the first write” per request**, then pinned the rest of that request to the primary to avoid intra-request stale reads.  
- **They extended the guarantee across requests** by storing each user’s last write **LSN** in Redis and only using replicas caught up to that LSN.  
- **This shifted the majority of reads off the primary** with ~**10 ms** added routing/verification latency and extra operational dependencies (ElastiCache + Envoy).  
- **Observed primary load improvements** included “rows fetched” dropping from **>800,000 to 400,000** on a busy Wednesday.  

## 1. Prerequisites — concepts you need first

### 1.1 PostgreSQL primary + read replicas (physical replication)

**What it is:** One primary accepts writes and produces WAL. Replicas stream WAL and replay it to converge to the primary’s state.

**Why it matters here:** The whole strategy is “send reads to replicas,” but replicas can be behind. Understanding WAL replay lag is necessary to reason about correctness.

**How it works (tiny example):**
- Primary commits: `INSERT pull_request(id=123)`
- WAL sequence: `… -> LSN=16/B3A0 -> LSN=16/B3F8`
- Replica has replayed only up to `16/B3D0`
- A read on that replica might not show PR `123` yet, even though the primary already does.

### 1.2 WAL and LSN (what “caught up” really means)

**What it is:** WAL is a byte stream of changes. An LSN is a “byte offset-ish” pointer into that stream. Replicas advance a “replay LSN” as they apply WAL.

**Why it matters here:** Atlassian’s router stores the user’s last-seen LSN and checks each replica’s replay LSN against it to avoid stale reads for that user.

**How it works (worked example you can follow):**

LSNs in Postgres are often shown as strings like `16/B3F8` (two hex numbers separated by `/`). You don’t need to interpret the hex to use them—you only need to compare order.

💭 Assumption / hypothetical: Suppose Alicia’s PR write commits at `user_lsn = "16/B3F8"` on the primary.

Now consider two replicas:

- Replica A has replayed to `"16/B3D0"` (slightly behind)
- Replica B has replayed to `"16/B410"` (slightly ahead)

The blog’s check uses `pg_xlog_location_diff(replay_lsn, user_lsn) >= 0`. Conceptually:

```sql
-- On Replica A (hypothetical outputs shown)
SELECT pg_xlog_location_diff('16/B3D0', '16/B3F8');  -- returns -40  (behind)

-- On Replica B
SELECT pg_xlog_location_diff('16/B410', '16/B3F8');  -- returns +24  (caught up)
```

So:
- Replica A is **not** safe for Alicia’s next reads (it may not include PR-123).
- Replica B **is** safe (it has replayed past the LSN where the write landed).

### 1.3 Read-your-writes consistency across requests

**What it is:** After a user writes, later reads by that user should reflect that write (even if served by replicas).

**Why it matters here:** The blog’s motivating bug is “create pull request, then list page doesn’t show it” because the list page read went to a lagging replica.

**How it works (worked request timeline with concrete data):**

| Step | HTTP request | DB action | Which DB should serve it | What Alicia sees |
|---|---|---|---|---|
| 1 | `POST /pull-requests` | Write PR row `id=123` | **Primary** (writes must) | PR created successfully |
| 2 | (end of step 1) | Save commit position | Redis stores `lsn:A-42 = 16/B3F8` | (no UI change) |
| 3 | `GET /pull-requests` | Read list of PRs | **Replica caught up to 16/B3F8** | PR-123 appears in list |

What goes wrong without the LSN rule:
- Step 3 hits a lagging replica whose replay LSN is `< 16/B3F8`.
- That replica’s list query returns “all PRs except PR-123”.
- From Alicia’s point of view, Bitbucket “lost” her PR for a moment.

What the fix guarantees:
- By selecting a replica with replay LSN `>= 16/B3F8`, the read in step 3 must include the write from step 1 (read-your-writes).

### 1.4 Request lifecycle + middleware (where to hook routing state)

**What it is:** Middleware runs at request start/end (and sometimes around response handling), so you can attach per-request context (user id, routing state) without rewriting every handler.

**Why it matters here:** Atlassian uses middleware to load the user’s saved LSN at request start and update it at request end.

**How it works (tiny sketch):**
```
request start -> auth middleware -> (now have Atlassian ID) -> load user_lsn from Redis
             -> handlers do DB work (router decides primary/replica)
request end   -> if writes happened -> compute current_lsn -> store to Redis
```

### 1.5 Connection pooling vs overload (why replicas help)

**What it is:** A pool caps concurrent DB connections. Under heavy traffic, requests queue waiting for a pooled connection, increasing latency even before the DB is CPU-bound.

**Why it matters here:** Bitbucket’s primary degraded at peak because clients waited for pool connections. Moving reads to replicas reduces contention on the primary pool.

**How it works (worked queueing example):**

💭 Assumption / hypothetical:
- Primary pool size \(C = 200\) connections.
- Average request executes \(Q = 10\) queries (📄 From the source: 10+).
- Each query holds a DB connection for \(t_q = 5\) ms on average (just to make the math concrete).

Then average DB-connection time per request is:
\[
t_{req} = Q \times t_q = 10 \times 5\text{ ms} = 50\text{ ms}
\]

If every request needs the primary pool for its reads, the rough sustainable throughput before queueing explodes is:
\[
R_{max} \approx \frac{C}{t_{req}} = \frac{200}{0.05} = 4000\ \text{req/s}
\]

If you can move 80% of primary read load to replicas (📄 From the source: 80%), you reduce the fraction of requests competing for those 200 connections, which:
- reduces the probability of hitting “pool empty”
- reduces time spent waiting for a connection
- improves tail latency at peak

Even if the DB itself isn’t maxed out, connection pool contention alone can become the user-visible bottleneck—exactly the symptom the blog describes.

### 1.6 Redis (ElastiCache) as a low-latency state store

**What it is:** Redis is a fast in-memory key-value store. ElastiCache is AWS-managed Redis.

**Why it matters here:** The router needs a per-user “last write LSN” that is fast to read/write on every request. Redis fits this pattern.

**How it works (tiny key example):**
- Key: `lsn:<atlassian_id>` → Value: `16/B3F8` (string LSN)
- Update at request end, read at next request start.

## 2. The problem

- **Context and requirements**
  - 📄 From the source: `gu-bb` and `gu-api` serve millions of requests per hour, with **10+ queries per request**.
  - 📄 From the source: PostgreSQL has **one primary** and **N replicas**.
  - 📄 From the source: The system should use replicas for scaling, not only failover.

- **Previous architecture (and why it broke)**
  - 📄 From the source: Requests were routed **almost entirely to the primary**.
  - 📄 From the source: Developers could manually force replica usage, but it was rarely done and not scalable.
  - 📄 From the source: Connection pooling protected the primary from runaway connections, but at peak hours latency rose due to **pool waits**.

- **What “good” looks like**
  - 📄 From the source: Shift **80% of the load** that currently hits the primary onto replicas.
  - 📄 From the source: Keep added latency within ~**10 ms**.
  - 📄 From the source: Avoid correctness bugs from stale reads due to replication lag, especially “read-your-writes”.

## 3. The solution at a glance

```mermaid
flowchart LR
  U["User (browser, Git client, REST client)"] --> S["Bitbucket services<br/>gu-bb / gu-api (Django)"]

  S --> M["Django middleware<br/>load/store per-user LSN"]
  M <--> R["Redis (ElastiCache)<br/>keys: lsn:<id>, blacklist"]
  S --> E["Envoy proxy<br/>Redis connection pooling"]
  E <--> R

  S --> DR["DB router<br/>read->replica, write->primary<br/>replica must be caught up to user LSN"]

  DR --> P["PostgreSQL primary<br/>(read-write)"]
  DR --> R1["Replica 1<br/>(read-only)"]
  DR --> R2["Replica 2<br/>(read-only)"]
  DR --> RN["Replica N<br/>(read-only)"]

  P -->|"WAL stream (async)"| R1
  P -->|"WAL stream (async)"| R2
  P -->|"WAL stream (async)"| RN
```

In simple terms: **remember the user’s last write position (LSN)**, then **only read from replicas that have replayed up to that position**, and **pin to primary after any write in a request**.

## 4. How it works — step by step

### Running example (concrete)

We’ll trace one user, **Alicia** (Atlassian ID `A-42`), doing:

1. Create pull request `PR-123`
2. Immediately load the pull request list page

Assume replicas have small but non-zero lag.

### Step-by-step flow (numbered)

1. **Request start:** `GET /repo/...` hits `gu-bb` (Django).
2. **Middleware authenticates** Alicia, learns Atlassian ID `A-42`.
3. **Middleware loads** `user_lsn = Redis.get("lsn:A-42")` (if missing, treat as “no constraint”).
4. **Router selects a replica** for reads by evaluating replicas in parallel/sequence:
   - skip any replica in `blacklist`
   - prefer replicas where `replica_replay_lsn >= user_lsn`
5. **Reads execute on the chosen replica** until the request performs a write.
6. **Alicia submits PR create:** `POST /pull-requests`:
   - Router sends the write transaction to the **primary**.
   - After the write, the router pins any remaining DB operations in that request to the **primary**.
7. **Request end:** middleware computes the “current LSN” from the DB and writes it:
   - `Redis.set("lsn:A-42", <lsn_string>)`
8. **Next request begins:** `GET /pull-requests`:
   - Middleware loads `lsn:A-42` (the write’s LSN from step 7).
   - Router selects a replica that has replayed at least that LSN.
9. **Result:** The pull request list includes `PR-123` even if some replicas are behind, because the chosen replica is caught up for this user.

### Sequence diagram (requests + routing decisions)

```mermaid
sequenceDiagram
  participant C as Client (Alicia)
  participant A as gu-bb / gu-api (Django)
  participant MW as Middleware (LSN)
  participant RR as Redis (ElastiCache)
  participant RT as DB Router
  participant PR as Postgres Primary
  participant RP as Postgres Replica

  C->>A: POST /pull-requests (create PR-123)
  A->>MW: request start, authenticate user
  MW->>RR: GET lsn:A-42
  RR-->>MW: null (first time)
  MW-->>RT: user_lsn = none
  RT->>PR: WRITE PR-123 (transaction)
  PR-->>RT: commit ok
  RT-->>A: write result
  A->>MW: request end
  MW->>PR: SELECT current LSN
  PR-->>MW: LSN=16/B3F8
  MW->>RR: SET lsn:A-42 = 16/B3F8
  RR-->>MW: ok
  MW-->>A: response
  A-->>C: 201 Created

  C->>A: GET /pull-requests (list)
  A->>MW: request start, authenticate user
  MW->>RR: GET lsn:A-42
  RR-->>MW: 16/B3F8
  MW-->>RT: user_lsn=16/B3F8
  RT->>RP: check caught up? (replay LSN >= user_lsn)
  RP-->>RT: true
  RT->>RP: READ list pull requests
  RP-->>RT: includes PR-123
  RT-->>A: result
  A-->>C: 200 OK
```

## 5. Deep dive — internals

### 5.1 Why “reads to replicas until a write” is the easy part

In simple terms: within a single request, it’s straightforward to enforce “read from replica until first write, then primary” because you can keep per-request state.

📄 From the source: The rule is:
- route all reads in a request to a replica until a write happens
- after a write, everything goes to primary

🧠 Engineering knowledge: This prevents **intra-request** anomalies such as:
- `INSERT ...; SELECT ...` in one request reading from a lagging replica and missing the inserted row.

Concrete per-request state (toy pseudocode):
```python
state = {"has_written": False}

def execute(sql):
    if is_write(sql):
        state["has_written"] = True
        return primary.execute(sql)
    else:
        return primary.execute(sql) if state["has_written"] else replica.execute(sql)
```

What it does *not* solve is **inter-request** consistency (request 1 writes, request 2 reads), which is why the LSN mechanism exists.

### 5.2 WAL + LSN: the core correctness mechanism

In simple terms: WAL is the ledger of changes; LSN is the bookmark. “Replica caught up” means its bookmark passed your bookmark.

📄 From the source: Postgres provides WAL and LSNs, and the router saves the LSN after writes.

🧠 Engineering knowledge: In Postgres streaming replication, replicas apply WAL in order. If a replica’s replay LSN is \(<\) your saved LSN, the replica’s state is missing some committed changes that happened before/at your write.

Recreated diagram (LSN timeline view):
```mermaid
flowchart LR
  subgraph Primary["Primary WAL positions (monotonic)"]
    P0["..."] --> P1["LSN 1040"] --> P2["LSN 1050<br/>(Alicia writes PR-123)"] --> P3["LSN 1065"] --> P4["..."]
  end

  subgraph ReplicaA["Replica A replay"]
    A0["..."] --> A1["LSN 1040"] --> A2["LSN 1045"] --> A3["(not yet 1050)"]
  end

  subgraph ReplicaB["Replica B replay"]
    B0["..."] --> B1["LSN 1040"] --> B2["LSN 1055"] --> B3["LSN 1065"]
  end

  P2 -. user_lsn=1050 .-> A3
  P2 -. user_lsn=1050 .-> B2
```

Interpretation:
- Replica A is unsafe for Alicia right after she writes at LSN 1050.
- Replica B is safe.

### 5.3 Capturing the “current LSN” at request end (source code)

In simple terms: after a request finishes, ask the DB “what WAL position am I at?” and store it as the user’s new minimum read position.

📄 From the source: The blog shows a method that queries Postgres and returns the current location depending on whether the DB is in recovery:

```python
def _current_db_lsn(cls):
    ...
    cursor.execute(
        'SELECT '
        '  CASE '
        '    WHEN pg_is_in_recovery() '
        '    THEN pg_last_xlog_replay_location() :: VARCHAR'
        '    ELSE pg_current_xlog_location() :: VARCHAR'
        '  END')
    return cursor.fetchone()[0]
```

🧠 Engineering knowledge:
- This query works on both primary and replicas, returning an LSN string.
- Function names in the blog (`*_xlog_*`) reflect older Postgres naming; newer versions use `*_wal_*` equivalents. The *idea* remains: fetch current write LSN on primary, replay LSN on replica.

Worked example (what gets stored):
- Request included a write, committing at `LSN=16/B3F8` (string).
- Store: `Redis.set("lsn:A-42", "16/B3F8")`.

### 5.4 Evaluating whether a replica is caught up (source code)

In simple terms: ask a replica “have you replayed up to at least this LSN?” with a small SQL query under a timeout.

📄 From the source: The blog shows code that runs a query to decide if a replica is up to date or promoted to master:

```python
def caught_up(self, replica, user_lsn, lsn_manager):
    """Check to see if given replica is up to date or promoted to
    master."""
    query = dedent("""
        SELECT NOT pg_is_in_recovery()
                  OR pg_xlog_location_diff(
                    pg_last_xlog_replay_location(),
                    '%s') >= 0
          AS result
    """ % user_lsn)
    try:
        with timeout(
            settings.DATABASE_LSN_QUERY_TIMEOUT_SEC, ReplicaTimeoutError):
            cursor = connections[replica].cursor()
            cursor.execute(query)
            return cursor.fetchone()[0]
    except ...
```

Interpretation:
- `NOT pg_is_in_recovery()` covers the “replica was promoted” case.
- `pg_xlog_location_diff(replay_lsn, user_lsn) >= 0` means \(replay\_lsn \ge user\_lsn\).
- The timeout prevents slow replicas from hanging routing.

Recreated decision table:

| Condition | Meaning | Router decision |
|---|---|---|
| `NOT pg_is_in_recovery()` | Node is primary (or promoted), so it has all writes | Safe to read |
| `replay_lsn >= user_lsn` | Replica has replayed at least the user’s last write | Safe to read |
| `replay_lsn < user_lsn` | Replica is behind the user’s last write | Do not use for this user |
| Timeout/error | Replica might be unhealthy/slow | Avoid + optionally blacklist |

### 5.5 Where the routing lives (and why developers don’t touch it)

In simple terms: by putting the logic in a shared routing layer, every DB call automatically benefits without per-endpoint changes.

📄 From the source: The approach is executed at the routing level so most reads across all requests go to replicas, and there’s no extra work for developers.

🧠 Engineering knowledge: In Django, this often maps to a “database router” + connection wrapper pattern:
- intercept connection selection
- choose connection alias (primary vs replica)
- keep request-local state (written/not, chosen replica)

Recreated component boundaries:
```mermaid
flowchart TD
  subgraph App["Django app process"]
    H["Request handler code"] --> ORM["Django ORM"]
    ORM --> RT["Routing layer<br/>select DB connection"]
    RT --> DB["DB driver connections<br/>(primary + replicas)"]
  end
```

### 5.6 Redis/ElastiCache as the LSN store (and why sharding mattered)

In simple terms: Redis holds tiny per-user state, but it’s updated very frequently, so throughput (writes/sec) matters more than storage size.

📄 From the source: They store LSNs in Redis keyed by Atlassian ID. They moved from a shared on-prem Redis cluster to AWS ElastiCache. Even though LSNs don’t use much storage, they update them frequently, and sharding helps spread write load.

🧠 Engineering knowledge: The LSN write rate is proportional to request rate for authenticated users:
- each authenticated request might read 1 key
- each request that performs writes might write 1 key

Recreated key schema (minimal):

| Key | Value | Access pattern |
|---|---|---|
| `lsn:<atlassian_id>` | latest LSN string for that user | GET at request start, SET at request end |
| `replica:blacklist` | set/map of replica IDs with expiry | read during replica choice, update on errors |

### 5.7 Envoy: why a proxy helps for Redis connection pooling

In simple terms: Envoy reduces the number of direct Redis connections by pooling multiplexed connections from many app workers.

📄 From the source: They use a proxy called Envoy to pool connections from services to the ElastiCache cluster.

🧠 Engineering knowledge: In high-QPS services, directly connecting every app process/thread to Redis can cause:
- many TCP connections
- many TLS sessions (if enabled)
- uneven load spikes on Redis

Recreated connection pooling picture:
```mermaid
flowchart LR
  subgraph AppFleet["gu-bb + gu-api fleet"]
    A1["App worker 1"] --> EV["Envoy (pool)"]
    A2["App worker 2"] --> EV
    A3["App worker 3"] --> EV
  end
  EV --> RC["Redis cluster (sharded)"]
```

### 5.8 Replica blacklist: routing around operational issues

In simple terms: when a replica is misbehaving, temporarily stop sending it traffic, then retry later.

📄 From the source: They store a blacklist of replicas to catch operational errors and blacklist them for a configurable time, routing around to others.

Worked example flow:
1. Router pings Replica 2 to check caught-up status.
2. Replica 2 times out (or errors).
3. Router writes `Replica2` into blacklist with expiry (e.g., 💭 60 seconds).
4. Subsequent requests skip Replica 2 until expiry.

Recreated logic (ASCII):
```
replicas = [r1, r2, r3]
blacklist = Redis.get("replica:blacklist")

for r in replicas:
  if r in blacklist: continue
  if caught_up(r, user_lsn): return r
return primary  # safe fallback (more load)
```

## 6. Scaling & performance math

📄 From the source: Two key inputs:
- Traffic volume is **millions of requests per hour**
- **10+ DB queries per request** on average

Let:
- \(R\) = requests/sec across `gu-bb` + `gu-api`
- \(Q\) = avg queries/request (≥ 10)
- \(QPS_{db}\) = total DB queries/sec generated by these services

Then:
\[
QPS_{db} = R \times Q
\]

Example scale framing (clearly hypothetical):
- 💭 Assumption / hypothetical: \(R = 1{,}000\) req/s (≈ 3.6M req/hour)
- 📄 From the source: \(Q \approx 10\)
- Then \(QPS_{db} \approx 10{,}000\) DB queries/sec

### What “move 80% of the load” means for the primary

📄 From the source: Their analysis showed **80%** of the traffic currently hitting the primary can be moved to replicas.

Model it as:
- \(f = 0.8\) movable fraction of primary traffic (from the source)
- \(QPS_{primary, before}\) = queries/sec hitting primary before
- \(QPS_{primary, after} \approx (1-f)\times QPS_{primary, before}\) for reads, plus all writes

Even without exact write ratios, the key effect is **connection pool relief**:
- fewer read queries contending for primary connections
- shorter pool wait time

### Latency budget for routing correctness checks

📄 From the source: The added routing logic queries ElastiCache and replicas. Their tolerable margin was roughly **10 ms**, and they kept added latency close to that.

You can think of routing overhead per request as:
\[
T_{overhead} \approx T_{redis} + T_{replica\_lsn\_check}
\]

Where:
- \(T_{redis}\) = Redis GET/SET time through Envoy
- \(T_{replica\_lsn\_check}\) = time to run `caught_up()` SQL on one or more replicas

This is a classic tradeoff: **pay small latency** to **avoid large primary contention** and enable scale-out reads.

### What changes at 10× / 100×

- **10× traffic:** If you keep routing reads to the primary, pool waits explode. If you shift reads, you can add replicas horizontally *until* you hit new bottlenecks (replica CPU, WAL apply rate, Redis throughput).
- **100× traffic:** You start caring about:
  - WAL generation and replay throughput (replicas must keep up)
  - hot partitions / hot rows (some reads are not evenly distributable)
  - Redis scaling (more shards, stronger client-side batching, or different state strategy)
  - longer-tail failures (some replicas lag far behind more often)

## 7. Design decisions & alternatives

📄 From the source: Atlassian chose per-user LSN tracking + replica selection, accepted ~10 ms overhead, and added dependencies (Envoy + ElastiCache).

Alternative approaches (engineering knowledge) compared:

| Approach | How it ensures read-your-writes | Pros | Cons / why not |
|---|---|---|---|
| **Always read from primary** | Trivial | Simple, strongest consistency | Doesn’t scale reads, causes pool waits (the original problem) |
| **Time-based stickiness** | After write, read from primary for \(X\) seconds | Simple, no replica LSN checks | Needs careful \(X\), can still be wrong under lag spikes, pushes more load to primary |
| **Session pinning to a replica** | Pick one replica per user session | Stable experience, fewer checks | Still stale if that replica lags, and lag varies across replicas |
| **Synchronous replication** | Commit waits for replica(s) to ack | Stronger consistency on replicas | Higher write latency, operational complexity, may reduce availability |
| **DB proxy read/write split** | Proxy routes queries by type | Centralized, transparent to apps | Still needs “read-your-writes” mechanism under lag; proxy becomes critical path |
| **Logical replication + read models** | Build read-optimized stores | Great read scaling | Larger redesign, eventual consistency complexity |
| **Application caching** | Cache derived views | Very fast reads | Cache invalidation complexity, doesn’t solve all query types |

Why LSN-based per-user routing is compelling (in this context):
- It targets the **exact correctness problem** (stale reads due to lag).
- It preserves horizontal read scaling (use many replicas).
- It’s **transparent** to most application code.

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| Redis/ElastiCache unavailable | Redis client errors, Envoy stats, increased fallbacks | Router can’t load/store user LSN; may route more to primary (safe fallback) | Fail open to primary, restore Redis, degrade features | Multi-AZ Redis, circuit breakers, connection pooling, SLOs |
| Envoy proxy overload | Envoy queue/latency metrics | Higher request latency (extra 10 ms may become 50+ ms) | Scale Envoy, tune pools/timeouts | Capacity planning, autoscaling, load tests |
| A replica is down | Connection failures | Reduced read capacity, more load on remaining replicas/primary | Remove from rotation, promote/replace | Health checks, auto-replacement, blacklisting |
| A replica is very lagged | `caught_up()` returns false frequently | More reads fall back to primary, reduces benefit | Wait for catch-up, rebalance WAL replay | Monitor lag, provision replica resources, tune WAL sender/receiver |
| LSN check query times out | Timeout exceptions | Router may avoid that replica and/or fall back to primary | Blacklist replica temporarily | Tight timeouts, replica health monitoring |
| Wrong user identity (auth gaps) | Missing Atlassian ID path | Some traffic can’t use per-user LSN | Those requests keep using primary or weaker routing | Extend middleware to all auth methods (source future work) |
| Anonymous users | No Atlassian ID | No per-user LSN guarantee | Route reads without per-user constraint, or to primary for sensitive flows | Define policy for anonymous flows (future work) |
| Replica promotion event | `pg_is_in_recovery()` flips | Routing must handle role change | Code already treats “not in recovery” as safe | Robust service discovery, role-aware routing |

Operational note (from source + engineering knowledge): This design adds new “critical path dependencies” (Redis + Envoy). It’s common to make them **soft dependencies** by falling back to primary when they fail, trading cost/scale for correctness and availability.

## 9. Critical evaluation

**Strengths**
- 📄 From the source: Moves most reads to replicas and reduces primary load (“rows fetched” halves).
- 🧠 Engineering knowledge: Per-user LSN tracking is a precise fix for read-your-writes under async replication without forcing primary reads globally.
- 📄 From the source: Transparent to developers because it’s in the routing layer.

**Weaknesses / risks**
- 📄 From the source: Added dependencies and operational overhead (Envoy + ElastiCache).
- 🧠 Engineering knowledge: Added correctness surface area:
  - what counts as “user identity” for shared devices / multiple sessions
  - long-running requests with multiple writes
  - background jobs not tied to a request lifecycle
- 🧠 Engineering knowledge: Added latency sensitivity: if `caught_up()` must probe multiple replicas, tail latency can increase.

**Hidden assumptions**
- 🧠 Engineering knowledge: WAL replay is “fast enough” most of the time, so a caught-up replica exists. Under heavy write bursts, all replicas may lag and you fall back to primary.
- 🧠 Engineering knowledge: Storing only “last write LSN” is sufficient for the needed guarantee (read-your-writes). It doesn’t guarantee monotonic reads across devices unless the same user key is used consistently.

**Potential improvements**
- 🧠 Engineering knowledge: Replica selection optimization (reduce probes):
  - maintain a periodically refreshed “replica replay LSN” map in memory
  - choose the best candidate first rather than probing many replicas
- 🧠 Engineering knowledge: Expand identity handling (aligns with source future work):
  - anonymous flows: choose a consistent policy (e.g., primary for write-adjacent pages)
  - alternate auth methods: ensure Atlassian ID is available early enough

## 10. Interview angle (Staff / Principal)

### How to present this design in an interview

Frame it as a classic “scale reads without breaking correctness” problem:
- Start with symptoms: primary pool contention and peak-hour latency.
- State constraints: async replica lag, must preserve read-your-writes.
- Propose solution: per-request routing + per-user LSN guardrails.
- Call out tradeoffs: extra dependencies + ~10 ms overhead.
- Show outcome: major load shift and primary metric improvement (800k → 400k rows fetched).

### Follow-up questions (with model answers)

**Q1: Why do we need per-user LSN? Why not just pick any replica?**  
Answer: Because replication lag means a replica may not have applied the user’s most recent write. Per-user LSN provides a minimal correctness constraint: only use replicas whose replay position is at least the user’s last write.

**Q2: Why “reads to replica until a write” within a request?**  
Answer: It enforces read-your-writes within a single request automatically. After a write, any subsequent reads must come from the primary to avoid reading from a lagging replica mid-request.

**Q3: What do you do if no replica is caught up?**  
Answer: Fall back to primary for that request/user. It’s safe (correct), but reduces scaling benefits temporarily. In practice you’d monitor how often this happens and whether it indicates lag issues.

**Q4: How do you avoid probing all replicas and adding too much latency?**  
Answer: Use timeouts and blacklisting (as in the source), and optimize selection by tracking replica replay positions out-of-band so you choose likely-caught-up replicas first.

**Q5: What new failure modes did you introduce?**  
Answer: Redis/Envoy becoming part of the request critical path, plus routing bugs. You mitigate by making Redis best-effort (fail open to primary), adding circuit breakers/timeouts, and testing routing invariants.

**Q6: How would you validate correctness and performance?**  
Answer: Correctness via targeted tests (write then read patterns under injected lag), canaries, and metrics like stale-read error rates. Performance via p95/p99 latency comparisons and primary pool wait/rows fetched metrics (as in the blog).

### Common mistakes

- Treating “read replicas exist” as equivalent to “read scaling is solved” without handling lag-induced stale reads.
- Solving correctness by always reading from primary after any write for *all* users (overly conservative) rather than per-user constraints.
- Adding routing checks without strict timeouts, causing tail-latency regressions.

## 11. Key insights & reusable patterns

- **Read scaling is mostly a correctness problem**, not a mechanics problem. Replicas help only if you can bound staleness for user-visible flows.
- **Per-user causal consistency** can be approximated with a “last write position” token (LSN) stored in a fast key-value store.
- **Request-scoped state** (“has written”) is a powerful, low-effort way to prevent intra-request anomalies.
- **Operational safeguards** (timeouts, blacklists, fallbacks) turn correctness checks into production-ready systems.

## 12. Common misconceptions

- **“Async replication is basically instant.”** It’s often fast, but not guaranteed, and correctness must handle the tail.
- **“If we send reads to replicas, the primary stops being a bottleneck.”** Writes still go to primary, and under lag spikes many reads may fall back to primary.
- **“Redis storage is the challenge.”** Here the challenge is **update frequency and throughput**, not value size.
- **“This guarantees global consistency.”** It’s per-user read-your-writes. It doesn’t automatically provide cross-user strong consistency.

## 13. Revision cheat sheet

- **Goal:** move ~80% of primary read load to replicas without stale reads.  
- **Within a request:** read from replica until first write, then primary.  
- **Across requests:** store user’s last write LSN in Redis keyed by Atlassian ID.  
- **Replica choice:** pick a replica where replay LSN ≥ user LSN (or not in recovery).  
- **Safety knobs:** timeouts + replica blacklist + fallback to primary.  
- **Tradeoff:** +~10 ms overhead and new dependencies (ElastiCache + Envoy).  
- **Result metric:** primary rows fetched \(>800k \rightarrow 400k\) (busy Wednesday).  

## 14. Self-test questions

<details><summary>1) Why does “read/write split” break without extra logic under async replication?</summary>
Because replicas can lag behind the primary, so a read routed to a replica may not reflect the most recent writes, causing user-visible stale reads.</details>

<details><summary>2) What’s the difference between “read from replica until a write” and “per-user LSN routing”?</summary>
The first prevents stale reads within a single request by pinning post-write operations to the primary. The second extends the guarantee across multiple requests by ensuring chosen replicas are caught up to the user’s last write.</details>

<details><summary>3) What does it mean for a replica to be “caught up” to a user LSN?</summary>
It means the replica’s WAL replay position (replay LSN) is at least the user’s stored LSN, so the replica has applied all changes up to and including the user’s last write.</details>

<details><summary>4) Why store LSN keyed by Atlassian ID?</summary>
It provides a stable per-user key so all that user’s requests share the same “minimum safe read position,” enabling per-user read-your-writes behavior.</details>

<details><summary>5) Why are timeouts essential around the replica LSN check?</summary>
Because if a replica is slow or unhealthy, waiting for the check can add unbounded latency to user requests. A timeout bounds tail latency and lets routing skip bad replicas.</details>

<details><summary>6) What is the “safe fallback” if the router can’t find a caught-up replica?</summary>
Route reads to the primary for that request/user. It’s correct (no staleness), but increases primary load temporarily.</details>

<details><summary>7) What is the main operational cost of this design?</summary>
Introducing and operating additional dependencies in the request path (Redis/ElastiCache and Envoy), plus monitoring/maintaining replica health and lag.</details>

## ✅ Source coverage map

| Source section / point | What it says (1 line) | Where covered in this note |
|---|---|---|
| Title | Scaling Bitbucket’s Database | Title + 📰 retelling |
| Date / context | Published Oct 8, 2020, “How We Build” | Header + 📰 retelling |
| Core services | `gu-bb` and `gu-api` serve website + public REST API | 📰 + Keywords |
| Request volume | Millions of requests per hour | 📰 + §6 math |
| Query volume | 10+ DB queries per request | 📰 + §6 math |
| Baseline DB architecture | PostgreSQL with 1 primary + N read-only replicas | 📰 + Keywords + §1.1 |
| Current routing | Traffic routed almost entirely to primary | 📰 + §2 |
| Manual replica forcing | Developers can force replicas but rarely used | 📰 + §2 |
| Service-level routing | Routing done at service level, replicas mostly for failover | 📰 + Keywords + §2 |
| Connection pooling symptom | Peak performance degrades as clients wait for pool connections | 📰 + §1.5 + §2 |
| Goal | Route reads to replica until a write, then primary | 📰 + §4 + §5.1 |
| Motivation | Avoid race where user can’t see data they just wrote | 📰 + §1.3 + §4 |
| Load shift estimate | 80% of primary traffic can move to replicas | 📰 + §2 + §6 |
| Replica choice problem | Replication fast but not instant, stale reads possible | 📰 + §1.2 + §5.2 |
| PR example | Create PR then list page doesn’t show it due to lag | 📰 + §4 running example |
| WAL + LSN | Postgres WAL has LSN; save LSN on write | 📰 + §1.2 + §5.2 |
| Code: current LSN query | Query selects replay LSN if in recovery else current LSN | §5.3 (code) |
| Code: replica caught up | Query checks not in recovery OR xlog diff >= 0 | §5.4 (code + table) |
| Routing layer benefit | Most reads go to replicas, no dev work needed | 📰 + §5.5 |
| Middleware usage | Save LSN end of request, look up at beginning | 📰 + §1.4 + §4 |
| Redis chosen | Use Redis as LSN store | 📰 + §5.6 |
| Keying strategy | LSNs keyed by user Atlassian ID (per-user routing) | 📰 + §4 + §5.6 |
| Redis migration | Shared datacenter Redis → ElastiCache | 📰 + §5.6 |
| Frequent updates | LSNs updated frequently; sharding helps spread write load | 📰 + §5.6 |
| Envoy proxy | Envoy pools connections to Redis cluster | 📰 + §5.7 |
| Replica blacklist | Store blacklist in Redis; route around bad replicas | 📰 + §5.8 |
| Tradeoff: added latency | Extra queries add latency; tolerable margin ~10 ms | 📰 + §6 |
| Tradeoff: dependencies | Envoy + ElastiCache add operational overhead | 📰 + §8 + §9 |
| Results: traffic shift | Majority traffic shifted to replicas with ~10 ms added latency | 📰 + TL;DR |
| Results: snapshots | Before: mostly primary, After: load spread to replicas | 📰 + §3 diagram + TL;DR |
| Results: rows fetched | Primary rows fetched reduced >800k → 400k | 📰 + TL;DR + §13 |
| Future work: auth gaps | Middleware used primarily for auth; not all auth/anonymous covered | 📰 + §8 + §9 |
| Future work: more services | Other services still use primary without LSN routing | 📰 + §9 |
| Future work: goal | Aim for stress-free primary DB | 📰 + §11 |
| Author | Nithin Tharakan | 📰 retelling (end) |

## References

- Atlassian Engineering: [Scaling Bitbucket’s Database](https://www.atlassian.com/blog/atlassian-engineering/scaling-bitbuckets-database)
