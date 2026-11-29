# Building a Notification Framework for a Microservice Application (Walmart) — Explained

> **Source:** [Building a notification framework for microservice based application](https://medium.com/walmartglobaltech/building-a-notification-framework-for-microservice-based-application-6fe5ac9dfcee) · Walmart Global Tech (Medium) · (date not shown in WebFetch output)  
> **Related sources used:**  
> - Redis Pub/Sub semantics: [Redis Pub/Sub](https://redis.io/docs/latest/develop/pubsub/)  
> - Server-Sent Events: [MDN, EventSource](https://developer.mozilla.org/en-US/docs/Web/API/EventSource/EventSource) and [WHATWG HTML, server-sent events](https://html.spec.whatwg.org/multipage/server-sent-events.html)  
> - SharedWorker (share one SSE connection across tabs): [MDN, SharedWorker](https://developer.mozilla.org/en-US/docs/Web/API/SharedWorker)  
> - Page Visibility API: [MDN, `visibilitychange` event](https://developer.mozilla.org/en-US/docs/Web/API/Document/visibilitychange_event)  
> - Redis HA: [Redis Sentinel](https://redis.io/docs/latest/operate/oss_and_stack/management/sentinel/)  
> - Redis durability: [Redis persistence (RDB + AOF)](https://redis.io/docs/latest/operate/oss_and_stack/management/persistence/)  
> - Distributed locks: [Redis distributed locks (Redlock)](https://redis.io/docs/latest/develop/clients/patterns/distributed-locks/)  
> - Resilience4j: [Retry](https://resilience4j.readme.io/docs/retry) and [CircuitBreaker](https://resilience4j.readme.io/docs/circuitbreaker)  
> **Access notes:** The Medium article was accessible via the source URL (no paywall encountered in this environment).  
> **Reading time:** ~75 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

Walmart describes building a reusable **notification framework** for a microservice-based application. Their concrete target is a web UI that should show near-real-time notifications—things like “job finished,” “record updated,” “alert triggered”—originating from many backend services.

They highlight a typical microservices pain point: if each microservice implements its own notification mechanism, you end up with:

- duplicated effort,
- inconsistent user experience (what gets notified, how, and when),
- inconsistent reliability (some services retry, some drop),
- and no central control over notification preferences (per user, per channel).

So they build a platform component with two main deliverables:

1. A backend framework (they call it **`notification4J`**) that application services can use to publish notifications.
2. A server + client architecture that fans notifications out to end users in real time via the browser.

### What “notification” means in this article

**📄 From the source:** Notifications can be delivered through different channels:

- UI notifications (in-browser)
- Email
- SMS
- Push notifications

The blog focuses heavily on **UI notifications** and the mechanics of building a scalable “live notification” experience in a browser.

### Architecture overview (what components exist)

**📄 From the source:** Their design includes:

- **Microservices** that publish notifications through `notification4J`.
- A **Notifier service** (server) that:
  - receives new notifications,
  - persists them (so users can see history),
  - and pushes them to connected clients in near real time.
- **Redis** as a central infrastructure component:
  - used as a data store for notifications,
  - and used for real-time fan-out (Pub/Sub).
- A **UI notifier client** (front-end library) that:
  - connects using **Server-Sent Events (SSE)** via `EventSource`,
  - shows notifications,
  - and supports multi-tab behavior (only the active tab should show popups).

Their architecture also includes maintenance and operational pieces:

- periodic cleanup of expired notifications from Redis,
- high availability via Redis replication and Sentinel,
- and resiliency wrappers around Redis operations via Resilience4j.

### Why SSE (Server-Sent Events) for browser delivery

**📄 From the source:** The browser receives server push events using SSE.

**🧠 Engineering knowledge:** SSE is a good fit for “server → client” unidirectional pushes:

- It runs over HTTP with `text/event-stream`.
- It supports automatic reconnection.
- It’s simpler than WebSockets if you don’t need client→server streaming.

**📄 Related reference:** `EventSource` is the browser API for SSE. ([MDN, EventSource](https://developer.mozilla.org/en-US/docs/Web/API/EventSource/EventSource))

### The key scaling problem they hit: browser connection limits

Browsers limit concurrent connections to the same origin. The article states:

- A browser can open **6 SSE connections** per origin.
- If the user opens more tabs than that, additional SSE connections fail or behave poorly.

**📄 From the source:** They solve this by introducing a **SharedWorker**:

- Instead of every tab opening its own SSE connection, all tabs talk to one SharedWorker.
- The SharedWorker owns a single SSE connection and broadcasts messages to all tabs via `MessagePort`.

### Multi-tab UX: only show popups on the active tab

**📄 From the source:** They use the **Page Visibility API** to detect whether a tab is visible. On `visibilitychange`:

- if the tab becomes visible, they refresh the Redux store with notifications from the backend, which triggers a UI render and shows the notification in a snackbar.

**📄 Related reference:** [`visibilitychange` (MDN)](https://developer.mozilla.org/en-US/docs/Web/API/Document/visibilitychange_event)

### Backend storage model: Redis hashes keyed by user ID

**📄 From the source:** They use Redis both as:

- a persistent-ish backing store for notification history, and
- a real-time signaling channel.

They store notifications using Redis **hashes**:

- Each user has a Redis key = `userId`
- The value is a hash map of `notificationId → notificationJSON`

They note that Redis supports high-concurrency workloads and that production-grade deployments can use **Sentinel** for HA and **AOF** for durability backups.

### Backend-to-frontend “push”: Redis Pub/Sub → UI server → SSE

**📄 From the source:** For real-time delivery, they use **Redis Pub/Sub** as a feedback channel:

- Backend publishes to a Redis channel when a new notification is created.
- A UI-facing server (they mention an **Express** server already used for auth/session) listens and forwards new notifications to the browser over SSE.
- The Express server uses Node.js’s event model to write SSE events as notifications arrive, matching notifications to connections by logged-in `userId`.

### The library: `notification4J`

**📄 From the source:** They built a Java library that microservices import. It:

- writes notifications to Redis (using **Jedis**, with connection pooling and Sentinel support),
- wraps Redis calls with **Resilience4j** for retries and error handling,
- exposes an API to update a notification’s status (given `notificationId`, `userId`, and new status), which services can wrap with REST or gRPC,
- and runs a scheduled cleaner (Quartz) to remove expired/deleted notifications, protected by a distributed lock (Redlock) so only one cleaner runs at a time.

They link the framework as open source: [`daichi-m/notification4J`](https://github.com/daichi-m/notification4J).

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| **Notification framework** | A shared backend + client architecture that standardizes how microservices create, store, and deliver notifications to users. |
| **Fan-out** | Taking one event (“notify user X”) and delivering it to potentially multiple endpoints (many browser tabs, email, etc.). |
| **`notification4J`** | Walmart’s Java library for writing/reading/updating notifications in Redis and running cleaning tasks. |
| **Redis** | In-memory key-value store used here as both a persistent store (with AOF/RDB) and a real-time signaling bus (Pub/Sub). |
| **Redis hash** | Redis data structure like a map/dictionary. Here: one hash per user where fields are `notificationId`. |
| **`userId` key** | Redis key chosen as the unique identifier per user; used to locate that user’s notification hash. |
| **`notificationId`** | Unique ID per notification; used as the hash field and supports updates/deduping. |
| **Notification JSON** | Payload stored as the hash value; contains message and metadata. |
| **Redis Pub/Sub** | Redis mechanism for publish/subscribe messaging; used as “new notification available” signal. ([Redis Pub/Sub](https://redis.io/docs/latest/develop/pubsub/)) |
| **At-most-once delivery** | Pub/Sub messages can be dropped if subscribers are disconnected; consumers must tolerate missing events. |
| **Express server** | Node.js server used for auth/session; extended to read from Redis and forward notifications to browsers. |
| **Node.js event model** | Event-driven IO; makes it easy to write incremental SSE events as messages arrive. |
| **SSE (Server-Sent Events)** | HTTP streaming mechanism for server→browser events (`text/event-stream`). |
| **EventSource** | Browser API for SSE connections. ([MDN, EventSource](https://developer.mozilla.org/en-US/docs/Web/API/EventSource/EventSource)) |
| **SharedWorker** | Browser worker shared across tabs; used to share one SSE connection among tabs. ([MDN, SharedWorker](https://developer.mozilla.org/en-US/docs/Web/API/SharedWorker)) |
| **Browser connection limit** | Practical limit (the article cites 6 connections per origin) that motivates SharedWorker to avoid per-tab SSE connections. |
| **Safari / IE fallback** | SharedWorker isn’t supported in some browsers; they fall back to “one SSE per tab” with the 6-tab limit. |
| **Redux store** | Frontend state store; they refresh it to re-render notifications. |
| **Snackbar** | UI component for transient notifications/popups. |
| **Page Visibility API** | Browser API to detect tab visibility; used to show notifications only on active tab. ([`visibilitychange`](https://developer.mozilla.org/en-US/docs/Web/API/Document/visibilitychange_event)) |
| **Jedis** | Java Redis client used in the library, with Sentinel and pooling support. |
| **Connection pooling** | Reusing TCP connections to Redis to reduce latency and prevent connection storms. |
| **Resilience4j** | Java fault-tolerance library used to wrap Redis operations with retries/circuit breakers. |
| **Retry** | Retry transient failures with backoff and attempt limits. ([Resilience4j retry](https://resilience4j.readme.io/docs/retry)) |
| **Circuit breaker** | Stop calling a failing dependency temporarily to prevent cascades. ([Resilience4j circuit breaker](https://resilience4j.readme.io/docs/circuitbreaker)) |
| **Quartz scheduler** | Java job scheduler used to run periodic cleanup. |
| **Distributed lock** | Mechanism to ensure only one instance runs the cleaner job at a time. |
| **Redlock** | Redis-based distributed lock algorithm referenced by the article for cleaner-job singleton behavior. ([Redlock docs](https://redis.io/docs/latest/develop/clients/patterns/distributed-locks/)) |
| **Redis Sentinel** | Redis HA system for monitoring and automatic failover. ([Sentinel docs](https://redis.io/docs/latest/operate/oss_and_stack/management/sentinel/)) |
| **AOF (Append Only File)** | Redis durability option logging writes so state can be rebuilt on restart. ([Redis persistence](https://redis.io/docs/latest/operate/oss_and_stack/management/persistence/)) |
| **Idempotency** | Ability to safely retry without duplicates; commonly achieved by using stable IDs (`notificationId`) and overwrite semantics. |

## TL;DR (5 bullets max)

- **📄 Architecture:** Microservices publish notifications via a shared Java library (**`notification4J`**), storing per-user notification maps in **Redis hashes** and signaling new notifications via **Redis Pub/Sub**.
- **📄 Real-time UI delivery:** A UI-facing **Express server** listens for Pub/Sub signals and pushes notifications to browsers using **SSE (`EventSource`)**.
- **📄 Multi-tab fix:** To avoid browser per-origin connection limits (article cites **6**), they use a **SharedWorker** to share one SSE connection across tabs; unsupported browsers fall back to per-tab SSE.
- **📄 Reliability posture:** Redis operations are wrapped with **Resilience4j** for retries; Redis is deployed with **Sentinel** + **AOF** for HA/durability.
- **📄 Ops detail:** Notification cleanup runs via **Quartz**, with **Redlock** to ensure only one cleaner runs at a time across instances.

## 1. Prerequisites — concepts you need first

- **Pub/Sub vs queues**
  - **🧠 Engineering knowledge:** Pub/Sub is good for “broadcast now” but often has weak durability semantics (subscribers that disconnect can miss messages). Queues/streams (Kafka, Redis Streams, SQS) are better when every message must be processed.

- **SSE and browser limitations**
  - **🧠:** SSE is one HTTP connection that stays open. Browsers limit the number of concurrent connections per origin; if you open one per tab, you can hit the ceiling.

- **Redis durability and HA (AOF/Sentinel)**
  - **🧠:** Redis can be “just a cache” or can be configured to survive restarts/failover with replication + persistence; you must choose the right durability tradeoff for notifications.

- **Idempotency**
  - **🧠:** At-least-once systems deliver duplicates; “retryable publish” needs idempotent storage, often by writing to a stable key (`notificationId`) and overwriting.

## 2. The problem

- **Context and requirements (functional + non-functional)**
  - **📄 From the source:** Provide a reusable framework for microservices to create and deliver notifications through multiple channels, focusing on near-real-time UI notifications.
  - **📄:** Persist notifications so users can see history (not just transient pushes).
  - **📄:** Support high concurrency, resiliency, and ease of adoption by any microservice.

- **Previous architecture and why it broke**
  - **📄:** Without a framework, each microservice would implement its own notification approach, causing duplication and inconsistent behavior.

- **Why the new solution is necessary**
  - **📄:** A single shared framework allows standard preferences, shared delivery channels, consistent reliability, and easier evolution.

## 3. The solution at a glance

```mermaid
flowchart LR
  subgraph Producers["Backend microservices"]
    S1["Service A"]
    S2["Service B"]
    N4J["notification4J\n(Java library)"]
    S1 --> N4J
    S2 --> N4J
  end

  subgraph RedisLayer["Redis"]
    Store["Per-user hashes\nuserId → {notificationId → JSON}"]
    PS["Pub/Sub channel\n(new notification signal)"]
  end

  subgraph Delivery["Delivery"]
    UI["Express UI server\n(auth + SSE)"]
    SSE["SSE stream\n(EventSource)"]
    SW["SharedWorker\n(one SSE per origin)"]
    Tabs["Browser tabs\n(active tab shows UI)"]
  end

  N4J -->|write/update| Store
  N4J -->|publish| PS
  PS --> UI
  UI --> SSE --> SW --> Tabs
```

**One-paragraph explanation:** Walmart’s framework standardizes notification creation by putting Redis read/write logic, resilience wrappers, and cleanup into a Java library used by all microservices. Notifications are persisted per user as Redis hashes. Real-time delivery is achieved by signaling via Redis Pub/Sub to a UI-facing server that streams updates to the browser using SSE. A SharedWorker shares the SSE connection across tabs to avoid connection limits and uses the Page Visibility API to display notifications only on the active tab.

## 4. How it works — step by step

### Running example: “Service completes a job → user sees a UI notification”

1. **Service emits notification**
   - **📄 From the source:** A microservice uses `notification4J` to create a notification with `notificationId` and `userId`.
2. **Persist to Redis**
   - **📄:** The library writes `notificationId → notificationJSON` into the Redis hash at key `userId`.
3. **Signal real-time update**
   - **📄:** The library publishes a Pub/Sub message so the UI tier learns a new notification is available.
4. **UI server forwards to browser**
   - **📄:** Express server pushes an SSE event to the connected browser session for that `userId`.
5. **SharedWorker broadcasts across tabs**
   - **📄:** The SharedWorker receives the SSE message and relays it to all tabs; only the visible tab renders it (visibilitychange).

```mermaid
sequenceDiagram
  autonumber
  participant S as Microservice
  participant L as notification4J
  participant R as Redis
  participant P as Redis Pub/Sub
  participant UI as Express UI server (SSE)
  participant SW as SharedWorker
  participant T as Browser tab (active)

  S->>L: createNotification(userId, notificationId, payload)
  L->>R: HSET userId notificationId notificationJSON
  L->>P: PUBLISH newNotification(userId, notificationId)
  UI->>P: SUBSCRIBE newNotification(...)
  P-->>UI: message(userId, notificationId)
  UI->>R: HGET userId notificationId (or fetch latest list)
  UI-->>SW: SSE event: notification payload
  SW-->>T: postMessage(notification)
  T-->>T: render snackbar if visible
```

## 5. Deep dive — internals

### 5.1 Redis data model: one hash per user

**📄 From the source:** For each user, a corresponding hash of `notificationId → notificationJSON` is stored with `userId` as the Redis key. They note this “ensures support for \(2^{32}\) users, with each user having \(2^{32}\) potential notifications.”

**🧠 Engineering knowledge:** That statement is about theoretical key/field cardinality, not about practical capacity. Practical limits are usually:

- Redis memory per node
- key/field overhead
- network bandwidth
- and cleanup/expiration strategy

### 5.2 Pub/Sub is a signal, not a durable queue

**📄 From the source:** They use Redis Pub/Sub to inform the UI server in real time.

**🧠:** Redis Pub/Sub is typically **at-most-once**: if the UI server is down or disconnected, messages can be lost. This is fine if:

- the UI server can always fall back to reading “current state” from Redis, and
- a missed Pub/Sub event only delays delivery until the next refresh/reconnect.

If you need “never miss a notification,” you usually choose a durable stream/queue (Kafka, Redis Streams) rather than Pub/Sub.

### 5.3 SSE behavior under disconnects and reconnection

**📄 From the source:** SSE is used for streaming to browser.

**🧠:** `EventSource` automatically reconnects. To make reconnection correct, servers often include an event ID and support replay (via `Last-Event-ID`). The blog doesn’t describe replay; if replay isn’t implemented, reconnections may rely on “fetch the current Redis state” to fill gaps.

### 5.4 SharedWorker pattern: one connection for many tabs

**📄 From the source:** SharedWorker is used to bypass the per-origin SSE connection limit.

**🧠 Implementation sketch:** the SharedWorker holds:

- one `EventSource` connection,
- a set of tab ports (`MessagePort`s),
- and broadcasts each event to every port.

Tabs decide whether to show popups based on visibility state. (SharedWorker docs: [MDN](https://developer.mozilla.org/en-US/docs/Web/API/SharedWorker))

### 5.5 Quartz cleaner + Redlock singleton

**📄 From the source:** They clean expired/deleted notifications using Quartz and ensure one instance runs via Redlock.

**🧠:** This is “distributed cron.” You must ensure:

- the lock expires (lease) to avoid deadlocks,
- the job is idempotent (safe if it runs twice),
- and the lock is acquired close to the operation (to avoid split-brain).

**📄 Related reference:** Redis documents the Redlock pattern and its assumptions/tradeoffs. ([Redlock](https://redis.io/docs/latest/develop/clients/patterns/distributed-locks/))

### 5.6 Redis durability/HA in production: Sentinel + AOF

**📄 From the source:** They cite Redis Sentinel for HA and AOF backups for durability.

**📄 Related references:** [Sentinel docs](https://redis.io/docs/latest/operate/oss_and_stack/management/sentinel/) and [Redis persistence](https://redis.io/docs/latest/operate/oss_and_stack/management/persistence/).

## 6. Scaling & performance math

### 6.1 Memory sizing for per-user notification storage

**💭 Assumption / hypothetical:** Suppose:

- average notification JSON payload = 1 KB
- average notifications retained per user = 100
- active users with retained notifications = 1,000,000

Payload-only memory = \(1\text{ KB} \times 100 \times 10^6 = 100\text{ GB}\).

**🧠 Reality check:** Redis also has overhead:

- key strings and hash field names,
- pointers/metadata per entry,
- allocator fragmentation,
- replication and persistence overhead.

So capacity planning should add significant headroom beyond payload size.

### 6.2 Pub/Sub fan-out vs storing state

**🧠:** Pub/Sub is cheap for “wake up the UI tier,” but it doesn’t remove the need for state storage. Storing state in Redis allows:

- initial load (user opens the app and sees history),
- reconnection recovery,
- and “mark as read” updates.

## 7. Design decisions & alternatives

### 7.1 SSE vs WebSockets vs polling

| Mechanism | Pros | Cons | When to use |
|---|---|---|---|
| SSE (**📄**) | Simple, built-in reconnect, HTTP-friendly | Server→client only; per-origin connection limits | Notifications, live feeds |
| WebSockets | Bi-directional, flexible | More complex infra and failure handling | Chat, collaborative editing |
| Polling | Very simple | Wasteful latency/bandwidth | Low-frequency updates |

### 7.2 Redis Pub/Sub vs durable streams/queues

| Mechanism | Pros | Cons |
|---|---|---|
| Pub/Sub (**📄**) | Low latency; simple | At-most-once; missed messages possible |
| Redis Streams / Kafka | Durable; replay; consumer groups | More ops complexity; backlog management |

### 7.3 “Library in each service” vs “central notification producer service”

| Approach | Pros | Cons |
|---|---|---|
| Library (**📄**) | Easy adoption; consistent client; low latency | Many services need Redis credentials; versioning across services |
| Central producer service | Central governance; one place to harden retries/idempotency | Another network hop; potential bottleneck |

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| Redis master failure | Sentinel failover events; Redis errors | Temporary publish/store failures | Failover to replica; clients reconnect | Sentinel quorum; client retry policy |
| AOF rewrite stalls / disk full | Latency spikes; disk alerts | Increased Redis latency, possible data loss | Free disk; tune rewrite; restart | Capacity planning; monitor AOF size |
| Pub/Sub subscriber disconnect | Missing realtime signals | Delayed UI updates | On reconnect, fetch state from Redis | Treat Pub/Sub as signal; periodic resync |
| SSE connection drops | Browser reconnect events | Temporary notification gap | Auto-reconnect; fetch missed state | Heartbeats; event IDs + replay (if implemented) |
| SharedWorker unsupported (Safari/IE) | User agent detection | Tab limit hit | Fallback to per-tab SSE | Prefer BroadcastChannel or Service Worker where available |
| Cleaner job runs twice | Duplicated deletes | Low risk if idempotent | Ensure job idempotency | Strong lock discipline; safe deletes |

## 9. Critical evaluation

- **Strengths**
  - **📄** Very pragmatic: use Redis for both state and low-latency signaling; use SSE for simple browser delivery.
  - **📄** Addresses real browser constraints (connection limit) with a concrete SharedWorker solution.
  - **📄** Includes production concerns: HA (Sentinel), durability (AOF), retries (Resilience4j), and cleanup (Quartz + lock).

- **Weaknesses / risks**
  - **🧠** Redis Pub/Sub is not durable; if “every notification must be seen,” you need a replay mechanism or a durable stream.
  - **🧠** Storing full JSON payloads per notification can be memory-expensive; without TTL/retention controls, Redis cost can climb quickly.
  - **🧠** SharedWorker browser support is not universal; modern alternatives include Service Workers or BroadcastChannel (not discussed in the blog).

## 10. Interview angle (Staff / Principal)

### How to present this system in an interview

- Start from product requirements: near-real-time UI notifications, preferences, history, multi-tab UX.
- Explain the chosen primitives: Redis hashes for history, Pub/Sub for wakeups, SSE for delivery, SharedWorker to avoid connection limits.
- Discuss reliability explicitly: what is durable (Redis with AOF), what is not (Pub/Sub), and what recovery path exists (read state from Redis).
- End with tradeoffs and improvements (streams for durability, per-user retention policies, replay IDs).

### Follow-up questions with model answers

- **Q: Is Redis Pub/Sub reliable enough for notifications?**  
  **A:** It depends. If Pub/Sub is only a low-latency signal and the authoritative state is in Redis (so UI can resync), it can be acceptable. If every event must be delivered exactly once, you’d move to durable streams/queues.

- **Q: Why not WebSockets?**  
  **A:** SSE is simpler for server→client pushes, uses plain HTTP, and has built-in reconnection. WebSockets are better if the client must stream messages back or if you need full duplex.

- **Q: How do you prevent duplicate notifications?**  
  **A:** Use stable notification IDs and idempotent writes (`HSET` overwrites), and design client rendering to dedupe by ID.

### Common mistakes

- Assuming Pub/Sub messages are durable.
- Ignoring multi-tab connection limits until production.
- Not defining retention/cleanup semantics up front (Redis memory blowups).

## 11. Key insights & reusable patterns

- **Store state + signal separately:** keep authoritative state in a store (Redis hash) and use Pub/Sub as a low-latency “wake up” mechanism.
- **SSE is a great default for notification pushes** if you only need server→client streaming.
- **SharedWorker is a practical pattern** to share one connection across tabs (when supported).
- **Distributed cron needs distributed locks + idempotency** (Quartz + Redlock).

## 12. Common misconceptions

- “Redis persistence makes Pub/Sub durable.”  
  **🧠:** Pub/Sub messages aren’t stored like key/value data; persistence affects data structures, not transient Pub/Sub delivery.

- “Supporting \(2^{32}\) users means the system is scalable.”  
  **🧠:** Cardinality limits don’t equal practical capacity. Real scale is bounded by memory, bandwidth, and operational limits.

## 13. Revision cheat sheet

- **Producer side:** microservice → `notification4J` → Redis hash (per user) + Pub/Sub signal.  
- **Delivery side:** Express server subscribes → SSE (`EventSource`) → SharedWorker broadcasts to tabs.  
- **Ops:** Sentinel + AOF for Redis; Resilience4j retries; Quartz cleaner protected by Redlock; visibilitychange determines which tab renders.

## 14. Self-test questions

Q1: Why use Redis hashes for per-user notification storage?
<details><summary>Answer</summary>
A Redis hash models “one key per user” with many notification fields. It supports fast reads/writes and updates by notificationId, which helps with status updates and idempotency.
</details>

Q2: What’s the key reliability limitation of Redis Pub/Sub?
<details><summary>Answer</summary>
It is generally at-most-once. If a subscriber disconnects, it can miss messages. You need a resync path (read state from Redis) or a durable stream if you require guaranteed delivery.
</details>

Q3: Why does SharedWorker help with SSE?
<details><summary>Answer</summary>
It lets multiple tabs share a single SSE connection to the origin, avoiding per-tab connection limits and reducing server load.
</details>

Q4: Why do you need a distributed lock for a cleaner job?
<details><summary>Answer</summary>
In a horizontally scaled service, multiple instances could run the cleanup concurrently and race. A distributed lock (with a lease) can ensure only one cleaner is active at a time, assuming correct lock discipline and idempotent cleanup.
</details>

## References

- Walmart Global Tech (Medium): [Building a notification framework for microservice based application](https://medium.com/walmartglobaltech/building-a-notification-framework-for-microservice-based-application-6fe5ac9dfcee)  
- GitHub: [`daichi-m/notification4J`](https://github.com/daichi-m/notification4J)  
- Redis: [Pub/Sub](https://redis.io/docs/latest/develop/pubsub/)  
- MDN: [EventSource (SSE)](https://developer.mozilla.org/en-US/docs/Web/API/EventSource/EventSource)  
- WHATWG: [Server-sent events](https://html.spec.whatwg.org/multipage/server-sent-events.html)  
- MDN: [SharedWorker](https://developer.mozilla.org/en-US/docs/Web/API/SharedWorker)  
- MDN: [`visibilitychange` event](https://developer.mozilla.org/en-US/docs/Web/API/Document/visibilitychange_event)  
- Redis: [Sentinel](https://redis.io/docs/latest/operate/oss_and_stack/management/sentinel/)  
- Redis: [Persistence (RDB + AOF)](https://redis.io/docs/latest/operate/oss_and_stack/management/persistence/)  
- Redis: [Distributed locks (Redlock)](https://redis.io/docs/latest/develop/clients/patterns/distributed-locks/)  
- Resilience4j: [Retry](https://resilience4j.readme.io/docs/retry) and [CircuitBreaker](https://resilience4j.readme.io/docs/circuitbreaker)  


