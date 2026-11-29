# Less is More: Improving job execution by ditching the job executor — Explained

> **Concept:** 04-streaming-cdc-and-queues
> **Source:** [Less is More: Improving job execution by ditching the job executor](https://zendesk.engineering/less-is-more-improving-job-execution-by-ditching-the-job-executor-d00eff680de4) · Zendesk · March 14, 2025
> **Related sources used:** none
> **Access notes:** The original URL was not fetched live. This note was written from the locally saved full text mirrored via Freedium (`https://freedium-mirror.cfd/https://zendesk.engineering/less-is-more-improving-job-execution-by-ditching-the-job-executor-d00eff680de4`). Images were not captured, so diagrams were recreated from the text.
> **Reading time:** ~35 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)
Zendesk has tooling to **move a customer account between regions** with near-zero downtime.
That tooling has a central **orchestrator** that coordinates the overall move, and a set of **data movers** that copy bytes for specific datastores.

📄 From the source: building a new data mover is expensive, and it’s often required when Zendesk acquires a company that uses a datastore Zendesk doesn’t already support.
So the author focuses on simplifying the *job management* part of data movers, so a new mover mostly implements “move the data” rather than “build a distributed job system”.

📄 From the source: a “job” here means something **long-running** (otherwise it could be a normal request) and **monitored for completion** (otherwise you’d just fire an event and walk away).
Zendesk’s data-mover jobs are often **continuous**: they replicate from source → destination, keeping up with new changes, and run until the overall account move is complete.

📄 From the source: the typical API shape for long-running jobs is:
- `StartJob(config) -> jobId`
- `GetStatus(jobId) -> status`
- `StopJob(jobId)`

📄 From the source: to be suitable for account-move jobs, the executor needs:
- **Durability**: don’t forget jobs after crash/restart.
- **Fault tolerance**: containers die, another container must take over.
- **Resumption**: don’t restart from scratch after interruptions.
- **Uniqueness**: don’t run the same job twice concurrently.
- **Dangling jobs**: detect and stop jobs the client “forgot”.

📄 From the source: the “obvious architecture” for that API uses a **job database** plus a **lock service** (either separate, like etcd/Consul, or reused via the same datastore).
- The DB provides durability and resumption (persist job record and its state).
- The lock provides uniqueness (only the lock-holder runs the job).
- Workers can pick up incomplete unlocked jobs (fault tolerance).

📄 From the source: even then, you still need extra logic for:
- **Dangling jobs**: Zendesk chose a pragmatic approach: only execute an inactive job when the client requests status. If the client stops calling `GetStatus`, the current container might continue until it dies, but the job won’t be picked up again.
- **Duplicate jobs**: if the client sends `StartJob` but errors before reading the response, it might accidentally create a job and then “forget it” immediately. Worse: two jobs moving the same data can cause write conflicts and move failures.

📄 From the source: one extremely effective fix for duplicates is **idempotency keys**.
The client generates a unique key per intended job and sends it with `StartJob`.
If the server sees the same key again, it knows it’s the same job, so `StartJob` can be retried safely.

Then the blog makes the big leap:

📄 From the source: “What if jobs were just requests?”
Two obvious problems appear:
1) the client needs status while it runs, and
2) requests/connections are fragile.

📄 From the source: they solve (1) with **streaming responses** (Zendesk uses gRPC streaming; streaming HTTP would also work).
The server emits state updates continuously, instead of the client polling status.

📄 From the source: they solve (2) by embracing **resumption**: if the connection ends, the client starts a new `RunJob` request with the **same idempotency key + config**, and the server resumes from the latest state.

📄 From the source: with this interface, Zendesk can remove the server’s lock API and server-side job store.
That sounds like “cheating” by moving responsibility to the client, but the author argues that in their context it’s a net win.

📄 From the source: why it’s “beautiful”:
- **No dangling jobs**: work only happens while the client is actively waiting (holding the connection open). When the connection drops, work stops.
- **Job assignment**: if the client does only one request per job at a time, there’s no need for distributed locks. The instance that receives the request runs it.
- **Errors and retries**: previously, servers had to implement robust retry/backoff. With `RunJob`, failures manifest as request failures, and the client (orchestrator) already knows how to retry and when to stop. Zendesk even defers to a human operator for “important” moves: the client stops retrying and waits for a human to abort/resume.
- **Workload balancing**: if “number of active connections” ≈ “number of active jobs”, then standard load balancers can balance jobs. Zendesk calls out Istio’s default least-active-requests behavior.
- **Storing state**: Zendesk goes further and makes servers **fully stateless** by streaming an opaque `persist_state` blob to the client, which stores it and sends it back as `persisted_state` when reconnecting.

📄 From the source: Zendesk trusts the orchestrator enough to do this, because it’s internal. They avoid including authorization-sensitive data inside the persisted blob. They acknowledge a malicious client could sabotage itself (e.g. falsify state and skip transfer parts), but not escalate to access other datastores.

