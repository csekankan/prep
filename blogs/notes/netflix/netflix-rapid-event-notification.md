# Rapid Event Notification System (RENO) at Netflix — Explained

> **Source:** [Rapid Event Notification System at Netflix](https://netflixtechblog.com/rapid-event-notification-system-at-netflix-6deb1d2b57d1) · Ankush Gulati, David Gevorkyan (Netflix) · Feb 18, 2022
> **Concept:** 13-notifications
> **Related sources used:** none
> **Access notes:** Fully accessible via `WebFetch` (no paywall, no missing sections).
> **Reading time:** ~50 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

📄 From the source: Netflix has **220M+ active members** and members perform lots of actions in a session (rename a profile, start watching a title, edit “My List”, change plan, etc.). Netflix wants those actions to be reflected **quickly and consistently across devices** so the experience stays in sync.

📄 From the source: That is hard because:
- Netflix runs on many device platforms (iOS, Android, smart TVs, Roku, FireStick, web browsers).
- Devices have different connectivity patterns (phones are usually online, TVs are online mainly while being used).
- The volume is high: at peak times, Netflix’s rapid notification system handles about **150k events/sec**.

📄 From the source: To handle “server-initiated” communication (the backend *pushing* changes to devices without waiting for a device request), Netflix built **RENO (Rapid Event Notification System)**. The goal is to support many use cases that need near-real-time device refresh in a **scalable, extensible** way.

### What kinds of “events” need rapid device notification?

📄 From the source: Examples the blog calls out:
- **Viewing activity / Continue Watching**: starting a show should update Continue Watching across other devices.
- **Personalized experience refresh**: recommendations are refreshed continuously and updates should reach devices quickly.
- **Membership plan changes**: the plan affects the experience and should show up immediately everywhere.
- **“My List” updates**: adding/removing titles should reflect across devices.
- **Member profile changes**: add/delete/rename profiles, change maturity level, etc.
- **System diagnostic signals**: occasionally send diagnostics to devices for troubleshooting or tracing.

### The key design decisions Netflix made

📄 From the source: RENO’s architecture is shaped by five big decisions:

1) **Single events source**
- Netflix has many microservices where events originate.
- Netflix’s near-real-time event flow is managed by an internal distributed computation framework called **Manhattan**.
- RENO uses Manhattan’s event framework as an indirection layer, so RENO sees a unified stream instead of integrating with every microservice directly.

2) **Event prioritization**
- Events vary in importance.
- Example: a “profile maturity level change” should be treated as higher priority than a “diagnostic signal”.
- RENO assigns a priority per use case, then **shards traffic** by routing events to **priority-specific queues** and **priority-specific processing clusters**. This lets Netflix scale and tune each priority tier independently.

3) **Hybrid communication model (Push + Pull)**
- Problem: device connectivity is heterogeneous.
  - Mobile devices are often reachable.
  - Smart TVs may be offline most of the day.
- Pure pull would make mobile apps too chatty and could trigger iOS/Android background communication limits (and hurt low-bandwidth users).
- Pure push would miss TVs that are offline.
- Solution: **hybrid**.
  - Server tries to push notifications immediately.
  - Devices also “call home” (poll) during app lifecycle stages to catch up.
- Bonus: supports legacy devices that only support one model.

4) **Targeted delivery**
- Use cases differ by which devices should be notified.
- RENO applies use-case business logic, then builds an **eligible device list**, and attempts delivery only to those device categories, reducing outbound traffic.

5) **Managing high RPS**

📄 From the source: At peak, RENO serves about **150k events/sec**, which can create a thundering herd effect and overload downstream services. Netflix lists specific mitigations:
- **Event age (staleness filter)**: drop events older than a threshold; protects queues from stale flood.
- **Online devices only**: send notifications only to devices currently online by using an existing registry kept updated by **Zuul**.
- **Scaling policies**: scale up aggressively, scale down less aggressively to keep latency acceptable.
- **Event deduplication**: merge duplicates (esp. important because iOS/Android restrict backgrounded apps).
- **Bulkheaded delivery**: deliver in parallel across platforms; failures in one downstream (e.g., APNS) shouldn’t block other platforms. Best-effort per platform.

### The architecture Netflix describes

📄 From the source: RENO is broken into components:
- **Event triggers**: member actions + system-driven updates.
- **Event management engine**: Manhattan, configured to listen/forward events.
- **Event priority-based queues**: **Amazon SQS** queues, populated via Manhattan’s forwarding rules.
- **Event priority-based clusters**: processing clusters (AWS instances) subscribed to those queues, producing actionable device notifications.
- **Outbound messaging system**:
  - For mobile, a Netflix messaging system sends in-app push notifications.
  - For web/TV/streaming devices, **Zuul Push**, a Netflix solution with always-on persistent connections to online devices.
  - For platform push services: **APNS** for Apple devices and **FCM** for Android.
- **Persistent store**: **Cassandra** stores notifications per device so devices can poll at their own cadence.

### Observability and operations

📄 From the source: Netflix emphasizes robust observability because RENO sits between many upstream sources and many downstream delivery systems. They use:
- Metrics + alerting + logging, including “edge-of-service” metrics (upstream/downstream anomalies).
- Trend analysis (catch slow degradations).
- Instrumentation with **Mantis**, a real-time stream processing application, to track events “over the wire” at device-level granularity.
- Platform-specific alerting (iOS vs Android etc.) to find root causes faster.

### Wins and what they want next

📄 From the source: RENO started to support one use case (“Personalized Experience Refresh”), then evolved into a centralized rapid notification service across product areas.

