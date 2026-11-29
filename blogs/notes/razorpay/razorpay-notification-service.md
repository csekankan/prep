# How Razorpay’s Notification Service Handles Increasing Load — Explained
> **Source:** [How Razorpay’s Notification Service Handles Increasing Load](https://engineering.razorpay.com/how-razorpays-notification-service-handles-increasing-load-f787623a490f) · Razorpay · May 16, 2022
> **Concept:** 13-notifications
> **Related sources used:** none
> **Access notes:** Full text was obtained via a browser copy of the original post and stored locally (`sources/cache/razorpay-notification-service.md`) because automated fetching hits a Cloudflare 403. The original post’s inline images were not captured in the cache, so the diagrams below are **recreated from the article text** (structure/labels preserved, exact layout may differ).
> **Reading time:** ~60 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

📄 From the source: Razorpay runs a platform **Notification Service** for customer notifications like **SMS**, **Email**, and **webhooks**. The post says the system was reliable for a long time, but transaction volume grew “exponentially” and webhook notifications became the biggest scaling challenge. The article focuses only on webhooks.

📄 From the source: The post defines a **webhook** (also called “Web Callback, HTTP Push API or Reverse API”) as a one-way mechanism where one web application sends information to another application in “real-time” when a specific event happens. Example: subscribe to the `order.paid` webhook to receive a notification every time a user pays for an order.

📄 From the source: Existing flow:

- **API pods** receive requests and do **validation**.
- Publish to an **SQS queue**.
- A **worker** reads from SQS and executes the webhook.
- Workers write the execution result to the **database** and also push it to the **data lake**.
- A periodic **Scheduler** reads retry requests and republishes them to SQS.

📄 From the source: The existing system could handle up to **2K TPS**. Razorpay “generally” sees peak load up to **1K TPS**. At peak, **p99 latency** increased from about **~2 seconds** to about **~4 seconds**, and could degrade further based on load and “customers’ response time.”

📄 From the source: As Razorpay onboarded more use cases and services, multiple issues appeared:

- DB **read query performance** degraded as table size increased. Razorpay uses a **replica DB**, but the replica also “peaks” as write operations increase.
- Worker pods could auto-scale with load, but **DB IOPS** became the bottleneck. Adding pods increased DB IOPS and degraded the DB.
- A short-term fix was **vertical scaling** of the DB: **2x.large → 4x.large → 8x.large**, but Razorpay later hit a “cliff” where scaling up didn’t help.
- Razorpay must meet SLAs for payment operations, but traffic variability + customer response time made SLAs harder when DB limitations prevented scaling.
- Unexpected spikes (Quarter Closing, festivals, annual flagship sales, World Cup, IPL) impacted notifications.

📄 From the source: Since load would keep increasing year-on-year, Razorpay avoided designing for one “certain load.” Instead, the post lists initiatives to “tame” the problem:

- Prioritizing incoming load
- Reducing DB bottleneck
- Managing SLAs with unexpected customer-server response times
- Reducing detection and resolution time

📄 From the source: Prioritization starts from two observations:

- Not all notification requests are equally critical.
- One type of notification should not impact other notifications.

📄 From the source: Razorpay created **priority queues**:

- **P0**: critical events with highest business impact, exclusive queue, “very few” notification types.
- **P1**: default queue, containing all notification types other than P0.
- **P2**: burst events, with very high TPS in a short span.

📄 From the source: Priority segregation reduced the impact of rogue events, but a rogue event inside a queue could still cause SLA breaches. So Razorpay introduced a **rate limiter**:

- For **P0**, each event has an **X limit**. If breached, the event goes to a **Rate Limit queue** so other events aren’t impacted.
- For **P1**, each event has a **Y limit** (lower than P0). If breached, it goes to the Rate Limit queue.

📄 From the source: Rate limits can be customized based on consumer requests and load patterns. This prioritization + rate limiting helped secure the system from “different DOS attacks,” and helped build a **multi-tenant** system.

📄 From the source: The biggest scaling pain came from the database. Worker pods scaled with load, but as pods increased, DB IOPS increased, DB performance degraded, and SLA latency increased. Vertical scaling helped for some time, but later it didn’t. Razorpay introduced a **stream** between workers and DB writes:

- Workers push messages to the stream.
- A **DB writer** writes messages into the DB.
- Messages pushed on **Kinesis** are **idempotent**.

📄 From the source: Benefits claimed by the post:

- DB IOPS can be throttled, so DB writes “remain constant” under high load.
- Separation of concern improved by moving “send data to the data lake” and “write attempt audit to DB” away from workers.
- Worker pods can scale higher without degrading DB performance.
- Retry queue was segregated from the main queue, improving overall service quality.

📄 From the source: Customer response time is another key variable. Razorpay waits for customer responses to ensure webhook execution is complete; slow customers block workers. Razorpay introduced customer QoS:

- If response time crosses a limit (example: **5 mins**), decrease priority for that customer’s events for the next few minutes.
- After that window, check again whether the customer server has recovered.

📄 From the source: QoS outcomes: mischievous customer systems don’t impact all events; SLA misses better controlled (reducing **GMV loss**); alerts can inform stakeholders when customers degrade.

📄 From the source: To reduce detection and resolution time, Razorpay improved observability using all three pillars:

- Dashboards/alerts (rogue events, rate-limited events, high-response-time customers, success rate) in **Grafana**.
- Dashboards on logs to detect error patterns.
- Distributed tracing integration.

📄 From the source: The post ends with the lesson: for complex problems, first reduce the size of the problem without breaking changes; it buys time for long-term solutions.

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| Notification Service | 📄 Razorpay’s platform service for customer notifications; this post focuses on webhooks. |
| Webhook (Web Callback / HTTP Push API / Reverse API) | 📄 A one-way mechanism to notify another application in “real-time” when an event happens. |
| `order.paid` | 📄 Example webhook subscription used in the post. |
| API pods / validation | 📄 Entry tier that validates notification requests before queueing. |
| SQS / queue | 📄 Buffer between API pods and workers in the old (and still present) design. |
| Worker / worker pods | 📄 Consumers that execute webhooks; their autoscaling increased DB IOPS in the old design. |
| Scheduler / retry | 📄 Periodic component that republishes retry requests to SQS. |
| DB / replica DB / read query performance | 📄 Storage bottleneck: reads slow down with table growth; replica also peaks as writes rise. |
| IOPS | 📄 The DB limit that constrained worker scaling and led to vertical scaling. |
| TPS | 📄 “Transactions per second” style throughput metric used by the post (2K TPS capacity, peak ~1K TPS). |
| p99 latency | 📄 Tail latency metric in the post, rising from ~2s to ~4s at peak (and potentially worse with load and customer response time). |
| Cliff | 📄 Post’s description for the point where vertical DB scaling stopped being viable. |
| Throughput & latency numbers | 📄 Old system up to 2K TPS, peak ~1K TPS, p99 ~2s→~4s at peak. |
| Vertical scaling sizes | 📄 2x.large → 4x.large → 8x.large, later hit a “cliff.” |
| Data lake | 📄 Destination where execution results were pushed, later separated from workers’ concerns. |
| Attempt audit | 📄 Writes about webhook attempts, moved behind the stream + DB writer. |
| Priority queues (P0/P1/P2) | 📄 P0=critical, P1=default, P2=burst lane, based on criticality and business impact. |
| Rogue event | 📄 A misbehaving event that can breach SLAs even within a priority queue. |
| Rate limiter (X/Y) + Rate Limit queue | 📄 Per-event limits (X for P0, Y for P1) with overflow isolation. |
| Multi-tenant / DOS attacks | 📄 Prioritization + rate limiting supports multi-tenancy and mitigates DOS patterns. |
| Stream / Kinesis / DB writer / idempotent | 📄 Async DB writes: workers publish idempotent messages to Kinesis, DB writer writes to DB and can throttle IOPS. |
| Customer response time / QoS / 5 mins | 📄 If a customer is slow (example 5 mins), temporarily downgrade that customer’s priority, then re-check later. |
| GMV loss | 📄 SLA misses cause GMV loss; QoS reduced misses and GMV loss. |
| Observability (Grafana, logs dashboards, distributed tracing) | 📄 Used to reduce detection and resolution time via dashboards/alerts, log views, and traces. |
| Diagram recreation | The cached text did not include inline images; diagrams were recreated from the article text. |

## TL;DR (5 bullets max)

- **At peak ~1K TPS**, webhook delivery **p99 latency** rose from **~2s to ~4s**, even though the old system could handle up to **2K TPS**. 📄
- **DB IOPS limited scaling**: more worker pods increased DB IOPS and degraded the DB, leading to vertical DB scaling **2x.large → 4x.large → 8x.large** and eventually a cliff. 📄
- **Priority queues (P0/P1/P2)** reduced cross-impact between critical/default/burst traffic, including burst days like festivals and IPL. 📄
- **Rate limiting (X/Y) + Rate Limit queue** contained rogue events, improved multi-tenancy, and helped defend against DOS patterns. 📄
- **Async DB writes (Kinesis + DB writer) + QoS + observability** kept DB writes constant under load, prevented slow customers from blocking the whole system, and reduced detection and resolution time. 📄

## 1. Prerequisites — concepts you need first

### 1.1 Webhooks and external dependency latency

**What it is:** 📄 A webhook is a one-way HTTP push to a consumer when an event happens. The sender waits for a response to ensure execution is complete.

**Why it matters here:** 📄 The post says customer servers can respond poorly and take longer than expected, which blocks workers and impacts system performance and SLAs.

**How it works (tiny example):**

1. Merchant subscribes to `order.paid`.
2. Razorpay sends a webhook call.
3. If the merchant responds in 4 minutes, the worker handling that call is blocked for those 4 minutes (unless the system isolates the customer via QoS or other controls).

### 1.2 Queues and workers (why SQS is central)

**What it is:** 📄 A queue buffers work so producers (API pods) can enqueue quickly and consumers (workers) can process asynchronously.

**Why it matters here:** 📄 The post’s baseline architecture is API pods → SQS → workers. The redesign keeps SQS but adds priority segregation and rate limiting, because bursts and rogue events otherwise create backlogs and SLA risk.

**How it works (tiny example):**

| Moment | Incoming requests | Worker capacity | Result |
|---|---:|---:|---|
| Normal | 500/s | 600/s | Small queue |
| Burst | 5,000/s | 600/s | Backlog grows, p99 rises |

💭 Assumption / hypothetical: The numbers illustrate buffering; the post does not specify worker capacity.

### 1.3 Tail latency (p99) and why it matters

**What it is:** p99 latency is the time below which 99% of webhook requests finish. It’s a common way SLAs get violated: a small fraction of requests becomes very slow.

**Why it matters here:** 📄 The post reports p99 increasing from ~2 seconds to ~4 seconds at peak load, and says it can degrade further depending on load and customer response time.

**How it works (tiny example):** If 99% of requests finish in under 500ms but 1% take 6 seconds (often due to slow customer endpoints), then p99 is around 6 seconds. Even when the median looks fine, users experience the tail.

### 1.4 DB IOPS and the “autoscaling cliff”

**What it is:** IOPS is how many DB read/write operations happen per second. Past a certain point, latency grows sharply.

**Why it matters here:** 📄 The post says scaling pods increased DB IOPS and degraded DB performance; vertical scaling helped (2x.large → 8x.large) until it didn’t.

**How it works (tiny example):**

💭 Assumption / hypothetical:

- If each webhook attempt requires 1 DB write (attempt audit), then 1K TPS implies ~1K writes/s.
- If a burst forces higher throughput, DB writes rise with it unless you decouple writes (which is exactly what the stream + DB writer change does).

### 1.5 Priorities and rate limits (isolation + containment)

**What it is:** 📄 Priority queues isolate criticality classes; rate limits cap how much one event can consume.

**Why it matters here:** 📄 The post says not all requests are equally critical, one type shouldn’t impact others, and rogue events can still breach SLAs unless they’re contained.

**How it works (tiny example):** Put a few critical events in P0, route bursty events to P2, and cap P1 events with Y so a single spike doesn’t starve other P1 work.

### 1.6 Idempotency (why Kinesis can be replayed safely)

**What it is:** Idempotency means processing the same message twice leads to the same final state.

**Why it matters here:** 📄 The post explicitly says the Kinesis messages are idempotent in the async DB-write design.

**How it works (tiny example):** If a worker emits an “attempt audit” message twice (because it retried publishing), the DB writer can safely apply it twice because it updates the same attempt record key.

## 2. The problem

### Context and requirements

📄 From the source: The Notification Service supports multiple notification types, but this post focuses on webhook delivery and meeting SLAs for payment operations under growing volume and variable customer response times.

### Previous architecture and why it broke

📄 From the source: Old flow: API pods validate → SQS → worker executes webhook → write to DB + push to data lake; scheduler republishes retries.

📄 From the source: Pain points:

- Read performance worsens as the DB table grows; replica also peaks as writes rise.
- Scaling worker pods increases DB IOPS, degrades the DB, and increases SLA latency.
- At peak load up to 1K TPS, p99 goes ~2s→~4s (and can degrade further).
- Vertical scaling to 8x.large eventually hits a cliff.

### Why a new solution is necessary

📄 From the source: Unpredictable spikes (sales, IPL, etc.) and year-on-year growth pushed Razorpay toward incremental “taming” steps that reduce cross-impact, DB bottlenecks, and slow-customer impact.

## 3. The solution at a glance

📄 From the source: The redesign combines priority segregation (P0/P1/P2), rate limiting (X/Y limits + Rate Limit queue), async DB writes (Kinesis + DB writer), customer QoS, and observability.

```mermaid
flowchart LR
  API["API pods (validate)"] --> CLS["Classifier (P0/P1/P2)"]
  CLS --> P0["SQS: P0"]
  CLS --> P1["SQS: P1"]
  CLS --> P2["SQS: P2 (burst)"]

  P0 --> L0["Rate limiter, X limit"]
  P1 --> L1["Rate limiter, Y limit"]

  L0 -->|"ok"| W["Workers"]
  L1 -->|"ok"| W

  L0 -->|"breach"| RLQ["Rate Limit queue"]
  L1 -->|"breach"| RLQ

  W --> CUST["Customer server"]
  W --> DL["Data lake"]
  W -->|"attempt audit"| K["Kinesis"]
  K --> DBW["DB writer"]
  DBW --> DB["Database"]

  DB --> SCH["Scheduler (retries)"]
  SCH --> P0
  SCH --> P1
  SCH --> P2
```

## 4. How it works — step by step

### Running example

📄 From the source: Use the post’s example event `order.paid`.

💭 Assumption / hypothetical: Merchant `m_1` subscribes to `order.paid` and receives webhooks on `https://merchant.example/razorpay`.

💭 Assumption / hypothetical (concrete payload): one webhook delivery request could look like:

```json
{
  "event": "order.paid",
  "merchant_id": "m_1",
  "order_id": "order_123",
  "webhook_url": "https://merchant.example/razorpay",
  "attempt": 1,
  "created_at": "2022-05-16T12:00:00Z"
}
```

### Step-by-step flow

1. **API pods receive and validate** the notification request. 📄
2. **Classifier assigns priority** (P0/P1/P2). 📄
3. **Publish to SQS** for that priority. 📄
4. **Rate limit per event** (X for P0, Y for P1). If breached, route to Rate Limit queue. 📄
5. **Worker executes** the webhook call and waits for customer response. 📄
6. **QoS**: if the customer is too slow (example: 5 mins), temporarily downgrade that customer’s priority for a few minutes, then re-check. 📄
7. **Async audit**: worker pushes an idempotent Kinesis message; DB writer writes to DB at a throttled rate. 📄
8. **Retry loop**: scheduler republishes retry requests to SQS. 📄

```mermaid
sequenceDiagram
  participant Api as API pods
  participant Cls as Classifier
  participant Q as SQS
  participant Lim as Rate limiter
  participant W as Worker
  participant Cust as Customer server
  participant K as Kinesis
  participant Dwr as DB writer
  participant DB as DB
  participant Sch as Scheduler

  Api->>Cls: Validate request
  Cls->>Q: Enqueue to P0/P1/P2
  Q->>Lim: Deliver message
  alt Under limit
    Lim->>W: Allow processing
    W->>Cust: Send webhook (wait for response)
    W-->>K: Emit attempt audit (idempotent)
    K->>Dwr: Stream record
    Dwr->>DB: Throttled writes
  else Over limit
    Lim-->>Q: Route to Rate Limit queue
  end
  Sch->>DB: Periodic scan for retries
  Sch->>Q: Republish retry requests
```

## 5. Deep dive — internals

### 5.1 The old pipeline: why the DB became the limiter

In simple terms: **scaling workers increased DB pressure, which degraded DB performance and pushed p99 up**.

📄 From the source: Workers write results to DB and data lake; scheduler reads retry requests and republishes; reads slow down with table growth; replica peaks with write increase; DB IOPS becomes the scaling bottleneck; vertical scaling eventually stops helping.

```mermaid
flowchart LR
  API["API pods"] -->|"enqueue"| SQS["SQS"]
  SQS --> W["Workers"]
  W -->|"execute"| Cust["Customer server"]
  W -->|"write"| DB["DB"]
  W -->|"push"| DL["Data lake"]
  DB --> Sch["Scheduler"]
  Sch -->|"re-enqueue"| SQS
```

### 5.2 Prioritization with P0 / P1 / P2

In simple terms: **separate critical traffic from default and burst traffic to reduce cross-impact**.

📄 From the source: P0 is an exclusive queue with very few critical notification types; P1 is default; P2 is for bursts.

| Priority | Definition (📄) | Operational intent (📄) |
|---|---|---|
| P0 | Highest impact, exclusive queue, few types | Protect most critical events |
| P1 | Default lane | Baseline isolation |
| P2 | Burst lane, very high TPS short span | Isolate spikes |

### 5.3 Rate limiting and overflow isolation

In simple terms: **cap a rogue event so it doesn’t starve other events in the same priority lane**.

📄 From the source: X limits for P0, Y limits for P1 (lower). Breaches go to Rate Limit queue. Limits can be customized. Helps DOS resilience and multi-tenancy.

```mermaid
flowchart LR
  P0["P0"] --> L0["X limit"]
  P1["P1"] --> L1["Y limit"]
  L0 --> W["Workers"]
  L1 --> W
  L0 -->|"breach"| RLQ["Rate Limit queue"]
  L1 -->|"breach"| RLQ
```

💭 Assumption / hypothetical (worked example): If X is 1,000/min for some P0 event and the event produces 3,000/min, then ~2,000/min routes to Rate Limit queue, reducing impact on other P0 events.

### 5.4 Async DB writes via stream + Kinesis + DB writer

In simple terms: **make DB writes constant-rate under load by interposing a stream and a throttled writer**.

📄 From the source: Razorpay introduced a stream between workers and DB; workers push idempotent Kinesis messages; DB writer writes to DB; DB IOPS can be throttled so writes remain constant under high load.

```mermaid
flowchart LR
  W["Workers"] -->|"idempotent"| K["Kinesis"]
  K --> Dwr["DB writer"]
  Dwr -->|"throttle"| DB["DB"]
```

📄 From the source: The post also claims better separation of concern (data lake + attempt audit moved away from workers) and higher worker scaling without DB degradation.

### 5.5 Customer QoS for slow responders

In simple terms: **temporarily deprioritize slow customers so they don’t block the whole system**.

📄 From the source: If response time crosses a limit (example 5 mins), decrease priority for that customer’s events for the next few minutes, then re-check.

```mermaid
flowchart TD
  Call["Webhook call"] --> RT["Response time"]
  RT -->|"<= limit"| OK["Normal"]
  RT -->|"> limit (eg 5 mins)"| Down["Downgrade customer"]
  Down --> Wait["Next few minutes"]
  Wait --> Re["Re-check"]
  Re -->|"recovered"| OK
  Re -->|"still slow"| Down
```

### 5.6 Observability (dashboards, logs, tracing)

In simple terms: **reduce detection and resolution time by detecting rogue events and slow customers quickly, then debugging with logs and traces**.

📄 From the source: Grafana dashboards/alerts (rogue events, rate-limited events, high-response-time customers, success rate), logs dashboards (error patterns), and distributed tracing.

```mermaid
flowchart LR
  G["Grafana alerts"] --> Detect["Detect"]
  L["Log dashboards"] --> Detect
  T["Tracing"] --> Debug["Debug"]
  Detect --> Debug
```

## 6. Scaling & performance math

### 6.1 Hard numbers from the post

📄 From the source:

- Up to 2K TPS supported by the old system.
- Peak load up to 1K TPS.
- p99 ~2s → ~4s at peak.

### 6.2 Why decoupling DB writes can reduce tail latency (intuition)

📄 From the source: DB IOPS rose with worker pods and degraded DB performance.

💭 Assumption / hypothetical:

- If each webhook attempt creates at least 1 DB write (attempt audit), then throughput increases produce proportional IOPS increases.
- Near a DB’s saturation point, queueing effects cause p99 to rise quickly.

📄 From the source: By moving writes behind Kinesis + DB writer and throttling IOPS, Razorpay kept DB writes constant under high load, preventing DB degradation.

## 7. Design decisions & alternatives

📄 From the source: Razorpay used incremental “taming” steps: priorities, rate limits, async DB writes, QoS, and observability.

| Problem | Razorpay decision (📄) | Alternative (🧠) | Tradeoff (🧠) |
|---|---|---|---|
| Cross-impact | P0/P1/P2 queues | One queue with priorities | Separate queues are often operationally simpler to isolate |
| Rogue events | X/Y + Rate Limit queue | Concurrency caps | Caps are simpler but don’t explicitly buffer overflow |
| DB IOPS bottleneck | Kinesis + DB writer throttling | Shard/split audit storage | More operational complexity |
| Slow customers | QoS downgrade window | Hard timeouts only | Timeouts alone may not prevent global p99 spikes |
| Slow detection | Grafana/log dashboards/tracing | Managed APM | Cost and dependency tradeoffs |

## 8. Failure scenarios & operations

📄 From the source: Main failure drivers called out are spikes, rogue events, DB degradation, slow customers, and observability gaps.

| Failure | Detection signals (📄) | Impact (📄) | Mitigation (📄) |
|---|---|---|---|
| Burst days (IPL, festivals, sales) | Queue growth + p99 rise | Backlog, SLA misses | Segregate bursts (P2), enforce rate limits |
| Rogue event floods a lane | Rate limit breaches, RLQ growth | Starvation risk | Overflow to Rate Limit queue |
| DB degrades with IOPS | DB metrics + p99 rise | Scaling cliff | Async writes + throttled writer |
| Slow customer servers | High-response-time customer alerts | Workers blocked, p99 rises | QoS downgrade window |
| Slow resolution | Lack of clear dashboards | Longer incidents | Grafana/log dashboards/tracing |

🧠 Engineering knowledge: The post doesn’t specify policies for draining RLQ backlog or bounding retries, which are important operational details.

## 9. Critical evaluation

### Strengths

- Priorities align with business criticality and reduce cross-impact. 📄
- Rate limits contain rogue events inside a lane. 📄
- Stream + DB writer directly targets the DB IOPS bottleneck and stabilizes DB load. 📄
- QoS acknowledges customer response time as a first-class scaling input. 📄

### Risks / missing details (not in the post)

🧠 Engineering knowledge: You still need specifics for retry semantics (including bounds), idempotency keys for audit writes, and a clear policy for how Rate Limit queue work is handled during sustained overload.

## 10. Interview angle (Staff / Principal)

### How to present this design

- Lead with the observed symptom: peak ~1K TPS, p99 ~2s→~4s, worsened by slow customers. 📄
- Explain the core coupling: autoscaling workers increased DB IOPS and degraded the DB. 📄
- Walk through the post’s levers: P0/P1/P2 priorities → X/Y limits + Rate Limit queue → async DB writes via Kinesis + DB writer → QoS downgrade window → observability improvements. 📄

### Follow-up questions with model answers

**Q1. Why do priorities alone not prevent SLA breaches?**  
<details><summary>Answer</summary>
Because the post says a rogue event inside a queue can still cause SLA breaches. Rate limiting + overflow isolation was added to handle that.
</details>

**Q2. What does the DB writer buy you?**  
<details><summary>Answer</summary>
The post says DB writes can be throttled so they remain constant under high load. That prevents DB degradation and allows worker pods to scale.
</details>

**Q3. How does QoS reduce GMV loss?**  
<details><summary>Answer</summary>
The post ties SLA misses to GMV loss and says slow customer servers block workers. QoS downgrades slow customers temporarily (example 5 mins), preventing them from impacting all events.
</details>

### Common mistakes

- Ignoring DB IOPS when scaling workers.
- Assuming bursts are rare and not designing for them.
- Treating customer response time as “not our problem,” even though it drives p99.

## 11. Key insights & reusable patterns

- Segregate traffic by criticality (P0/P1/P2) to prevent cross-impact. 📄/🧠
- Contain rogue producers with rate limits and an overflow lane. 📄/🧠
- Stabilize bottlenecks by interposing a stream + throttled writer (constant-rate DB writes). 📄/🧠
- Use QoS to keep slow external consumers from dominating tail latency. 📄/🧠
- Reduce the problem size first before deeper redesigns. 📄

## 12. Common misconceptions

- “Replicas solve read scaling permanently.” 📄 The post says replicas also peak as writes rise.
- “Autoscaling pods means the system scales.” 📄 The post says pods increased DB IOPS and degraded DB performance.
- “Only TPS matters.” 📄 The post says customer response time affects p99 and SLAs.

## 13. Revision cheat sheet

- **Numbers (📄)**: up to 2K TPS, peak ~1K TPS, p99 ~2s→~4s.
- **Old flow (📄)**: API pods → SQS → workers → DB + data lake; scheduler retries via SQS.
- **Issues (📄)**: reads degrade with table growth, replica peaks, DB IOPS limits scaling, vertical scaling hits cliff, spikes + slow customers cause SLA misses.
- **Fixes (📄)**: P0/P1/P2; X/Y + RLQ; stream/Kinesis + DB writer; QoS; Grafana/log dashboards/tracing.

## 14. Self-test questions

**1) What three numbers does the post give about load and latency?**  
<details><summary>Answer</summary>
Up to 2K TPS supported, peak up to 1K TPS, and p99 latency ~2 seconds to ~4 seconds at peak.
</details>