📄 From the source: the approach doesn’t eliminate the need for a job executor overall.
Instead, it consolidates the “real job executor” at the outer layer (the orchestrator).
Data movers stop being little job executors of their own.
That makes new data movers (e.g., for acquisitions) far simpler to build.

📄 From the source: the author closes with a pragmatic view: maybe an off-the-shelf job system could have worked, but multi-language requirements made it unclear.
The key lesson is that when you use the broader context of a system (like a capable client), you can sometimes get a solution that is “orders of magnitude less complex”.

## 📖 Keywords used in this note
| Term | Gist (what it means here) |
|---|---|
| Account move | Moving a customer account’s data between Zendesk regions with near-zero downtime. |
| Region | A geographic deployment location where an account’s data lives (e.g., US/EU). |
| Orchestrator | Central client that coordinates an account move end-to-end and calls data movers. |
| Data mover | Server/service responsible for copying bytes for one datastore during an account move. |
| Datastore | The underlying storage system holding customer data, different movers support different datastores. |
| Long-running job | Work that can’t be done in one normal request because it takes minutes/hours and needs progress tracking. |
| Continuous job | A job that keeps running to replicate ongoing changes until a higher-level workflow completes. |
| Job execution server | A service that “runs jobs” and must handle crashes, retries, resumption, uniqueness, etc. |
| StartJob/GetStatus/StopJob | Typical long-running job API pattern: create, poll status, and cancel. |
| Durability | If the server crashes/restarts, it must not forget that a job exists. |
| Fault tolerance | If a container dies, another instance can continue the same job. |
| Resumption | Continuing from the last saved state, rather than starting the job from scratch. |
| Uniqueness | Ensuring at most one executor runs a given job at a time. |
| Dangling job | A job that keeps running even though the client is gone or forgot it. |
| Job store | Server-side persistence (typically a DB) for job records and progress state. |
| Distributed lock | Coordination mechanism to ensure a single worker owns execution at a time (often via etcd/Consul). |
| etcd / Consul | Lock/coordination systems frequently used to build distributed locks and leader election. |
| Kubernetes container churn | Pods can be killed/restarted/replaced, so job systems must survive instance loss. |
| Duplicate job | Two jobs doing the “same” work, often caused by retries where the client didn’t get the first response. |
| Idempotency key | Client-generated unique key so retries don’t create duplicate jobs; server returns “same job” for same key. |
| gRPC streaming | A single RPC where the server can send many messages over time, useful for progress updates. |
| Streaming HTTP | HTTP responses that stream data over time (similar idea to gRPC streaming, different protocol). |
| RunJob | The redesigned API call: the job “runs” as a long-lived streaming request, not a persisted server-side job. |
| Connection as liveness | The open client connection is treated as proof the client still cares about the job. |
| Structured concurrency | Pattern where child tasks cannot outlive the parent scope, preventing runaway background work. |
| Backoff / retries | Strategy for retrying failed operations with delays, often increasing delays to reduce overload. |
| Human-in-the-loop | The orchestrator can stop retrying and wait for an operator to decide abort/resume for important moves. |
| Istio least-active-requests | Load balancer behavior that routes new requests to the instance with the fewest active requests. |
| Opaque bytes | A blob whose internal format is not interpreted by intermediaries (the server defines, the client stores). |
| `persist_state` / `persisted_state` | Server outputs progress state; client persists it and sends it back to resume after reconnect. |
| Stateless server | Server does not persist job state; it relies on the client to provide state on each request. |
| Write conflicts | Concurrent movers writing overlapping data can conflict and fail the move. |

## TL;DR (5 bullets max)
- **Zendesk simplified data movers by turning “jobs” into long-lived streaming `RunJob` requests** instead of server-managed job records + locks.
- **Idempotency keys prevent duplicate jobs**, even if the client retries after losing the response.
- **An open connection becomes the “job liveness” signal**, eliminating dangling jobs without server-side scavenging.
- **Retries/backoff and even human escalation live in the orchestrator**, keeping data movers simpler across many languages.
- **If active connections ≈ active jobs**, load balancers (e.g., Istio least-active-requests) can balance work “for free”.

## 1. Prerequisites — concepts you need first
### Long-running jobs vs normal requests (and why “jobs” exist)
**What it is:** A long-running job is work that can’t reliably complete inside a single request/response window. You need progress tracking and the ability to resume after failures. **Why it matters here:** Zendesk’s core trick is to *make the job look like a request again* by using a long-lived streaming request and reconnection. **How it works:** a job is usually modeled as “a record + state + executor”. The record lives in a job DB; the state changes as the job progresses; an executor periodically checkpoints state.

```text
Normal request:  Client -> Server: do X (200ms) -> done
Job model:       Client -> Server: start job -> jobId
                Client -> Server: poll status (many times)
                Server persists: {jobId, status, checkpoint}
```

