# Explore near Real-time Streaming Data Using a Web UI — Explained

> **Source:** [Explore near Real-time Streaming Data Using a Web UI](https://medium.com/expedia-group-tech/explore-near-real-time-streaming-data-using-a-web-ui-da116079a74a) · Expedia Group · Nov 14, 2023
> **Concept:** 04-streaming-cdc-and-queues
> **Related sources used:** none
> **Access notes:** Medium-hosted, fetched directly; images not captured, diagrams recreated from text.
> **Reading time:** ~50 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

📄 From the source: Expedia Group generates large volumes of “Clickstream” data (events produced by website/app interactions such as searches, clicks, and bookings). Teams use it to personalize experiences, improve operations, and run experiments.

📄 From the source: A big challenge in keeping data high-quality is **seeing events as soon as they enter the pipeline**. Traditional querying via data lakes/warehouses is too slow because those systems batch, compact, and index data before it becomes queryable.

📄 From the source: The Clickstream team built a **web UI tool** that lets internal users query “near real-time” streaming data and then see a live feed of matching events in their browser. The tool combines:

- Kafka (the streaming message bus)
- Postgres (as a shared “filter registry” + notification mechanism)
- WebSockets (to stream results back to a browser without refreshes)

📄 From the source: They started with a simple proof-of-concept:

- A user types a filter like event name `user.clicked_event` in a UI and presses **Connect**.
- The browser establishes a full-duplex WebSocket connection to a server-side “WebSocket handler” (they used SockJS + STOMP for the client protocol).
- The WebSocket handler subscribes to a Kafka topic, filters messages to those matching the user’s criteria, and sends matching events back to that browser session over the WebSocket connection.

📄 From the source: This worked on **low-volume topics**, but failed on “heavily loaded” topics. The team observed:

- **Several hours of latency** from event creation time to when the handler could process it (i.e., huge consumer lag).
- No events appearing in the UI for a user, even though matching events existed.
- A single instance trying to consume **400+ Kafka partitions**.

📄 From the source: Their explanation is intuitive: it’s like “drinking a swimming pool using a straw.” One server instance + one consumer is not enough throughput for the topic’s volume/rate.

📄 From the source: Kafka’s core scaling feature is that **consumer groups** can split partitions across multiple consumer instances, so adding nodes increases consumption throughput. But they hit a constraint:

- A WebSocket session (a browser’s live connection) terminates on **one server**.
- If you scale the WebSocket handler horizontally, a given user still connects to only one handler node.
- If that handler node is the one consuming/ filtering, the user only sees the subset of messages processed by that single node.

📄 From the source: Their fix was to **separate responsibilities**:

- Keep the WebSocket handler focused on WebSocket session routing (browser ↔ handler).
- Create a scalable “Filter worker” application running in Kubernetes. Workers consume heavily loaded Kafka topics in a consumer group, filter events, and publish matches into a smaller “filtered” Kafka topic.

📄 From the source: This enables scaling the filtering path by adding more worker nodes to the consumer group, while allowing the WebSocket handler to scale separately for “number of connected users.”

📄 From the source: They also added **backpressure** by limiting output per worker node, e.g. **100 events per node** (configurable). Example they give: 10 nodes × 100 events/node = 1,000 events returned for a user filter.

📄 From the source: A key question remains: how do all workers know what to filter for, and how do they stay consistent?

📄 From the source: They used Postgres as a shared store for filters and leveraged **LISTEN/NOTIFY** to avoid polling:

- When a user connects, the handler **adds a filter** to a `filters` table.
- When the user disconnects, the handler **deletes the filter**.
- They also delete filters via:
  - TTL (for lingering sessions)
  - backpressure (when “enough” events have been received)
- A Postgres trigger calls a function that issues `pg_notify('filter_updated', ...)` on inserts/updates/deletes.
- Workers LISTEN for notifications; when they receive an update, they update an **in-memory local cache** of filters. Then filtering on each Kafka message consults only the local cache.

📄 From the source: After filtering, workers publish results to a smaller “filtered Kafka topic” that aggregates results for all users’ filters (but at far lower overall volume/rate because it contains only matches).

📄 From the source: The WebSocket handler subscribes to the filtered topic and consumes from the **latest offsets** (i.e., it acts like “tail -f” rather than replaying old results).

📄 From the source: The filtered topic is **partitioned by `filter id`**, which is unique per WebSocket user session. The handler uses the `filter id` on each message to route results to the correct connected user.

📄 From the source: This design lets them scale handler nodes too: each node can consume the latest messages independently, and regardless of which handler node a browser connects to, it can receive the correct events for its filter (because all handler nodes have access to all filtered results, and routing is done by `filter id`).

📄 From the source: Results: the tool can process at scale— they mention **~3 million records per minute** workload requirements. They report the resulting tool can handle an additional **~1.1 million more records per minute** compared to similar tools previously developed, and with an **~50% reduction in monthly running cost**.

📄 From the source: Their closing lessons:

- Separate consuming/filtering from WebSocket session handling.
- Use Postgres notification to efficiently notify workers of filter changes.
- Use a filtered topic to scale and load-balance WebSocket handlers.

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| Clickstream | High-volume event stream capturing user interactions (searches, clicks, etc.) used for analytics and product intelligence at Expedia Group. |
| Event | One record in the stream (often JSON) representing something that happened, e.g. a click. |
| Near real-time | Fast enough to validate “what’s being emitted” shortly after production, without waiting for lake/warehouse batch delays. |
| Kafka | Distributed log where producers append events to topics and consumers read them, tracking progress via offsets. |
| Topic | Named stream in Kafka (e.g. “clickstream_raw”) split into partitions for parallelism. |
| Partition | Ordered sub-stream of a Kafka topic; parallelism unit for consumers (one partition is read by at most one consumer in a group at a time). |
| Consumer group | Kafka mechanism where multiple consumer instances share work by splitting partitions among themselves. |
| Consumer lag | Gap between the latest produced offset and the consumer’s current offset; large lag means “hours behind.” |
| Offset | Monotonic position in a partition; consumers commit offsets to resume after failures. |
| Latest offset | Starting consumption from “now” (tailing new messages) rather than replaying from beginning. |
| WebSocket | Long-lived, bidirectional connection between browser and server; used to stream results continuously. |
| Full-duplex | Both sides can send messages at any time over the same connection. |
| SockJS | Library that emulates WebSocket-like APIs and can fall back to other transports; used in their proof of concept. |
| STOMP | Text-based messaging protocol often layered over WebSockets for pub/sub semantics (SUBSCRIBE, SEND). |
| WebSocket handler | Expedia-internal service that owns browser sessions and routes server-side events to the correct WebSocket connection. |
| Filter worker | Expedia-internal service deployed on Kubernetes that consumes high-volume Kafka topics, filters events based on active user filters, and publishes matches to a filtered topic. |
| Kubernetes (K8s) | Container orchestration platform; here it provides easy horizontal scaling of filter worker pods. |
| Node / pod | A running unit in Kubernetes (pod) scheduled onto a machine (node); the blog uses “nodes” informally for scaling worker instances. |
| Backpressure | Preventing downstream overload by limiting output rate/volume (e.g., 100 events per worker node). |
| Filter | A user’s query criteria applied to the stream (e.g., event name equals `user.clicked_event`). |
| Filter id | Unique identifier per user session’s filter; used as a routing/partition key for filtered results. |
| Routing | Mapping each filtered event to the correct browser session based on `filter id`. |
| Postgres | Relational database used here primarily as a durable registry of active filters plus a notification bus. |
| `filters` table | Database table holding active filters; insert/update/delete drives worker behavior. |
| TTL (time-to-live) | Automatic expiration time for a filter to clean up lingering sessions. |
| LISTEN/NOTIFY | Postgres feature where clients subscribe to a channel (LISTEN) and the DB pushes notifications (NOTIFY/pg_notify) on events. |
| Trigger | Postgres mechanism to run a function automatically on table changes (INSERT/UPDATE/DELETE). |
| `pg_notify` | Postgres function that emits a notification payload to all listeners on a channel. |
| `plpgsql` | Postgres’ procedural language used to implement trigger functions. |
| Local in-memory cache | Each worker’s internal memory store of active filters, updated by DB notifications, used during per-message filtering. |
| Source topic | Original high-volume Kafka topic(s) containing raw clickstream events. |
| Filtered topic | Smaller Kafka topic where workers publish only matching events for all users; used by handlers to serve browsers. |
| Partitioning by key | Kafka pattern: choose a key (here `filter id`) so all messages for that key go to the same partition, preserving order per filter. |
| Load balancing (handlers) | Scaling the number of WebSocket handler instances so many concurrent browsers can connect, while each handler can still deliver correct messages. |
| Proof of concept (POC) | Initial simple design that worked on low-volume data but failed at real scale. |

## TL;DR (5 bullets max)

- **Problem**: a single WebSocket server filtering a high-volume Kafka topic fell hours behind (400+ partitions), so users saw no “near real-time” events.
- **Key idea**: split “consume/filter at scale” from “route results to WebSocket sessions.”
- **Design**: Kubernetes filter workers consume source topics in a consumer group, filter using a Postgres-notified in-memory filter cache, and publish matches to a filtered Kafka topic keyed by `filter id`.
- **Delivery**: WebSocket handlers read the filtered topic from latest offsets and route messages to browsers by `filter id`, allowing handler scaling independent of filtering.
- **Outcome**: supports very high throughput (they cite ~3M records/min), with reported improvements of ~+1.1M records/min and ~50% lower monthly cost versus similar prior tools.

## 1. Prerequisites — concepts you need first

### Kafka partitions & consumer groups

**What it is:** A Kafka topic is split into partitions. A consumer group is a set of consumers where Kafka assigns partitions so each partition is read by at most one consumer in the group at a time.

**Why it matters here:** The original design had one consumer (inside the WebSocket handler) trying to read **400+ partitions**, which can fall behind. With a consumer group, you scale by adding worker instances.

**How it works (tiny example):** Suppose topic `clickstream_raw` has 6 partitions \(p0..p5\).

- With 1 consumer instance: it must read all 6 partitions.
- With 3 consumers in one group: Kafka might assign \(\{p0,p1\}\), \(\{p2,p3\}\), \(\{p4,p5\}\). Each instance reads fewer partitions → higher total throughput.

### Kafka offsets, lag, and “consume latest”

**What it is:** Within each partition, messages have offsets. Lag is how far behind you are from the newest offset.

**Why it matters here:** The UI is “near real-time,” so it’s often acceptable to start at “latest” offsets (tail new events) instead of replaying an entire history. Big lag explains “several hours” delay.

**How it works (tiny example):** If partition p0 newest offset is 1,000,000 and your consumer is at 900,000, your lag is 100,000 messages. If producers keep writing, you can get “stuck behind” unless you scale consumption.

### WebSockets + STOMP/SockJS (at a high level)

**What it is:** WebSockets provide a long-lived TCP connection between browser and server. STOMP is a simple messaging protocol layered on top; SockJS helps browsers connect even when native WebSockets are constrained.

**Why it matters here:** The tool pushes a continuous feed of matching events to the browser without polling. The “one browser session attaches to one server” constraint shaped the redesign.

**How it works (tiny example):** The browser sends a “connect + subscribe” message once, then the server streams “event” messages as they arrive; no repeated HTTP GET needed.

### Postgres LISTEN/NOTIFY + triggers

**What it is:** Postgres can push lightweight notifications to connected clients listening on a channel. Triggers can emit those notifications whenever a table row changes.

**Why it matters here:** Filter workers need shared context (“what are current user filters?”) without polling a central cache on every message.

**How it works (tiny example):**

- Worker executes `LISTEN filter_updated`.
- WebSocket handler inserts a row into `filters`.
- Trigger runs and calls `pg_notify('filter_updated', '{...json...}')`.
- Worker receives the payload and updates its in-memory filter map.

### Backpressure (bounded outputs)

**What it is:** A control mechanism to keep downstream components healthy by limiting work or output (rate/volume), instead of letting queues grow unbounded.

**Why it matters here:** Even after filtering, popular filters can match many events. Limiting each worker to e.g. 100 outputs prevents the WebSocket handler and browser from being overwhelmed.

**How it works (tiny example):** If 10 worker instances each cap at 100 events per filter, the system caps at ~1,000 events delivered for that filter, even if the source stream contained millions of matches.

### Key-based partitioning for correct routing

**What it is:** In Kafka, the producer can set a message key; Kafka hashes the key to pick a partition. All messages with the same key go to the same partition (preserving order per key).

**Why it matters here:** They partition the filtered topic by `filter id`, making it easy for handlers to read and route per-filter streams consistently.

**How it works (tiny example):** If `filter_id = f-123`, every matching event published for `f-123` uses key `f-123` → always lands in the same partition, so the handler sees a consistent ordered stream for that filter.

## 2. The problem

📄 From the source: Expedia Group’s clickstream pipeline produces huge volumes. They cite needing to handle **~3 million records per minute**.

📄 From the source: Data quality debugging and consumer understanding often require “show me what events are coming through right now,” but lake/warehouse querying is too slow.

📄 From the source: Initial architecture: a single WebSocket handler instance did everything:

- accept browser connections
- consume from Kafka topics
- filter messages to user criteria
- stream results to browser

📄 From the source: Why it broke at scale:

- Subscribing to a heavily loaded topic meant consuming **400+ partitions** from one instance.
- They observed **hours** of delay (consumer lag), so UI looked empty.

🧠 Engineering knowledge: A single process can be CPU-bound (deserialization/filtering), network-bound (fetching from Kafka brokers), or limited by number of partitions it can fetch/heartbeat/commit for reliably. Once lag gets large, “near real-time” is lost and user experience collapses.

📄 From the source: The subtle distributed-systems constraint is session affinity: one browser WebSocket connects to one server at a time, so scaling the handler doesn’t automatically scale “what that user sees” if filtering happens inside the handler.

## 3. The solution at a glance

```mermaid
flowchart LR
  U["Browser UI<br/>(query + live results)"] <-->|"WebSocket (SockJS/STOMP)"| H["WebSocket handler<br/>(session routing)"]

  subgraph PG["Postgres"]
    F["filters table"]
    N["LISTEN/NOTIFY<br/>channel: filter_updated"]
    F -->|"trigger → pg_notify"| N
  end

  subgraph K8S["Kubernetes"]
    W1["Filter worker pod #1"]
    W2["Filter worker pod #2"]
    WN["Filter worker pod #N"]
  end

  Ksrc["Kafka: source topic(s)<br/>(high volume, 400+ partitions)"] -->|"consume as consumer group"| W1
  Ksrc -->|"consume as consumer group"| W2
  Ksrc -->|"consume as consumer group"| WN

  H -->|"insert/delete filter rows"| F
  N -->|"push notifications"| W1
  N -->|"push notifications"| W2
  N -->|"push notifications"| WN

  W1 -->|"publish matches (key=filter_id)"| Kf["Kafka: filtered topic<br/>(low volume, partitioned by filter_id)"]
  W2 -->|"publish matches (key=filter_id)"| Kf
  WN -->|"publish matches (key=filter_id)"| Kf

  Kf -->|"consume latest offsets"| H
```

📄 From the source: In one sentence: **filtering scales with Kafka consumer groups in Kubernetes**, while **WebSocket routing scales separately**, and Postgres LISTEN/NOTIFY keeps worker filter state synchronized without polling.

## 4. How it works — step by step

We’ll trace one concrete user query end-to-end.

💭 Assumption / hypothetical: The UI asks the user for:

- source topic: `clickstream_raw`
- filter: `event_name == "user.clicked_event"`
- optional time window: “from now” (tail), not replay history

💭 Assumption / hypothetical: A clickstream event looks like:

```json
{
  "event_name": "user.clicked_event",
  "event_time": "2023-11-14T10:15:30.123Z",
  "user_id": "u-42",
  "session_id": "s-abc",
  "page": "/hotels/123",
  "metadata": { "device": "mobile" }
}
```

💭 Assumption / hypothetical: When the browser connects, the handler generates a unique `filter_id = "f-9d2c"` for this user session.

### Numbered flow (what happens)

1. **User connects**: Browser opens a WebSocket connection to a WebSocket handler node and submits the query (`event_name == "user.clicked_event"`).
2. **Filter is registered**: Handler inserts a row into Postgres `filters` describing `filter_id=f-9d2c`, query criteria, TTL, and limits (like “stop after 1,000 results”).
3. **Workers get notified**: Postgres trigger fires and sends `NOTIFY filter_updated` with JSON payload. Every filter worker instance receives it (because they LISTEN on that channel).
4. **Workers update local cache**: Each worker updates its in-memory map `filters[filter_id] = criteria`.
5. **Workers consume source topics**: As a Kafka consumer group, workers collectively read all partitions of `clickstream_raw` in parallel.
6. **Workers filter**: On each message, a worker checks whether it matches any active filter (e.g., `event_name == "user.clicked_event"`). Only matches proceed.
7. **Workers publish to filtered topic**: For each match, the worker publishes a message to `clickstream_filtered` with Kafka key = `filter_id` (so all `f-9d2c` messages are co-partitioned).
8. **Backpressure caps output**: Each worker enforces “at most 100 outputs per node” for this filter (as in the blog), so worst-case output volume is bounded even if the source matches are huge.
9. **Handler consumes filtered topic**: Every WebSocket handler node consumes from `clickstream_filtered` starting at latest offsets (tailing new messages).
10. **Handler routes to correct browser**: When handler sees a filtered message with `filter_id=f-9d2c`, it writes it to the WebSocket session associated with that filter id.
11. **User disconnects / TTL expires**: Handler deletes the filter row. Postgres NOTIFY triggers “stop filtering,” and workers remove it from local cache.

### Sequence diagram (same flow, tighter)

```mermaid
sequenceDiagram
  participant B as Browser UI
  participant H as WebSocket handler
  participant P as Postgres
  participant W as Filter workers (consumer group)
  participant Ks as Kafka source topics
  participant Kf as Kafka filtered topic

  B->>H: Connect, submit filter (event_name=user.clicked_event)
  H->>P: INSERT filters(filter_id=f-9d2c, criteria, ttl)
  P-->>W: NOTIFY filter_updated (add f-9d2c)
  W->>W: Update local in-memory cache
  W->>Ks: Consume partitions in parallel
  W->>W: Filter messages by cached criteria
  W->>Kf: Publish matches (key=f-9d2c)
  H->>Kf: Consume latest offsets
  H-->>B: Stream matching events over WebSocket
  B->>H: Disconnect
  H->>P: DELETE filters WHERE filter_id=f-9d2c
  P-->>W: NOTIFY filter_updated (remove f-9d2c)
  W->>W: Remove from local cache
```

## 5. Deep dive — internals

### The original POC: why one handler fell behind

In simple terms: **one server was trying to do two different scaling jobs at once**—serve many browser sessions and keep up with massive Kafka throughput.

📄 From the source: The POC had the handler subscribe directly to Kafka and filter messages per user criteria, then push matches to that user over WebSockets.

📄 From the source: On heavily loaded topics (400+ partitions), they saw “several hours” latency from creation time to processing time.

🧠 Engineering knowledge: What “hours of lag” usually means internally:

- The consumer cannot fetch/process/commit as fast as producers write.
- Lag grows, so “latest events” are still far in the future for that consumer.
- The UI can look empty because (a) user expects “now,” and (b) the handler might only start returning matches once it finally reaches offsets where those matches exist.

💭 Assumption / hypothetical (why 400+ partitions hurts): Even if each partition produces only 100 msgs/sec, 400 partitions means 40,000 msgs/sec. If each message takes 0.2 ms to parse/filter, that’s 8 seconds of CPU per second (8 cores just for filtering), plus Kafka IO, GC, and WebSocket serialization overhead.

💭 Assumption / hypothetical (worked example): what the throughput math looks like in a single handler:

| Quantity | Example value | Why it matters |
|---|---:|---|
| Partitions consumed by one handler | 400 | More partitions → more concurrent fetch/heartbeat/commit work |
| Average msgs/sec/partition | 100 | Even “moderate” per-partition rates add up |
| Total msgs/sec into one process | \(400 × 100 = 40,000\) | The handler must deserialize/filter *all* of these before routing |
| CPU per message (parse + predicate) | 0.2 ms | Small costs explode at high rates |
| CPU-seconds needed per second | \(40,000 × 0.0002 = 8\) | You’re effectively at ~8 fully utilized cores just for filtering |

### The WebSocket handler: session routing only

In simple terms: The handler becomes a **router**, not a “big stream processor.”

📄 From the source: After the redesign, the handler focuses on WebSocket user sessions and routing messages between sessions and the browser.

🧠 Engineering knowledge: What “routing” typically includes:

- authenticating/authorizing the user (not discussed in the source)
- tracking `session_id → WebSocket connection`
- tracking `filter_id → session_id` mapping
- handling disconnects and timeouts cleanly

💭 Assumption / hypothetical: Minimal routing data structure in a handler:

| Map | Key → value | Used for |
|---|---|---|
| `sessions` | `session_id` → websocket connection | Send messages to a specific browser |
| `filters` | `filter_id` → `session_id` | Route a filtered message to a session |

### Filter workers: consuming at scale, filtering locally

In simple terms: Filter workers are “**parallel readers**” of Kafka that share filter context and emit only matches.

📄 From the source: Filter workers run in Kubernetes and use Kafka client libraries to consume heavily loaded topics using consumer groups.

📄 From the source: Workers need the same filter context so they can cooperate to filter across all partitions.

🧠 Engineering knowledge: Why “shared context + local reads” is a big deal:

- If every worker queried a central DB/Redis for every Kafka message, throughput would collapse due to network and serialization overhead.
- Instead, notifications push changes only when filters change; per-message filtering becomes a cheap in-memory check.

#### A concrete “filter cache” model

In simple terms: Each worker maintains a local hash map from `filter_id` to compiled predicate(s).

💭 Assumption / hypothetical: Local cache data structure:

| Field | Example | Why |
|---|---|---|
| `filter_id` | `f-9d2c` | Unique per user session filter |
| `criteria` | `event_name == "user.clicked_event"` | Predicate applied to each message |
| `max_outputs_per_worker` | `100` | Backpressure |
| `expires_at` | timestamp | TTL expiration |

🧠 Engineering knowledge: Workers often “compile” criteria into something fast (e.g., pre-parse JSONPath; precompute hash sets). The source doesn’t specify; treat this as an implementation option, not a claim.

### Postgres as filter registry + notification bus

In simple terms: Postgres acts like a **durable shared registry** (filters table) plus an **event bus for changes** (LISTEN/NOTIFY), so workers only react when something changes.

📄 From the source: They want cache actions:

- Add a filter when user connects.
- Delete a filter when user disconnects.
- Delete a filter after TTL.
- Delete a filter when the handler has received enough events (backpressure).
- Notify workers on add/remove so workers start/stop filtering.

📄 From the source: They used a trigger + function that sends a `pg_notify` payload on INSERT/UPDATE/DELETE:

```sql
CREATE OR REPLACE FUNCTION notify_filter_changes()  RETURNS trigger AS $$  BEGIN IF TG_OP = 'INSERT' OR TG_OP = 'UPDATE'  THEN PERFORM pg_notify('filter_updated', json_build_object('filter', NEW, 'operation', TG_OP)::text);  ELSE PERFORM pg_notify('filter_updated', json_build_object('filter', OLD, 'operation', TG_OP)::text);  END IF;  RETURN NEW;  END; $$  LANGUAGE plpgsql;
```

```sql
CREATE TRIGGER filter_updated  AFTER INSERT OR  UPDATE OR  DELETE ON filters  FOR EACH ROW EXECUTE PROCEDURE notify_filter_changes();
```

🧠 Engineering knowledge: Operational implications of LISTEN/NOTIFY:

- Notifications are “signals,” not a guaranteed durable queue. A worker that disconnects could miss events and should refresh state on reconnect (the blog hints at doing actions “when a new node has been created,” i.e., bootstrap cache).
- NOTIFY payload sizes are limited; typically you send the filter row or a pointer, not huge state.
- Postgres becomes part of your availability story; you must size it for the write rate of filter changes (which is usually far smaller than clickstream volume).

💭 Assumption / hypothetical: A `filters` table might include:

| Column | Type | Example |
|---|---|---|
| `filter_id` | UUID/text | `f-9d2c` |
| `created_at` | timestamp | now |
| `expires_at` | timestamp | now + 10 min |
| `topic` | text | `clickstream_raw` |
| `criteria_json` | jsonb | `{ "event_name": "user.clicked_event" }` |
| `status` | text | `active` |

### Filtered topic: the “fan-in” that enables handler scaling

In simple terms: The filtered topic is a **shared results bus**: many workers publish, many handlers consume, and the key (`filter_id`) keeps results attributable.

📄 From the source: Workers publish matched events to a smaller filtered Kafka topic.

📄 From the source: The filtered topic is partitioned by `filter id` (unique per session), and handlers use `filter id` to route.

🧠 Engineering knowledge: Why this solves the “WebSocket session pins you to one server” issue:

- The user’s browser can connect to any handler instance.
- That handler instance can still read the user’s results because results are in Kafka, not stuck in a different handler’s memory.
- Scaling handlers becomes a normal stateless service scaling problem (modulo WebSocket connection stickiness at the load balancer).

#### Message envelope on the filtered topic

In simple terms: Each published match must carry enough metadata to route and display it.

💭 Assumption / hypothetical: Filtered topic message:

```json
{
  "filter_id": "f-9d2c",
  "matched_at": "2023-11-14T10:15:30.200Z",
  "source_topic": "clickstream_raw",
  "source_partition": 317,
  "source_offset": 93281044,
  "event": { "event_name": "user.clicked_event", "user_id": "u-42", "page": "/hotels/123" }
}
```

🧠 Engineering knowledge: Capturing source partition/offset makes debugging easier (you can locate the exact original event), but the source does not explicitly say they include it.

### Backpressure: limiting events per worker node

In simple terms: Backpressure is implemented as a **hard cap on outputs**, so the downstream (filtered topic, handlers, browsers) stays responsive.

📄 From the source: Output is limited, e.g. **100 events per node**, configurable. Example: 10 nodes → 1,000 events per user filter.

🧠 Engineering knowledge: Common ways to implement this cap:

- per filter_id per worker: `count[filter_id]++` and stop publishing after limit
- global per worker: stop after N outputs total per interval
- time-based sampling: publish at most 1 per X ms

💭 Assumption / hypothetical: The blog mentions deleting a filter when “specified number of events have been received by the WebSocket handler.” One plausible implementation is:

- handler increments a delivered count per `filter_id`
- once delivered count hits threshold, handler deletes filter row (triggering workers to stop)

## 6. Scaling & performance math

📄 From the source: They needed to handle **~3 million records per minute**.

Convert to per-second:

- \(3{,}000{,}000 / 60 \approx 50{,}000\) records/sec

💭 Assumption / hypothetical: If an average event payload is 1 KB (including overhead), that’s:

- ~50,000 KB/sec ≈ **50 MB/sec** inbound, before replication and protocol overhead.

📄 From the source: The POC struggled with 400+ partitions from one instance. If 50,000 records/sec are spread evenly across 400 partitions:

- \(50{,}000 / 400 = 125\) records/sec/partition (average)

🧠 Engineering knowledge: Even “only 125/sec/partition” can overwhelm one process once you multiply by:

- number of partitions it must fetch from concurrently
- JSON decode and filter logic
- any per-message routing bookkeeping
- GC pressure from allocating per-message objects

### Where the redesign wins (bottleneck shift)

📄 From the source: Filter workers scale out via Kafka consumer groups, so consumption throughput grows with number of worker pods.

🧠 Engineering knowledge: The real bottleneck becomes:

- **filtering CPU per message** in workers (scalable horizontally), and
- **filtered topic throughput** + handler WebSocket fanout (also scalable, but bounded by backpressure).

### 10× and 100× thinking

💭 Assumption / hypothetical: If traffic spikes to 30M records/min (10×), you need ~500k records/sec sustained ingestion/filtering capacity.

- With this architecture, you can add worker pods until you saturate Kafka broker/network or hit coordination/commit overhead.
- The backpressure cap keeps handler/browser load roughly stable even if the raw stream explodes.

💭 Assumption / hypothetical: At 100× (300M/min), Kafka broker throughput, network IO, and cost likely dominate; you’d consider:

- more partitions (to increase max parallelism),
- faster serialization (e.g., Avro/Protobuf vs JSON),
- stream processing frameworks (Kafka Streams/Flink) with stateful operators and sampling,
- shifting “quality debugging” to sampled streams instead of full firehose.

📄 From the source: They report an improvement of **~+1.1 million records/min** and **~50% monthly cost reduction** versus “similar tools previously developed.” The blog does not break down where cost savings come from; likely contributors are fewer overprovisioned handler nodes and reduced wasted compute from lagging consumers (hypothesis, not a claim).

## 7. Design decisions & alternatives

### Why separate workers from handlers?

📄 From the source: Because WebSocket sessions connect to a single server, scaling handlers doesn’t scale consumption/filtering for that user. Decoupling lets each layer scale on the axis it’s responsible for.

### Why Postgres LISTEN/NOTIFY for filter distribution?

📄 From the source: It avoids polling and reduces network/CPU overhead; workers only update caches on changes.

🧠 Engineering knowledge: Alternatives and tradeoffs:

| Approach | Pros | Cons | When to choose |
|---|---|---|---|
| Postgres `LISTEN/NOTIFY` (this blog) | Simple, event-driven, reuses existing DB skills/ops | Notifications can be missed; payload limits; DB becomes critical dependency | Filter change rate is moderate; you want simplicity |
| Redis pub/sub | Low latency, built for pub/sub | Also not durable; need Redis ops | You already run Redis and want a dedicated pub/sub layer |
| Redis Streams / Kafka compacted topic for filters | Durable change log; replayable | More moving parts; need careful schema/versioning | You want “no missed updates” + replay |
| Poll DB/cache every N seconds | Very simple | Wasteful, adds steady load, stale filters | Very small scale or low SLA needs |

### Why a filtered topic?

📄 From the source: It reduces volume/rate by keeping only selected events and allows handler scaling with correct routing by filter id.

🧠 Engineering knowledge: Alternative is “push from workers directly to handlers (or browser).” That can work but creates coupling and harder fanout semantics.

| Delivery design | Pros | Cons |
|---|---|---|
| Filtered Kafka topic (this blog) | Decouples workers and handlers; Kafka provides buffering; supports multiple handler consumers | Extra topic, extra publish/consume hop, needs partitioning strategy |
| Workers push directly to handler over RPC | Lower latency, fewer hops | Tight coupling; handler discovery; harder backpressure; retry/ordering complexity |
| Workers push directly to browser | Simplest conceptual | Breaks security/networking model; browsers not reliable consumers |

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| Worker pods crash/restart | Kubernetes restarts; Kafka consumer group rebalances | Temporary drop in filtered output; possible duplicates depending on offset commit timing | Restart pods; workers rejoin group; resume from committed offsets | Graceful shutdown; idempotent publishing; tune session timeouts |
| Postgres unavailable | Handler can’t create/delete filters; workers can’t receive updates | Users can’t start/stop queries reliably; stale filters may persist | Restore DB; on reconnect, workers refresh full filter set | HA Postgres; bootstrap refresh; TTL cleanup |
| Worker misses NOTIFY event | Filter cache out of date | Wrong filtering (missed results or extra results) | Worker periodically reconciles by reading `filters` table (bootstrap/refresh) | Design “refresh on reconnect” and periodic reconciliation |
| Kafka source topic retention/lag issues | Lag metrics spike; consumer lag dashboards | UI becomes non-real-time; missing latest events | Scale workers; reduce filter cost; possibly skip ahead to latest for this UI use case | Capacity planning; backpressure; sampling |
| Filtered topic becomes hot partitioned | One partition lags | Some users see delays | Increase partitions; change key distribution; use more granular key | Choose good keys; monitor partition skew |
| Handler node overload (too many WebSockets) | CPU/memory, open connections, event loop latency | Dropped connections; slow UI | Scale handlers horizontally; adjust LB | Limits per node; autoscaling; keep handler stateless |
| Browser disconnect without cleanup | Filter row lingers | Workers keep filtering unnecessarily | TTL expiration cleans up | TTL; heartbeat/ping; cleanup jobs |

## 9. Critical evaluation

**Strengths**

- 📄 From the source: Clear separation of concerns and scaling axes (filtering vs session routing).
- 📄 From the source: Event-driven cache updates with LISTEN/NOTIFY avoids per-message remote lookups.
- 📄 From the source: Filtered topic provides a stable decoupling point and enables handler scaling.
- 📄 From the source: Explicit backpressure control (100 events/node) keeps UI responsive.

**Weaknesses / risks (engineering analysis)**

- 🧠 Engineering knowledge: LISTEN/NOTIFY is not a durable queue; you must handle missed notifications (bootstrap refresh, reconciliation).
- 🧠 Engineering knowledge: “Filter per user” can become expensive if criteria are complex or many users connect; per-message scanning across many active filters can become the next bottleneck unless you index filters intelligently (e.g., group by event_name).
- 🧠 Engineering knowledge: Partitioning filtered results by `filter_id` is great for routing but may cause many partitions to have tiny traffic; too many partitions can also increase overhead.

**Improvements you might consider**

- 🧠 Engineering knowledge: Add a periodic “full filter sync” for workers (or use a durable change log).
- 🧠 Engineering knowledge: Build a fast filter index: `event_name -> set(filter_id)` so each event does O(1) lookups instead of scanning all filters.
- 🧠 Engineering knowledge: Add per-user rate limits and sampling for very hot filters.

## 10. Interview angle (Staff / Principal)

### How to present this design in an interview

Explain it as a scaling story:

- Start with the naive “stream to browser” POC and why it fails at high throughput (lag, partitions, session affinity).
- Introduce the key architectural move: decouple “stream processing” from “session routing.”
- Show how Kafka consumer groups and a filtered topic enable independent scaling.
- Cover state distribution (filters) and why event-driven cache updates matter.
- Close with failure modes (missed notifications, rebalances, duplicates) and operational mitigations.

### Follow-up questions (with answers)

1) **Why can’t we just scale the original WebSocket handler horizontally and let Kafka consumer groups handle it?**  
<details><summary>Answer</summary>Because each browser’s WebSocket connects to one handler node. If filtering happens inside the handler, that user only sees what that node consumes. Consumer groups would split partitions across nodes, so each node sees only a subset of partitions. The user would miss events from partitions assigned to other nodes. The redesign moves filtering to a worker group and centralizes results in a filtered topic that any handler can read.</details>