📄 From the source: Early design choices paid off:
- New use cases are “plug-and-play”.
- The hybrid delivery model works across platforms.
- Horizontal scalability: shard by event type or priority; async processing scales by adding machines.

📄 From the source: Looking ahead, Netflix mentions evaluating:
- **Guaranteed delivery** (stronger delivery assurances than best-effort push paths).
- **Message batching** (reduce communication footprint).

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| RENO | Netflix’s Rapid Event Notification System that turns backend events into device-facing notifications. |
| Event | A member action or system update (e.g., “My List updated”) that should refresh device state. |
| Notification | A message that tells a device to refresh some part of the Netflix experience. |
| Server-initiated communication | The server contacts devices without waiting for a device request (push-style). |
| Request-response model | Traditional pattern where the client requests and the server responds, no server push. |
| Asynchronous architecture | Work is decoupled with queues/streams so producers and consumers scale independently. |
| Online computation | Work done in the request path or near-real-time after an event (low latency). |
| Offline computation | Work done asynchronously / later, often batch or delayed processing. |
| Device platform heterogeneity | Different devices/platforms have different connectivity and OS restrictions. |
| Continue Watching | Product surface that must update quickly when a member starts watching. |
| Personalized Experience Refresh | Recommendation updates that should reach devices quickly. |
| Membership plan changes | Account changes that impact playback/UX and must reflect across devices. |
| My List | Member-managed list of titles; edits must sync across devices. |
| Profile maturity level | A setting that affects content availability; changes must propagate quickly. |
| Diagnostic signal | A special notification used for troubleshooting/tracing device behavior. |
| Microservices | Many independent services where events originate; RENO must integrate at scale. |
| Manhattan | Netflix internal near-real-time event flow management framework (the event source indirection). |
| Single events source | Architectural choice: aggregate diverse event origins behind one event system interface. |
| Event prioritization | Assign per-use-case priorities to isolate and tune traffic/latency characteristics. |
| Sharding by priority | Routing events into separate pipelines based on priority (queues + clusters). |
| Queue | Buffer that decouples event production from processing; enables backpressure and scaling. |
| Amazon SQS | AWS managed queue service used as RENO’s priority-based queues (per the blog). |
| Processing cluster | Fleet of instances consuming from queues and generating actionable notifications. |
| Push model | Server attempts immediate delivery to devices (e.g., APNS/FCM or persistent connections). |
| Pull model / polling | Devices “call home” periodically or during app lifecycle to retrieve missed messages. |
| Hybrid Push + Pull | Use push for immediacy, pull for catch-up and offline/legacy scenarios. |
| Targeted delivery | Only notify device categories that need the update to reduce outbound traffic. |
| Eligible device list | The computed set of devices that should receive a given notification. |
| RPS | Requests/events per second; RENO peaks around 150k events/sec (from the blog). |
| Thundering herd | Large synchronized load spike (e.g., many events => many downstream calls) causing overload. |
| Event age / staleness filter | Drop too-old events early so backlog doesn’t create pointless downstream load. |
| Online device registry | A system tracking which devices are online so RENO can avoid sending to offline devices. |
| Zuul | Netflix system that (among other things) keeps an online device registry up to date (per the blog). |
| Scale-up vs scale-down policies | Autoscaling tuned to recover quickly from queue growth, shrink cautiously. |
| Deduplication | Combine duplicate events so devices aren’t spammed and OS limits aren’t triggered. |
| Bulkheading | Isolate failures by platform so one downstream doesn’t take down the whole service. |
| Downstream service | Any service RENO calls to deliver messages (APNS, FCM, Netflix systems). |
| APNS | Apple Push Notification Service; used to push to Apple devices (per the blog). |
| FCM | Firebase Cloud Messaging; used to push to Android devices (per the blog). |
| Zuul Push | Netflix homegrown push system with always-on connections to online streaming devices. |
| Persistent connection | Long-lived TCP-ish connection (often WebSocket-like) to push messages to online devices. |
| Cassandra | Distributed NoSQL database used to store notifications per device for later polling. |
| Observability | Being able to understand system health via metrics/logs/alerts/traces. |
| Edge-of-service metrics | Metrics focused on boundaries: upstream inputs and downstream outputs, not just CPU. |
| Trend analysis | Looking at long-term metric trends to catch gradual regressions. |
| Mantis | Netflix real-time stream processing app used to observe RENO’s traffic at device granularity. |

## TL;DR (5 bullets max)

- **RENO** is Netflix’s platform for **near-real-time, server-initiated device updates**, built to keep multi-device experiences consistent.
- Netflix chose a **hybrid Push + Pull** model to handle always-online phones and mostly-offline TVs without being too chatty.
- The core scaling trick is **priority-based sharding** (SQS queues + separate processing clusters) plus filters like **event age** and **dedup**.
- Delivery is **bulkheaded per platform** (APNS/FCM/Zuul Push), so a failure in one channel doesn’t block others.
- A **Cassandra notification store** enables device polling/catch-up and reduces reliance on “always reachable” assumptions.

## 1. Prerequisites — concepts you need first

### Event-driven systems (events, producers, consumers)

**What it is:** An architecture where producers emit events and consumers react asynchronously, instead of tightly coupled synchronous calls.

**Why it matters here:** RENO sits between many event producers (member actions, system updates) and many consumers (device delivery channels). Asynchrony keeps the system scalable under bursts.

**How it works (tiny example):** A “My List updated” producer emits:

```json
{"memberId":"M123","profileId":"P7","eventType":"MY_LIST_CHANGED","ts":"2026-11-29T10:00:00Z"}
```