🧠 Engineering knowledge: the job abstraction is often a workaround for “connections are unreliable” + “work takes longer than timeouts” + “you need retries/resumption without repeating side effects”. Zendesk’s redesign attacks those root causes directly.

### Streaming responses (gRPC streaming / HTTP streaming) as “live status”
**What it is:** A streaming response is a single request where the server sends many messages over time, like a continuous status feed. **Why it matters here:** it replaces `GetStatus` polling with push updates, and the client’s open stream becomes proof it still cares about the job. **How it works:** the client initiates `RunJob(...)` once; the server periodically emits progress messages.

```text
Client: RunJob(config) -------------- open -------------->
Server:          progress#1  progress#2  progress#3  ...
Client:                 receives updates immediately
```

🧠 Engineering knowledge: streaming doesn’t magically remove failures. It reframes them: a failure is “stream ended”, which the client can treat as a retryable error with backoff, instead of a server needing a job-retry engine.

### Idempotency keys (dedupe retries without server-side locks)
**What it is:** An idempotency key is a client-chosen identifier for an intended operation. The server stores “key → outcome” so retries return the original outcome rather than performing the operation again. **Why it matters here:** Zendesk uses idempotency keys to prevent accidental duplicate job creation when the client retries after a partial failure. **How it works:** the key must be stable across retries, and unique across distinct jobs.

| Attempt | Request | Server behavior |
|---|---|---|
| 1 | `StartJob(key=K1, cfg=A)` | create job `J123`, store `K1→J123` |
| 2 (retry) | `StartJob(key=K1, cfg=A)` | return existing `J123` (no duplicate) |
| 3 (new job) | `StartJob(key=K2, cfg=B)` | create new `J124` |

🧠 Engineering knowledge: idempotency works best when (a) requests are deterministic given the key, (b) the server can persist the key mapping durably, and (c) the client never reuses keys across distinct intents.

### Resumption with persisted checkpoints (what “resume from state” really means)
**What it is:** Resumption means after a crash/disconnect you can continue from a checkpoint instead of starting over. **Why it matters here:** Zendesk’s `RunJob` model depends on resuming when the stream drops, possibly on a different server instance. **How it works:** the job periodically produces a compact checkpoint representing “how far I got”. On resume, the server consumes that checkpoint and continues.

```text
Checkpoint example (hypothetical):
- last_copied_log_seq = 987654
- last_copied_table = "tickets"
- last_primary_key = 120044

On resume, server reads checkpoint and continues copying after PK 120044.
```

🧠 Engineering knowledge: checkpoints must be (1) small enough to store frequently, (2) safe against duplication (replaying slightly is ok), and (3) compatible across versions, or you need schema/versioning for the blob.

### Load balancing by “least active requests” (when connections represent work)
**What it is:** Many L7 proxies can route new requests to the backend with the fewest active in-flight requests. **Why it matters here:** if “one job == one long-lived connection”, then balancing jobs reduces to balancing connections, which load balancers already do well. **How it works:** each backend reports its current active request count (directly or implicitly by tracking). New `RunJob` streams are placed onto less-loaded instances.

```text
Instance A:  3 active RunJob streams
Instance B:  7 active RunJob streams
New RunJob -> routed to Instance A
```

🧠 Engineering knowledge: this works best when streams are similarly “costly”. If one job is 100x heavier than another, “count of streams” can be a misleading load metric and you may need weighted routing or explicit scheduling.

## 2. The problem
📄 From the source: Zendesk’s account move system has a central orchestrator and many data movers (one per datastore).
Building a new data mover is expensive, and a large part of that cost is often the **distributed job execution machinery**, not the actual data movement logic.

Requirements for mover “jobs” (from the source):
- **Durable** across crashes.
- **Fault tolerant** under Kubernetes churn.
- **Resumable** from near the last point.
- **Unique** (no concurrent duplicate execution).
- **Not dangling** (stop if the client disappears).

Why the “obvious” initial design breaks down in practice:
- 🧠 Engineering knowledge: DB + distributed locks is conceptually simple, but it adds many failure modes: lock expiry, split brain, clock skew assumptions, stale workers, state checkpoint races, and “who cleans up abandoned jobs?”.
- 📄 From the source: even after adopting “only run inactive jobs when `GetStatus` is called”, you still can get **immediately dangling** work if the client never receives the `StartJob` response.
- 📄 From the source: duplicates are particularly painful for data movement because two movers can conflict on writes and cause failures.

So the underlying problem is not “we can’t run jobs”, it’s:
- **Data movers are forced to be mini job executors**, duplicating complexity across multiple services and languages.

## 3. The solution at a glance
📄 From the source: replace `StartJob/GetStatus/StopJob` with a single long-lived streaming request: **`RunJob`**.
- Work happens only while the stream is open.
- Progress is streamed to the client.
- If the stream breaks, the client reconnects with the same idempotency key and last persisted checkpoint.