2) **Why use Postgres for filter distribution instead of a dedicated cache?**  
<details><summary>Answer</summary>Postgres gives both durability (filters table) and push-based updates (LISTEN/NOTIFY) with low operational overhead if Postgres is already a core dependency. It avoids polling and lets workers keep an in-memory cache. The tradeoff is that notifications aren’t a durable queue, so workers need a bootstrap/reconcile strategy.</details>

3) **How does `filter_id` partitioning help?**  
<details><summary>Answer</summary>Using `filter_id` as the Kafka message key ensures all messages for one filter go to the same partition, preserving order per filter and making it straightforward to route results to the right session. It also reduces cross-partition merging complexity for the handler.</details>

4) **What’s the next bottleneck once filtering scales out?**  
<details><summary>Answer</summary>Often it becomes per-message filter cost (CPU), filtered-topic throughput, handler fanout over WebSockets, and worst of all “filter explosion” (many concurrent user filters). Backpressure caps the worst-case load, but you also need efficient filter indexing and operational limits.</details>

5) **How do you handle duplicates or out-of-order events?**  
<details><summary>Answer</summary>Kafka preserves order within a partition but not across partitions. The UI can treat results as a stream where approximate order is acceptable, or it can sort by event time in the browser. Duplicates can happen during consumer rebalances or retries, so include an event id (if available) and dedupe in handler/browser for display.</details>