A consumer reads it later and produces device notifications, even if the original request finished already.

### Queues and backpressure (why buffering is not optional)

**What it is:** A queue buffers work so spikes don’t instantly overload processors or downstream services.

**Why it matters here:** 📄 From the source: RENO peaks around **150k events/sec**. Without buffering, any transient spike would force every downstream delivery system to handle the spike immediately.

**How it works (tiny example):** If processors handle 100k events/sec and input is 150k/sec for 60 seconds, the queue grows by \(50k \times 60 = 3M\) events, buying time to autoscale. (💭 Assumption / hypothetical numbers for processor capacity.)

### Push vs pull (and why hybrid exists)

**What it is:** Push means the server initiates delivery; pull means the client polls/requests updates.

**Why it matters here:** 📄 From the source: TVs can be offline most of the day (push-only loses messages), while mobile OSes penalize chatty background networking (pull-only can be too noisy).

**How it works (tiny example):**
- Push path: server sends “refresh Continue Watching” via APNS/FCM.
- Pull path: when the Netflix app foregrounds, it polls Cassandra for “any pending notifications since lastSeenSeq”.

### Priorities + bulkheads (preventing important work from starving)

**What it is:** Priorities separate “urgent” from “nice-to-have”. Bulkheads isolate failures/overload in one area from spreading to others.

**Why it matters here:** 📄 From the source: “profile maturity level change” should beat “diagnostic signal”, and APNS failures shouldn’t block other platforms.

**How it works (tiny example):**
- Priority queues: P0 events go to Queue-P0, P2 diagnostics go to Queue-P2.
- Bulkheads: iOS push workers have their own threadpool + rate limits, Android workers have another.

### Idempotency and deduplication (why duplicates are normal)

**What it is:** Idempotent handling means processing the same event twice has the same effect as once. Dedup merges repeated events.

**Why it matters here:** 📄 From the source: RENO deduplicates events to reduce background activity on iOS/Android and handle high RPS.

**How it works (tiny example):** If two “MY_LIST_CHANGED” events arrive for the same profile within 5 seconds, the device really only needs one “refresh My List” notification.

### Persistent notification storage (why you store “notifications”, not just “events”)

**What it is:** A per-device store of pending notifications so devices can fetch them when online.

**Why it matters here:** 📄 From the source: Cassandra stores all notifications emitted by RENO for each device, enabling device polling “at their own cadence”.

**How it works (tiny example):** Store rows keyed by `(deviceId, seq)` so devices can do “give me everything after seq=1024”.

## 2. The problem

📄 From the source: Netflix wants **experience consistency across devices** (phone, TV, web, set-top boxes). Many changes originate server-side or in other sessions and must be reflected quickly.

### Requirements (functional)

- **Propagate member-driven changes** (My List, profiles, plan) quickly to other devices.
- **Refresh personalization** on devices when recommendations update.
- **Send diagnostic signals** to devices in special scenarios.
- **Support many device categories** with different capabilities.

### Requirements (non-functional)

- **Low latency** for high-priority events.
- **High throughput** (📄 peak ~150k events/sec).
- **Scalable and extensible**: add new use cases “plug-and-play”.
- **Fault isolation** across delivery platforms (bulkheading).
- **Observability** at edge-of-service boundaries.

### Why the old model breaks

🧠 Engineering knowledge: In a pure request/response model, device state changes propagate only when:
- the user opens each device again (slow), or
- devices poll frequently (chatty), or
- devices maintain always-on connections (not always feasible across all platforms).

📄 From the source: OS limits on mobile background activity and offline TVs make “choose only push” or “choose only pull” insufficient.

## 3. The solution at a glance

```mermaid
flowchart LR
  A["Event triggers<br/>(member actions + system updates)"] --> B["Manhattan<br/>(event management engine)"]
  B --> C1["SQS queue (P0)"]
  B --> C2["SQS queue (P1)"]
  B --> C3["SQS queue (P2)"]

  C1 --> D1["RENO cluster (P0)"]
  C2 --> D2["RENO cluster (P1)"]
  C3 --> D3["RENO cluster (P2)"]

  D1 --> E["Notification builder<br/>(use-case logic + targeting)"]
  D2 --> E
  D3 --> E

  E --> F["Persistent store<br/>(Cassandra per-device inbox)"]
  E --> G1["Mobile push<br/>(Netflix messaging -> APNS/FCM)"]
  E --> G2["Streaming devices push<br/>(Zuul Push persistent connections)"]

  H["Devices"] -->|"pull (app lifecycle polls)"| F
  G1 -->|"push"| H
  G2 -->|"push"| H
```

In one paragraph: **RENO consumes events** (via Manhattan), **routes them by priority into SQS queues**, and has **separate processing clusters per priority**. Workers apply use-case logic (including device targeting), **persist notifications** in Cassandra for pull-based catch-up, and also **push** notifications via platform-appropriate channels (APNS/FCM for mobile, Zuul Push for online TVs/streaming devices).

## 4. How it works — step by step

We’ll trace one concrete running example end-to-end.

### Running example: “My List updated on phone, TV refreshes”

💭 Assumption / hypothetical: Member `M123` has three devices: iPhone (`Dios`), Android tablet (`Dand`), and a smart TV (`Dtv`). Only the phone and TV are currently online.

#### End-to-end flow (numbered)

1) **Member action occurs**
   - 📄 From the source: “My List updates” are a key use case.
   - Member adds “Stranger Things” to My List on the iPhone.

2) **An event is emitted**
   - A backend system emits an event like `MY_LIST_CHANGED(memberId=M123, profileId=P7, ts=...)`.