```mermaid
flowchart LR
  O["Account-move orchestrator\n(client, job executor at outer layer)"]
  LB["Load balancer (e.g., Istio)\nleast-active-requests"]
  M1["Data mover instances\n(stateless RunJob servers)"]
  S["Client state store\n(orchestrator persists checkpoints)"]

  O -->|"RunJob(key, config, persisted_state)"| LB
  LB -->|"routes stream"| M1
  M1 -->|"stream: status + persist_state"| O
  O -->|"store persist_state"| S

  %% The mover talks to source/destination datastores, but those are mover-specific
```

One-paragraph explanation:
Zendesk keeps a single “real” job executor in the orchestrator. Data movers no longer implement job persistence + distributed locks. Instead, a job is the act of holding a streaming `RunJob` request open. The client dedupes creation with idempotency keys, retries on failure, stores checkpoints, and reconnects to resume. This collapses dangling-job cleanup, uniqueness, retries, and balancing into properties the client + load balancer already provide.

## 4. How it works — step by step
Running example used throughout:
- 💭 Assumption / hypothetical: We are moving account `acct_42` from `us-east` to `eu-west`.
- The orchestrator needs a mover to copy a dataset `tickets` plus incremental changes.
- The mover emits checkpoints as an opaque blob.

### The old model (classic job executor inside each data mover)
📄 From the source: the “obvious” design has a job DB and a lock service.

```mermaid
flowchart LR
  C["Orchestrator (client)"]
  W1["Mover worker A"]
  W2["Mover worker B"]
  DB["Job DB\n(job record + checkpoints)"]
  L["Lock service\n(etcd/Consul)"]

  C -->|"StartJob"| W1
  W1 -->|"persist job + state"| DB
  W1 -->|"acquire lock(jobId)"| L
  W1 -->|"checkpoint updates"| DB

  %% failover
  W1 -. crash .-x
  W2 -->|"find unlocked incomplete job"| DB
  W2 -->|"acquire lock(jobId)"| L
  W2 -->|"resume from checkpoint"| DB
```

### The new model (job == streaming request)
Numbered flow (based on the source’s described behavior):
1. Orchestrator calls `RunJob(idempotency_key=K, config=C, persisted_state=S0)` and keeps the stream open.
2. Load balancer routes the stream to some mover instance (say `Mover A`).
3. `Mover A` begins moving data and streams progress messages.
4. Each progress message includes an updated `persist_state` blob (opaque bytes).
5. Orchestrator stores the latest `persist_state` as `S1`, `S2`, ... in its own storage.
6. If the stream drops (network, deploy, crash), the orchestrator retries `RunJob` with the same `K` and latest stored checkpoint `S_latest`.
7. The new mover instance resumes from that checkpoint.

Sequence diagram (including resumption on a different instance):

```mermaid
sequenceDiagram
  participant O as Orchestrator
  participant LB as LoadBalancer
  participant A as MoverA
  participant B as MoverB
  participant SS as StateStore

  O->>LB: RunJob(K, config, persisted_state=empty)
  LB->>A: stream RunJob(K, config, persisted_state=empty)
  A-->>O: status: copying tickets, persist_state=S1
  O->>SS: put(K, S1)
  A-->>O: status: copied up to pk=120044, persist_state=S2
  O->>SS: put(K, S2)

  Note over O,A: connection drops (deploy, crash, network)

  O->>SS: get(K) => S2
  O->>LB: RunJob(K, config, persisted_state=S2)
  LB->>B: stream RunJob(K, config, persisted_state=S2)
  B-->>O: status: resumed from S2, persist_state=S3
  O->>SS: put(K, S3)
```

Where this meets the original requirements (mapping to the source’s claims):
- **Durability**: the mover can be stateless if the client persists checkpoints.
- **Fault tolerance**: reconnection can land on a different instance.
- **Resumption**: checkpoint blob is sent back on reconnect.
- **Uniqueness**: the client ensures only one active stream per job.
- **No dangling jobs**: when the stream ends, work stops.

## 5. Deep dive — internals
### `RunJob` as an API contract (what the messages look like)
In simple terms: Instead of “create a job then poll it”, the client opens one streaming call that *is* the job, and the server continuously sends progress plus a checkpoint for resumption.

A minimal gRPC-ish shape consistent with the source’s fields:

```text
rpc RunJob(RunJobRequest) returns (stream RunJobEvent)

RunJobRequest:
- idempotency_key: string
- config: bytes or structured fields (job parameters)
- persisted_state: bytes (last checkpoint from previous run)

RunJobEvent:
- status: structured progress state
- persist_state: bytes (new checkpoint to store)
```

Why this contract reduces complexity:
- 📄 From the source: status is pushed, not polled.
- 📄 From the source: the server doesn’t need a lock API if the client only opens one stream.
- 🧠 Engineering knowledge: the server implementation becomes “pure function-ish” over time: given (config, checkpoint) it makes forward progress and periodically emits new checkpoints.