6) **What would you monitor?**  
<details><summary>Answer</summary>Kafka consumer lag (source + filtered), worker CPU/memory, publish rate to filtered topic, handler WebSocket connection count, message delivery latency (event_time → displayed_time), Postgres notify rate and connection health, and “filters table size + TTL expirations.”</details>

### Common mistakes candidates make

- Ignoring the “one WebSocket session attaches to one node” constraint and assuming horizontal scaling automatically fixes throughput.
- Using a central store lookup per message (DB/Redis roundtrip) instead of local caches with event-driven updates.
- Forgetting backpressure, leading to handlers/browsers being overwhelmed even if filtering is “correct.”

## 11. Key insights & reusable patterns

- **Separate scaling axes**: stream processing throughput and user session fanout are different problems.
- **Use a durable bus between tiers**: Kafka topics can decouple producers/consumers and make scaling easier.
- **Push-based cache invalidation** beats polling when change rate is low but read rate is massive.
- **Backpressure is a feature**: a debugging UI needs bounded outputs to stay usable.

## 12. Common misconceptions

- “WebSockets solve streaming at scale by themselves.”  
  WebSockets solve low-latency delivery to a browser, not high-volume stream processing.

- “If you have Kafka, adding more handler nodes always increases what each user sees.”  
  Not if each user is pinned to one node and that node only reads a subset of partitions.