3) **Manhattan forwards the event**
   - 📄 From the source: Manhattan is configured to listen for specific events and forward them.
   - Based on the use case, Manhattan routes the event to a priority lane (say P1).

4) **Event enters a priority queue**
   - 📄 From the source: Manhattan forwarding rules populate **Amazon SQS** priority queues.

5) **RENO priority cluster consumes**
   - 📄 From the source: a corresponding priority cluster subscribed to that SQS queue processes the event.

6) **Staleness filter gates work**
   - 📄 From the source: if event age is older than a threshold, it is not processed.
   - This protects the pipeline if upstream backlogs created old work that is no longer valuable.

7) **Use-case logic builds an actionable notification**
   - Example actionable notification: “Refresh My List for profile P7”.

8) **Targeting selects eligible devices**
   - 📄 From the source: RENO gathers the list of eligible devices to receive the notification.
   - It may target “all devices for this profile” or “only streaming devices” depending on use-case needs.

9) **Online filter reduces outbound traffic**
   - 📄 From the source: notifications are sent only to currently online devices using a registry kept updated by Zuul.
   - In our example, the Android tablet is offline, so it will not receive an immediate push.

10) **Bulkheaded push delivery attempts happen in parallel**
   - 📄 From the source: iOS and Android push use APNS/FCM; TV/web uses Zuul Push.
   - A failure delivering to one platform does not block others.

11) **Notification is persisted**
   - 📄 From the source: Cassandra stores all emitted notifications per device so devices can poll.
   - Even if the TV missed a push (temporary network issue), it can pull on reconnect.

12) **Devices react**
   - TV receives a push (Zuul Push) and refreshes “My List”.
   - The offline Android tablet later launches the app and polls Cassandra, receives the missed notification, then refreshes.

### Sequence diagram

```mermaid
sequenceDiagram
  participant Dev as Device (iPhone)
  participant Svc as Netflix backend
  participant Man as Manhattan
  participant Q as SQS (P1)
  participant Reno as RENO cluster (P1)
  participant Store as Cassandra
  participant Push as Push gateways (APNS/FCM/Zuul Push)
  participant Tv as Device (TV)
  participant Tab as Device (Android tablet)

  Dev->>Svc: Add title to My List
  Svc->>Man: Emit MY_LIST_CHANGED event
  Man->>Q: Route event to priority queue
  Q->>Reno: Deliver event to consumer
  Reno->>Reno: Staleness check (event age)
  Reno->>Reno: Deduplicate / merge if needed
  Reno->>Reno: Compute eligible devices (targeting)
  Reno->>Push: Send best-effort pushes (bulkheaded by platform)
  Reno->>Store: Persist per-device notification
  Push->>Tv: Push refresh message (if online)
  Tv->>Tv: Refresh My List UI
  Tab->>Store: Poll on app open (pull catch-up)
  Store->>Tab: Return pending notifications
  Tab->>Tab: Refresh My List UI
```

## 5. Deep dive — internals

### Event triggers and normalization

In simple terms: Many different product actions produce “refresh needed” signals; RENO’s job starts with getting those signals into a consistent event form.

📄 From the source: Event triggers include member actions and system-driven updates. The sources are many microservices.

🧠 Engineering knowledge: In practice, you usually need a consistent envelope:

| Field | Example | Why it exists |
|---|---|---|
| `eventType` | `MY_LIST_CHANGED` | Determines use-case logic and priority. |
| `memberId` / `profileId` | `M123` / `P7` | Needed to find devices and scope refresh. |
| `timestamp` | `...Z` | Needed for staleness filtering and ordering heuristics. |
| `dedupeKey` | `MY_LIST_CHANGED:M123:P7` | Enables merging duplicates. |

### Single events source via Manhattan (indirection)

In simple terms: Manhattan acts like a “universal adapter” so RENO doesn’t integrate separately with every microservice.

📄 From the source: Netflix uses Manhattan’s event management framework as a level of indirection and a single source of events for RENO.

🧠 Engineering knowledge: This is an organizational scalability choice as much as a technical one:
- Adding a new use case often becomes “configure Manhattan forwarding + add RENO logic” instead of “touch N producer services”.
- You centralize concerns like schema evolution, routing, and replay/backfill policies in one place.

```mermaid
flowchart LR
  S1["Profile service"] --> M["Manhattan<br/>(listen + forward)"]
  S2["Playback service"] --> M
  S3["Billing service"] --> M
  M --> Q["Priority queues<br/>(SQS)"]
  Q --> R["RENO consumers"]
```

Worked routing example (💭 hypothetical, to make the indirection concrete):

| Incoming event | Manhattan rule | Result |
|---|---|---|
| `PROFILE_MATURITY_CHANGED` | `priority=P0` | Enqueue to `SQS(P0)` |
| `MY_LIST_CHANGED` | `priority=P1` | Enqueue to `SQS(P1)` |
| `DIAGNOSTIC_SIGNAL` | `priority=P2` | Enqueue to `SQS(P2)` |

### Priority-based sharding (queues + clusters)

In simple terms: Separate pipelines per priority prevent low-value work from drowning out high-value work.

📄 From the source: Events are routed to **priority-specific SQS queues** and processed by **priority-specific clusters**.

Why this helps (concretely):
- If diagnostics spike, they fill P2 queues and scale P2 consumers, but **P0 latency stays protected**.
- You can set different autoscaling targets:
  - P0: low queue depth target, faster scale-up.
  - P2: higher queue depth tolerated, slower scaling to save cost.

Worked mini-example (💭 hypothetical):
- P0 cluster target: keep queue at < 10 seconds of backlog.
- P2 cluster target: tolerate 5 minutes backlog.