Visual: request/response evolution over time:

```text
Time --->

Request:   RunJob(K, config, persisted_state=S2)
Response:  event(status=..., persist_state=S3)
           event(status=..., persist_state=S4)
           event(status=done, persist_state=S_final)
```

### Idempotency in the `RunJob` world (what exactly is deduped?)
In simple terms: The same idempotency key ties together retries and reconnects, so “same job” is recognized even if the client resends the request many times.

📄 From the source: idempotency keys are presented as the clean way to prevent duplicate job creation.
In a `RunJob` world, there are two related dedupe problems:
- **Start dedupe**: do we accidentally start two separate jobs for the same intent?
- **Concurrent execution**: do we accidentally run the same job in parallel?

A practical pattern:
- The client generates key `K` once per intended job.
- The client enforces *one active stream per key*.
- The server treats requests with the same key as referring to the same logical job.

Worked example (hypothetical):

| Scenario | What happens | Why it’s safe |
|---|---|---|
| client times out waiting for first bytes | client retries `RunJob(K, ...)` | server can accept; client still keeps a single stream “active” by canceling older attempt |
| network drops mid-stream | client reconnects with `persisted_state=S_latest` | server resumes instead of restarting |
| bug opens 2 streams for same key | duplicates can happen | this is the client responsibility in Zendesk’s model |

🧠 Engineering knowledge: if you cannot trust clients to enforce single-stream-per-key, you would need server-side fencing (leases, locks, or compare-and-swap epoch tokens) to prevent concurrent execution.

### “No dangling jobs” via connection liveness (and why it resembles structured concurrency)
In simple terms: The open stream is a leash. If the client lets go (disconnects), the job stops, so jobs can’t run forever unnoticed.

📄 From the source: Zendesk’s new model has “no such thing as a dangling job”, because work only happens while the client is actively waiting.

Recreated mental model:

```text
Old world:
- Job exists independently in server DB.
- If client disappears, server may keep running.
- Need TTLs, scavengers, policies.

New world:
- Job exists only while stream exists.
- No stream => no work.
- Cleanup is automatic at disconnect.
```

🧠 Engineering knowledge: structured concurrency tries to prevent “background tasks that outlive their owner scope”. Here, the “scope” is literally the open connection. This is a strong and simple invariant, but it only holds if (a) the server stops doing work when the stream ends, and (b) the client actually keeps the stream open when it wants progress.

### Stateless servers by pushing checkpoints to the client (benefits and risks)
In simple terms: The mover doesn’t store job progress. It sends a checkpoint blob to the orchestrator, which stores it and returns it on reconnection.

📄 From the source: Zendesk includes `persist_state` in the stream, and the client stores it “somewhere” and sends it back as `persisted_state`.

A concrete checkpointing loop (hypothetical):

```text
Every N seconds or M records:
1) mover computes checkpoint S
2) mover emits event(..., persist_state=S)
3) orchestrator writes S to its DB keyed by idempotency_key
```

Benefits (aligned with the source):
- Server instances can be replaced freely (no job DB migrations, no distributed coordination).
- New movers in any language avoid building “job store + lock + scavenger” subsystems.

Risks / constraints (also consistent with the source’s caveats):
- **Trust**: if the client can lie about state, it can cause skipped work.
- **Security**: the persisted blob must not contain secrets or authorization material.
- **Compatibility**: versioning the blob matters when you deploy new mover versions.

Small “blob versioning” table (recommended engineering practice):

| Field | Purpose |
|---|---|
| `version` | decode/upgrade rules |
| `payload` | actual checkpoint data |
| `checksum` | detect corruption |

### Workload balancing “for free” (when it’s true, and when it isn’t)
In simple terms: If each job is one long-lived request, then the load balancer can spread jobs by spreading active requests.

📄 From the source: Zendesk points out Istio’s default least-active-requests behavior.

A simplified model:

```text
If each job consumes ~1 stream and similar CPU/IO,
then active_streams(instance) approximates load(instance).
```

Counterexample (engineering caveat):

| Two jobs | Streams count | Real load |
|---|---:|---:|
| job A (tiny) + job B (huge) | 2 streams | could be 100x different |

🧠 Engineering knowledge: if job costs vary widely, you may need explicit scheduling (queue + worker pull) or request routing with weights / cost hints.

## 6. Scaling & performance math
💭 Assumption / hypothetical: 100 concurrent account moves, each requiring 1 continuous data-mover job.

### Classic job executor inside each mover
- Each mover needs a job DB write rate for checkpoints.
- Each mover needs lock acquisition/renewal traffic.
- Each mover needs background scanning for unowned jobs.

If each job checkpoints every 5 seconds:
- Checkpoint writes per second: 
  
  \[
  100\ \text{jobs} \times \frac{1\ \text{checkpoint}}{5\ \text{s}} = 20\ \text{writes/s}
  \]