- “LISTEN/NOTIFY is a queue.”  
  It’s a notification mechanism. You still need a source of truth (the `filters` table) and a resync plan.

## 13. Revision cheat sheet

- **Problem**: one handler consuming 400+ partitions → hours of lag → empty UI
- **Fix**: decouple into:
  - **Filter workers**: Kafka consumer group reads source, filters, publishes matches
  - **Filtered topic**: keyed by `filter_id`, low volume
  - **WebSocket handlers**: consume filtered topic (latest), route by `filter_id`
  - **Postgres**: `filters` registry + trigger + LISTEN/NOTIFY for worker cache updates
- **Control**: backpressure cap (e.g., 100 events/worker node)
- **Reported results**: ~3M/min requirement; +1.1M/min improvement; ~50% cost reduction

## 14. Self-test questions

1) Why does consuming inside the WebSocket handler break correctness or completeness when you scale handlers out?  
<details><summary>Answer</summary>Because consumer groups split partitions across handler instances, and a user connected to one instance would only see events from partitions assigned to that instance. They’d miss events from other partitions handled by other instances.</details>

2) What’s the difference between “notifications” and “durable change logs,” and why does it matter for filters?  
<details><summary>Answer</summary>Notifications can be missed when a client disconnects. A durable change log (or reading the table) can be replayed to reconstruct state. Workers need a bootstrap/reconcile mechanism so missed notifications don’t lead to stale filter caches.</details>