### Staleness filtering (“event age” gate)

In simple terms: If a message is too old, sending it is wasted work (and may create worse load).

📄 From the source: RENO applies an event-age check early; events older than a configurable threshold are not processed.

Why it matters:
- If an upstream outage builds a 30-minute queue, “refresh Continue Watching from 30 minutes ago” may no longer be useful because newer events supersede it.
- Dropping stale events protects downstream services from a pointless catch-up storm.

Worked example (💭 hypothetical):

| Current time | Event time | Age | Threshold | Decision |
|---|---|---:|---:|---|
| 10:40 | 10:39 | 1 min | 10 min | process |
| 10:40 | 10:25 | 15 min | 10 min | drop as stale |
| 10:40 | 10:05 | 35 min | 10 min | drop as stale |

You can think of the check as: if \(now - eventTs > maxAge\), do not enqueue downstream delivery work.

Tiny policy sketch (💭 hypothetical):
- P0 events (plan changes): drop if older than 2 minutes.
- P1 events (My List): drop if older than 10 minutes.
- P2 diagnostics: drop if older than 1 hour.

### Deduplication and merge logic

In simple terms: Many events imply the same device action (“refresh”), so merge them to avoid spamming devices and to respect mobile OS limits.

📄 From the source: Incoming events are deduplicated; duplicates are merged when it doesn’t lose context for the device.

One practical approach (🧠):
- Maintain a short-lived in-memory (or cache) map `dedupeKey -> lastSeenTs`.
- If a duplicate arrives within a window, increment a counter or update “latest timestamp”, but emit only one notification.

Worked mini-example (💭):
- Events:
  - `MY_LIST_CHANGED(M123,P7,10:00:00)`
  - `MY_LIST_CHANGED(M123,P7,10:00:03)`
- Output:
  - one notification “refresh My List”, annotated with “covers changes up to 10:00:03”.

### Targeted delivery (computing eligible devices)

In simple terms: Don’t notify devices that can’t benefit from the event.

📄 From the source: RENO uses use-case-specific business logic and attempts delivery to eligible device categories.

Why it matters:
- Reduces cost and downstream load.
- Reduces noise (devices do less background work).

Example targeting matrix (💭):

| Use case | Notify mobile? | Notify TV? | Why |
|---|---:|---:|---|
| Profile maturity change | Yes | Yes | Affects browse/play everywhere. |
| Diagnostic signal | Maybe | Maybe | Only when debugging, targeted to certain devices. |
| Continue Watching update | Yes | Yes | Cross-device continuity. |

### Online device filtering (leveraging Zuul registry)

In simple terms: Push only to devices that are currently reachable.

📄 From the source: RENO sends notifications only to online devices using a registry kept up to date by Zuul.

🧠 Engineering knowledge: This is a major lever for traffic reduction.
- If half a member’s devices are offline at any time, you can cut push attempts roughly in half.
- Offline devices still get correctness via pull/poll.

Mini registry example (💭 hypothetical):

| deviceId | platform | online? | lastSeen | Immediate push? |
|---|---|---:|---|---|
| `Dios` | iOS | yes | 10:39:58 | yes |
| `Dand` | Android | no | 07:12:10 | no (store-only) |
| `Dtv` | TV | yes | 10:39:55 | yes |

If the eligible device list is 3 devices but only 2 are online, immediate push attempts drop by \(\frac{1}{3}\) for that event.

### Delivery channels and bulkheads (best-effort per platform)

In simple terms: Use different delivery “lanes” per platform and don’t let one platform outage stop all notification delivery.

📄 From the source:
- Mobile push uses APNS and FCM (via Netflix’s outbound messaging system).
- Streaming devices use Zuul Push persistent connections.
- Delivery is parallelized; failures are best-effort per platform.

```mermaid
flowchart LR
  Reno["RENO notification"] --> Fan["Fanout by platform"]
  Fan --> Ios["iOS lane<br/>(bulkhead)"]
  Fan --> And["Android lane<br/>(bulkhead)"]
  Fan --> Tv["Streaming lane<br/>(bulkhead)"]

  Ios -->|"push"| APNS["APNS"]
  And -->|"push"| FCM["FCM"]
  Tv -->|"push"| Zuul["Zuul Push"]

  Ios -. circuit breaker .-> Ios
  And -. circuit breaker .-> And
  Tv -. circuit breaker .-> Tv
```

Concrete bulkhead design (🧠):
- Per-platform worker pools:
  - `iosPushPool`
  - `androidPushPool`
  - `zuulPushPool`
- Independent rate limits and circuit breakers:
  - If APNS starts timing out, open circuit for iOS pushes, but keep Zuul pushes flowing.

### Persistent store (Cassandra “device inbox”)

In simple terms: Store notifications per device so devices can pull later and so the system doesn’t rely on “always online”.

📄 From the source: Cassandra stores notifications emitted by RENO for each device, allowing devices to poll at their own cadence.

One workable data model (💭, but consistent with “per device”):

| Partition key | Clustering key | Columns |
|---|---|---|
| `deviceId` | `seq` (monotonic) | `eventType`, `payload`, `createdAt`, `ttlSeconds` |

Device polling algorithm (🧠):
1) Device stores `lastAckedSeq`.
2) On app start/resume, call: `GET /reno/inbox?deviceId=Dtv&afterSeq=1024`.
3) Server reads Cassandra rows `(deviceId=Dtv, seq>1024)` up to a limit.
4) Device applies actions and acknowledges new `lastAckedSeq`.

