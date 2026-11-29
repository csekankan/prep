# FOQS: Scaling a Distributed Priority Queue (MySQL-backed) — Explained

> **Source:** [FOQS: Scaling a distributed priority queue](https://engineering.fb.com/2021/02/22/production-engineering/foqs-scaling-a-distributed-priority-queue/) · Engineering at Meta · 2021-02-22  
> **Related sources used:** [MySQL InnoDB MVCC (undo logs, row versions)](https://dev.mysql.com/doc/refman/8.0/en/innodb-multi-versioning.html) · [MySQL InnoDB purge / history list length](https://dev.mysql.com/doc/refman/8.0/en/innodb-purge-configuration.html)  
> **Access notes:** Fully accessible via `WebFetch`.  
> **Reading time:** ~55 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

📄 From the source: Meta (Facebook) runs thousands of internal services and microservices. Many of them would like to do work **asynchronously** (later, in the background) to smooth peak traffic, improve reliability, and schedule work for the future. To do that, they need a queueing primitive that can hold work durably and let many consumers process it safely.

📄 From the source: **FOQS (Facebook Ordered Queueing Service)** is that primitive: a **fully managed, multitenant, persistent, horizontally scalable distributed priority queue** built on **sharded MySQL**. The team published the design so others can reuse the ideas.

### What FOQS is used for

📄 From the source: FOQS supports hundreds of use cases across the stack, including:

- **Async**, Facebook’s general-purpose asynchronous compute platform (notifications, integrity checks, scheduled posts, etc.).
- **Video encoding** (split an upload into many jobs, queue them, process later).
- **Language translation** (break expensive work into parallel jobs).

All these workloads need: durability, large backlogs, delayed delivery, and priority ordering.

### The API surface (what a client does)

📄 From the source: FOQS exposes a Thrift API with five operations:

- **Enqueue**: add an item to a topic.
- **Dequeue**: get items from one or more topics (by priority + deliver-after time).
- **Ack**: confirm successful processing (delete the item).
- **Nack**: processing failed; make it eligible for redelivery later (optionally with updated metadata).
- **GetActiveTopics**: discover which topics currently have work.

### The data model: namespace → topic → item

📄 From the source: FOQS organizes data as:

- **Namespace**: the multitenancy unit (“this is one queueing use case”). Each namespace gets guaranteed capacity measured as **enqueues per minute**.
- **Topic**: a logical priority queue within a namespace. Topics are **cheap and dynamic**: they “exist” when they have items and “disappear” when empty.
- **Item**: one queued message. Key fields include:
  - **Priority**: a user-specified **32-bit integer** (lower number = higher priority).
  - **Payload**: immutable binary blob up to **10 KB**.
  - **Metadata**: mutable binary blob (recommended only a few **hundred bytes**).
  - **Dequeue delay / `deliver_after`**: when the item becomes eligible.
  - **Lease duration**: how long a consumer has to ack/nack after dequeue.
  - **TTL**: how long the item can live before deletion.
  - **FOQS item ID**: assigned on enqueue; it encodes the shard identity and a **64-bit primary key** so any host can route operations to the owning shard.

📄 From the source: Each item is stored as **one row in a MySQL table** on the appropriate shard.

### How enqueue works (single-host view)

📄 From the source:

1. A client sends **Enqueue** to a FOQS host.
2. The host buffers the request and immediately returns a promise/future (so enqueue can be handled asynchronously internally).
3. Each MySQL shard has a corresponding worker thread/process that drains the buffer and inserts rows into that shard.
4. When the insert completes, FOQS fulfills the promise and returns success/failure to the client.

📄 From the source: FOQS also uses a **circuit breaker** to protect MySQL shards. A shard is marked unhealthy based on **slow queries** (>\(x\) ms average over a rolling window) or **error rate** (>\(x\%\) average over a rolling window). When unhealthy, the worker stops taking more work until the shard recovers.

### How dequeue works (the core scalability trick)

📄 From the source: The dequeue API requests items by providing a list of `(topic, count)` pairs; for each topic, FOQS returns up to `count` items, ordered by:

1. **Priority** (lower integer first).
2. **deliver_after** (older/earlier deliver-after first when priorities tie).

📄 From the source: Naively, doing “pick the globally highest-priority item” across many MySQL shards would require lots of cross-shard queries per dequeue. FOQS instead builds two key in-memory structures on each host:

1) **Per-shard in-memory index**

📄 From the source: Each shard maintains an in-memory index of the primary keys of items that are **ready to deliver**, sorted by priority. This index is updated when items become ready (enqueues, and other transitions).

2) **Prefetch Buffer**

📄 From the source: In the background, FOQS continuously:

