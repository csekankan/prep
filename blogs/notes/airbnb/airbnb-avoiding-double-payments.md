# Avoiding double payments in a distributed payments system — Explained
> **Source:** [Avoiding double payments in a distributed payments system](https://medium.com/airbnb-engineering/avoiding-double-payments-in-a-distributed-payments-system-2981f6b070bb) · Airbnb Engineering · Apr 16, 2019
> **Concept:** 12-payments-fraud-and-security
> **Related sources used:** none
> **Access notes:** Source fetched successfully via direct fetch (no paywall blocks encountered).
> **Reading time:** ~45 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

📄 From the source: Airbnb migrated payments toward a service-oriented architecture (SOA). That helps teams move faster, but it makes **data integrity** harder: one API call can fan out into many downstream API calls, and each service can change state and trigger side effects. In effect, you’ve built a **distributed transaction** without a single database transaction boundary.

📄 From the source: In theory you could use strong coordination protocols like **two-phase commit (2PC)** to keep services consistent. In practice, requests will fail (timeouts, dropped connections, partial responses), and you still need graceful degradation and eventual consistency across services.

📄 From the source: The post frames three broad eventual-consistency techniques:
- **Read repair**: fix inconsistencies when you read.
- **Write repair**: fix inconsistencies when you write (each write attempt also tries to “heal” broken state).
- **Asynchronous repair**: background consistency checks (table scans, cron jobs, lambda functions) and asynchronous notifications (common in payments) that force clients to reconcile.

📄 From the source: Airbnb’s solution in this post is **write repair**. That makes clients “smarter” (they may need to retry safely), but it lets clients keep retrying the same request without having to track partial server state. The critical enabling property is **idempotency**.

📄 From the source: An API request is **idempotent** if clients can call it repeatedly with identical parameters and the outcome is the same as calling it once. In payments, that must mean: **move money at most once** even if the client retries or a user double-clicks “Book”.

📄 From the source: Airbnb’s requirements for idempotency in an SOA payments system were:
- **Generic but configurable**: not one-off custom solutions per endpoint/use case.
- **No consistency compromises** while products and services evolve.
- **Ultra-low latency**: a separate “idempotency service” would add latency and would itself be subject to the same distributed failure modes.
- **Shield product developers** from correctness complexity so they can iterate on product features.
- Avoid big tradeoffs in **readability**, **testability**, and **troubleshooting**.

📄 From the source: They built **Orpheus**, a general-purpose **idempotency library** used across multiple payments services. They chose a library (embedded in each service) for low latency and clean separation between:
- “High-velocity” product logic (changes often)
- “Low-velocity” system/correctness logic (changes carefully)

📄 From the source: Orpheus is built around a few concepts:
- The client passes an **idempotency key** representing one idempotent request.
- The service stores idempotency state in **database tables** that are always read/written from a **sharded master database** (for consistency).
- It combines application database work and library database work into atomic units using **Java lambdas** (functional interfaces).
- It classifies error responses as **retryable** vs **non-retryable**.

📄 From the source: One core principle is minimizing database commits and avoiding mixing database work with unreliable network calls. Orpheus assumes most API requests can be decomposed into three phases:
1. **Pre-RPC**: record request details in the database.
2. **RPC**: call downstream services over the network (could be external payment processors/banks).
3. **Post-RPC**: record downstream response details in the database (including success/failure and retryability).

📄 From the source: Two “ground rules” enforce separation:
1. No network calls during **Pre-RPC** or **Post-RPC**.
2. No database calls during the **RPC** phase.

📄 From the source: This separation prevents issues like connection pool exhaustion and performance degradation when network calls happen inside database transactions. The library wraps the Pre and Post phases inside database transactions it controls.

📄 From the source: A request may include multiple RPCs. Orpheus can support multi-RPC flows, but the post focuses on a simpler single-RPC example.

📄 From the source: Combining all necessary database commits into a single transaction per phase is good for atomicity, but naïvely doing that can create “spaghetti” and make it the product developer’s burden to call library routines correctly. Orpheus uses **Java lambdas** to combine “Orpheus DB instructions” and “application DB instructions” into one transaction, without nested DB transactions.

📄 From the source: Correctness also depends on **exception classification**:
- **Retryable**: usually transient infra/network failures (think 5xx). A later retry may succeed.
- **Non-retryable**: validation/state errors (think 4xx). All retries should fail consistently.

📄 From the source: Misclassification is dangerous:
- Labeling a transient failure as non-retryable can “brick” a request forever.
- Labeling a real “manual intervention required” failure as retryable can cause double payments.

📄 From the source: They emphasize that request payloads must remain identical across retries; mutating payloads breaks idempotency.

📄 From the source: Clients have responsibilities in a write-repair system:
- Generate a unique key for each new request and reuse it for retries.
- Persist the key before calling the service (so a later retry can reuse it).
- Consume successful responses and then “unassign/nullify” keys.
- Don’t mutate request payloads across retries.
- Implement careful retry strategies (exponential backoff + jitter) to avoid thundering herds.

📄 From the source: Choosing idempotency keys can be:
- **Request-level** (most common): random unique key (e.g., UUID). Different keys allow multiple distinct payments for the same “entity collection”.
- **Entity-level** (stricter): deterministic key derived from an entity to prevent duplicates at the entity level (e.g., `payment-1234-refund`).

📄 From the source: To prevent race conditions (double-clicks, aggressive retries), each API call acquires a **database row-level lock** for its idempotency key, granting an expiring **lease**. Retries can proceed only after the lease expires. The lease expiry should be longer than the RPC timeout. Orpheus also supports a maximum retry window (“safety net”) to prevent rogue retries.

📄 From the source: Orpheus can record responses to return them quickly for requests that already reached a deterministic terminal state (success or non-retryable failure). That helps idempotency, but increases storage and introduces schema-compatibility concerns (don’t delete too early; beware backward-incompatible response changes).

📄 From the source: A big design choice: **avoid replica databases** for idempotency reads/writes. Replica lag can cause a retry to “not find” a previously-recorded response, which can lead the service to execute the payment again (duplicate). Their system uses MySQL, and they chose to read and write idempotency information directly from **master** for consistency, and shard by idempotency key to scale.

📄 From the source: Final thoughts: Orpheus is lightweight and generalizable, but it introduces real complexity: clients must manage keys and retries; developers must write lambdas carefully; exception handling must be precise. They mention ongoing improvements: payload matching for retries, better schema change support, restricting DB access during RPC phases, etc.

📄 From the source: Reported outcome: since launch, they achieved **five nines (99.999%) consistency** for payments while annual payment volume **doubled** (they link out to more details on measurement).

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| SOA / service-oriented architecture | A style where business capabilities are split into many independently deployable services that talk over the network. Helps team velocity, but makes cross-service correctness harder. |
| Microservice | A small service with its own API and state; a common SOA unit. In this note it’s part of a multi-hop payments workflow. |
| Distributed transaction | A “logical transaction” spanning multiple services/datastores. Hard because there’s no single atomic commit boundary. |
| Data integrity | “No impossible states” across services (e.g., charged twice, or charged without a booking). The central goal of the blog. |
| Side effect | An external observable action (charging money, sending payout, writing to a ledger) that must not happen twice. |
| Two-phase commit (2PC) | A protocol to coordinate a commit across participants. Mentioned as a possible approach, but not the chosen one here. |
| Eventual consistency | The system may be temporarily inconsistent but converges to a consistent state over time (often via retries/repair). |
| Read repair | Detect/fix inconsistencies during reads (e.g., reconcile or backfill when data is read). |
| Write repair | Detect/fix inconsistencies during writes (each write attempt also repairs broken state). The approach used for Orpheus. |
| Asynchronous repair | Background reconciliation (scans, cron, lambdas) and/or async notifications to push clients toward consistency. |
| Idempotency | Repeating the same request with the same key/payload produces the same outcome as doing it once, especially “money moves at most once.” |
| Exactly-once delivery | The aspirational user-level behavior: a payment request is processed completely once. In practice you enforce “at most once” side effects with idempotency. |
| At-most-once | Guarantee that side effects happen no more than once, even under retries. The safety property Orpheus targets. |
| Retry | Client re-sends a request because it didn’t get a response or got a transient failure. Safe retries require idempotency. |
| Timeout | Client or server stops waiting for a response. Common trigger for retries and duplicate requests. |
| Race condition | Two requests for the “same” operation overlap in time (double click, concurrent retries). Must not create double payment. |
| Idempotency key | A client-provided identifier that represents one idempotent request, reused across retries. Stored and locked on the server. |
| Request-level idempotency | A random unique key per request (e.g., UUID), allowing distinct requests to proceed separately. |
| Entity-level idempotency | A deterministic key derived from the entity/action (e.g., `payment-1234-refund`) to prevent duplicates for that entity-action. |
| Orpheus | Airbnb’s general-purpose idempotency library embedded in services (not a standalone service). |
| Library vs service | A library runs in-process with low latency; a standalone service adds network hops and can share the same failure modes it tries to prevent. |
| Pre-RPC phase | The “before calling downstream” phase where request details are recorded in DB, inside a transaction. |
| RPC phase | The network phase: call downstream services (internal or external) and get a response. No DB operations here per ground rules. |
| Post-RPC phase | The “after downstream response” phase where response details are recorded in DB, inside a transaction. |
| RPC | “Remote procedure call”, here meaning any network call to downstream services like payment processors/banks. |
| Transaction (database) | An ACID unit: commits all-or-nothing. Used to make Pre-RPC and Post-RPC state updates atomic. |
| Atomicity | Property that a group of DB changes commits as a unit or not at all. Helps avoid partial “mystery states.” |
| Connection pool exhaustion | Running out of DB connections, often because network calls hold DB transactions open longer than expected. A risk Orpheus avoids. |
| Java lambda | A functional interface value passed to Orpheus so library + app DB operations can be executed within one transaction cleanly. |
| Nested transaction | A transaction inside another; Orpheus avoids nested DB transactions and instead composes work into one commit. |
| Retryable error | A failure that is safe to retry later (often transient infra/network failures). |
| Non-retryable error | A failure that should deterministically fail on every retry (often validation/state errors). |
| Validation error | A request is invalid (e.g., “refund a refund”). This should be non-retryable. |
| Request payload | The request body/parameters. Must not mutate between retries for idempotency to hold. |
| Row-level lock | A database lock on a single row. Used to serialize work per idempotency key. |
| Lease | A time-bounded permission to proceed for a given idempotency key; prevents concurrent execution and enables safe retry after expiry. |
| Lease expiration | TTL for the lock/lease. Should exceed RPC timeout to avoid overlap. |
| Maximum retry window | A time window after which the system refuses retries to prevent rogue repeated calls. |
| Response recording | Persisting a terminal response so future retries can return the exact same result quickly. |
| Replica lag | Delay between master writes and replica visibility. Dangerous for idempotency lookups. |
| Master database | The primary DB node accepting writes; read-your-writes consistency is strongest here. Orpheus reads/writes idempotency state on master. |
| Replica database | A read replica that may lag. Using it for idempotency can cause “response not found” and duplicates. |
| MySQL | The backing database tech referenced in the source; strong consistency depends on reading from master (or strong-consistency replicas). |
| Sharding | Partitioning data across multiple DB shards. Orpheus shards by idempotency key to scale master load. |
| High cardinality key | A key with many distinct values (e.g., UUIDs). Good for even shard distribution. |
| Thundering herd | Many clients retry at once, amplifying load. Mitigated by backoff and jitter. |
| Jitter | Randomized delay added to retries to avoid synchronization. |

## TL;DR (5 bullets max)

- **Orpheus** is an in-process idempotency library that makes payment APIs safe to retry, preventing double charges/payouts in an SOA payments system.
- It structures requests into **Pre-RPC / RPC / Post-RPC** with strict “no network in DB phases, no DB in network phase” rules to avoid partial failure traps.
- It relies on **idempotency keys + row locks (leases) + recorded terminal responses** so retries return the same result without repeating side effects.
- Correctness hinges on **retryable vs non-retryable** error classification and **immutable request payloads** across retries.
- It avoids **read replicas** for idempotency lookups (replica lag can cause duplicates) and scales master reads/writes via **sharding by idempotency key**.

## 1. Prerequisites — concepts you need first

### Idempotency (API-level)
**What it is:** A property where repeating the same request produces the same effect as doing it once. In payments, the “effect” includes side effects like charging money.  
**Why it matters here:** Retries are inevitable; idempotency is how you make retries safe (no double payments).  
**How it works (tiny example):** If `POST /charge` is called twice with the same idempotency key `k=abc` and same payload `{reservation:R1, amount:100}`, the server must ensure the external “charge” happens at most once and the second call returns the same result as the first.

### Eventual consistency + repair strategies
**What it is:** Accept temporary inconsistency but ensure convergence. “Repair” is the mechanism that drives convergence.  
**Why it matters here:** A multi-service payment flow will fail mid-flight sometimes; you need a way to converge to the right end state.  
**How it works (tiny example):** With **write repair**, a retry of `charge(k=abc)` checks/repairs state (e.g., finds stored response) and returns it instead of charging again.

### Database transactions (ACID) as an atomic “envelope”
**What it is:** A transaction makes a group of DB writes commit all-or-nothing.  
**Why it matters here:** You need deterministic state transitions around the RPC so crashes/timeouts don’t leave you in ambiguous half-written states.  
**How it works (tiny example):** In Pre-RPC, you write “request received” + “lease acquired” in one transaction. If the commit fails, nothing is recorded and no RPC is allowed to proceed.

### Why mixing network calls inside DB transactions is risky
**What it is:** If you do network work while holding DB resources, you stretch transaction duration unpredictably.  
**Why it matters here:** The source calls out failure modes like connection pool exhaustion and degraded performance.  
**How it works (tiny example):** If a downstream bank call takes 10s while your DB transaction is open, you tie up connections/locks for 10s. Under concurrency, you can deadlock or starve the pool.

### Retryable vs non-retryable failures
**What it is:** A classification that decides whether a failed request may be retried safely.  
**Why it matters here:** Wrong classification can either “brick” correctness (never recover) or cause double charges (retry when you shouldn’t).  
**How it works (tiny example):** A 503 from a processor is retryable (try again later). A “refund a refund” validation error is non-retryable (always fail the same way).

### Replica lag and why “read your writes” matters
**What it is:** Replicas apply writes later than master; a read from replica may be stale.  
**Why it matters here:** Idempotency depends on reliably finding the stored response on retry. Stale reads can trick you into redoing side effects.  
**How it works (tiny example):** Request 1 succeeds and stores response on master; Request 2 retries quickly but reads replica where the row isn’t visible yet, then charges again.

## 2. The problem

📄 From the source: In an SOA payments architecture, one “payment request” can involve multiple services and multiple state changes. Failures are inevitable (timeouts, dropped connections, duplicate clicks), and without special handling you can end up with:
- **Double charges** to guests
- **Double payouts** to hosts
- Or other inconsistent intermediate states that are hard to reason about and hard to repair

📄 From the source: The requirements were not just “make one endpoint idempotent”, but:
- **Generic + configurable** across payments services
- **Low latency** (avoid extra network hop to an idempotency service)
- **Strong correctness** with good developer ergonomics (readability, testability, debuggability)

🧠 Engineering knowledge: This is the classic “distributed systems reality” triangle:
- You cannot rely on “exactly-once messages” between services.
- You must design for **at-least-once delivery** (retries) and enforce correctness at the application layer (idempotency + state machine).
- You must make state transitions **durable** and **queryable** so retries can “observe” prior outcomes.

## 3. The solution at a glance

```mermaid
flowchart LR
  C["Client (web/mobile/service)"] -->|"POST /charge, idempotencyKey=k"| S["Payments service + Orpheus library"]

  subgraph DB["Sharded master DB (idempotency tables)"]
    K["Idempotency key row (k)"]:::db
    R["Recorded response row (k)"]:::db
  end

  S -->|"Pre-RPC txn: lock k, record request"| DB
  S -->|"RPC: call processor/bank (no DB)"| P["Downstream processor/bank"]
  P -->|"RPC response"| S
  S -->|"Post-RPC txn: record response + terminal state"| DB

  classDef db fill:#f7f7ff,stroke:#4c6ef5,stroke-width:1px;
```

One paragraph explanation: Orpheus runs inside each payments service as a library. For each request, it uses an idempotency key to find (or create) an idempotency record on a sharded **master** database, acquires a lock/lease, records request metadata, performs downstream RPCs without touching the database, then records the final response in a second transaction. Retries reuse the same key, observe the recorded state/response, and return it instead of repeating side effects.

## 4. How it works — step by step

### Running example
We’ll trace one payment: **charge \$100** for reservation `R-123` using idempotency key `k = "550e8400-e29b-41d4-a716-446655440000"` (UUID).

Assume the downstream processor supports idempotency too (or has its own safe “query by transaction id” API). If it doesn’t, Orpheus’s job becomes even harder and you typically need a ledger/outbox pattern; we’ll keep this example aligned with the source’s “RPC can include idempotent computations or RPCs” framing.

### Numbered flow (happy path)
1. **Client** sends `POST /charge` with payload `{reservationId:R-123, amount:100}` and `idempotencyKey=k`.
2. **Pre-RPC (DB transaction)**:
   - Create or load idempotency row for `k`.
   - Acquire **row lock** on `k` and a **lease** with expiration `t_lease`.
   - Store request metadata (hash/payload pointer, timestamps, status = “IN_PROGRESS”).
3. **RPC (no DB calls)**:
   - Call the processor to charge \$100.
   - Receive response `processorChargeId=ch_789`, status success.
4. **Post-RPC (DB transaction)**:
   - Store terminal response (including success flag, response body, classification).
   - Mark idempotency row status = “SUCCEEDED”.
5. **Service** returns success response to client.
6. **Client** persists the success outcome and “unassigns” the idempotency key so a new payment attempt uses a new key.

### Sequence diagram (with retry)

```mermaid
sequenceDiagram
  participant C as Client
  participant S as Payments service (Orpheus)
  participant D as Master DB (sharded)
  participant P as Processor/Bank

  C->>S: POST /charge(k, payload)
  S->>D: Pre-RPC txn, lock+lease for k, record request
  D-->>S: commit ok
  S->>P: RPC charge request
  P-->>S: success (chargeId=ch_789)
  S->>D: Post-RPC txn, record response, mark SUCCEEDED
  D-->>S: commit ok
  S-->>C: 200 OK (chargeId=ch_789)

  note over C: Client times out, retries same key
  C->>S: POST /charge(k, same payload)
  S->>D: Read idempotency row for k + response
  D-->>S: SUCCEEDED + recorded response
  S-->>C: 200 OK (same response)
```

🧠 Engineering knowledge: The key trick is making the “already done” result **durable and lookupable** under the same idempotency key. This turns ambiguous “did it charge?” uncertainty into a deterministic “what does the DB record say?” check.

## 5. Deep dive — internals

### Request lifecycle: Pre-RPC / RPC / Post-RPC
In simple terms: **split the request into two DB transactions around one network phase** so crashes/timeouts don’t interleave network and DB work unpredictably.

```mermaid
flowchart TD
  A["Start request (k,payload)"] --> B["Pre-RPC (DB txn)"]
  B --> C["RPC (network only)"]
  C --> D["Post-RPC (DB txn)"]
  D --> E["Return response"]

  subgraph Rules["Ground rules from source"]
    R1["No network in Pre/Post"]:::rule
    R2["No DB in RPC"]:::rule
  end

  classDef rule fill:#fff4e6,stroke:#f59f00,stroke-width:1px;
```

📄 From the source: They use this separation to avoid holding DB transactions open across unreliable network calls (which can cause performance issues like pool exhaustion).

### The idempotency record tables (what you store)
In simple terms: For each idempotency key, store **state + metadata + (optionally) the terminal response** so retries can be answered without repeating side effects.

🧠 Engineering knowledge (example schema): A typical design uses two logical records:

| Table | Key | What it stores | Why |
|---|---|---|---|
| `idempotency_requests` | `idempotency_key` | status, lease expiry, payload hash, timestamps, last error classification | Lets you decide what to do on retry (continue/wait/fail/return response). |
| `idempotency_responses` | `idempotency_key` | serialized response + terminal state (success/non-retryable failure) | Lets you return the exact same response on retries. |

📄 From the source: Airbnb stores these idempotency tables on a **sharded master database**, and reads/writes them from master for consistency.

### Why “lease + row lock” matters
In simple terms: The lease prevents two overlapping requests with the same key from both executing the downstream payment.

📄 From the source: Orpheus acquires a **DB row-level lock** on the idempotency key row, granting an expiring **lease**. Retries should proceed only after the lease expires.

🧠 Engineering knowledge (worked timing example):
- RPC timeout = 5s
- Lease expiry = 8s (source suggests lease > RPC timeout)

If Request A starts at \(t=0\) and times out at \(t=5\) without client seeing response, a retry at \(t=6\) should **not** start a new RPC because the lease is valid until \(t=8\). The retry either:
- waits/returns “still in progress”, or
- returns the recorded terminal response if Post-RPC already committed.

This avoids “overlapping” RPCs that could both succeed and double-charge.

### Recording and replaying responses
In simple terms: Once a request reaches a deterministic end state, store its response so every retry returns that same result quickly.

📄 From the source: Orpheus records responses for terminal states (success or non-retryable errors). That helps retries return fast and consistently.

🧠 Engineering knowledge (tradeoff table):

| Benefit | Cost / risk |
|---|---|
| Fast deterministic retries (no extra RPC) | Storage growth proportional to throughput |
| Easier debugging (you can inspect the stored outcome) | Response schema evolution (don’t make backward-incompatible response changes casually) |
| Stronger idempotency guarantees | Retention policy is tricky (delete too early and late retries may repeat side effects) |

### Error classification: retryable vs non-retryable
In simple terms: You need a consistent rule for whether retries should keep trying or must stop forever.

```mermaid
flowchart LR
  E["Exception / error"] --> Q{"Retryable?"}
  Q -->|"Yes (transient)"| R1["Mark retryable, allow retry after lease expiry"]
  Q -->|"No (deterministic)"| R2["Mark non-retryable, record terminal error response"]
```

📄 From the source: They generally treat infra/network 5xx as retryable and validation/state 4xx as non-retryable. They built a generic exception class defaulting to non-retryable, with some cases marked retryable.

🧠 Engineering knowledge: A practical pattern is to classify based on “could this succeed later with the same payload?” If yes, it’s retryable. If no, it’s non-retryable. This aligns with the source’s warning that misclassification can cause either “permanent failure” or “double payments”.

### Payload immutability (and optional payload matching)
In simple terms: The same idempotency key must correspond to the same request intent; otherwise “retry” turns into “different request under same key.”

📄 From the source: Request payloads must remain identical and must not be mutated between retries.

🧠 Engineering knowledge (practical enforcement):
- Store a **payload hash** in Pre-RPC.
- On retry, recompute hash and compare:
  - If different: fail as non-retryable (client bug) or return a clear error.
  - If same: safe to treat as a retry.

🧠 Engineering knowledge (tiny worked example):

| Attempt | `idempotencyKey` | Payload | Payload hash (stored/checked) | What the server should do |
|---|---|---|---|---|
| 1 | `k=abc` | `{amount:100, reservation:R-123}` | `h1` (store) | Proceed (acquire lease, run RPC, record response) |
| 2 (retry) | `k=abc` | `{amount:100, reservation:R-123}` | `h1` (match) | Treat as retry and return recorded outcome |
| 2 (buggy “retry”) | `k=abc` | `{amount:120, reservation:R-123}` | `h2` (mismatch) | Reject: same key must not mean new intent |

📄 From the source: They mention “request-payload matching for retries” as a future improvement area, implying this wasn’t perfect from day one.

### Java lambdas for transaction composition
In simple terms: Pass functions (“do these DB operations”) so Orpheus and the application can share one transaction boundary without nested transactions or messy call ordering.

📄 From the source: They use Java lambdas (functional interfaces) to combine multiple statements into a single database transaction, keeping readability and testability.

🧠 Engineering knowledge (pseudocode sketch, simplified):

```java
orpheus.runIdempotent(k,
  preRpcTxn = (ctx) -> {
    // Orpheus: lock row, set lease, record request
    ctx.idempotencyDao.acquireLease(k, payloadHash);
    // App: write app-specific rows in same transaction
    reservationDao.markPaymentInitiated(R123);
  },
  rpc = (ctx) -> {
    return processor.charge(amount=100, reservation=R123);
  },
  postRpcTxn = (ctx, rpcResult) -> {
    // Orpheus: record response + status
    ctx.idempotencyDao.recordSuccess(k, rpcResult);
    // App: write app-specific rows
    ledgerDao.writeChargeEntry(rpcResult.chargeId);
  }
);
```

💭 Assumption / hypothetical: The exact API shape differs in Airbnb’s code, but the key idea (from the source) is composition of Orpheus DB instructions + application DB instructions into one commit per phase.

### Why replicas are dangerous for idempotency state
In simple terms: If a retry can’t see the previously-stored response due to replica lag, it may repeat the side effect (double-charge).

📄 From the source: Orpheus reads and writes idempotency info directly from **master**, avoiding replicas/caches for these tables.

```mermaid
sequenceDiagram
  participant C as Client
  participant S as Service
  participant M as DB master
  participant R as DB replica (lagging)
  participant P as Processor

  C->>S: Request 1 (k)
  S->>M: record response for k (success)
  M-->>R: async replication (lag)
  C->>S: Request 2 retry (k)
  S->>R: lookup response for k
  R-->>S: not found (stale)
  S->>P: charge again (duplicate risk)
```

📄 From the source: Their mitigation is to store idempotency state on master only and shard by idempotency key to scale.

### Sharding strategy: shard by idempotency key
In simple terms: Use a high-cardinality, evenly distributed key (UUID-like) to spread load across shards.

📄 From the source: They shard the master database by idempotency key. Their keys have high cardinality and even distribution, making them effective shard keys.

🧠 Engineering knowledge: This works well because idempotency keys are effectively random, reducing hot-shard risk. The remaining “hotness” comes from:
- the same key being retried many times (one shard still handles that key),
- or correlated traffic spikes, which sharding alone doesn’t solve (clients still need backoff/jitter).

🧠 Engineering knowledge (tiny worked example):

💭 Assumption / hypothetical: 4 shards, and `shard = hash(idempotencyKey) mod 4`.

| `idempotencyKey` | `hash(k)` (illustrative) | Shard | Note |
|---|---:|---:|---|
| `k1` | 101 | 1 | Random-ish keys spread evenly |
| `k2` | 202 | 2 | Different key → likely different shard |
| `k3` | 303 | 3 | Shard mapping is deterministic per key |
| `k4` | 404 | 0 | Retries for `k4` always hit shard 0 |

## 6. Scaling & performance math

💭 Assumption / hypothetical: Suppose a payments service handles 300 QPS at peak for idempotent endpoints, and you record terminal responses for 100% of them.

### Storage growth for recorded responses
- Assume average serialized response size (including metadata) = 1 KB
- Writes/day = \(300 \text{ QPS} \times 86400 \approx 25.9\) million/day
- Storage/day = \(25.9\) million KB \( \approx 25.9\) GB/day
- Storage/30 days \( \approx 777\) GB

**Bottleneck:** the recorded-response table can bloat quickly, exactly as the source warns (“growth proportional to throughput”).  
**Mitigation knobs (from source + engineering knowledge):**
- From source: consider periodic removal of old rows, but be careful not to delete too early.
- Engineering knowledge: compress responses, store minimal response for idempotent replay, or store a pointer to a canonical ledger/transaction record rather than the entire response.

### Lease contention and throughput
💭 Assumption / hypothetical:
- Lease acquisition is a single-row lock and update.
- 1% of requests retry concurrently (aggressive clients).

Contention is per key. With request-level UUID keys, most keys are unique, so contention is low. The hot case is retries for the same key, where lock serialization is desired (prevents duplicates) but can increase tail latency for those callers. This is why the source emphasizes careful client retry strategies (backoff + jitter).

### Replica lag risk impact (why master reads matter)
💭 Assumption / hypothetical:
- Replica lag p95 = 2s during load spikes.
- A client retries within 1s after a timeout.

If the idempotency response is written to master at \(t=0\) but visible on the replica at \(t=2\), a retry at \(t=1\) can incorrectly decide “no prior response exists” and run the RPC again. This is exactly the duplicate-payment scenario the source calls out.

**Bottleneck:** stale reads under lag create correctness risk, not just performance risk.  
**Mitigation (from source):** read/write idempotency info from **master**, and shard master load by idempotency key.

### What changes at 10x / 100x?
💭 Assumption / hypothetical:
- 10x QPS means 10x growth in response table and 10x master write load for idempotency rows.
- 100x QPS makes “record every response forever” infeasible without sharding + retention/compaction.

At scale, the same design pressures intensify:
- **Storage pressure**: response recording becomes your dominant storage growth driver.
- **Master pressure**: even with sharding, hot shards can emerge if key distribution isn’t random or if certain keys get retried heavily.
- **Operational pressure**: schema evolution of recorded responses becomes harder, because more historical rows exist and more clients may rely on deterministic replay.

## 7. Design decisions & alternatives

### Why a library (Orpheus) instead of a separate idempotency service?
In simple terms: a library avoids an extra network hop and avoids building another distributed dependency that can fail in the same ways.

📄 From the source: They required ultra-low latency and argued a standalone service would both add latency and suffer from the same distributed failure modes.

| Option | Pros | Cons | When to choose |
|---|---|---|---|
| **In-process library** (Orpheus) | Low latency, no extra hop, easy to adopt across services, can wrap local DB txns | Must integrate carefully in each service; consistent patterns required | When each service already has a DB and you need correctness without added network dependency |
| Central idempotency service | Centralized logic, uniform policy, can be language-agnostic | Adds hop + latency, becomes critical dependency, must solve its own correctness/availability | When services cannot share a DB or you need centralized policy/control at the cost of latency |

### Why split into Pre-RPC / RPC / Post-RPC?
In simple terms: it prevents holding DB resources while doing unreliable network calls, and makes state transitions easier to reason about.

📄 From the source: They explicitly avoid mixing network communication with database work and wrap Pre/Post in transactions.

### Why master-only for idempotency reads/writes?
In simple terms: idempotency depends on “seeing” what you just wrote; replica lag breaks that.

📄 From the source: Using replicas can cause duplicate payments; they use master only for these tables.

### Alternatives: sagas, outbox, and ledgers
🧠 Engineering knowledge: Orpheus is one tool in a broader toolbox.

| Pattern | What it is | Strengths | Weaknesses |
|---|---|---|---|
| Saga | A workflow of steps with compensating actions | Works across services without 2PC | Compensation can be complex or impossible for payments (you may not be able to “undo” a transfer instantly) |
| Transactional outbox | Write DB state + an event in one local txn, publish reliably later | Strong local atomicity, good for event-driven flows | Still needs idempotent consumers; doesn’t automatically solve external side effects |
| Ledger-first | A durable ledger is source of truth; external actions reference ledger entries | Auditable, easier reconciliation | More upfront modeling; may add latency or complexity |

💭 Assumption / hypothetical: In many payments systems, you use **multiple** of these patterns. The source focuses on idempotency as a practical “write repair” mechanism within SOA payments.

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| Client times out after RPC succeeds | Client retry with same idempotency key | Duplicate charge risk if not idempotent | Return recorded response for key | Require idempotency keys + record terminal responses |
| Client double-clicks “Book” | Two near-simultaneous requests with same intent | Two RPCs could run concurrently | Lease/row lock serializes per key | Acquire lease with expiry, require unique key reuse |
| Service crashes after Pre-RPC commit, before RPC | “IN_PROGRESS” state persists | Client sees no result | Retry after lease expiry triggers RPC | Lease expiry + retry window |
| Service crashes after RPC succeeds, before Post-RPC commit | Missing recorded response | Client retries might redo RPC | On retry, RPC phase should query downstream “status” first (idempotent RPC) | Make RPC idempotent or queryable; minimize crash window |
| Misclassified exception (retryable vs non) | Repeated wrong outcomes in logs/metrics | Either permanent failure or duplicates | Manual correction + reprocess | Define classification policy, test edge cases, review codes |
| Payload mutated between retries | Payload hash mismatch | Undefined behavior; correctness risk | Reject retry as non-retryable client bug | Enforce payload immutability, store/compare payload hash |
| Replica lag while reading idempotency state | Monitoring of replication lag; duplicate indicators | Duplicate payments | Use master-only for idempotency tables | Shard master, avoid replica reads for correctness state |
| Hot shard / lock contention | Increased latency, lock wait metrics | Tail latency spikes | Add capacity / reshard | Use high-cardinality shard key; jitter/backoff; rate limits |

Operational notes (practical):
- **Metrics to watch**: duplicate detection signals, retry rates, lease wait time, error classification distribution, replication lag (even if you don’t use replicas for idempotency), and DB shard imbalance.
- **Runbooks**: how to manually mark a key terminal, how to correct misclassified error states, and how to reconcile ledger vs processor records.

## 9. Critical evaluation

### Strengths
- **Explicitly retry-safe** behavior, aligned with how distributed systems behave in practice (timeouts and retries).
- **Developer ergonomics**: a generic library can standardize correctness patterns across teams.
- **Clear separation** of DB and network work reduces a common source of production instability.

### Weaknesses / hidden assumptions
- Assumes you can make the **RPC phase** idempotent or safely queryable (source hints at “query status first if it’s a retry attempt”).
- Requires **correct error classification** and consistent client behavior (key persistence + immutability).
- Response recording and retention policies are hard at high scale; deletion too early can re-enable duplicates.

### Improvements suggested/mentioned by the source
📄 From the source: They call out areas they’re improving:
- request-payload matching for retries
- schema change + nested migration support
- restricting DB access during RPC phases

🧠 Engineering knowledge: Additional practical enhancements:
- Make idempotency state transitions an explicit finite state machine (they mention a service using StatefulJ).
- Store a canonical ledger/transaction id and use it as the replay source instead of storing large responses.
- Add “in-progress” responses for retries during an active lease (so clients don’t hammer).

## 10. Interview angle (Staff / Principal)

### How to present this design in an interview
Explain it as: “We accept at-least-once requests, then enforce at-most-once side effects using an idempotency key, a durable state machine, and a lock/lease per key. We separate DB work from network work to avoid long transactions and simplify failure recovery.”

### Follow-up questions (with answers)

**Q1: Why can’t we just retry the whole request until it works?**  
**Answer:** Because without idempotency, retries can repeat side effects (double-charge). Distributed failures make “did it happen?” ambiguous; you need durable recorded state keyed by idempotency key.

**Q2: Why is replica lag a correctness problem here, not just a performance issue?**  
**Answer:** Because idempotency relies on reliably finding the recorded response/state. A stale read can make a retry believe “nothing happened yet” and re-run the RPC, causing duplicates.

**Q3: Why do we need a lease expiration at all?**  
**Answer:** If a request crashes or loses its response, you need a bounded time after which a retry can proceed. The lease prevents concurrent execution, and expiry provides progress/liveness.

**Q4: How do you pick lease expiry vs RPC timeout?**  
**Answer:** The source recommends lease expiry > RPC timeout. That reduces overlap where a retry starts while the original RPC may still succeed.

**Q5: What’s the hardest part operationally?**  
**Answer:** Error classification and schema evolution. Misclassifying retryability can cause permanent stuck requests or duplicates, and changing recorded response formats can break deterministic replay.

**Q6: When would request-level vs entity-level idempotency be appropriate?**  
**Answer:** Request-level (random UUID) is flexible and allows multiple distinct operations. Entity-level (deterministic key) is stricter and prevents repeats of a specific entity-action like “refund payment 1234”.

### Common mistakes
- Using idempotency keys but **not persisting** them client-side, so retries use new keys.
- Reading idempotency state from **replicas** without strong consistency guarantees.
- Letting the request payload mutate across retries (turns “retry” into “different request”).
- Holding DB transactions open across network calls.

## 11. Key insights & reusable patterns

- **Design for retries first**: assume timeouts and duplicates; build the API contract to make them safe.
- **Separate DB and network phases**: short transactions, predictable locks, and simpler recovery.
- **Durable state keyed by idempotency key**: turn ambiguous outcomes into deterministic replay.
- **Treat replicas carefully**: for correctness-critical reads, you need strong read-your-writes semantics.

## 12. Common misconceptions
- “Idempotency means the request succeeds once.”  
  No—idempotency means repeating the request has the same externally visible effect (often “at most once” side effects).
- “A read replica is fine because it’s ‘almost’ up to date.”  
  For payments idempotency, “almost” can still mean duplicates.
- “Just use exactly-once messaging.”  
  Exactly-once delivery is hard to guarantee end-to-end; you usually enforce at-most-once side effects at the application layer.

## 13. Revision cheat sheet
- **Goal**: safe retries without double payments.
- **Mechanism**: idempotency key → lock/lease → Pre-RPC txn → RPC (no DB) → Post-RPC txn → record response.
- **Client duties**: generate+persist key, reuse on retry, don’t mutate payload, backoff+jitter.
- **Server duties**: classify errors correctly, record terminal responses, avoid replica reads, shard by key.

## 14. Self-test questions
1. What does “idempotent” mean for a payments API, concretely?
2. Why does Orpheus separate Pre-RPC / RPC / Post-RPC and enforce ground rules?
3. How can replica lag create duplicate payments in an idempotent system?
4. What’s the purpose of a lease, and why should it outlive the RPC timeout?
5. Why is error classification (retryable vs non-retryable) so critical?
6. When would you use entity-level idempotency instead of request-level?
<details><summary>Answer</summary>
1) It means repeating the same request (same key + same payload) results in the same external effect, specifically that money movement happens at most once and retries return the same response.  
2) To avoid holding DB transactions open during unreliable network calls and to make state transitions atomic and recoverable.  
3) A retry might not see the stored response on a lagging replica, assume nothing happened, and run the RPC again.  
4) The lease serializes work per key to prevent concurrent duplicates, and expiry ensures liveness so retries can proceed after failures; making it longer than RPC timeout reduces overlap.  
5) Misclassifying can permanently fail recoverable requests or allow unsafe retries that double-charge.  
6) When the business rule is “this entity-action must not repeat” (e.g., refund payment 1234 once), you can use a deterministic key derived from the entity/action.  
</details>
## ✅ Source coverage map