Why Cassandra fits (🧠):
- High write throughput.
- Per-partition ordered reads.
- TTL support (auto-expire old notifications) is a common pattern for inbox-like storage.

### Autoscaling policy tuning (scale up faster than down)

In simple terms: When backlog grows, add capacity quickly; when backlog shrinks, remove capacity slowly to avoid thrashing.

📄 From the source: RENO uses more aggressive scale-up than scale-down policies to catch up quickly when queues grow.

🧠 Engineering knowledge: This is common for queue consumers because:
- Scale-up lag directly increases end-to-end latency.
- Scale-down too fast causes oscillation and increases tail latency.

Worked autoscaling sketch (💭 hypothetical):

| Minute | Input (events/sec) | Capacity (events/sec) | Queue trend | Action |
|---:|---:|---:|---|---|
| 0 | 150k | 140k | growing | scale up fast |
| 1 | 150k | 180k | shrinking | keep scaling until stable |
| 2 | 120k | 180k | shrinking | hold (avoid thrash) |
| 3 | 120k | 150k | stable | scale down slowly |

### Observability (edge-of-service + Mantis)

In simple terms: You need to see what comes in, what goes out, and where it gets stuck.

📄 From the source: Netflix added edge-of-service metrics/logging, trend analysis, and used Mantis to track events in real time at device granularity; also platform-specific alerting.

A practical metric set (🧠):
- **Ingest**: events/sec by use case, by priority.
- **Queue health**: SQS visible messages, age of oldest message.
- **Processing**: event-to-notification latency (p50/p95/p99).
- **Delivery**: push success rate by platform, error codes, retries.
- **Store**: Cassandra write/read latency, partition hotness, TTL expirations.

Example “edge-of-service” checklist (💭 hypothetical):

| Boundary | Metric | Question it answers |
|---|---|---|
| Manhattan → SQS | events forwarded/sec by use case | Are we receiving what we expect from upstream? |
| SQS → RENO | age of oldest message | Are consumers keeping up, and what’s the worst-case delay? |
| RENO → APNS/FCM | push error rate by code | Is a platform provider failing, throttling, or timing out? |
| RENO → Cassandra | write latency p99 | Is the catch-up path becoming the bottleneck? |

## 6. Scaling & performance math

📄 From the source: Peak load is about **150k events/sec**.

We’ll do back-of-envelope sizing to expose bottlenecks. (All numbers besides 150k are 💭 hypothetical.)

### Where the “real” multiplier comes from: fanout

💭 Assumption / hypothetical:
- Average devices per active member: 3
- Fraction online at the moment: 50%
- Average eligible devices per event after targeting: 2

Then:
- Push attempts/sec \(\approx 150k \times 2 = 300k\) push attempts/sec.
- If bulkheaded across 3 channels (iOS/Android/Zuul Push), each sees maybe ~100k/sec on average, but skew is likely.

**Key bottleneck:** downstream push gateways (APNS/FCM) and persistent-connection servers can become the limiting factor, not the queue consumers.

### Queue backlog and staleness filter impact

Suppose a transient downstream incident cuts effective processing capacity to 75k events/sec for 5 minutes:
- Backlog growth = \((150k - 75k) \times 300s = 22.5M\) events.

Without staleness filtering, that backlog could later unleash a catch-up storm. With staleness filtering:
- Many events may be dropped once older than threshold, reducing downstream blast radius.

### Priorities reduce tail latency for important updates

If P0 events are 5% of traffic:
- P0 rate = 7.5k/sec
- P1/P2 = 142.5k/sec

Separate queues/clusters ensure:
- P0 doesn’t wait behind P1/P2 backlog.
- You can overprovision P0 to keep p99 latency low.

### What changes at 10x and 100x?

📄 From the source: Netflix expects member growth and more notification use cases.

At 10x events/sec (1.5M/sec), the system pressure shifts:
- Storage writes: Cassandra write throughput becomes a primary constraint.
- Network: push payload bandwidth becomes huge.
- Hot partitions: if writes are keyed poorly (e.g., by member instead of device), you can hotspot.

At 100x, you likely need:
- More aggressive **coalescing** (“one refresh per device per N seconds”).
- **Batching** (which Netflix mentions evaluating) to reduce per-message overhead.
- Potentially multi-region designs (not covered in the blog, so treat as an extension idea).

## 7. Design decisions & alternatives

### Why these choices make sense (and alternatives)

| Decision in RENO | Why it’s good here | Common alternatives | Tradeoffs |
|---|---|---|---|
| Single events source via Manhattan | Reduces integration cost and keeps event routing centralized | Direct service integrations; CDC streams; event bus per domain | Extra indirection layer; depends on Manhattan reliability |
| Priority sharding (queues + clusters) | Prevents low-priority work from starving high-priority work | Single shared queue with per-message priorities; per-use-case pipelines | More ops surface (multiple clusters/queues) |
| Hybrid Push + Pull | Covers always-online and often-offline devices; reduces mobile chatter | Push-only; pull-only; long-lived connections everywhere | Complexity (two mechanisms); needs careful dedup and state |
| Targeted delivery | Cuts traffic and cost; avoids unnecessary device work | Broadcast to all devices; device-side filtering | Requires device registry and targeting logic correctness |
| Bulkheaded per-platform delivery | Platform outages don’t become full outage | Single delivery pipeline | Potential inconsistency between platforms; best-effort semantics |

### When you would choose push-only or pull-only