3) Why key the filtered topic by `filter_id`?  
<details><summary>Answer</summary>It makes routing straightforward and preserves per-filter ordering by sending all messages for a filter to the same partition.</details>

4) Where does backpressure apply in this design and why?  
<details><summary>Answer</summary>At the workers’ output. Limiting how many events are published per worker (and stopping the filter when “enough” have been delivered) prevents the filtered topic, handlers, and browsers from being overloaded by very broad filters.</details>

5) What does “consume from latest offset” imply for the UI’s semantics?  
<details><summary>Answer</summary>It’s a “tail the stream” view. You mostly see new events after you connect, not historical backlog. That matches the “near real-time validation” use case.</details>

6) Name two metrics that indicate your system is falling behind.  
<details><summary>Answer</summary>Kafka consumer lag (source and filtered topics) and end-to-end event delay (event_time → browser display time).</details>

7) What is one new bottleneck introduced by supporting many concurrent user filters?  
<details><summary>Answer</summary>Per-message filter evaluation complexity. If each message is checked against many filters, CPU cost can grow with number of active filters unless you index filters (e.g., by event_name) or limit filter complexity.</details>

## ✅ Source coverage map

| Source section / point | What it says (1 line) | Where covered in this note |
|---|---|---|
| Title | Explore near Real-time Streaming Data Using a Web UI | Title + 📰 retelling |
| Subtitle | Tool to query near real-time streaming data using Kafka, Postgres, WebSockets | 📰 + TL;DR + §§2–4 |
| Authors | Ryan Lacerna + co-authors list | 📰 (source attribution implied) + References |
| Intro: data is critical | Expedia uses data for customers/ops/decisions | 📰 Introduction |
| Quote | “Clickstream is the lifeblood …” | 📰 Introduction |
| Why clickstream matters | personalization, efficiency, BI, experimentation | 📰 Introduction |
| Traditional methods are slow | lakes/warehouses take time to process | 📰 Introduction + §2 |
| Why WebSockets | real-time updates without refresh; single long-lived connection | 📰 + Prereq WebSockets |
| Prior art exists | many examples exist but not production-ready | 📰 (context) + §7 alternatives |
| Scale requirement | need to process at scale; ~3 million records/min | 📰 + §2 + §6 math |
| Challenge: UI query example | user filters on event name `user.clicked_event` | 📰 + §4 running example |
| POC uses SockJS/STOMP | browser establishes full-duplex connection | 📰 + Keywords + Prereq WebSockets |
| Handler responsibilities | consumes Kafka + maintains session routing | 📰 + §5 handler section |
| POC behavior | subscribe to topic; filter; send matches to UI | 📰 + §5 POC |
| POC works only low volume | fails on heavy topics | 📰 + §2 |
| Observed symptom | hours of latency from creation to processing | 📰 + §5 POC explanation |
| Partition count | consuming 400+ partitions from single instance | 📰 + §2 + §6 |
| Metaphor | drinking a swimming pool with a straw | 📰 + §2 |
| Kafka consumer groups scale | partitions balanced across consumers by adding nodes | 📰 + Prereq consumer groups |
| Handler limitation | one WebSocket session connects to one server | 📰 + §2 + interview Q1 |
| Separation of responsibilities | handler does WebSockets; workers consume/filter | 📰 + §3 diagram + §5 |
| Filter worker in K8s | scalable consumer group reading heavy topics | 📰 + Keywords + §5 workers |
| Backpressure via cap | output limited to 100 events per node, configurable | 📰 + §4 step 8 + §5 backpressure |
| Example math | 10 nodes × 100 = 1,000 events | 📰 + §5 backpressure |
| Need shared cache | workers need same context to filter together | 📰 + §4 step 4 + §5 cache model |
| Cache operations list | add/delete on connect/disconnect, TTL, delete on enough events, notify on add/remove | 📰 + §5 Postgres section |
| DB notify diagram idea | notify listeners on update/delete | §3 architecture + §5 Postgres section |
| LISTEN/NOTIFY choice | event-driven reduces polling overhead | 📰 + §7 design decisions |
| Trigger function code | `notify_filter_changes()` uses `pg_notify` on insert/update/delete | §5 Postgres section (code) |
| Trigger definition code | trigger calls notify function after DML on filters | §5 Postgres section (code) |
| Next step after filtering | publish matches to destination Kafka topic | 📰 + §4 step 7 + §5 filtered topic |
| Filtered topic purpose | lower volume; contains only selected events | 📰 + §5 filtered topic |
| Handler subscribes to filtered topic | consumes from latest offset | 📰 + Prereq offsets + §4 step 9 |
| Partition key | filtered topic partitioned by filter id | 📰 + Prereq partitioning + §5 filtered topic |
| Routing by filter id | handler routes messages back to correct user | 📰 + §4 step 10 |
| Handler scaling | can scale handlers; correct messages returned regardless of node | 📰 + §5 filtered topic + §7 |
| Summary bullets | separated concerns, Postgres notify, filtered topic enables scaling | 📰 Summary + TL;DR + §11 |
| Results numbers | +~1.1M records/min more; ~50% cost reduction | 📰 + §6 + cheat sheet |

## References

- 📄 Source: “Explore near Real-time Streaming Data Using a Web UI” (Expedia Group Tech, Medium), by Ryan Lacerna, Vishnu Shankar, Istvan Megyeri, Dimple Verma, Zhiying Gao, Chris Savio, Connor Culleton, Connor Culleton, Lukasz Krawiec, Amit Kumar, Nov 14, 2023.