- finds candidate “next best” keys across its shards via a **k-way merge** over those per-shard sorted indexes,
- issues targeted SQL selects to fetch those rows,
- marks them as “delivered” in MySQL (to avoid double delivery),
- stores them in an in-memory **Prefetch Buffer** so that **Dequeue mostly becomes a memory read**.

📄 From the source: The prefetch buffer also tracks **demand** per topic (dequeue request rate) and replenishes items proportional to that demand (hot topics get more prefetched items).

### Leases + ack/nack (how redelivery works)

📄 From the source: When an item is dequeued, its **lease** starts. The consumer must:

- **Ack** within the lease to confirm success (FOQS deletes the row).
- **Nack** to request redelivery later (FOQS updates the row, including a new deliver_after, and optionally updated metadata).

📄 From the source: If neither happens before the lease expires, FOQS applies the customer’s retry policy:

- **At-least-once**: make item available for redelivery.
- **At-most-once**: delete it when the lease expires (may lose work on consumer failure).

### Why FOQS is pull-based (push vs pull)

📄 From the source: FOQS chose a **pull** model (consumers ask for work) because their workloads vary widely in:

- desired end-to-end latency (milliseconds → days),
- processing capacity over time,
- priority semantics,
- regional affinity constraints.

Pull keeps the queue layer simpler and pushes rate control decisions to consumers, while FOQS supports discoverability via routing and `getActiveTopics`.

### What “Facebook scale” looked like (numbers they report)

📄 From the source: FOQS experienced exponential growth and now processes **close to one trillion items per day**, with processing backlogs reaching the order of **hundreds of billions of items** (which also demonstrates tolerance for downstream outages).

### Two hard production problems they highlight

1) **Checkpointing to avoid MySQL MVCC “history list” pain**

📄 From the source: FOQS runs background threads that update item states based on timestamps (e.g., “make deferred items ready”, “expire leases”, “purge expired items”). A naive query like `WHERE timestamp_column <= now()` creates large locking/history overhead in InnoDB (they mention InnoDB keeping old versions in a linked “history list”, which slows reads when it grows).

📄 From the source: FOQS uses **checkpointing**: track the last processed timestamp as a lower bound, and query within a bounded range:

- `WHERE last_checkpoint <= timestamp_column AND timestamp_column <= now()`

This bounds the number of rows involved and reduces history list growth and read/update cost.

2) **Disaster readiness across regions**

📄 From the source: Each MySQL shard is replicated to **two additional regions**. Replication is asynchronous across regions, but the MySQL binlog is also persisted to another building in the same region **synchronously**.

📄 From the source: For data center drains or maintenance, they:

- put the primary in **read-only** until replicas catch up (usually **a few milliseconds**),
- promote a replica in another region to be the new primary,
- reassign the shard to a FOQS host in that region to reduce cross-region traffic.

📄 From the source: FOQS also implements:

- **Enqueue forwarding**: if a host is overloaded, forward the enqueue to a host with capacity.
- **Global rate limiting** per namespace across all regions (namespaces are the multitenancy unit).

### What they’re working on next