- **Push-only** fits when devices are reliably reachable (e.g., a single always-connected mobile platform) and you can tolerate occasional missed pushes by having clients reconcile.
- **Pull-only** fits when the client is active frequently and you can poll cheaply (e.g., web app with open tab) without OS limits.
- **Hybrid** fits when both “offline devices” and “OS background limits” exist at the same time (RENO’s case).

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| Upstream event surge | Manhattan ingest metrics spike | Queue growth, increased latency | Autoscale consumers; shed low priority | Priority sharding; rate limits upstream |
| Queue backlog / oldest message age rising | SQS oldest-age metric | Devices see stale updates | Scale up; staleness-drop old events | Better scale-up policy; capacity planning |
| Cassandra latency / partial outage | Store latency metrics, timeouts | Pull path degrades; missed catch-up | Failover, degrade to push-only | Tune schema; TTL; avoid hot partitions |
| APNS outage / FCM outage | Platform-specific alerting, error codes | Some platforms miss pushes | Best-effort per platform, rely on pull | Bulkheads + circuit breakers + retries |
| Zuul Push connectivity issues | Connection health metrics | TVs/streaming devices miss immediate pushes | Pull on reconnect/app lifecycle | Persistent connection tuning; backpressure |
| Device registry stale | Discrepancy between “online” vs observed | Push wasted or missed | Refresh registry, fallback to store/pull | Health checks + TTL on registry entries |
| Dedup bug (over-merge) | Unexpected stale UI reports | Devices miss important refresh | Rollback dedup change | Use-case-specific dedupe keys; tests |

Operational posture from the blog (📄):
- Strong metrics + alerting + logging.
- Edge-of-service metrics to spot upstream/downstream anomalies.
- Real-time event visibility with Mantis.

## 9. Critical evaluation

### Strengths

- 📄 From the source: **Extensible** (“plug-and-play” new use cases).
- **Scales horizontally** by sharding (priority/type) and adding machines.
- **Correctness under offline devices** via Cassandra-backed pull.
- **Failure isolation** via bulkheaded delivery per platform.

### Weaknesses / hidden costs (engineering critique)

🧠 Engineering knowledge:
- Hybrid push+pull tends to create tricky “exactly-once UI refresh” semantics. You must ensure devices don’t double-refresh or oscillate.
- Cassandra per-device inbox can create storage churn; TTL helps but you need careful compaction tuning (not covered in the blog).
- Priority sharding solves starvation but can introduce priority inversion if some use cases are misclassified or if “priority” is overloaded as a routing dimension.

### Improvements (consistent with the blog’s “looking ahead”)

📄 From the source: Netflix is evaluating **guaranteed delivery** and **message batching**.

🧠 Engineering knowledge:
- Guaranteed delivery usually means stronger end-to-end acknowledgement tracking and retry semantics; it can also mean pushing more state to the store and requiring device ACKs.
- Batching can be implemented as:
  - “Bundle multiple notifications per device per time window”
  - “Coalesce to one ‘refresh everything’ notification”
  - But batching increases latency for some events unless you do priority-aware batching.

## 10. Interview angle (Staff / Principal)

### How to present this design in an interview

- Start with the core constraint: **multi-device consistency + heterogeneous connectivity + high throughput**.
- Explain why push-only and pull-only each fail, then motivate **hybrid**.
- Explain the scaling strategy: **priority sharding** + **filters (staleness, online-only, dedup)** + **bulkheads**.
- Close with operations: observability, platform-specific alerting, and future improvements (guaranteed delivery/batching).

### Follow-up questions (with model answers)

**Q1: How do you prevent low-priority work from delaying plan-change notifications?**  
**A:** Use separate priority queues and separate consumer clusters per priority. Then tune autoscaling and resource allocation for P0 independently from P2.

**Q2: Why store notifications in Cassandra if you already push?**  
**A:** Push is inherently best-effort because devices can be offline or delivery can fail. A per-device inbox provides a correctness backstop via pull/catch-up.

**Q3: How do you handle duplicate events and avoid device spam?**  
**A:** Use dedupe keys per use case and merge within a window. Prefer idempotent device actions like “refresh section X” rather than “apply delta Y”.

**Q4: What is the main risk at 10x traffic growth?**  
**A:** The multiplier is fanout to multiple devices and multiple delivery channels. Downstream push providers and storage write throughput can become the bottleneck before the consumers do.

**Q5: How do you isolate an APNS outage from affecting TV notifications?**  
**A:** Bulkhead by platform with separate worker pools/circuit breakers so iOS failures don’t block other platforms.

**Q6: Where would you add guaranteed delivery?**  
**A:** Add durable per-device state with device ACKs and retry scheduling, plus idempotent notification identifiers. You must define what “guaranteed” means (delivered to provider vs received by device vs acted upon).

### Common mistakes candidates make

- Treating “push notifications” as reliable delivery (they aren’t).
- Ignoring device OS background limits and assuming frequent polling is free.
- Not separating priorities, then being surprised by starvation during spikes.
- Designing without observability at upstream/downstream boundaries.

## 11. Key insights & reusable patterns

- **Hybrid push+pull** is a general pattern for “sync state across intermittently connected devices”.
- **Priority sharding** is an effective queue-based pattern to protect latency-sensitive work.
- **Drop stale work early** when the value decays rapidly; it’s a legitimate load-shedding strategy.
- **Bulkhead by downstream dependency** (APNS vs FCM vs internal channels) to prevent cascading failures.
- **Persist device-facing intent** (“refresh”) rather than raw events, especially when devices are offline.

## 12. Common misconceptions

- “If we push, we don’t need storage.”  
  Not true; offline devices and delivery failures require a catch-up path.

- “Higher throughput just means more consumers.”  
  Often the bottleneck is downstream delivery or fanout, not queue consumption.