| Source section / point | What it says (1 line) | Where covered in this note |
|---|---|---|
| Background (SOA challenges) | SOA makes data integrity hard; fan-out calls look like distributed transactions | 📰 plain English; §2 |
| 2PC mention | 2PC can ensure consistency but distributed failures remain | 📰 plain English; §2 |
| Eventual consistency techniques | Read repair, write repair, async repair tradeoffs | 📰 plain English; §1 prereqs |
| Write repair choice | Their solution uses write repair and needs idempotency | 📰 plain English; §1 prereqs |
| What is idempotency? | Same call repeated → same outcome; charge at most once | 📰 plain English; §1 prereqs |
| Problem statement questions | Lost response, timeouts, double-clicks create issues | 📰 plain English; §2 |
| Requirements list | Generic/configurable, low latency, shield devs, no readability/testability loss | 📰 plain English; §2 |
| Orpheus library intro | General-purpose idempotency library used across services | 📰 plain English; §3 |
| Key concepts list | Keys, DB tables on sharded master, lambdas, retryable classification | 📰 plain English; Keywords; §5 |
| Three phases | Pre-RPC, RPC, Post-RPC split | 📰 plain English; §4; §5 lifecycle |
| Ground rules | No network in Pre/Post; no DB in RPC | 📰 plain English; §5 lifecycle |
| “Keep commits minimal” | Combine commits per phase into single transaction | §5 lifecycle; §5 lambdas |
| Java lambdas section | Lambdas combine Orpheus + app DB work into one commit | §5 lambdas |
| Tradeoffs of separation | Developers must maintain readability and dependencies | §9 critical evaluation |
| FSM note | One service used FSM with StatefulJ for idempotent transitions | §9 improvements |
| Exceptions handling | Must classify retryable vs non-retryable carefully | 📰 plain English; §5 error classification; §8 table |
| Payload immutability | Payload must not mutate across retries | 📰 plain English; §5 payload immutability |
| Client responsibilities | Generate/persist keys, unassign, backoff+jitter | 📰 plain English; §4; §8 ops |
| Choosing key | Request-level UUID vs entity-level deterministic keys | 📰 plain English; §10 Q6 |
| Expiring lease | Lock row for key; lease expiry > RPC timeout; retry window | 📰 plain English; §5 lease; §8 |
| Recording responses | Persist terminal responses; performance + schema tradeoffs | §5 recording; §6 storage math |
| Avoid replicas | Replica lag can cause duplicates; use master | §5 replicas; §7; §6 |
| Duplicate payment example (replica lag) | Retry reads stale replica, can execute payment twice | §5 replica sequence diagram |
| Sharding | Scale by sharding master by idempotency key | §5 sharding; §6 |
| Final thoughts | Idempotency helps but adds complexity; ongoing improvements | 📰 plain English; §9 |
| Reported results | Five nines consistency; annual volume doubled | 📰 plain English; TL;DR |

## References
- Airbnb Engineering: [Avoiding double payments in a distributed payments system](https://medium.com/airbnb-engineering/avoiding-double-payments-in-a-distributed-payments-system-2981f6b070bb)