That’s not huge, but the operational overhead is the coordination and correctness, not raw throughput.

### `RunJob` streaming model
In Zendesk’s model:
- Server-side job DB writes go to ~0 (server is stateless).
- The orchestrator writes checkpoints instead.

Connections:
- One job ≈ one open stream.
- With 100 jobs, you have ~100 long-lived connections.

If you run 10 mover instances:
- Ideal balance: ~10 streams per instance.
- Least-active-requests routing gets close to that automatically *when streams represent similar work*.

Real bottleneck to watch:
- 🧠 Engineering knowledge: long-lived streaming requests can bottleneck on connection limits, per-connection memory, and head-of-line effects in proxies. The design shifts the primary scaling concern from “job coordination correctness” to “stream fanout + resource limits per connection”.

At 10x scale (1000 jobs):
- You likely need to raise proxy/sidecar connection limits and tune keepalives.
- You may need to reduce event frequency (checkpoint less often) or compress progress messages.

At 100x scale (10,000 jobs):
- You may need sharding: multiple orchestrators (clients) and multiple mover fleets, or a higher-level scheduler.
- The “trust the client with state” model may become harder if there are many heterogeneous clients.

## 7. Design decisions & alternatives
Comparison (what to choose when):

| Approach | How it works | Pros | Cons | Best when |
|---|---|---|---|---|
| Classic job DB + distributed locks | server persists job + state; workers lock and execute; clients poll | works with dumb clients; server controls scheduling | complex failure modes, coordination, dangling cleanup, duplicated logic across services | many clients; untrusted clients; need server-driven scheduling |
| Queue + worker model (SQS/Kafka/Redis) | jobs are messages; workers consume, checkpoint externally | good throughput, backpressure, visibility | still needs dedupe + idempotency + state store; “status” becomes another system | discrete tasks; event-driven workloads |
| Zendesk `RunJob` streaming (this blog) | job == open stream; client persists state and retries; LB assigns | simplest mover servers; dangling jobs disappear; retries centralized | requires a capable/trusted client; concurrency control is client-driven | a small number of internal clients; long-lived workflows with strong orchestrator |

📄 From the source: Zendesk explicitly calls out “we have far more servers than clients (one client for the foreseeable future)” as a reason the trade is worth it.

## 8. Failure scenarios & operations
| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| Mover instance crashes mid-job | stream ends unexpectedly | job pauses | orchestrator reconnects `RunJob` with latest `persisted_state` | keep checkpoints frequent enough; graceful shutdown drains streams |
| Network blip / proxy restart | gRPC stream reset | temporary pause | client retries with backoff | configure keepalive, timeouts, and retry budget |
| Orchestrator crash | no active stream | movers stop doing work (good) | orchestrator restarts and resumes by reading stored checkpoint | orchestrator must persist checkpoints durably |
| Client bug opens 2 streams for same job | duplicate progress, possible write conflicts | uniqueness violated | stop one stream; reconcile state | enforce single-stream-per-key invariant in client |
| Checkpoint storage outage | cannot store `persist_state` | resumption may lose progress | fall back to in-memory checkpoint; pause moves | redundant storage; write-ahead of checkpoints |
| Malicious/faulty client sends bad `persisted_state` | mover fails validation or silently skips | data loss / inconsistency risk | validate checkpoints, fail closed; require checksums | keep blob minimal; include version + checksum; restrict who can call mover |
| Hot instance (uneven job cost) | high CPU/IO despite few streams | latency / instability | drain streams, route new ones elsewhere | add cost hints, weighted routing, or explicit scheduler |
| Human escalation path stalls | move paused waiting for operator | extended downtime risk | operator resume/abort | clear runbooks + alerts + SLOs |

Operational notes (practical):
- 🧠 Engineering knowledge: instrument “active streams”, “stream duration”, “retry rate”, and “checkpoint size”.
- 📄 From the source: job importance can change retry policy (automatic vs human-in-loop).

## 9. Critical evaluation
Strengths (aligned to the source):
- **Large complexity reduction** in each data mover: fewer moving parts (no lock service, no job DB, no scavenging).
- **Clear invariants**: no stream ⇒ no work (dangling jobs vanish).
- **Better responsibility placement**: retries/backoff/human escalation live where workflow context exists (the orchestrator).

Weaknesses / hidden assumptions:
- **A “smart client” is mandatory**: the orchestrator becomes the real job executor; if it’s down, nothing progresses.
- **Trust boundary**: pushing state to clients is only safe for internal trusted clients, as Zendesk notes.
- **Uniqueness is client-enforced**: if the client violates “one active request per job”, the server-side system has no lock to save you.
- **Work == connection** is not always true: connection count may not correlate with load.