- “Deduplication is optional.”  
  At high RPS and with mobile OS limits, dedup/coalescing can be mandatory for reliability.

## 13. Revision cheat sheet

- **RENO goal**: keep device experience consistent via rapid notifications.
- **Key constraints**: heterogeneous connectivity, OS background limits, high RPS.
- **Core architecture**: Manhattan → priority SQS queues → priority clusters → targeting + dedup + staleness → push + Cassandra store.
- **Scaling levers**: shard by priority, drop stale, send only to online devices, aggressive scale-up, bulkhead delivery.
- **Ops**: edge-of-service metrics, trend analysis, Mantis for real-time device-level visibility.

## 14. Self-test questions

<details><summary>1) Why is hybrid push+pull better than push-only for Netflix?</summary>
Because many devices (like TVs) are offline much of the day, so push-only would miss them. Pull during app lifecycle lets devices catch up reliably while still using push for low latency when online.</details>

<details><summary>2) What does priority-based sharding buy you operationally?</summary>
It isolates latency and capacity. You can scale, tune, and protect P0 pipelines independently so low-value traffic doesn’t starve urgent updates.</details>

<details><summary>3) Why would you drop “stale” events instead of processing them eventually?</summary>
For time-sensitive device refreshes, old events have low/no value and can create harmful catch-up storms that overload downstream systems.</details>

<details><summary>4) What is bulkheading in the context of notifications?</summary>
Separating delivery by platform (APNS vs FCM vs Zuul Push) so an outage/slowdown in one doesn’t block delivery to others.</details>

<details><summary>5) Why does deduplication help with mobile OS restrictions?</summary>
Fewer notifications means fewer background wakes/network operations, reducing the chance of hitting platform communication limits and improving battery/network efficiency.</details>

<details><summary>6) What makes Cassandra a reasonable choice for a per-device inbox?</summary>
High write throughput, partitioned access patterns (by deviceId), ordered reads via clustering keys, and TTL-based expiry for ephemeral notifications.</details>

<details><summary>7) If you add guaranteed delivery, what must you define precisely?</summary>
You must define “guaranteed” (delivered to provider vs received by device vs acted upon), then implement durable state, retries, and idempotent identifiers accordingly.</details>

## ✅ Source coverage map

| Source section / point | What it says (1 line) | Where covered in this note |
|---|---|---|
| Intro | 220M+ members, many actions; need near-real-time cross-device consistency | 📰 Intro; §2 Problem |
| Intro | RENO supports scalable/extensible server-initiated communication | 📰 Intro; TL;DR; §3 |
| Motivation | Async architecture; request-response is insufficient | 📰 Motivation; §2 |
| Use cases | Viewing Activity / Continue Watching updates across devices | 📰 Use cases; Keywords; Running example notes |
| Use cases | Personalized Experience Refresh delivery to devices | 📰 Use cases; TL;DR |
| Use cases | Membership plan changes must reflect immediately | 📰 Use cases; §1 bulkheads/priorities examples |
| Use cases | My List updates sync across devices | §4 running example; Keywords |
| Use cases | Profile changes (add/delete/rename; maturity level) | 📰 Use cases; §5 priorities |
| Use cases | System diagnostic signals | 📰 Use cases; Keywords; §7 table |
| Design decisions | Single Events Source via Manhattan | 📰 Design decisions; §5 Manhattan |
| Design decisions | Event Prioritization and priority sharding | 📰 Design decisions; §5 priority sharding; §6 math |
| Design decisions | Hybrid Push + Pull due to device heterogeneity | 📰 Hybrid model; §1 push vs pull; §4 flow |
| Design decisions | Targeted delivery to specific device categories | 📰 Targeted delivery; §5 targeting |
| Managing high RPS | Peak ~150k events/sec; thundering herd risks | 📰 Managing High RPS; §6 |
| Managing high RPS | Event age staleness filter drops old events | 📰 Managing High RPS; §5 staleness |
| Managing high RPS | Online devices only via Zuul registry | 📰 Managing High RPS; §5 online filtering |
| Managing high RPS | Aggressive scale-up vs scale-down | 📰 Managing High RPS; §5 autoscaling |
| Managing high RPS | Event deduplication (iOS/Android limits) | 📰 Managing High RPS; §1 dedup; §5 dedup |
| Managing high RPS | Bulkheaded best-effort per platform (APNS/FCM) | 📰 Managing High RPS; §5 bulkheads |
| Architecture | Components list: triggers, Manhattan, SQS queues, clusters, outbound messaging, Zuul Push, Cassandra store | 📰 Architecture; §3 diagram; §5 deep dives |
| Outbound Messaging | Netflix messaging system for mobile; Zuul Push for streaming devices | 📰 Architecture; §5 delivery channels |
| Persistent Store | Cassandra stores notifications for polling | 📰 Architecture; §1 store prerequisite; §5 Cassandra |
| Observability | Edge-of-service metrics/logging + trend analysis | 📰 Observability; §5 observability |
| Observability | Mantis used for real-time tracking at device granularity | 📰 Observability; Keywords; §5 observability |
| Observability | Platform-specific alerting | 📰 Observability; §5 observability |
| Wins | Plug-and-play new use cases; scales horizontally | 📰 Wins; TL;DR; §9 strengths |
| Looking Ahead | Evaluating guaranteed delivery and batching | 📰 Looking Ahead; §9 improvements |

## References

- Netflix Tech Blog — “Rapid Event Notification System at Netflix” (Feb 18, 2022): `https://netflixtechblog.com/rapid-event-notification-system-at-netflix-6deb1d2b57d1`