**2) What is the bottleneck that limited scaling worker pods?**  
<details><summary>Answer</summary>
DB IOPS. More pods increased DB IOPS and degraded DB performance.
</details>

**3) What are P0/P1/P2, and what problem do they solve?**  
<details><summary>Answer</summary>
They are priority queues: P0 critical, P1 default, P2 burst. They reduce cross-impact so one type doesn’t impact others.
</details>

**4) What happens when a P0/P1 event breaches its limit?**  
<details><summary>Answer</summary>
It goes to the Rate Limit queue, protecting other events.
</details>

**5) Why add Kinesis + DB writer between workers and DB?**  
<details><summary>Answer</summary>
To make DB writes asynchronous and throttle IOPS so DB writes remain constant under high load.
</details>

**6) What does the QoS policy do when a customer is too slow (example threshold)?**  
<details><summary>Answer</summary>
If response time crosses the limit (example 5 mins), decrease priority for that customer’s events for the next few minutes, then re-check.
</details>

## ✅ Source coverage map

| Source section / point | What it says (1 line) | Where covered in this note |
|---|---|---|
| Intro | Notification Service for SMS/Email/webhooks, focus on webhooks | 📰 plain English; Keywords; §2 |
| Webhook definition | Web Callback/HTTP Push API/Reverse API | 📰 plain English; Keywords; §1.1 |
| Example `order.paid` | Subscribe to get notified on payments | 📰 plain English; §4 |
| Existing flow (image) | API pods validate, SQS, worker, DB + data lake, scheduler retries | 📰 plain English; §5.1 (diagram recreation) |
| Load/latency | 2K TPS capacity, 1K TPS peak, p99 ~2s→~4s | 📰 plain English; TL;DR; §6 |
| DB scaling issues | Reads degrade with table growth, replica peaks, IOPS bottleneck | 📰 plain English; §2; §5.1 |
| Vertical scaling | 2x.large→4x.large→8x.large then cliff | 📰 plain English; TL;DR |
| Spiky days | Quarter closing, festivals, sales, World Cup, IPL | 📰 plain English |
| Initiatives list | Prioritize, reduce DB bottleneck, manage SLAs, reduce detection time | 📰 plain English |
| P0/P1/P2 (image) | Priority queues definitions and intent | 📰 plain English; §5.2 |
| Rate limiting (image) | X/Y limits, RLQ overflow, customizable | 📰 plain English; §5.3 |
| DOS + multi-tenant | Helps protect against DOS and build multi-tenant | 📰 plain English; §5.3 |
| Kinesis + writer (image) | Stream, idempotent messages, DB writer throttles writes | 📰 plain English; §5.4 |
| Async benefits | Constant DB writes, separation of concern, scale pods, retry segregation | 📰 plain English; §5.4 |
| QoS (image) | 5-min example threshold, downgrade window, re-check | 📰 plain English; §5.5 |
| QoS outcomes | Mischievous customers isolated, reduced SLA misses + GMV loss, alerts | 📰 plain English; §5.5 |
| Observability (image) | Grafana dashboards/alerts, log dashboards, tracing | 📰 plain English; §5.6 |
| Conclusion | Reduce size of problem without breaking changes | 📰 plain English; §11 |

## References

- Anand Prakash (Razorpay), “How Razorpay’s Notification Service Handles Increasing Load” (May 16, 2022), `https://engineering.razorpay.com/how-razorpays-notification-service-handles-increasing-load-f787623a490f`