Potential improvements (engineering suggestions):
- Add a server-issued **fencing token** (epoch) per `RunJob` session; mover rejects stale epochs to prevent concurrent sessions.
- Validate checkpoints with checksums and strict decoding; fail closed on unknown versions.
- Consider a hybrid: keep `RunJob` streaming, but store checkpoints server-side if clients are many/untrusted.

## 10. Interview angle (Staff / Principal)
How to present the design:
- Start from requirements: durability, resumption, uniqueness, dangling jobs.
- Explain the classic DB+locks solution and why it’s operationally complex.
- Pitch the key reframing: **“job == long-lived streaming request”**.
- Highlight where responsibilities move: client handles retries, dedupe, and state.
- Call out constraints: trusted client, few clients, connection-based balancing.

Follow-up questions with model answers:

1) **Q: How does this guarantee uniqueness without locks?**
   <details><summary>Answer</summary>
   It doesn’t intrinsically guarantee it server-side. Zendesk’s model relies on the orchestrator enforcing “only one active `RunJob` stream per idempotency key”. If that invariant can’t be trusted, you add server-side fencing (epochs/leases) or revert to a lock-based design.
   </details>

2) **Q: What happens when the mover crashes mid-transfer?**
   <details><summary>Answer</summary>
   The stream ends. The orchestrator treats that as a request failure and retries `RunJob` with the latest stored `persisted_state`. The new instance resumes from that checkpoint. The durability/fault tolerance shifts to client-side checkpoint persistence.
   </details>

3) **Q: Isn’t pushing state to the client unsafe?**
   <details><summary>Answer</summary>
   It can be, which is why Zendesk says “don’t do this unless you trust the client”. You must ensure the blob contains no authorization-sensitive material, and you should validate/version/checksum it. For untrusted clients, keep the `RunJob` API but store checkpoints on the server.
   </details>

4) **Q: Why does streaming improve dangling jobs?**
   <details><summary>Answer</summary>
   Because liveness becomes “the client is still connected and waiting”. When the connection drops, the server stops work. There’s no need for TTL scans or “did the client forget?” heuristics. This is analogous to structured concurrency: child work can’t outlive its parent scope.
   </details>

5) **Q: When would you NOT use this design?**
   <details><summary>Answer</summary>
   When you have many external/untrusted clients, when work must continue even if a client disappears (true background jobs), or when you need central scheduling/preemption. In those cases, server-side job persistence + locks/leases (or a queue-based scheduler) is more appropriate.
   </details>

Common mistakes candidates make:
- Treating “streaming” as equivalent to “durability” (it isn’t; you still need checkpoints).
- Missing the trust boundary and assuming client-provided state is safe.
- Assuming connection-count always represents load; ignoring job heterogeneity.

## 11. Key insights & reusable patterns
- **Turn liveness into a simple invariant** (open connection == “still cared about”).
- **Centralize retries where context exists** (the orchestrator knows importance and can involve humans).
- **Exploit existing infrastructure** (load balancer request balancing) instead of building custom job assignment.
- **Use idempotency keys everywhere** for “create-like” operations and any retryable long-running intent.

## 12. Common misconceptions
- “If you stream responses, you don’t need checkpoints.” (False: streams break; resumption needs state.)
- “Stateless movers mean no state exists.” (False: state exists, it’s just stored by the orchestrator.)
- “No locks means no duplicates.” (False: duplicates are prevented by client discipline + idempotency, not by server enforcement.)

## 13. Revision cheat sheet
- **Classic job executor**: DB for job records + checkpoints, lock service for uniqueness, polling for status.
- **Zendesk approach**: one streaming `RunJob`, idempotency key, checkpoints pushed to client, reconnect resumes.
- **Key invariant**: no stream ⇒ no work ⇒ no dangling jobs.
- **Key constraint**: trusted, capable client that enforces single active stream per job.

## 14. Self-test questions
1) What requirement does “open connection == liveness” primarily solve?
<details><summary>Answer</summary>
Dangling jobs. If the client disconnects, work stops, so jobs can’t run indefinitely after the client forgets.
</details>

2) Why are idempotency keys especially important for `StartJob`-style APIs?
<details><summary>Answer</summary>
Because network/client errors can prevent the client from seeing the response; without idempotency, retries can create duplicate jobs that do the same work twice.
</details>

3) In the `RunJob` model, where does durability come from?
<details><summary>Answer</summary>
From persisting checkpoints outside the mover (in Zendesk’s case, in the orchestrator/client’s storage). The mover can be stateless but the system is still durable because the client stores `persist_state` and replays it as `persisted_state` on reconnect.
</details>

4) What breaks if the client opens two `RunJob` streams for the same job?
<details><summary>Answer</summary>
Uniqueness breaks. Two mover instances may run the same job concurrently, potentially causing duplicate writes or conflicts.
</details>

5) Why does least-active-requests load balancing work well for this design?
<details><summary>Answer</summary>
Because each long-lived `RunJob` stream corresponds to one active job, so distributing connections distributes jobs—assuming jobs are roughly similar in cost.
</details>