📄 From the source: Near-term focus areas include handling multiple simultaneous failure domains, improving enqueue load balancing and dequeue discoverability as data becomes more globally distributed, and expanding features for workflows/timers/strict ordering.

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| Meta / Facebook | The company operating FOQS; the blog post is from “Engineering at Meta.” |
| FOQS (Facebook Ordered Queueing Service) | A fully managed internal distributed priority queue service built on sharded MySQL. |
| Queue | A durable buffer of work items to be processed asynchronously. |
| Priority queue | A queue where each item has a priority and higher-priority items are delivered first. |
| Distributed priority queue | A priority queue spread across many machines/shards while preserving ordering by (priority, deliver_after) per topic. |
| Multitenant | One service instance hosts many independent customers/use cases (namespaces) with isolation guarantees. |
| Persistent / durable | Items are stored on disk (MySQL rows) so they survive crashes and can be redelivered. |
| Asynchronous computing | Executing work later/out of band (not inline with the original request) to smooth load and improve reliability. |
| Microservice | A small service that may enqueue work to be processed later by another service/worker pool. |
| Producer | A service that enqueues items into FOQS. |
| Consumer | A service that dequeues items from FOQS and processes them. |
| Namespace | The multitenancy unit in FOQS; corresponds to one queueing use case with capacity limits. |
| Topic | A logical priority queue inside a namespace; dynamic and cheap to create by enqueueing. |
| Item | A queued message (one MySQL row) with priority, payload, metadata, delay, lease, and TTL. |
| Priority (32-bit int) | User-specified ordering; lower numbers are delivered first. |
| Payload | Immutable bytes carried by the item, up to 10 KB in FOQS. |
| Metadata | Mutable bytes (recommended small) that can be updated on nack to store partial progress. |
| `deliver_after` / dequeue delay | A timestamp after which an item becomes eligible for delivery (delayed queue semantics). |
| Lease | A time window after dequeue during which the consumer must ack or nack, or FOQS may redeliver. |
| Ack | API call that confirms success and deletes the item so it won’t be delivered again. |
| Nack | API call that requests redelivery (optionally delayed) and can update metadata instead of deleting. |
| Redelivery | FOQS making an item available again after a nack or lease expiry (for at-least-once semantics). |
| At-least-once | Delivery mode where duplicates are possible; consumers must be idempotent/deduplicate. |
| At-most-once | Delivery mode where no duplicates are delivered, but items can be lost on consumer failure. |
| TTL (time to live) | A time limit after which FOQS deletes items to bound storage. |
| Sharding | Partitioning data across many MySQL instances; each FOQS item lives on exactly one shard. |
| Shard | One MySQL database instance storing a subset of items. |
| Shard ownership | The rule that each shard is assigned to at most one FOQS host at a time for serving operations. |
| Shard Manager | Internal Meta service that assigns shards to FOQS hosts and helps route requests to the owner. |
| Thrift | The RPC framework FOQS uses to expose APIs to internal clients. |
| Buffer (enqueue path) | An in-memory queue on the FOQS host that holds incoming enqueues until shard workers write them to MySQL. |
| Promise / future | The async handle returned internally while an enqueue is being persisted to MySQL. |
| Circuit breaker | A protection mechanism that stops sending work to unhealthy shards (slow/erroring) until they recover. |
| Slow query | A signal used for shard health (>\(x\) ms average over a rolling window, per the post). |
| Error rate | Another shard health signal (>\(x\%\) average over a rolling window, per the post). |
| Dequeue API | API that requests items from one or more topics, returning up to N items per topic in priority order. |
| Prefetch Buffer | FOQS’s background-filled in-memory cache of “next items” so dequeue is mostly a memory read. |
| Per-shard index | An in-memory sorted index of ready-to-deliver primary keys per shard, used to find high-priority items. |
| K-way merge | Merging multiple sorted lists (one per shard) to efficiently find global top items. |
| Reduce operation | The host-level computation to select highest-priority items across the shards it owns. |
| Demand tracking | Measuring dequeue request rate per topic to prefetch proportionally for hot topics. |
| Pull model | Consumers poll/dequeue work when they are ready, rather than FOQS pushing work to them. |
| Push model | Alternative design where the queue would proactively push items to consumers, risking overload. |
| End-to-end processing delay | Time from item becoming eligible to being dequeued by a consumer; varies widely across workloads. |
| Checkpointing (FOQS) | Tracking a “last processed timestamp” lower bound so background scans update bounded ranges and avoid MVCC blowups. |
| MVCC / InnoDB history list | MySQL internals that can cause performance degradation when large update scans grow undo/history. |
| Disaster readiness | Design for losing a data center/region without losing data, enabled by cross-region replication. |
| Cross-region replication | Replicating each shard to two other regions (async) to survive regional loss. |
| MySQL binlog | The write-ahead log used for replication; the post notes it’s persisted synchronously to another building. |
| Read-only drain | Temporarily putting a primary in read-only to let replicas catch up before promotion. |
| Promotion | Making a replica the new primary for a shard during a failover or maintenance event. |
| Enqueue forwarding | FOQS host-to-host forwarding when the initial host is overloaded. |
| Global rate limiting | Enforcing per-namespace enqueue limits across all regions to preserve multitenant isolation. |

## TL;DR (5 bullets max)

- **📄 FOQS is a managed, multitenant, persistent distributed priority queue** built on **sharded MySQL**, exposing a Thrift API: enqueue, dequeue, ack, nack, getActiveTopics.
- **📄 Core trick for priority dequeue at scale**: an in-memory per-shard index + a **Prefetch Buffer** that continuously fetches “next best” items across shards (k-way merge) so the dequeue API is mostly a read from memory.
- **📄 Reliability comes from leases + ack/nack**: dequeued items are “delivered” with a lease; if not acked/nacked, they are redelivered (at-least-once) or deleted (at-most-once).
- **📄 FOQS scaled to ~1 trillion items/day** with backlogs of hundreds of billions, requiring optimizations like **checkpointing** to avoid MySQL MVCC/history-list pain.
- **🧠 If you remember one design pattern**: “**durable queue in a database + stateless queue hosts + shard ownership + background prefetch**” is a practical alternative to building a bespoke log/queue storage engine—when you manage MySQL carefully.

## 1. Prerequisites — concepts you need first

