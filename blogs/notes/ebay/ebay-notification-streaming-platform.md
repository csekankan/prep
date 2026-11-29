# eBay's Notification Streaming Platform — Explained

> **Concept:** 13-notifications
> **Source:** [eBay's Notification Streaming Platform: How eBay Handles Real-Time Push Notifications at Scale](https://innovation.ebayinc.com/stories/ebays-notification-streaming-platform-how-ebay-handles-real-time-push-notifications-at-scale/) · eBay · Jul 13, 2022
> **Related sources used:** none
> **Access notes:** Used the locally saved source text at `/Users/kjana/Downloads/blogs/sources/cache/ebay-notification-streaming-platform.md` (includes the article text + figure captions, but not the original rendered diagrams). Diagrams below are recreated from the text.
> **Reading time:** ~45 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

📄 From the source: eBay built a **high-throughput event streaming platform** inside a **microservice architecture** so external partners can subscribe to eBay business events (product feed updates, bid status changes, shipment updates) and receive **HTTP push notifications** in real time.

📄 From the source: The high-level flow is:

1. An external subscriber creates a subscription via the **eBay Notification Public API**.
2. The subscription is stored as notification configuration **metadata**.
3. An event producer publishes an event (via REST or a message queue).
4. The raw event is delivered to the event streaming platform.
5. The platform resolves matching subscriptions from the metadata store and performs “complex event processing”.
6. The platform pushes the event to subscribers via HTTP.

📄 From the source: A key challenge was **broadcast notifications**: the domain team needed the platform to push a broadcast event to **20,000 subscribers** “in real time”.

📄 From the source: Their naive approach (“load all subscriptions from DB, then process and dispatch”) was too slow and, worse, it **blocked the event-processing thread** while it fetched/processed the full list, increasing end-to-end latency and risking timeouts.

📄 From the source: They considered offloading to a dedicated distributed streaming system like **Flink** or **Spark**, but decided it was a poor fit because:

- The work here is **not stateful stream computation**; it is mostly “enriching the raw event with several blocking-service calls”.
- eBay’s **microservice ecosystem** (CI/CD, frameworks, internal integrations, monitoring/alerting) is “mature and comprehensive”, and adopting a separate streaming framework would mean giving up those conveniences.

📄 From the source: They also note the core problem is not “microservice-specific”: even if you adopt another streaming system, **broadcast still requires decomposing and optimizing a long-running fan-out task**.

📄 From the source: Their solution is a sequence of optimizations that keep the microservices approach, but make broadcast scalable:

1. **Reconstructable data partitioning**: split the subscription dataset into partitions that can be reconstructed efficiently for distribution and reprocessing.
2. **Materialized view**: precompute the list of partitions (time windows) so the event processor can fetch partition boundaries in (near) constant time rather than scanning linearly.
3. **Reactive (non-blocking) pipeline**: build the event processing pipeline with **Reactive Streams** so stages are asynchronous and concurrency is controlled by **backpressure**.
4. **Distributed processing via a message queue**: instead of running all subtasks in one instance/threadpool, publish each partition-subtask to a task queue so the cluster shares the work.
5. **Caching with task affinity**: route tasks deterministically to queue partitions so the same instance tends to process the same subset of subscription partitions, enabling effective instance-local caching; prevent **cache stampede** with **Caffeine `AsyncCache`** (store a `CompletableFuture` per key so concurrent reads share one in-flight fetch).

📄 From the source: After these changes, when an instance receives a broadcast event, it only needs to:

1. Split the broadcast task into subtasks.
2. Submit subtasks to the task queue.
3. Acknowledge back to the upstream message broker.

📄 From the source: This removed a **message consumption timeout** problem (the instance no longer does the long-running fan-out work inline) and produced a “scalable, near-optimal (most computations are cached)” platform while still leveraging eBay’s microservice ecosystem.

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| Broadcast notification | One inbound event must be pushed to many subscribers (e.g., 20,000), forcing a large fan-out workload. |
| Unicast notification | One inbound event maps to one (or a small number of) subscriber(s), so the system can fetch a small set of subscriptions and respond quickly. |
| Subscription | A record saying “subscriber X wants events of type/topic Y under rules Z”, stored as configuration metadata. |
| Metadata store | The database/storage holding subscriptions and other notification configuration used to resolve recipients. |
| Event streaming platform | The set of services that ingest raw events, resolve subscriptions, enrich/transform, and deliver pushes. |
| Event producer | A service that emits business events (via REST or message queue) into the platform. |
| Event processor | A service instance that consumes raw events and performs subscription resolution + dispatch or task-splitting. |
| HTTP push | Server-initiated delivery over HTTP to subscriber endpoints (often implemented as outbound HTTP requests). |
| Complex event processing | In this article: enrichment/processing that may include multiple blocking service calls, not heavy stateful aggregation. |
| Long-running task | Work that takes long enough to exceed broker/client timeouts if done in the hot consumption path (e.g., huge fan-out). |
| Reconstructable partitioning | A partitioning scheme where any partition can be “reconstructed” quickly (identified and queried) without scanning/sorting the full dataset. |
| Pagination partitioning | Splitting by page number/offset; often expensive to reconstruct “page 200” because DB must scan/skip earlier pages. |
| UTC timestamp (`createdAt`) | The immutable creation time of a subscription; used as an indexed, chronological key for partitioning. |
| Time-series data | Data naturally ordered by time; useful for range queries like `createdAt BETWEEN start AND end`. |
| Monotonically increasing | Values only move forward; here, `createdAt` increases for newly created rows, making historical windows stable. |
| Window size (`m`) | The number of subscriptions per group/window when creating partitions. |
| Time window (`W_k`) | The `[start_ts, end_ts]` bounds for the k-th subscription group, used to fetch only that group’s subscriptions. |
| Materialized view | A precomputed table-like structure storing the windows so they can be fetched quickly, refreshed on inserts. |
| Reactive Streams | A standard for asynchronous stream processing with backpressure; implemented in Java by libraries like Reactor/RxJava/Akka Streams. |
| Backpressure | A flow-control signal so downstream can slow upstream, preventing unbounded buffering and overload. |
| DAG (directed acyclic graph) | A graph of pipeline stages/operators without cycles, describing how data flows through transformations. |
| Operator | A pipeline stage (map/flatMap/buffer/window/parallel transform) composing the DAG in Reactive Streams. |
| Reactive connector/client | A message queue client exposing asynchronous/reactive APIs so ingestion/egress participate in backpressure. |
| Fan-out | Creating many per-subscriber notification deliveries from one event. |
| Fire-and-forget | A task pattern where the producer enqueues work and doesn’t wait for the full computation synchronously. |
| Task queue / message queue | Broker used to distribute subtask messages across a cluster (e.g., Kafka/RabbitMQ/Pulsar; implementation not specified). |
| Transactional send | Publishing multiple subtask messages atomically with broker semantics so you don’t lose/duplicate tasks inconsistently. |
| Task affinity / partition affinity | Routing tasks deterministically to partitions so the same consumer instance repeatedly sees the same subset of data. |
| Cache stampede | Many concurrent misses for the same key cause a thundering herd of backend calls, harming latency and reliability. |
| Read-through cache | Cache that loads from backend on miss; if uncontrolled, concurrent misses can stampede. |
| Caffeine `AsyncCache` | Java cache whose values are futures; concurrent loads share one in-flight `CompletableFuture`. |
| `CompletableFuture` | A Java promise-like object representing an asynchronous computation result used to coalesce concurrent cache loads. |

## TL;DR (5 bullets max)

- **Broadcast at 20k scale breaks “load everything and fan-out inline”**: it blocks the consumer thread and triggers broker timeouts.
- **Partition subscriptions by immutable `createdAt` into reconstructable time windows**, then process windows concurrently.
- **Precompute windows in a materialized view** refreshed on subscription inserts to avoid linear scans for every broadcast.
- **Use Reactive Streams + backpressure** to build a non-blocking pipeline, then **distribute window-subtasks via a queue** to use the whole cluster.
- **Add task affinity + async caching** so repeated window processing hits instance-local caches while preventing cache stampedes.

## 1. Prerequisites — concepts you need first

### Partitioning for parallel fan-out

**What it is:** Partitioning means splitting one big dataset (all subscriptions) into smaller chunks that can be processed independently and in parallel.

**Why it matters here:** Broadcast requires touching “many” subscriptions. If you can split the recipient list into chunks, you can spread the work across threads or machines.

**How it works (tiny example):** Suppose 12 subscriptions must be notified for topic `shipment.updated`. With window size \(m=4\), we build 3 partitions: `[1..4]`, `[5..8]`, `[9..12]`. Each partition becomes a separate task message. Three workers can process them concurrently.

### Why offset-based pagination is slow to reconstruct

**What it is:** Offset pagination asks the DB for “page k” by scanning/ordering rows and skipping the first \(k \cdot pageSize\) rows.

**Why it matters here:** The blog wants a partitioning where “partition 200” can be reconstructed efficiently for distribution/retry, without scanning the entire table each time.

**How it works (tiny example):** If you request page 200 with `LIMIT 200 OFFSET 39800`, many databases still must walk/skip ~39,800 rows (and often also sort) before returning 200 rows. Doing this repeatedly to enumerate all pages becomes linear in total rows.

### Range queries on an indexed timestamp

**What it is:** A range query like `WHERE createdAt BETWEEN start AND end` is efficient if `createdAt` is indexed.

**Why it matters here:** eBay uses the subscription’s immutable `createdAt` as the partition key. The “time window” becomes the partition identifier.

**How it works (tiny example):** If there’s an index on `(topicId, createdAt)`, querying one window can be close to “seek to start” + “read next m rows” instead of scanning unrelated rows.

### Materialized views (as precomputed partition metadata)

**What it is:** A materialized view stores the result of a query physically, so reads are fast, and it is refreshed when base data changes.

**Why it matters here:** Enumerating all time windows by scanning the subscription table is still linear in the number of subscriptions. Precomputing windows makes “get all windows” fast.

**How it works (tiny example):** Maintain a table `subscription_windows(topicId, windowId, startTs, endTs, count)` updated on each subscription insert. Then “get all windows” is just `SELECT * FROM subscription_windows WHERE topicId=?`.

### Reactive Streams and backpressure

**What it is:** Reactive Streams is a standard for asynchronous pipelines where consumers can signal demand. Backpressure limits how much work is in flight.

**Why it matters here:** Broadcast fan-out mixes many I/O calls (DB reads, service calls, HTTP pushes). Blocking threads wastes CPU and causes timeouts. Backpressure prevents “buffer everything” overload.

**How it works (tiny example):** Downstream can request only 1,000 notifications at a time. If the HTTP push stage slows, upstream stages automatically slow ingestion rather than piling up millions of pending deliveries in memory.

### Cache stampede and async coalescing

**What it is:** A cache stampede happens when many requests miss the same key concurrently and all hit the backend at once.

**Why it matters here:** Parallel operators can all call “load subscription metadata” before the cache is populated, amplifying backend load and increasing latency.

**How it works (tiny example):** Store `cache[key] = future` on first miss. All concurrent misses await the same future. With Caffeine `AsyncCache`, the first thread triggers the load; others reuse the in-flight `CompletableFuture`.

## 2. The problem

📄 From the source: eBay’s event streaming platform supports partner subscriptions and real-time push delivery. A major requirement was **broadcast** fan-out to **20,000 subscribers**.

📄 From the source: The “simple” design that works for unicast does not work for broadcast:

- For **unicast**, it is feasible to fetch a small set of subscriptions from the DB, process, and dispatch.
- For **broadcast**, fetching all 20,000 subscriptions and processing them becomes a long-running task.

📄 From the source: Two specific issues show up with the naive broadcast approach:

- **Latency**: loading and processing 20,000 rows is slow.
- **Blocking**: the event processing thread is blocked until it finishes, which increases overall pipeline latency.

📄 From the source: They wanted to keep the microservices architecture rather than adopting Flink/Spark because the workload is mostly enrichment via blocking service calls, and because eBay already has a mature microservice ecosystem (CI/CD, internal integration, alerting/monitoring, framework upgrades).

🧠 Engineering knowledge: The core shape of this problem is: **one message in → N messages out**, where \(N\) can be 20,000. If you do “N” in the broker consumer thread, you risk:

- Broker consumer timeouts (no poll/ack/commit within the configured interval).
- Huge memory growth (queues of pending pushes).
- Cascading failure (downstream push endpoints slow, retries multiply).

## 3. The solution at a glance

📄 From the source: The solution is to decompose broadcast into many **reconstructable time-window subtasks**, precompute window boundaries, run an **end-to-end reactive pipeline**, distribute subtasks via a **message queue**, and use **task affinity + caching** for speed and reliability.

```mermaid
flowchart LR
  subgraph Ext["External partner"]
    Sub["Subscriber app"]
  end

  subgraph eBay["eBay notification streaming platform (microservices)"]
    API["Notification Public API"]
    Meta["Metadata store\n(subscriptions + config)"]
    Win["Subscription windows\n(materialized view/table)"]
    InQ["Upstream queue\n(raw events)"]
    EP["Event processor\n(split + enqueue)"]
    TaskQ["Task queue\n(partitioned)"]
    Worker["Subtask worker(s)\n(fetch window + fan-out + enrich)"]
    Cache["Instance-local caches\n(subscriptions, configs, enrichments)"]
  end

  Prod["Event producer\n(REST or MQ)"]
  Down["Subscriber endpoints\n(HTTP push)"]

  Sub -->|"create subscription"| API -->|"persist"| Meta
  Meta -->|"update windows"| Win

  Prod -->|"publish raw event"| InQ -->|"consume"| EP
  EP -->|"fetch windows"| Win
  EP -->|"enqueue window subtasks"| TaskQ
  Worker -->|"consume window tasks"| TaskQ
  Worker -->|"fetch subscriptions in window"| Meta
  Worker -->|"use caches"| Cache
  Worker -->|"push notifications"| Down
```

One paragraph: The key trick is to avoid “load all 20,000 subscriptions and process them in one hot path.” Instead, treat “broadcast” as a set of independent, reconstructable tasks: each task corresponds to a time window over `createdAt` (a deterministic range query). Precompute those windows, enqueue tasks per window, and let many instances process them concurrently with reactive backpressure. Pin windows to queue partitions to improve caching and avoid repeated backend calls.

## 4. How it works — step by step

### Running example (we’ll trace this end-to-end)

💭 Assumption / hypothetical: Topic is `shipment.updated`. There are 20,000 subscriptions for this topic, each with immutable `createdAt`. Window size \(m=200\) subscriptions per window.

Example subscription rows (simplified):

| subscriptionId | topic | createdAt (UTC) | endpoint |
|---|---|---|---|
| s0001 | shipment.updated | 2022-01-01T00:00:10Z | `https://p1.example/push` |
| s0002 | shipment.updated | 2022-01-01T00:00:13Z | `https://p2.example/push` |
| ... | ... | ... | ... |
| s20000 | shipment.updated | 2022-07-12T18:21:05Z | `https://p20000.example/push` |

### Step-by-step flow (numbered)

1. 📄 From the source: A partner has already created subscriptions via the Notification Public API; subscriptions live in a metadata store.
2. 📄 From the source: A producer publishes an event (REST or queue). The raw event lands in the upstream message queue.
3. 📄 From the source: An event processor instance consumes the raw event.
4. 📄 From the source: The processor fetches the list of subscription partitions (time windows) from the materialized view (instead of generating them by scanning subscriptions).
5. 📄 From the source: The processor creates one subtask per time window and sends those subtasks transactionally to the task queue.
6. 📄 From the source: The processor immediately acknowledges the raw event back to the upstream broker (so it doesn’t time out).
7. 📄 From the source: Many instances in the cluster consume window-subtasks.
8. 📄 From the source: Each subtask worker queries subscriptions in its window (`createdAt BETWEEN startTs AND endTs`) and fans out notifications.
9. 📄 From the source: During processing, the pipeline does enrichment that may involve blocking service calls, but is implemented in a reactive, non-blocking style with backpressure.
10. 📄 From the source: With task affinity, a worker tends to repeatedly process the same partitions, enabling effective local caching and reducing external calls.

### Sequence diagram (control plane + data plane)

```mermaid
sequenceDiagram
  participant Sub as Subscriber
  participant API as Notification API
  participant Meta as Metadata store
  participant Win as Windows view
  participant InQ as Upstream queue
  participant EP as Event processor
  participant TaskQ as Task queue
  participant W1 as Worker instance
  participant Endp as Subscriber endpoint

  Sub->>API: CreateSubscription(topic, endpoint, filters)
  API->>Meta: INSERT subscription row
  Meta->>Win: Refresh last window row

  Note over InQ,EP: Broadcast event arrives
  InQ->>EP: Consume RawEvent(e)
  EP->>Win: SELECT windows for topic
  EP->>TaskQ: Publish subtask per window
  EP->>InQ: Ack/commit raw event

  TaskQ->>W1: Consume WindowTask(windowId, startTs, endTs)
  W1->>Meta: SELECT subscriptions WHERE createdAt in [start,end]
  loop for each subscription in window
    W1->>Endp: HTTP push notification
  end
```

## 5. Deep dive — internals

### Reconstructable partitioning with immutable `createdAt`

In simple terms: **Use creation time to define “chunks”** of subscriptions so any chunk can be fetched quickly and deterministically.

📄 From the source: eBay evaluated common partitioning approaches like hashing and pagination, and found pagination inefficient for reconstruction (“to reconstruct page 200, you need to sort the entire dataset and iterate until the 200th page is reached” for their DB).

📄 From the source: They choose `createdAt` (UTC timestamp) because it is chronologically ordered, indexed, immutable, and monotonically increasing.

Worked example: build windows from sorted subscriptions.

💭 Assumption / hypothetical: \(m=3\) for a small demo. Subscriptions for one topic, sorted by time:

| i | subscriptionId | \(t_i =\) createdAt |
|---:|---|---|
| 1 | s1 | 10:00:01 |
| 2 | s2 | 10:00:02 |
| 3 | s3 | 10:00:05 |
| 4 | s4 | 10:00:06 |
| 5 | s5 | 10:00:07 |
| 6 | s6 | 10:00:10 |

Group into windows of size \(m=3\):

| window k | rows | time window \(W_k\) |
|---:|---|---|
| 0 | s1,s2,s3 | \([10:00:01, 10:00:05]\) |
| 1 | s4,s5,s6 | \([10:00:06, 10:00:10]\) |

Then subtask \(k\) can be reconstructed by querying:

- `WHERE createdAt >= W_k.start AND createdAt <= W_k.end`

🧠 Engineering knowledge: You usually also need **tie-breaking** because timestamps can collide (two subscriptions created at the same time). Common fixes:

- Include `(createdAt, subscriptionId)` as the ordering key and store both bounds.
- Or store `windowId` plus a stable cursor (e.g., primary key range) in the window metadata.

This detail isn’t specified in the blog, so treat it as an implementation consideration.

### Boosting partition enumeration via a materialized view

In simple terms: **Don’t compute windows at broadcast time**; keep a precomputed list of windows that updates on inserts.

📄 From the source: Even if fetching windows is lighter than fetching all subscriptions, generating all windows still takes **linear time** in the number of subscriptions. With 20,000 subscriptions, enumerating windows via repeated DB queries/iterations becomes time-consuming and can become the next bottleneck.

📄 From the source: Because `createdAt` is immutable and monotonically increasing and \(m\) is constant, **historical windows don’t change**. Only the last window changes when new subscriptions arrive.

📄 From the source: So they propose a materialized view containing all time windows, refreshed on new subscription creation. Then the event processor can fetch windows directly in **constant time** (as described in the blog).

Recreated Figure 2 as dataflow:

```mermaid
flowchart TD
  API["Notification Public API"] -->|"INSERT subscription"| SubTbl["Subscription table"]
  SubTbl -->|"trigger refresh\n(update last window)"| Win["Materialized view / table\n(time windows)"]
  EP["Event processor"] -->|"SELECT windows"| Win
```

🧠 Engineering knowledge: Many databases support materialized views with refresh policies; if not, you can simulate it with a normal table updated by:

- a DB trigger on insert,
- an application-side write (dual-write), or
- an async consumer that maintains the window table (eventually consistent).

The blog mentions both alternatives: “simulated by using a database table or a distributed in-memory data grid” with you handling refresh yourself.

Concrete schema sketch (hypothetical):

| Column | Meaning |
|---|---|
| `topicId` | Event type/topic the window belongs to |
| `windowId` | Sequential id (0..N) |
| `startCreatedAt` | First createdAt in the window |
| `endCreatedAt` | Last createdAt in the window |
| `count` | How many subscriptions in the window (≤ m) |

### Building a reactive event processing pipeline

In simple terms: **Compose asynchronous stages with backpressure** so you don’t block threads while doing I/O-heavy enrichment and fan-out.

📄 From the source: Typical pipelines have multiple stages and require orchestrating multiple units into a DAG, managing concurrency at each stage. They tried Java Concurrency API and Reactive Streams API, and chose **Reactive Streams**.

📄 From the source: Their goal is “an asynchronous, non-blocking event processing pipeline” to maximize performance. Reactive Streams operators enable:

- parallel async transformation
- fan-in and fan-out
- grouping/windowing/buffering

📄 From the source: Combined with a reactive message queue client, they can build an end-to-end reactive pipeline “with built-in flow control based on backpressure.”

Recreated Figure 3:

```mermaid
flowchart LR
  In["Inbound events\n(reactive connector\n+ backpressure)"] --> P["Reactive pipeline\n(parallel transforms,\nnon-blocking calls,\nbuffer/window/group)"]
  P --> Out["Downstream queue\n(reactive connector\n+ backpressure)"]
```

🧠 Engineering knowledge: “Non-blocking” in practice means:

- Use async I/O (HTTP clients, DB drivers, MQ clients) so threads aren’t parked.
- Keep a bounded number of in-flight operations (backpressure).
- Avoid turning async into blocking by calling `.get()`/`.join()` on futures on an event-loop thread.

### Distributed processing: enqueue one subtask per window

In simple terms: **Use the message queue as the cluster’s work scheduler** for window subtasks.

📄 From the source: Even after partitioning, the number of subtasks can still be large. They give an example that “even with a window size of 200, 20,000 subscriptions can end up with 200 subtasks.” (This is a direct quote; see Critical evaluation for a note on the arithmetic.)

📄 From the source: A single instance’s thread pool parallelism is bounded by CPU cores; oversizing diminishes marginal benefits. So the ideal solution is to distribute subtasks across the cluster.

📄 From the source: Because each subtask is “simple fire-and-forget”, they use a message queue for distribution.

Recreated Figure 4:

```mermaid
flowchart TD
  InQ["Upstream queue\n(raw events)"] --> EP["Event processor instance\n(consumes raw event)"]
  EP -->|"fetch windows"| Win["Windows view"]
  EP -->|"transactional publish\n(window subtasks)"| TaskQ["Task queue"]

  subgraph Cluster["Processing cluster"]
    W1["Worker instance A"] -->|"fetch subscriptions\nfor its window"| Meta["Metadata store"]
    W2["Worker instance B"] -->|"fan-out pushes"| Push["HTTP push stage"]
    W3["Worker instance C"] -->|"enrichment calls"| Enrich["External services"]
  end

  TaskQ --> W1
  TaskQ --> W2
  TaskQ --> W3
```

📄 From the source: They list distributed steps explicitly:

1. Event processor instance receives raw events from upstream message queue.
2. It queries the materialized view for all subscription partitions (time windows).
3. It generates subtasks for each time window and sends them to the message queue transactionally.
4. Cluster instances receive tasks with partition info (time window) inside.
5. Subtask consumer fetches subscriptions within the time window.
6. Subtask consumer fans out notifications per subscription.

📄 From the source: After this optimization, the processor only splits, submits, and acknowledges; the “message consumption timeout issue has gone.”

🧠 Engineering knowledge: The operational win is: the raw-event consumer can keep up with broker liveness requirements, while the heavy work runs in separate consumers that can be scaled independently (more instances, more partitions, more throughput).

### Caching with task affinity (partition affinity)

In simple terms: **Route the same windows to the same workers** so instance-local caches stay warm and reduce external calls.

📄 From the source: External service call latency and DB query latency can severely impact performance and reliability. Subscription data and configuration metadata “don’t change often”, so they want to cache aggressively.

📄 From the source: Round-robin assignment loses data affinity. Their idea: bind each immutable time window to a partition index, and bind instances to partitions, so each instance repeatedly processes the same set of windows.

Recreated Figure 5:

```mermaid
flowchart LR
  EP["Event processor\nsplits broadcast"] -->|"subtask i"| Part["Task queue partition\n(i % partition_count)"]
  Part -->|"consumed by"| Inst["Worker instance\nassigned to that partition"]
  Inst --> Cache["Instance-local cache\n(config + subscription lookups\n+ enrichment results)"]
```

📄 From the source: Their assignment algorithm:

1. Split broadcast into a subtask list with indexes.
2. Send each task to partition `(task_index % partition_count)`.
3. Each processor instance is assigned to a specific partition and only receives its subset.

🧠 Engineering knowledge: This is the same core idea as **Kafka partitioning** or “consistent routing”: stable mapping enables locality. The tradeoff is that rebalances (instance restarts, scaling events) can reshuffle partitions, causing cold caches temporarily.

### Preventing cache stampede with Caffeine `AsyncCache`

In simple terms: **Cache the in-flight work** (a future) so many concurrent misses collapse into one backend call.

📄 From the source: In a parallel pipeline, multiple operators can access cache simultaneously before a mapping exists and “direct all traffic from the read-through cache to the backend services” (cache stampede).

📄 From the source: They mention several options (prefill cache, application locks). They use **Caffeine `AsyncCache`**: the first request stores a `CompletableFuture` as the cache value; other requests wait on the same future.

Worked example (hypothetical):

1. 50 parallel tasks need config key `topicRules:shipment.updated`.
2. Cache miss occurs concurrently.
3. With `AsyncCache`, only the first miss runs `loadFromService()`.
4. Cache stores `CompletableFuture<Rules>`.
5. Other 49 callers await that future, then proceed without additional backend calls.

## 6. Scaling & performance math

We’ll do back-of-envelope math to see where the bottleneck is and how these optimizations help.

### Cost model for naive broadcast

📄 From the source: Broadcast must reach **20,000 subscribers**.

💭 Assumption / hypothetical:

- Fetching one subscription row + minimal metadata costs ~0.2 ms DB time on average (includes index walk and network).
- Per-subscriber push attempt costs ~20 ms average (HTTP round trip), but is I/O-bound and parallelizable.
- Consumer must ack the raw event within a broker timeout window (often tens of seconds; exact timeout not given).

Naive design does: fetch 20,000 subscriptions inline, then schedule 20,000 pushes.

- DB time: \(20{,}000 \times 0.2\,ms = 4\,s\) just to read recipient rows.
- If pushes are also started inline and downstream is slower than expected, the consumer can easily exceed message consumption timeouts.

📄 From the source: This is consistent with their reported “message consumption timeout issue”.

### After partitioning + distributed subtasks

Pick window size \(m=200\) (blog example). Then number of windows is roughly:

\[
\text{windows} \approx \lceil 20{,}000 / 200 \rceil = 100
\]

📄 From the source: The blog states “20,000 subscriptions can end up with 200 subtasks” with window size 200; we treat that statement as the source of truth, but the arithmetic suggests either a different effective \(m\), multiple topics per event, or another reason (see §9).

Even with 100–200 subtasks, the key changes are:

- The raw-event consumer work becomes: fetch window list + publish subtask messages + ack. That is small and predictable.
- Subtasks are spread across the cluster. If you have 20 worker instances, each processes ~5–10 windows per broadcast event.

### Why the materialized view matters

📄 From the source: Generating windows on-demand is linear in subscription count. If you do it per broadcast event, it becomes a recurring bottleneck.

With a precomputed windows table, “enumerate windows” is:

- DB query time roughly proportional to number of windows (100–200 small rows), not number of subscriptions (20,000 large rows).
- And windows are stable historically; you update only the tail window on insert.

### 10x / 100x scaling

💭 Assumption / hypothetical: subscriber count grows.

- **10x (200k subscriptions):** With \(m=200\), windows ≈ 1,000. This is too many tasks per broadcast if each task has overhead. You’d likely increase \(m\), batch tasks (one message contains multiple windows), or use hierarchical fan-out (first-level tasks allocate ranges).
- **100x (2M subscriptions):** Windows explode unless you change strategy. You’d likely need multi-level partitioning, shard by topic or tenant, and stronger caching + rate limiting on outbound HTTP.

🧠 Engineering knowledge: The real bottleneck often becomes **egress** (outbound HTTP push throughput, retries, and endpoint slowness), not DB reads. Backpressure, queue depth monitoring, and per-subscriber rate limits become critical.

## 7. Design decisions & alternatives

### Why not Flink/Spark for this case (per the blog)

| Option | Pros | Cons / why eBay didn’t choose it (per source) |
|---|---|---|
| Dedicated streaming engine (Flink/Spark) | Powerful distributed execution, stateful operators, checkpointing | 📄 From the source: workload is mostly enrichment with blocking calls, not stateful compute; adopting would give up microservice ecosystem conveniences |
| Microservices + partitioned subtasks + queue | Leverages existing platform ecosystem; flexible integration; easy scaling by adding consumers/partitions | Needs careful partitioning, caching, idempotency, and failure handling; more custom engineering |

### Partitioning strategy alternatives

| Partitioning strategy | Reconstructable? | Notes |
|---|---:|---|
| Offset pagination | Often no | 📄 From the source: “page 200” requires scanning/sorting/iterating to reach it. |
| Hash by subscriberId | Yes | Good for load distribution; harder to express “give me exactly m rows” without extra index work. |
| Time windows on `createdAt` | Yes | 📄 From the source: immutable, indexed, monotonic; enables deterministic range queries and stable historical windows. |

When to choose what:

- Choose **time windows** when rows have an immutable monotonic key and you need stable partitions for reprocessing.
- Choose **hash partitioning** when you need even load distribution and don’t care about “time locality”.
- Avoid **offset pagination** for large datasets where you need to reconstruct arbitrary partitions frequently.

## 8. Failure scenarios & operations

The blog doesn’t enumerate failures, so this section adds production considerations (marked as engineering knowledge) for the architecture it describes.

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| Windows view/table is stale (misses newest subscriptions) | Mismatch between subscription count and window coverage; metrics on window refresh lag | Some subscribers don’t receive broadcast | Rebuild windows table; replay missed broadcasts if possible | Make refresh transactional with subscription insert; monitor refresh latency |
| Task queue publish fails after splitting | Producer errors; missing tasks vs expected windows | Partial delivery of broadcast | Retry transactional publish; dead-letter raw event if needed | Transactional send; idempotent task IDs |
| Duplicate subtask messages | Task dedupe metrics; downstream duplicates observed | Subscribers may get duplicate pushes | Idempotency keys per event+subscription; dedupe at subscriber or platform | Use exactly-once where feasible; deterministic task IDs |
| Worker crash mid-window | Consumer lag spikes; unacked tasks | Some windows delayed | Broker redelivery; restart worker | Small tasks; checkpoint progress within window if needed |
| Cache stampede on hot keys | Backend QPS spike; cache miss burst | Latency spike; backend overload | Enable async coalescing | 📄 From the source: use Caffeine `AsyncCache` / prefill / locks |
| Downstream endpoint slow/5xx | HTTP error rates; increased retries; queue growth | Backlog, higher latency, potential cascading | Retry with backoff; circuit breaking; isolate bad endpoints | Backpressure; per-endpoint rate limiting; timeout budgets |
| Rebalance breaks affinity | Cache hit-rate drops after deploy/scale | Temporary latency increase | Warm caches; gradual scale changes | Sticky partition assignment; pre-warm critical keys |

🧠 Engineering knowledge: Observability you’d want:

- Time-to-ack for raw events, and “time to last subscriber delivered” per broadcast.
- Task queue depth/lag per partition.
- Cache hit rate + load time + stampede indicators.
- HTTP push latency/error rates; top slow endpoints.

## 9. Critical evaluation

- **The partitioning idea is strong**: immutable, indexed keys make partitions stable and reconstructable, which is great for retries and distribution.
- **Materialized view freshness is a real risk**: correctness depends on the refresh path; you need careful transactional semantics (or acceptance of eventual consistency).
- **The blog’s subtask arithmetic is unclear**: it says window size 200 and 20,000 subscriptions yields 200 subtasks. That contradicts simple division (100). This likely reflects an unstated detail (multiple topics per broadcast, smaller effective windows, or another partition dimension).
- **Egress is usually the dominating bottleneck** at large fan-out: DB optimization helps, but outbound HTTP capacity, retries, and slow endpoints often dominate tail latency and cost.
- **Affinity improves caching but fights elasticity**: autoscaling and failures cause rebalances, which reduce cache warmth. You should plan for cold-start behavior and protect backends.

## 10. Interview angle (Staff / Principal)

How to present this design:

- Start from the symptom: broadcast fan-out blocks the consumer thread and triggers broker timeouts.
- Describe the decomposition: reconstructable partitioning + precomputed window metadata.
- Explain execution: reactive pipeline + distributed task queue + affinity caching.
- Close with operations: idempotency, retries, observability, and downstream protection.

Follow-up questions (with answers):

1. **How do you guarantee you notify every subscriber exactly once?**  
   🧠 Engineering knowledge: In practice you aim for at-least-once delivery with idempotency. Generate an idempotency key per `(eventId, subscriptionId)` and dedupe in the push layer (or have subscribers dedupe). Exactly-once across HTTP endpoints is rarely achievable.

2. **What happens if new subscriptions are created while a broadcast is in flight?**  
   🧠 Engineering knowledge: Define semantics: “broadcast to subscriptions existing at event time” vs “include late subscribers”. With window metadata refreshed on insert, you can snapshot window list at split time to define a stable recipient set.

3. **Why is `createdAt` a good partition key? What are the pitfalls?**  
   📄 From the source: immutable + monotonic + indexed, so historical windows are stable.  
   🧠 Engineering knowledge: collisions and skew: many rows can share timestamps; late inserts or clock issues can break monotonic assumptions; you may need a tie-breaker key.

4. **How do you prevent a single slow subscriber endpoint from stalling the broadcast?**  
   🧠 Engineering knowledge: Per-endpoint timeouts, retry budgets, circuit breakers, and isolating slow endpoints into separate queues. Use backpressure so the system degrades gracefully instead of OOMing.

5. **What metrics would you put on dashboards/SLOs?**  
   🧠 Engineering knowledge: end-to-end broadcast latency p50/p95/p99, task queue lag, worker throughput, cache hit rate, and outbound HTTP success rate/latency. Alert on window refresh lag and backlog growth.

Common mistakes:

- Doing fan-out synchronously in the broker consumer thread.
- Using offset pagination for large datasets and assuming page k is cheap.
- Adding parallelism without backpressure (leading to unbounded buffering).
- Caching without stampede protection.

## 11. Key insights & reusable patterns

- **Decompose long-running fan-out into reconstructable partitions** so you can distribute, retry, and cache effectively.
- **Precompute stable partition metadata** (materialized view/table) when partitions change slowly.
- **Backpressure-first pipelines** are safer under downstream slowness than “spawn threads and hope”.
- **Queue-based task distribution** turns one service into a scalable cluster computation without adopting a full streaming engine.
- **Affinity + async cache coalescing** is a powerful combination for I/O-heavy, repeated lookups.

## 12. Common misconceptions

- “If it’s streaming, you need Flink/Spark.”  
  📄 From the source: Not necessarily. If your work is mostly I/O-bound enrichment and you already have a strong microservice platform, a queue + reactive pipeline can be a better fit.

- “Pagination is a cheap way to partition.”  
  📄 From the source: Not for reconstructing deep pages; many DBs must scan/skip to reach high offsets.

- “More threads always increases throughput.”  
  📄 From the source: Thread pools are limited by CPU; oversizing can reduce marginal benefit. Distributed tasks can scale better.

## 13. Revision cheat sheet

- **Problem**: broadcast fan-out to 20k subscribers blocks event processing and causes timeouts.
- **Partition key**: immutable, indexed, monotonic `createdAt`.
- **Partition unit**: time window \(W_k = [startTs, endTs]\) containing \(m\) subscriptions.
- **Speedup #1**: precompute windows in materialized view/table refreshed on insert.
- **Speedup #2**: split event into window subtasks and enqueue them.
- **Execution**: reactive pipeline + backpressure, distributed workers.
- **Reliability**: transactional task publish, idempotency, retries, DLQ, stampede-safe async caching.

## 14. Self-test questions

1. Why is “offset pagination” often a poor partitioning scheme for reconstructing arbitrary partitions?
<details><summary>Answer</summary>
Because deep pages require scanning/skipping many rows (and often sorting), so “reconstruct page 200” is \(O(n)\) in rows skipped. This makes repeated enumeration and random partition reconstruction expensive.
</details>

2. Why does an immutable, monotonic `createdAt` make time windows stable?
<details><summary>Answer</summary>
If new rows always have newer timestamps, older windows never change. Only the last window grows, so precomputed window metadata remains valid and cheap to maintain.
</details>

3. What does “reconstructable partitioning” buy you operationally?
<details><summary>Answer</summary>
You can deterministically recreate the exact partition for retry/replay, distribute work across machines, and reason about completeness without scanning the full dataset.
</details>

4. What is backpressure and why does it matter for push notification fan-out?
<details><summary>Answer</summary>
Backpressure lets slow downstream stages reduce upstream ingestion, limiting in-flight work and memory usage. For fan-out, it prevents the system from buffering an unbounded number of pending HTTP pushes when endpoints slow down.
</details>

5. What’s a cache stampede and how does `AsyncCache` help?
<details><summary>Answer</summary>
A stampede is many concurrent cache misses for the same key, causing many backend calls. `AsyncCache` stores a future as the value, so concurrent misses share a single in-flight load and await its completion.
</details>

6. Why does task affinity improve caching?
<details><summary>Answer</summary>
If the same worker repeatedly processes the same partitions/windows, its instance-local cache is more likely to contain the needed subscription/config/enrichment data, reducing repeated external calls.
</details>

7. What’s the key reason distributing subtasks fixes “message consumption timeout”?
<details><summary>Answer</summary>
The raw-event consumer stops doing the long-running fan-out inline. It only splits and enqueues subtasks, then acknowledges promptly, keeping within broker liveness/timeout requirements.
</details>

## ✅ Source coverage map

| Source section / point | What it says (1 line) | Where covered in this note |
|---|---|---|
| Title + date + author | “eBay's Notification Streaming Platform…”, Jul 13, 2022, Xiaoye Wang | Header + 📰 plain English |
| Intro | Built high-throughput event streaming platform in microservices for partners subscribing to business events | 📰 plain English; §2 |
| Figure 1 caption + 1–6 steps | High-level flow: subscription API → metadata → producer → raw event → resolve subs/CEP → HTTP push | 📰 plain English; §3 diagram |
| Broadcast challenge | Need broadcast pushes to 20,000 subscribers in real time | 📰; §2; TL;DR; §6 |
| Unicast vs broadcast contrast | Unicast can fetch subscription and dispatch; broadcast cannot load all subs efficiently | 📰; §2 |
| Problem with naive approach | Loading all 20,000 blocks event thread and increases latency | 📰; §2; §6 |
| Flink/Spark option considered | Offload long task to Flink/Spark | 📰; §7 |
| Consideration 1 | Processing isn’t stateful; mostly enrichment with blocking calls | 📰; §7 table; §5 reactive pipeline |
| Consideration 2 | eBay microservice ecosystem is mature (CI/CD, integrations, monitoring, etc.) | 📰; §2; §7 |
| “Scale doesn’t change” point | Even with other systems, must decompose/optimize long-running task | 📰; §11 |
| Reconstructable partitioning section | Split long-running task into subtasks that fetch subsets | 📰; §1 partitioning; §5 partitioning |
| Pagination inefficiency example | Reconstructing page 200 requires sorting + iterating/skipping | §1 pagination; §12 misconception; §7 alternatives |
| Chosen criterion | `createdAt` UTC timestamp, chronologically ordered, indexed, immutable | §1 range queries; §5 partitioning |
| Matrix grouping idea | Sort chronologically, group into windows of size m, derive time windows \(W_k\) from first/last timestamp | §5 worked example; §13 |
| Two-phase broadcast process | (1) split task into time-window subtasks, (2) process concurrently | 📰; §4 numbered flow; §5 distributed processing |
| Materialized view section | Generating windows on demand still linear and slow as n grows | §5 materialized view; §6 |
| “Historical windows stable” argument | Monotonic createdAt means historical windows same; update only last window | §5 materialized view; §14 Q2 |
| Figure 2 caption | Subscription insert triggers refresh; processor fetches windows from view | §5 “Figure 2” diagram |
| Portability note | If DB lacks materialized view, simulate with table or in-memory grid and manage refresh | §5 materialized view (engineering note) |
| Reactive pipeline section | Pipelines are DAGs; concurrency control is tricky; chose Reactive Streams | §5 reactive pipeline |
| Reactive operators list | Parallel transform, fan-in/out, grouping, windowing, buffering | §5 reactive pipeline |
| Reactive MQ client | End-to-end reactive with flow control/backpressure | §1 reactive streams; §5 reactive pipeline |
| Figure 3 caption | Inbound via reactive connector → pipeline → downstream queue connector | §5 “Figure 3” diagram |
| Distributed processing motivation | 20k subs + window size 200 → many subtasks; threadpool bounded by cores | §5 distributed processing; §6 |
| “Fire-and-forget” property | Broadcast subtask is simple fire-and-forget, so MQ can distribute | §5 distributed processing |
| Figure 4 caption | Task distribution via MQ | §5 “Figure 4” diagram |
| Distributed steps 1–6 | Consume raw event → query windows → enqueue tasks → cluster consumes → fetch subs by window → fan-out | §5 distributed steps list; §4 flow |
| Post-optimization behavior | Split tasks, submit, ack broker; timeout issue gone | 📰; §4; §5 |
| “Confirms value” note | Confirms value of reconstructable partitioning strategy | §11 key insights |
| Caching with affinity section | External call latency hurts; subscription/config change rarely; cache aggressively | §5 caching; §8 |
| Task affinity algorithm 1–3 | Use `task_index % partition_count`; instances assigned to partitions | §5 caching + diagram |
| Cache stampede issue | Parallel operators can stampede backend on misses | §1 cache stampede; §5 stampede section; §8 |
| Mitigations listed | Prefill or app locks; Caffeine AsyncCache using CompletableFuture | §5 stampede; §14 Q5 |
| After optimizations | Solved broadcasting; scalable near-optimal platform; computations cached; kept microservices ecosystem | 📰 conclusion; §11 |
| Conclusion section | Techniques apply to long-running task optimization in microservices | 📰; §11 |
| References list | Wampler “Fast Data Architectures…”, Kleppmann “Making Sense of Stream Processing” | References |

## References

📄 From the source: Dean Wampler. “Fast Data Architectures for Streaming Applications.”

📄 From the source: Martin Kleppmann. “Making Sense of Stream Processing.”