6) Name one situation where you would keep the `RunJob` API but still store state server-side.
<details><summary>Answer</summary>
When clients are untrusted or numerous, or when you cannot rely on clients to persist checkpoints correctly. Server-side storage preserves correctness without trusting the client.
</details>

## ✅ Source coverage map
| Source section / point | What it says (1 line) | Where covered in this note |
|---|---|---|
| Background: Account moves at Zendesk | Accounts live in regions; account moves support near-zero downtime migrations and capacity balancing | 📰 plain English; §2 |
| Central orchestrator + data movers | Orchestrator coordinates lifecycle; data movers move bytes per datastore | 📰 plain English; Keywords |
| Acquisition integration challenge | New datastore requires new mover unless you can migrate to supported store | 📰 plain English; §2 |
| Focus on job management | Data movers implement jobs; this post focuses on simplifying job execution | 📰 plain English; §2 |
| What is a job? | Long-running + monitored for completion | 📰 plain English; Prereq 1 |
| Continuous replication jobs | Movers often run continuously until account move completes | 📰 plain English; Keywords |
| Typical API | `StartJob`, `GetStatus`, `StopJob` | 📰 plain English; Keywords |
| Durability requirement | Server must not forget jobs across crash/restart | 📰 plain English; §2 |
| Fault tolerance requirement | Containers die; another must take over | 📰 plain English; §4 |
| Resumption requirement | Interruptions shouldn’t restart from scratch | 📰 plain English; Prereq 4 |
| Uniqueness requirement | Don’t run same job in parallel | 📰 plain English; §4; Deep dive idempotency |
| Dangling jobs requirement | Detect and stop jobs the client forgot | 📰 plain English; Deep dive liveness |
| Obvious architecture | DB + lock service (etcd/Consul possible) | §4 old model diagram; Keywords |
| Execution/resumption story | Persist job + state; lock ownership; pickup by other worker | §4 old model diagram |
| Dangling jobs mitigation | Only execute inactive job when client calls `GetStatus` | 📰 plain English; §2 |
| Duplicate jobs problem | Client error can create immediate dangling job; duplicates cause conflicts/failures | 📰 plain English; §2 |
| Insight: idempotency keys | Client-supplied key makes retries safe and prevents duplicate job creation | 📰 plain English; Prereq 3; Deep dive idempotency |
| Brutally simple interface | “Jobs as requests” introduces status + fragility problems | 📰 plain English; §3 |
| Streaming responses | Use streaming (gRPC/HTTP) for live status vs polling | 📰 plain English; Prereq 2 |
| Reconnect + resume | New `RunJob` request resumes from latest state using same key & config | 📰 plain English; §4 sequence diagram |
| Remove lock API and job store | New interface eliminates server lock + job store | 📰 plain English; §3 diagram |
| No dangling jobs | Work happens only while client holds connection | Deep dive liveness; §4 |
| Structured concurrency analogy | Connection-held scope prevents runaway jobs | Deep dive liveness; Keywords |
| Job assignment | Client one request at a time removes need for explicit assignment/locks | 📰 plain English; §4 |
| Errors and retries | Client retries; client can escalate to human for important moves | 📰 plain English; §8; Interview Q/A |
| Workload balancing | Connections as proxy for jobs lets Istio LB balance | 📰 plain English; Prereq 5; Deep dive balancing |
| Storing state via client | Stream includes `persist_state`; client stores and sends back `persisted_state` | 📰 plain English; §4; Deep dive stateless |
| Trust and security caveat | Don’t do this unless you trust client; avoid auth-sensitive data in state | 📰 plain English; Deep dive stateless; §9 |
| Original motivation note | Statelessness motivated design; coordination removal may be bigger win | 📰 plain English; §9 |
| Why/when it works | Client has behavior like “not forgetting jobs” and “one request per job” | §7; §9 |
| Outer-layer executor remains | Orchestrator is a glorified job executor; approach consolidates it | 📰 plain English; §3 |
| Benefit for unwritten movers | New movers focus on data movement, not job execution complexity | 📰 plain English; §2 |
| Coupling discussion | Lightweight coupling can be beneficial despite “decoupling” instinct | §9; Key insights |
| Epilogue: job systems | Multi-language needs made off-the-shelf unclear; less code is better | 📰 plain English; §7 |
| Closing lesson | Use system context to reduce complexity by orders of magnitude | 📰 plain English; Key insights |

## References
- Freedium mirror (local cached source text was derived from this mirror): `https://freedium-mirror.cfd/https://zendesk.engineering/less-is-more-improving-job-execution-by-ditching-the-job-executor-d00eff680de4`
- Original Zendesk Engineering URL: `https://zendesk.engineering/less-is-more-improving-job-execution-by-ditching-the-job-executor-d00eff680de4`