- **Priority queue**: items have a priority; lower number = higher priority (📄 FOQS uses a 32-bit int).
- **Delayed/timer queue**: items become available after `deliver_after` (📄 FOQS calls this dequeue delay).
- **Lease**: when a consumer dequeues an item, it “owns” it for a lease duration; if it doesn’t ack/nack, the item may be redelivered.
- **At-least-once vs at-most-once**
  - At-least-once: duplicates possible; consumer must be idempotent/deduplicate.
  - At-most-once: no duplicates, but item can be lost on failure.
- **Sharding**: partitioning data across multiple MySQL instances (“shards”).
- **MVCC / undo logs / history list (InnoDB)**:
  - **📄 InnoDB stores older row versions in undo logs** to support consistent reads and rollback ([MySQL MVCC docs](https://dev.mysql.com/doc/refman/8.0/en/innodb-multi-versioning.html)).
  - **📄 Deleted/updated rows aren’t physically removed immediately**; purge processes undo history; a long **history list length** hurts performance ([purge docs](https://dev.mysql.com/doc/refman/8.0/en/innodb-purge-configuration.html)).

## 2. The problem

### Context and requirements (functional + non-functional)

- **📄 Many internal services want asynchronous execution**: notifications, video encoding, translation, scheduling, integrity checks.
- **Functional**
  - Store items durably with priority + delay.
  - Support many independent queues/topics.
  - Provide redelivery/ack semantics.
  - Let consumers discover which topics currently have work.
- **Non-functional**
  - Multitenant: isolate customers (namespaces) so noisy neighbors don’t break others (📄).
  - Horizontal scale: sustained very high throughput (📄 ~1T items/day).
  - Large backlogs tolerated (📄 hundreds of billions).
  - Disaster readiness across regions (📄).

### Previous architecture and why it broke (the generic story)

FOQS is presented as the “managed queue layer” for thousands of microservices. The typical pain points that trigger such a system (🧠) are:

- Too many teams reimplementing “queue-ish” storage differently.
- Existing queues lacking one of: strict priority, large durable backlog, delayed delivery, multi-tenant isolation, or operational guarantees.

### Why the new solution is necessary

- **📄 FOQS aims to be a “boring” shared primitive**: enqueue work, process later, don’t lose it, and don’t build a special-purpose queue in every service.

## 3. The solution at a glance

```mermaid
flowchart LR
  Prod["Producer service"] -->|"Thrift: Enqueue"| R["Routing layer (Shard Manager lookup)"]
  Cons["Consumer service"] -->|"Thrift: Dequeue/Ack/Nack/GetActiveTopics"| R

  R --> H1["FOQS host (owns shards)"]
  R --> H2["FOQS host (owns shards)"]

  H1 --> S1["MySQL shard 1"]
  H1 --> S2["MySQL shard 2"]
  H2 --> S3["MySQL shard 3"]
  H2 --> S4["MySQL shard 4"]

  SM["Shard Manager"] --> R
  SM --> H1
  SM --> H2
```

One paragraph: **FOQS stores each queue item as a MySQL row** on a shard. **Each shard is owned by exactly one FOQS host** at a time (📄). Hosts buffer writes, run shard-specific workers, and maintain in-memory indexes of “ready” items. A background **Prefetch Buffer** continuously selects top-priority items across shards so dequeues are fast. **Ack/Nack** route directly to the owning host using the shard ID embedded in the item ID (📄).

## 4. How it works — step by step

### Running example

We’ll model a **video encoding** workload (similar to FOQS use cases, 📄): when a user uploads a video, we enqueue encoding tasks for multiple renditions (1080p, 720p, thumbnails).

We’ll use:

- Namespace: `video-encoding`
- Topic: `upload:12345` (one topic per upload) or `rendition:1080p` (one topic per rendition type)
- Priority: smaller is higher (e.g., live video > VOD)
- `deliver_after`: now (immediate) or in the future (backoff / scheduling)
- Lease duration: 60s (💭 example)

### 4.1 Enqueue (write path)

1. Producer calls **📄 `Enqueue`** with (namespace, topic, priority, payload, metadata, deliver_after, lease, TTL).
2. FOQS routes request to the correct host/shard (details depend on routing policy; shard manager provides mapping, 📄).
3. **📄 The host buffers the request** and returns a promise/future.
4. **📄 A per-shard worker drains the buffer** and inserts a row into the shard’s MySQL table.
5. On success, **📄 FOQS returns an item ID** that encodes **(shard ID + 64-bit primary key)**.
6. Host updates in-memory structures so the item becomes visible to the Prefetch Buffer when ready.

### 4.2 Dequeue (read path)

1. Consumer calls **📄 `getActiveTopics`** to learn which topics currently have items.
2. Consumer calls **📄 `Dequeue`** with a list of `(topic, count)` pairs.
3. FOQS uses the **Prefetch Buffer** to return up to `count` items per topic, ordered by (priority, deliver_after) (📄).
4. Returned items are marked “delivered” so they aren’t double-delivered (📄).
5. Consumer processes items and then **acks** or **nacks**.

### 4.3 Ack / Nack (completion)

1. Consumer sends **📄 Ack(item_id)** on success.
2. Consumer sends **📄 Nack(item_id, new_deliver_after, maybe metadata update)** on failure or retry with backoff.
3. **📄 Because the shard ID is embedded in the item ID**, the client can route ack/nack to the shard’s owning host via shard manager lookup.
4. **📄 Ack deletes the row**; **📄 Nack updates deliver_after + metadata**, keeping payload immutable.
5. If neither happens before lease expiry, FOQS redelivers (at-least-once) or deletes (at-most-once) depending on policy (📄).

### Sequence diagram (enqueue → dequeue → ack)

```mermaid
sequenceDiagram
  participant P as Producer
  participant R as Router (Shard Manager lookup)
  participant H as FOQS host (owns shard)
  participant M as MySQL shard
  participant C as Consumer

  P->>R: Enqueue(namespace, topic, priority, payload, deliver_after, lease)
  R->>H: Forward to owning host
  H->>H: Buffer + create promise
  H->>M: INSERT item row
  M-->>H: OK (pk)
  H-->>P: EnqueueResponse(item_id="shard:pk")

  C->>R: Dequeue([(topic, count)])
  R->>H: Forward (based on topic/shard routing)
  H-->>C: Items (lease started)

  C->>R: Ack(item_id)
  R->>H: Route by shard ID
  H->>M: DELETE FROM items WHERE pk=...
  M-->>H: OK
  H-->>C: Ack OK
```

## 5. Deep dive — internals

### 5.1 Data model: namespace, topic, item

**📄 Items** include: namespace, topic, priority (32-bit), payload (immutable, up to 10 KB), metadata (mutable, usually small), `deliver_after`, lease duration, item ID, TTL.

**🧠 A plausible MySQL schema (illustrative)**

💭 Not from the source; FOQS doesn’t publish exact schemas. This is the minimal shape implied by their described operations.

```sql
CREATE TABLE foqs_items (
  pk BIGINT PRIMARY KEY AUTO_INCREMENT,
  namespace VARBINARY(128) NOT NULL,
  topic VARBINARY(256) NOT NULL,
  priority INT NOT NULL,
  deliver_after TIMESTAMP(6) NOT NULL,
  lease_expires_at TIMESTAMP(6) NULL,
  status ENUM('ready','delivered') NOT NULL,
  payload BLOB NOT NULL,
  metadata BLOB NULL,
  ttl_expires_at TIMESTAMP(6) NOT NULL,
  retry_count INT NOT NULL DEFAULT 0,
  KEY idx_ready (namespace, topic, status, priority, deliver_after, pk),
  KEY idx_ttl (ttl_expires_at),
  KEY idx_lease (lease_expires_at)
);
```

Key design constraints:

- Priority ordering needs an index that supports “next N ready items for (namespace, topic) by (priority, deliver_after)”.
- Lease/TTL maintenance need time-based scans; FOQS later introduces **checkpointing** to bound those scans (📄).

### 5.2 Host architecture: shard ownership + workers + circuit breakers

#### Shard ownership

- **📄 Each MySQL shard is assigned to exactly one FOQS host** (at a time).
- **Why it matters (🧠)**
  - Avoids multi-writer coordination for in-memory indexes / prefetch.
  - Simplifies ack/nack routing and prevents write/write conflicts.
  - Makes host failure recovery a shard-reassignment problem.

#### Buffered workers for MySQL

- **📄 Enqueue path**: shard-specific worker drains an in-memory buffer and performs inserts.
- **📄 Ack/Nack path**: shard-specific buffers and workers delete or update rows.
- **📄 Circuit breaker**: FOQS marks shards unhealthy based on slow queries or high error rate; unhealthy shards stop accepting work until healthy.

**🧠 Why buffers matter**

- MySQL latency variance is real; buffering converts “spiky client load” into “smoother shard write load”.
- Buffers provide a place to implement backpressure and fail-fast when shards degrade.

### 5.3 Dequeue optimization: Prefetch Buffer + in-memory indexes

FOQS’s hardest problem is: **How do you quickly return the highest-priority ready items, when the data is spread across many MySQL shards?**

#### The naive approach (slow)

- Query each shard: “give me the top item for each topic” → you run many queries and then do a global reduce.
- At FOQS scale, those queries dominate cost and increase tail latency.

#### FOQS approach (📄)

- **📄 Each shard maintains an in-memory index** of primary keys for items that are ready to deliver, sorted by priority.
- **📄 Prefetch Buffer performs a background reduce**:
  - Do a **k-way merge** over the per-shard “top candidates” to identify global top items.
  - Fetch rows for those primary keys from MySQL.
  - Mark them “delivered” in the DB to prevent double delivery (📄).
  - Store them in a memory buffer so Dequeue can just pop items.
- **📄 Prefetch replenishment uses demand tracking**: topics dequeued faster get prefetched more aggressively.

**🧠 Intuition**

- You’re moving work from the latency-critical path (Dequeue RPC) to a background thread.
- The Dequeue call becomes a memory read + some bookkeeping, which scales far better.

### 5.4 Leases and delivery semantics (at-least-once / at-most-once)

- **📄 Lease starts at dequeue.**
- If the consumer crashes after dequeue but before ack/nack:
  - At-least-once: FOQS redelivers after lease expires.
  - At-most-once: FOQS deletes on lease expiry (meaning: item may be lost, 📄).

**🧠 What this implies for consumers**

- At-least-once requires idempotency. A common pattern:
  - Write results with a unique key = item ID; if already processed, skip.
  - Or use a dedupe table keyed by (namespace, item_id).

### 5.5 “Active topics” and topic dynamism

- **📄 Topics are cheap and dynamic**: they exist if they have at least one item.
- **📄 Consumers call `getActiveTopics`** to discover topics with work.

**🧠 Why this API is important**

- With thousands of topics per namespace (📄), scanning topics client-side is expensive.
- “Active topics” is a **routing/discoverability layer**: it helps consumers focus on queues that matter now.

### 5.6 Checkpointing: making time-based scans MySQL-friendly

FOQS runs background tasks like:

- make deferred items ready (`deliver_after <= now`)
- expire leases (lease timeout)
- purge TTL-expired items

#### What goes wrong without checkpointing (📄 + 🧠)

- **📄** These operations are often implemented as “update all rows where `timestamp_column <= now`”.
- **📄** FOQS explains that MySQL may need to lock updates to all rows with timestamps up to “now” and keeps old row versions in a linked list (history list).
- **🧠** In InnoDB MVCC terms, updates/deletes create undo history so consistent reads can reconstruct old versions ([MVCC docs](https://dev.mysql.com/doc/refman/8.0/en/innodb-multi-versioning.html)). Purge later clears that history, but purge can lag, and a large history list length slows reads/updates ([purge docs](https://dev.mysql.com/doc/refman/8.0/en/innodb-purge-configuration.html)).

#### The checkpointing idea (📄)

- **📄 FOQS maintains a lower bound** (“last processed timestamp”) for each background scan.
- Instead of:
  - `WHERE timestamp_column <= now`
- It becomes:
  - **📄 `WHERE last_checkpoint <= timestamp_column AND timestamp_column <= now`**

**Why this helps (🧠)**: you convert an unbounded “ever-growing” scan into a bounded sliding window. That reduces the number of rows you touch per iteration, lowers lock footprint, and keeps MVCC history from ballooning.

### 5.7 Pull vs push: why FOQS chose pull (📄)

- **📄 FOQS uses a pull-based interface**: consumers call `Dequeue` to fetch items.
- **📄 Motivation**: workloads vary widely in acceptable end-to-end delay (ms to days), processing rate (10s/min to 10+ million/min), priorities, and region affinity.
- **📄 Stated tradeoff**:
  - Pull keeps the queue layer simpler and gives consumers flexibility.
  - Push would require FOQS to solve consumer overload/backpressure more aggressively.

**🧠 Design implication**: pull shifts “how fast should we process?” to the consumer side (or consumer’s worker pool autoscaling), while FOQS focuses on discoverability (`getActiveTopics`) and efficient selection (Prefetch Buffer).

### 5.8 Disaster readiness and regional failover (📄)

- **📄 Each MySQL shard is replicated to two additional regions** (async cross-region replication).
- **📄 Binlog is persisted to another building in-region synchronously** (durability against single-building loss).
- **📄 Planned drain / maintenance**:
  1. Temporarily set MySQL primary to **read-only**.
  2. Wait for replicas to catch up (usually milliseconds).
  3. Promote replica to primary.
  4. Reassign shard to a FOQS host in the new primary’s region (to avoid expensive cross-region traffic).
- **📄 Routing improvements were needed** because promotions can create large regional capacity imbalance; FOQS enqueues should go to hosts with capacity, and dequeues should go to hosts with the highest-priority items.
- **📄 FOQS reliability optimizations**:
  - Enqueue forwarding when a host is overloaded.
  - Global per-namespace rate limiting (enqueues/min) across regions.

## 6. Scaling & performance math

### 6.1 Throughput from “~1 trillion items/day” (📄)

- **📄 FOQS processes close to 1 trillion items/day.**

\[
\frac{10^{12}\ \text{items}}{86{,}400\ \text{sec/day}} \approx 11.6 \times 10^6\ \text{items/sec}
\]

**🧠 Interpretation**

- That’s an average of ~11.6M items/s across the whole fleet. Peak rates can be much higher due to diurnal patterns, product launches, or downstream outages that later “catch up”.
- It also implies you must optimize for:
  - *few queries per item* (you can’t do many round-trips per dequeue)
  - *tight indexes* (so the DB work per operation is small)
  - *background work amortization* (Prefetch Buffer, checkpointing)

### 6.2 Backlog sizing intuition (📄 + 💭)

- **📄 Backlogs reached hundreds of billions of items**, reflecting ability to tolerate widespread downstream failures.
- 💭 If backlog \(B = 200 \text{ billion}\) and average item size (payload+metadata+row overhead) is \(s = 2 \text{ KB}\), storage is:

\[
200 \times 10^9 \times 2 \text{ KB} = 400 \times 10^{12} \text{ bytes} \approx 400 \text{ TB}
\]

**🧠 Takeaway**: backlog drives not just storage cost but also *background scan cost* (TTL/lease/ready scans), which is why checkpointing matters.

### 6.3 The real bottlenecks (🧠) and how FOQS addresses them

- **MySQL contention / tail latency**: buffering + shard-local workers + circuit breakers (📄) smooth and isolate.
- **Cross-shard priority selection**: Prefetch Buffer + k-way merge + in-memory indexes (📄) shifts compute off the Dequeue RPC.
- **Time-based state transitions**: checkpointing (📄) bounds scans/locks/MVCC overhead.
- **Region failover traffic**: reassign shards to local hosts (📄) reduces cross-region cost.

## 7. Design decisions & alternatives

| Decision (FOQS) | Why | Alternatives | Tradeoffs |
| --- | --- | --- | --- |
| **MySQL rows as queue storage (📄)** | Durable, well-understood ops, replication | Kafka-like log, RocksDB-based custom store | DB needs careful indexing + background maintenance |
| **Pull-based dequeue (📄)** | Flexibility across diverse consumer workloads | Push-based delivery | Push requires complex backpressure + consumer health tracking |
| **Shard ownership = 1 host (📄)** | Simplifies consistency + routing | Multi-writer shards | Multi-writer needs coordination/locking; higher complexity |
| **Leases + ack/nack (📄)** | Handles consumer crashes | Exactly-once delivery | Exactly-once is much harder; usually needs idempotent consumers anyway |
| **Prefetch Buffer (📄)** | Low-latency dequeue at scale | Query DB on every dequeue | DB would become the bottleneck; higher tail latencies |

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
| --- | --- | --- | --- | --- |
| **MySQL shard becomes slow/unhealthy** | Slow-query metrics, error rate | Increased enqueue/dequeue latency; backlog growth | **📄 Circuit breaker** marks shard down; stop accepting more work | Capacity planning, schema/index tuning, isolate hot namespaces |
| **FOQS host crashes (owns shards)** | Host health checks, shard manager heartbeat | Shards temporarily unavailable | Shard manager reassigns shards to another host | Stateless hosts, fast reassignment; avoid large in-memory-only state |
| **Ack/Nack lost** | Lease expiry metrics; redelivery rate | Duplicate processing (at-least-once) | Redeliver after lease expiry (📄) | Idempotent consumers; reasonable lease duration; ack retries |
| **Consumer fleet outage** | Dequeue rate drops, backlog rises | Backlog balloons | Catch-up processing later | Backpressure + admission control; prioritize high-priority topics |
| **Region / DC failure** | Infra alarms | Local outage | **📄 Fail over via cross-region replicas + promotion** | Multi-region replication + runbooks; test drains |
| **Checkpointing lag** | Background worker metrics | Deferred items not becoming ready; TTL not applied | Increase worker capacity; repair checkpoint state | Store checkpoints durably; monitor window size |

**Operational metrics (🧠)**

- Per-namespace: enqueue rate, dequeue rate, backlog, age of oldest ready item.
- Per-topic: demand rate (used by Prefetch Buffer), starvation indicators.
- Per-shard: slow query p95/p99, history list length (InnoDB status), replication lag, buffer sizes, circuit breaker state.
- Delivery semantics: redelivery rate, lease expirations, nack rates, max retry reached.

## 9. Critical evaluation

- **Strengths**
  - **📄 Pragmatic storage choice**: MySQL provides durability and replication; FOQS adds queue semantics on top.
  - **📄 Prefetch Buffer is the key scaling lever**: it avoids DB round-trips on hot dequeue paths.
  - **📄 Disaster readiness is explicitly designed** (multi-region replicas + shard reassignment).
- **Weaknesses / hidden assumptions**
  - At-least-once semantics push complexity to consumers; org-wide idempotency discipline is required.
  - MySQL-based queues can suffer from “hot partitions” (hot topics) unless shard keying and tiering are carefully designed (not fully detailed in the blog).
  - Pull-based consumers must implement their own fairness and pacing; misbehaving consumers can thrash.
- **Improvements (💭)**
  - Add per-topic “fairness budgets” to reduce starvation when many topics compete.
  - Consider separating “hot ready index” storage from item payload storage (e.g., small index table + payload blob store) if payloads grow.

## 10. Interview angle (Staff / Principal)

### How to present this design in an interview

Emphasize that this is **a queue built out of databases + careful background processing**:

- Storage: rows (durable)
- Correctness: lease + ack/nack
- Performance: prefetch + in-memory indexes
- Scale: shard ownership + routing
- Reliability: circuit breakers + multi-region replication

### Follow-up questions with model answers

- **Q: Why does the item ID embed the shard ID? (📄)**  
  **A:** It makes ack/nack routing O(1): client can look up the shard owner and send the request to the correct host without extra indirection.

- **Q: How do you avoid doing N shard queries per dequeue? (📄)**  
  **A:** Use per-shard in-memory “ready” indexes and a background Prefetch Buffer that continuously performs a k-way merge and fetches the top items, so dequeue is mostly a memory read.

- **Q: What breaks if you implement “UPDATE ... WHERE timestamp <= now” without checkpointing? (📄 + 🧠)**  
  **A:** You touch/lock an ever-growing set of rows, create lots of undo history, and increase history list length; performance degrades and tail latency grows. Checkpointing bounds the scan window.

### Common mistakes

- Trying to offer “exactly-once” queue semantics without first demanding idempotent consumers.
- Not designing for *operational* realities (shard drains, replication lag, hot topics, slow query spikes).
- Putting prefetch/reduce work on the synchronous Dequeue path.

## 11. Key insights & reusable patterns

- **Background prefetch** is a general trick: move “expensive selection” off the critical path.
- **Lease + ack/nack** is the standard building block for reliable task queues.
- **Checkpointing time-based scans** is crucial when you build “queue semantics” on a general-purpose DB.
- **Shard ownership** is a powerful simplification when you can tolerate rebalancing costs.

## 12. Common misconceptions

- **“A database can’t be a queue.”** It can—if you carefully index, shard, and avoid pathological scans/locks.
- **“At-least-once means duplicates are rare.”** Under outages, redelivery can spike; consumers must be correct under duplication.
- **“Priority = just sort by priority.”** At scale, “sort” becomes a cross-shard selection problem; you need data structures (Prefetch Buffer) not just queries.

## 13. Revision cheat sheet

- **API**: enqueue, dequeue, ack, nack, getActiveTopics (📄).
- **Ordering**: priority asc, then deliver_after asc (📄).
- **Performance**: per-shard in-memory ready index + Prefetch Buffer k-way merge (📄).
- **Correctness**: leases; ack deletes, nack updates deliver_after/metadata; redelivery on lease expiry (📄).
- **DB gotcha**: unbounded time-based updates create large MVCC history; checkpointing bounds scans (📄).
- **DR**: 2 cross-region replicas + in-region binlog durability; promote replica; reassign shard to local hosts (📄).

## 14. Self-test questions

<details><summary>Why does FOQS keep the payload immutable but allow metadata updates on nack (📄)?</summary>
Payload immutability simplifies consistency and indexing assumptions and reduces the chance of large, frequent writes. Metadata updates allow consumers to record partial progress or retry context without rewriting large payloads.</details>

<details><summary>In your own words, what does the Prefetch Buffer buy you?</summary>
It trades background work for lower dequeue latency: instead of running many “top-N” DB queries during Dequeue, it continuously selects and fetches top items ahead of time and serves Dequeue from memory.</details>

<details><summary>What must be true for at-least-once delivery to be safe?</summary>
Consumers must be idempotent or have a deduplication mechanism, because failures can cause redelivery and duplicate processing.</details>

<details><summary>Why is checkpointing especially important for FOQS’s timestamp-based background tasks?</summary>
Because without a lower bound, each run touches an ever-growing prefix of time-ordered rows, generating large undo history and lock footprint; bounding the scan window keeps MVCC history manageable and makes queries predictable.</details>

## References

- [FOQS: Scaling a distributed priority queue](https://engineering.fb.com/2021/02/22/production-engineering/foqs-scaling-a-distributed-priority-queue/)
- [MySQL InnoDB Multi-Versioning](https://dev.mysql.com/doc/refman/8.0/en/innodb-multi-versioning.html)
- [MySQL InnoDB Purge Configuration (history list length / purge lag)](https://dev.mysql.com/doc/refman/8.0/en/innodb-purge-configuration.html)

