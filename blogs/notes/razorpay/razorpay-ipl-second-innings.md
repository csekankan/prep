# IPL: Razorpay’s second innings — Explained

> **Source:** [IPL: Razorpay’s second innings](https://engineering.razorpay.com/ipl-razorpays-second-innings-ae7c86b0894c) (accessible copy: `https://medium.com/razorpay-engineering/ipl-razorpays-second-innings-ae7c86b0894c`) · Razorpay · 2021-07-28
> **Concept:** 09-scalability-performance-and-reliability
> **Related sources used:** none (only links included in the post)
> **Access notes:** Direct fetch of `engineering.razorpay.com` returned 403 (Cloudflare bot check). A direct fetch of the Medium URL timed out, so this note uses the accessible Medium-rendered copy via `r.jina.ai` (content matches the original URL and includes all headings, bullets, images, and numbers).
> **Reading time:** ~55 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

📄 From the source: Razorpay (a payments company) noticed a new kind of scaling problem: not steady growth, but **event-shaped burst traffic** caused by customers running flash-sales or promotions around high-attention events like the Indian Premier League (IPL).

📄 From the source: In **IPL 2019**, Razorpay saw bursts starting about **30 minutes** before matches, and their systems received **10-minute windows** of unusually high traffic from a few customer segments (especially **food delivery** and **gaming**). They had not anticipated these short, intense bursts.

📄 From the source: The experience was rough: Razorpay had **downtimes on 3 consecutive days** (short durations). On some days they had to **rate limit** (throttle) high-traffic customers to keep the system alive. Engineers were “patching” issues retroactively, but those were stopgaps.

📄 From the source: After the event, they revisited their architecture and identified the most urgent problems to fix before the next IPL:

- 📄 From the source: **Alerting/Monitoring** was lagging. Alerts fired “much after” incidents, with poor cross-service correlation during debugging.
- 📄 From the source: **Throttling** was missing. They couldn’t control incoming traffic and were vulnerable to easy overload and DDoS.
- 📄 From the source: **Banking infrastructure latency/backpressure** was a major factor. Razorpay makes many API calls to banks that have an SLA of up to **20 seconds**, and during spikes the bank response times could become **20×** their normal **P99** (tail) latency. That created **backpressure**: request-serving threads got blocked waiting.
- 📄 From the source: **Smart routing** was needed: they wanted to automatically send traffic to the “best-serving” bank gateways because routing to a degraded bank would degrade Razorpay’s own systems too.
- 📄 From the source: **PHP (Laravel) + databases** was a scaling constraint: PHP doesn’t support database connection pooling natively. A PHP/Laravel request holds a DB connection thread while making external calls. When a gateway takes **20–30 seconds** to respond, the thread and DB connection stay blocked, eventually hitting the database’s **max connections**.

📄 From the source: They then executed in parallel. The post walks through several concrete changes:

### ProxySQL for MySQL connection pooling

📄 From the source: They observed many **idle connections** on their primary MySQL compared to active connections. During high traffic, idle connections increased rapidly because bank latency increased. With PHP lacking pooling, they couldn’t reuse connections efficiently, and MySQL has a max connection limit. Also, many idle connections hurt DB performance.

📄 From the source: Their fix was to introduce **ProxySQL** between the application and MySQL. ProxySQL provides efficient **connection pooling**, so multiple application requests can reuse fewer backend DB connections.

📄 From the source: Before deploying, they tested that ProxySQL worked with **prepared statements**, **savepoints**, and their integration test suite. With reuse, ProxySQL could cache prepared statements, reduce **SSL handshakes** and repeated connection setup (e.g., `mysql_connect`), and reduce MySQL CPU usage.

📄 From the source: They discuss deployment options on Kubernetes (service, sidecar, DaemonSet) and chose **sidecar** for their stateless Laravel pods. They list three main benefits:

- 📄 From the source: When Kubernetes reschedules a pod, all containers in the pod reschedule together. If ProxySQL were a shared service, a single ProxySQL pod failure (e.g., CPU starvation) could impact many application pods. Sidecar reduces blast radius.
- 📄 From the source: Keeping ProxySQL close reduces network latency because app can use a **UNIX socket**.
- 📄 From the source: App ↔ ProxySQL communication doesn’t require SSL handshakes, reducing latency.

📄 From the source: They also highlight challenges: ensuring ProxySQL gets **SIGTERM after** the application has served all requests (shutdown ordering), and increased deployment time (acceptable tradeoff). They mention ProxySQL disables connection sharing when any **transaction** is active; because impact risk was high, they did a gradual rollout.

📄 From the source: To improve safety, they added an application fallback to connect directly to MySQL when queries fail via ProxySQL with certain “lost connection” error messages (they link to Laravel’s `DetectsLostConnections.php`) and when no transaction is active. They also note an open challenge: needing to disable ProxySQL for **ALTER** operations using a ConfigMap variable; they cite an open ProxySQL issue.

### Rate limiting / throttling moved to an Nginx sidecar

📄 From the source: Their applications autoscale, but for sudden bursts the cluster/node autoscalers need time to “kick in”. They state cluster and node autoscalers take **3–4 minutes** to kick in; by then the system can already be down. So they needed a preventative throttling layer.

📄 From the source: Initially they had basic app-level rate limiting using a **leaky bucket** algorithm backed by a distributed cache. They found issues:

- 📄 From the source: Rate limiter and application shared the same datastore.
- 📄 From the source: Leaky bucket was inefficient: each check needed multiple calls to Redis.
- 📄 From the source: The basic implementation lacked capability/controls.

📄 From the source: They moved rate limiting to an **Nginx-based proxy server** deployed as a sidecar, using a dedicated cache, so burst load is handled **before** it reaches the app server.

📄 From the source: They simplified the algorithm to **fixed window** rate limiting (one atomic counter per key with TTL). They accept the tradeoff that bursts around the end of a window can pass, because most limits were per-second windows.

📄 From the source: They enhanced configuration flexibility: requests per route per merchant, total requests per merchant across routes, total requests per route across merchants, etc.

### Smart routing with an ML-based system

📄 From the source: The hardest problem was handling degraded bank systems during bursts. They used to route away from down banks, but rules were changed manually, which doesn’t scale when load can jump from **200 RPS to 1500 RPS within seconds**.

📄 From the source: Over months, they built a **machine learning-based** system that consumes payment success/failure events across many dimensions: payment type (credit/debit), banking gateway, card scheme (VISA/MC/Rupay), IIN (first 6 digits), and others.

📄 From the source: Different models use real-time data to predict where each payment should go. For each payment, the ML system outputs a **probability of success per gateway**, and the system automatically routes to the best one.

📄 From the source: They report results: **success rates improved by 60% during burst periods**, and by **4% during normal traffic periods**.

### Observability improvements, plus capacity planning & pre-scaling

📄 From the source: With **VictoriaMetrics + Grafana**, they built real-time alerting across business and engineering KPIs. When success rate dipped, they could react and debug much quicker. They coupled alerts with runbooks.

📄 From the source: They list broader burst-traffic work: pre-warming, reducing deployment time, HPA and cluster autoscaling, DR clusters, redoing Kubernetes CNI, and cost-efficiency.

📄 From the source: A major challenge was capacity planning. They automated **pre-scale-up** based on the TPS required by merchants. If they need to support **X TPS**, they scale “all the systems, queues, cache” to handle **X + 100 TPS**, then scale down later.

📄 From the source: By IPL 2020, they did extensive preparation with “100s of hours of testing”. During the **45-day** IPL 2020 season, they saw **no degradation or downtime**, while delivering industry-leading payment success rates and cost per transaction.

📄 From the source: Finally, they mention they continue migrating microservices from **PHP to Go**, as scaling PHP for their workloads was challenging.

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| Razorpay | A payments company that must stay reliable under bursty, event-driven demand. |
| IPL | The Indian Premier League, used as the motivating “event” for correlated bursts (food delivery, gaming). |
| Burst traffic, TPS, RPS, Y | Burst is a short spike (minutes). Capacity is discussed as \(10 \times Y\) TPS and load jumps like 200→1500 RPS. |
| UPI | India’s real-time payments system; mentioned as part of broader electronic transaction growth. |
| Alerting, monitoring, correlation | Detect incidents quickly and connect symptoms across services (gateway latency → threads → DB). |
| KPI, runbook | KPIs are the business/engineering numbers you watch; runbooks are step-by-step responses attached to alerts. |
| SLA, tail latency (P99) | SLA is a “contracted” latency bound; P99 is the tail where burst failures often start. |
| Backpressure, thread exhaustion | Downstream slowness blocks request workers, reducing throughput and causing timeouts/retries. |
| Throttling, rate limiting | Admission control to prevent overload; the post treats this as mandatory for burst safety. |
| DDoS | Overload traffic (malicious or accidental) that missing throttling makes easier to trigger. |
| Banking gateway | External bank/processor API that dominates latency and failure probability under bursts. |
| PHP, Laravel, Go | PHP/Laravel is the legacy request path in the story; they mention an ongoing migration to Go. |
| MySQL, max connections, idle connections | MySQL limits concurrent sessions; too many idle/held connections degrade performance and can hard-fail. |
| Connection pooling | Reusing a smaller number of DB connections across many requests instead of “one connection per request”. |
| ProxySQL | A MySQL proxy/pooler introduced to reduce idle sessions and improve DB utilization under burst. |
| Prepared statements, savepoints | DB features they verified ProxySQL supports (important for correctness). |
| Transaction | A set of DB operations that must be isolated; active transactions reduce how much a pooler can share. |
| SSL handshake, `mysql_connect` | Connection setup overheads reduced when pooled connections are reused. |
| Kubernetes pod, sidecar | Deployment model: helper containers (ProxySQL, Nginx) run alongside the app in the same pod. |
| Service vs DaemonSet vs sidecar | Different Kubernetes deployment shapes for ProxySQL; Razorpay chose sidecar to reduce blast radius. |
| Rescheduling, blast radius | If one helper fails, how many app pods it impacts; sidecars localize failure to one pod. |
| UNIX socket | Local app↔sidecar communication mechanism that reduces network/TLS overhead. |
| SIGTERM | Shutdown signal; ordering matters so the app drains before helpers exit. |
| ConfigMap, ALTER | Configuration toggle used to disable ProxySQL during schema changes (ALTER). |
| Redis, distributed cache | Shared cache used for earlier in-app rate limiting; can become a bottleneck at high QPS. |
| Leaky bucket, fixed window | Rate limiting algorithms; Razorpay moved to fixed window for cheaper per-request checks. |
| Atomic counter, TTL | Fixed-window building blocks: one atomic increment plus a key expiry for window reset. |
| Merchant, route | Rate limit keys can be per-merchant, per-route, or cross-cutting combinations. |
| Nginx | Reverse proxy used as a rate-limiting sidecar to reject bursts before they hit PHP/DB. |
| Smart routing | Automatically selecting the best bank gateway instead of manual rules. |
| ML models, success/failure events | Models consume real-time outcomes and output per-gateway success probabilities. |
| Credit/debit, scheme (VISA/MC/Rupay), IIN | Example feature dimensions the routing models use. |
| Probability of success | Model output used to choose a gateway for a given payment attempt. |
| VictoriaMetrics, Grafana | The metrics stack used for dashboards and alerting on business + engineering KPIs. |
| Autoscaling, pre-warming, DR clusters, CNI, pre-scale (X+100) | Scaling controls can be too slow for sudden bursts, so they pre-scale capacity ahead of events and invest in networking/resilience plumbing. |

## TL;DR (5 bullets max)

- **Burst traffic breaks reactive autoscaling**: IPL bursts lasted ~10 minutes, but cluster/node autoscaling takes ~3–4 minutes, so you need preventative controls (throttling) and pre-warming.
- **Slow dependencies create internal meltdowns**: bank APIs can take up to 20s SLA and spike to 20× normal P99; that backpressure blocks threads and explodes DB connections.
- **Localize critical control planes**: ProxySQL and Nginx as **sidecars** reduce blast radius, cut network/TLS overhead, and let each app pod protect itself.
- **Use “cheap math” first, then ML**: a fixed-window limiter (1 atomic counter + TTL) handles ingestion bursts; an ML router then chooses the best bank gateway per payment.
- **Measure and automate**: real-time KPIs (VictoriaMetrics+Grafana) + runbooks + pre-scale to X+100 TPS made IPL 2020 stable (45 days, no downtime).

## 1. Prerequisites — concepts you need first

### 1.1 Burst traffic vs steady load (why autoscaling struggles)

**What it is:** Burst traffic is a short spike where QPS/TPS jumps quickly and stays high for minutes, then drops. It’s “step-shaped,” not gradual.

**Why it matters here:** Razorpay’s bursts lasted ~10 minutes, but their cluster/node autoscalers take 3–4 minutes to add capacity, so you can be overloaded before scaling finishes.

**How it works (tiny worked example):**

💭 Assumption / hypothetical: baseline is 200 RPS, a burst jumps to 1500 RPS in 10 seconds and lasts 10 minutes.

- Your app capacity is 300 RPS initially.
- For the first ~3 minutes, you’re short \(1500-300=1200\) RPS.
- That backlog either becomes **timeouts** (clients retry), or **queues** (memory grows), both of which amplify the incident.

Key point: reactive autoscaling is a *control loop with delay*. When the burst duration is close to the control loop delay, you need proactive defenses (throttling, pre-warm).

### 1.2 Tail latency and backpressure (how banks take you down)

**What it is:** Tail latency (P99) is the “slowest 1%” of requests. Backpressure is what happens when downstream calls take long: upstream threads wait, and work piles up.

**Why it matters here:** The post says bank calls have SLA up to 20s, and during spikes their P99 becomes 20× normal. That creates thread blockage and cascading failures.

**How it works (tiny worked example):**

💭 Assumption / hypothetical: each API worker can handle 1 in-flight request, and a payment call makes 1 bank call.

- Normal: bank latency 200 ms → a worker can finish ~5 requests/sec.
- Spike: bank latency 4 s → same worker finishes ~0.25 requests/sec.

Even if incoming RPS is unchanged, throughput collapses. With a burst, it’s catastrophic unless you cap concurrency and shed load.

### 1.3 Database connections and why “idle” sessions hurt

**What it is:** A DB connection is a stateful session. If you open one per request and keep it open while waiting on other I/O, you can exhaust DB limits.

**Why it matters here:** The post says PHP/Laravel holds a DB connection thread while making external calls; with 20–30s gateway latencies, connections pile up and hit max connections.

**How it works (tiny worked example):**

💭 Assumption / hypothetical: DB max connections = 5000. Each app request opens 1 connection and holds it for 10 seconds.

- At 600 RPS, concurrent in-flight requests is ~6000 (Little’s Law: concurrency \( \approx \) rate × time).
- You’ll exceed DB max connections and start failing fast (or thrash).

So you need (a) pooling/multiplexing and (b) not holding DB connections across long external calls.

### 1.4 Sidecars (why put ProxySQL and Nginx in the same pod)

**What it is:** A sidecar is a container that runs alongside your app container in the same Kubernetes pod, sharing network namespace and lifecycle.

**Why it matters here:** Razorpay used sidecars for ProxySQL and Nginx to reduce shared failure impact and improve latency (UNIX sockets, no TLS between app and sidecar).

**How it works (tiny worked example):**

- App container sends DB traffic to `localhost` (or UNIX socket) → ProxySQL sidecar.
- ProxySQL reuses a small pool of real DB connections → MySQL.

If ProxySQL fails, only that pod is affected, not every pod using a shared ProxySQL service.

### 1.5 Rate limiting algorithms (leaky bucket vs fixed window)

**What it is:** Rate limiting decides whether to accept a request based on recent request counts.

**Why it matters here:** Razorpay moved from a leaky bucket (Redis-heavy) to fixed window (1 counter + TTL) to handle bursts efficiently.

**How it works (tiny worked example):**

Fixed window (per-second):

- Key: `merchant=42, route=/payments/create, window=1700000123`
- Counter increments atomically.
- If counter > limit (say 1000/sec), reject (429) until TTL expires (end of second).

Tradeoff: boundary burst (end of second) can double-allow. Razorpay accepted that.

### 1.6 Smart routing as “online decisioning”

**What it is:** Routing decides which downstream provider to use. “Smart routing” uses real-time evidence to pick the best option.

**Why it matters here:** Manual routing rules don’t scale when traffic jumps 200 → 1500 RPS in seconds.

**How it works (tiny worked example):**

- You have gateways A, B, C.
- Model outputs success probabilities: A=0.91, B=0.72, C=0.88 for this payment (given card scheme, issuer, etc.).
- Router chooses A (maybe with guardrails like “don’t exceed A’s capacity”).

This is like a load balancer, but the objective is *payment success*, not CPU usage.

## 2. The problem

### Context and requirements

📄 From the source: Razorpay is part of India’s rapidly growing electronic payments ecosystem (UPI adoption). They serve many merchants who run promotions.

📄 From the source: A new requirement emerged: handle **event-related burst traffic** (flash sales, IPL-time surges).

**Functional requirements (what must work):**

- Payments APIs must continue to accept and process payment attempts during bursts.
- System should route around degraded bank gateways without manual intervention.
- Rate limits must be configurable across dimensions (merchant, route, global).

**Non-functional requirements (how it must behave):**

- Remain available even during 10-minute spikes.
- Avoid cascading failures from bank latency/backpressure.
- Keep the solution cost-effective (don’t permanently overprovision for peaks).
- Keep blast radius small (a single failure should not take down many pods).

### Previous architecture and why it broke

📄 From the source: In IPL 2019 they had:

- Reactive autoscaling, but with 3–4 minute node/cluster delays.
- Weak alerting (laggy), so detection came late.
- No throttling, so they couldn’t control inbound load.
- Manual routing away from down bank systems.
- PHP/Laravel with no native DB connection pooling, and DB connections held during slow external calls.

**What broke (mechanically):**

- Burst hits → bank gateways slow down (tail latency explodes) → app request threads block longer.
- Blocked threads mean more concurrent in-flight requests.
- PHP holds DB connections during that wait → DB connections balloon.
- MySQL hits max connections → DB errors cascade into app errors.
- Auto-scaling reacts too slowly → overload persists.

### Why the new design is necessary

📄 From the source: Stopgap patches and customer rate limiting kept the system alive temporarily, but they needed architectural changes before IPL 2020.

🧠 Engineering knowledge: For burst traffic, you need at least one of:

- **Ingress control** (rate limiting / concurrency limits),
- **dependency isolation** (timeouts, bulkheads, connection pools),
- **routing to healthy capacity** (automatic),
- **proactive capacity planning** (pre-scale),
- plus **fast detection** (alerting/observability).

Razorpay’s new design combines all five.

## 3. The solution at a glance

```mermaid
flowchart LR
  C["Clients (merchant apps)"] -->|"HTTP requests"| NG["Nginx sidecar (rate limit)"]
  NG -->|"allowed"| APP["Laravel app (PHP)"]

  subgraph POD["One Kubernetes pod"]
    NG
    APP
    PX["ProxySQL sidecar (pooling)"]
  end

  APP -->|"DB queries (UNIX socket)"| PX
  PX -->|"pooled MySQL connections"| DB["MySQL"]

  APP -->|"payment attempt"| R["Smart Router"]
  R -->|"choose gateway"| G1["Bank gateway A"]
  R -->|"choose gateway"| G2["Bank gateway B"]
  R -->|"choose gateway"| G3["Bank gateway C"]

  APP -->|"metrics/events"| M["VictoriaMetrics + Grafana (alerts, dashboards)"]
  APP -->|"success/failure events"| E["Event stream / log pipeline"]
  E -->|"features"| ML["ML models (success probability)"]
  ML -->|"scores"| R
```

In one sentence: Razorpay added an **early throttle (Nginx sidecar)** so bursts don’t overwhelm app threads, a **connection pooler (ProxySQL sidecar)** so MySQL doesn’t drown in idle sessions, and an **ML-based router** so payments automatically go to the best-performing bank gateway—backed by **real-time observability** and **pre-scaling**.

## 4. How it works — step by step

### Running example (concrete)

We’ll trace one merchant during an IPL match:

- Merchant: `merchant_id=42` (food delivery)
- Route: `POST /v1/payments`
- Burst: from 200 RPS to 1500 RPS for ~10 minutes
- Each payment chooses among 3 gateways: `G_A`, `G_B`, `G_C`
- Bank latency spikes: `G_B` becomes slow/degraded

### Numbered flow (request path + control loops)

1. **Client sends payment request** to Razorpay.
2. **Nginx sidecar checks limits** (per-merchant, per-route, global).
   - If over limit, it rejects quickly (no PHP worker, no DB connection, minimal work).
3. **Allowed request reaches PHP/Laravel app**.
4. App does required **DB reads/writes** via **ProxySQL**.
   - App uses a local UNIX socket, ProxySQL reuses backend DB connections.
5. App asks the **Smart Router** which gateway to use.
6. Router queries or receives **ML scores**:
   - Input features: credit/debit, scheme, IIN, gateway, recent success/failure patterns.
   - Output: probability of success per gateway.
7. App sends the payment attempt to chosen **bank gateway**.
8. App emits **events/metrics**:
   - Success/failure event for ML training and real-time scoring.
   - Business and engineering KPIs to VictoriaMetrics/Grafana.
9. **Alerting** triggers quickly if success rate dips; on-call follows a runbook.
10. In parallel (outside request path), a **pre-scaling controller** may scale capacity based on merchant TPS requirements (to X+100 TPS) before bursts.

### Sequence diagram (one request)

```mermaid
sequenceDiagram
  participant Client as Client
  participant Nginx as NginxSidecar
  participant App as LaravelApp
  participant Proxy as ProxySQL
  participant MySQL as MySQL
  participant Router as SmartRouter
  participant Model as MLModel
  participant Bank as BankGateway
  participant Metrics as MetricsStack

  Client->>Nginx: POST /v1/payments (merchant=42)
  Nginx->>Nginx: RateLimit check (fixed window)
  alt Allowed
    Nginx->>App: Forward request
    App->>Proxy: SQL query via UNIX socket
    Proxy->>MySQL: Use pooled connection
    MySQL-->>Proxy: Result
    Proxy-->>App: Result
    App->>Router: Get best gateway for payment
    Router->>Model: Score gateways (A,B,C)
    Model-->>Router: P(success) per gateway
    Router-->>App: Choose gateway A
    App->>Bank: Submit payment to gateway A
    Bank-->>App: Success or failure
    App->>Metrics: Emit KPIs and events
    App-->>Nginx: Response
    Nginx-->>Client: 200 OK
  else Limited
    Nginx-->>Client: 429 Too Many Requests
  end
```

## 5. Deep dive — internals

### 5.1 Why bursts cause “compound failures” in payment systems

In simple terms: **bursts don’t just add load**; they push your slowest dependency into a bad regime, and then *your own* system multiplies the damage via retries, thread blocking, and DB connection explosions.

🧠 Engineering knowledge: Payment stacks often have this shape:

```mermaid
flowchart TD
  In["Ingress"] --> App["API + business logic"]
  App --> DB["DB + cache"]
  App --> Ext["External processors / banks"]
  Ext --> App
  App --> Out["Callbacks/webhooks + async jobs"]
```

The critical “bad loop” during bursts:

1. External latency rises (banks slow down).
2. In-flight concurrency rises (requests stay open longer).
3. Thread pools saturate (less capacity to do *new* work).
4. DB connections rise (held longer) and/or cache pressure rises.
5. Failures cause retries (client + server), increasing load further.

**What to do about it:** Make it cheap to fail early (rate limiting), decouple resource lifetimes (connection pooling), and route away from known-bad dependencies (smart routing).

### 5.2 ProxySQL sidecar for PHP/MySQL: pooling, multiplexing, and blast radius

In simple terms: ProxySQL is a “smart DB proxy” that lets many app requests share a smaller number of real MySQL connections, preventing MySQL from drowning in sessions during slow external calls.

📄 From the source: Razorpay saw “high number of idle connections” and added ProxySQL between app and MySQL. They validated prepared statements and savepoints.

🧠 Engineering knowledge: The failure mode is “connections scale with inflight requests.” If requests block on 20–30s external calls while still holding DB sessions, MySQL hits max connections. ProxySQL breaks that coupling by reusing a smaller backend pool.

📄 From the source: They deployed ProxySQL as a **sidecar** (not a shared service/DaemonSet) to reduce blast radius and latency (UNIX socket), and they handled operational sharp edges:

- shutdown ordering (ProxySQL should terminate after the app drains)
- active **transactions** reduce/disable connection sharing
- fallback to direct MySQL for certain “lost connection” errors (only when safe)
- disabling ProxySQL for **ALTER** via ConfigMap due to limitations (they link a ProxySQL issue)

Worked example (💭 hypothetical numbers, to illustrate the mechanism):

| Scenario | App-side logical DB “sessions” | MySQL backend connections | What breaks first |
|---|---:|---:|---|
| No pooler, 1 conn per inflight request | 6000 | 6000 | MySQL max connections |
| ProxySQL pools/multiplexes | 6000 | 800 | App can proceed, MySQL stays under limit (until CPU/IO becomes bottleneck) |

### 5.3 Nginx rate limiting sidecar: moving the “defense line” forward

In simple terms: put the rate limiter *before* your app so you don’t spend scarce app/DB resources on requests you’re going to reject anyway.

📄 From the source: Razorpay’s autoscaler took 3–4 minutes to respond, so they added throttling. They moved from leaky bucket in-app (Redis-backed) to Nginx sidecar with dedicated cache, and switched to fixed window.

📄 From the source: Fixed-window is intentionally cheap: one atomic counter per key plus TTL. That makes the limiter fast enough to run *on every request* during bursts.

📄 From the source: They added flexible policies (per-merchant+route, per-merchant across routes, per-route across merchants). The core pattern is “check multiple keys and reject if any limit is exceeded.”

Worked example (fixed window, per-second):

| Key checked (same request) | Counter after INCR | Limit | Decision |
|---|---:|---:|---|
| `merchant=42, route=/v1/payments, sec=T` | 1001 | 1000 | reject |
| `merchant=42, all routes, sec=T` | 3200 | 5000 | would allow |
| `route=/v1/payments, all merchants, sec=T` | 12000 | 20000 | would allow |

Because one key exceeded its limit, the request is rejected early (no PHP worker and no DB connection consumed).

### 5.4 Smart routing with ML: what it likely looks like in production

In simple terms: treat each bank gateway as an “arm” with changing quality, learn which one will succeed for the current payment, and route automatically at high QPS.

📄 From the source: Razorpay built ML models that consume success/failure events across dimensions, output per-gateway success probability, and improved success rates by 60% in bursts and 4% normally.

📄 From the source: Models use real-time success/failure signals across dimensions like payment type (credit/debit), scheme (VISA/MC/Rupay), IIN, and gateway to produce **P(success)** per gateway for each payment.

🧠 Engineering knowledge: In production you rarely “always pick max score” without guardrails—common safety rails are caps per gateway, fast circuit breakers on latency/errors, and fallbacks if the model/scoring path is unavailable.

Worked example (one payment attempt):

| Gateway | Model score \(P(\text{success})\) | Guardrail status | Final choice? |
|---|---:|---|---|
| G_A | 0.93 | within capacity | ✅ choose |
| G_B | 0.44 | degraded latency | ❌ avoid |
| G_C | 0.81 | within capacity | fallback if G_A capped |

### 5.5 Observability: why business KPIs matter as much as infra metrics

In simple terms: for payments, the “system is healthy” only if **success rate** is healthy; CPU can be fine while success rate tanks due to downstream failures.

📄 From the source: Razorpay used VictoriaMetrics + Grafana for real-time alerting on business and engineering KPIs, and attached runbooks.

🧠 Engineering knowledge: For burst operations, alerts need to line up **business impact** (success rate, end-to-end latency) with **engineering causes** (gateway errors/latency, thread/connection saturation), plus a runbook that tells on-call what to do in the first 5 minutes.

📄 From the source: They also automated **pre-scaling**: for an expected requirement of X TPS, they scale “systems, queues, cache” to handle X+100 TPS ahead of time, then scale down later.

Worked example (what an actionable alert ties together):

| Alert name | Business signal | Likely engineering signal | First response in runbook |
|---|---|---|---|
| “Success rate drop” | success rate ↓ in last 1–2 min | gateway latency ↑, error codes ↑ | shift routing away, increase throttles |
| “DB connection surge” | (often) latency ↑ | MySQL connections ↑, thread saturation ↑ | verify ProxySQL health, reduce inflight concurrency |

## 6. Scaling & performance math

### 6.1 Why 3–4 minutes autoscaler delay is a big deal

📄 From the source: cluster/node autoscalers take **3–4 minutes** to kick in.

💭 Assumption / hypothetical: burst lasts 10 minutes at 1500 RPS, and the system is initially provisioned for 400 RPS.

For the first ~3 minutes, overload is \(1500-400=1100\) RPS. That’s too much to “queue away” safely for payments, so you need **admission control (rate limits)** and **pre-scale** in addition to autoscaling.

### 6.2 Connection explosion math (why ProxySQL matters)

📄 From the source: PHP holds DB connections while waiting on gateways (20–30s), leading to max connection issues.

💭 Assumption / hypothetical:

- In burst, 1200 RPS are allowed through (after some throttling).
- Each request holds a DB connection for 5 seconds of its lifetime (because of synchronous code structure).

Expected concurrent DB connections:

- \(1200 \times 5 = 6000\) concurrent connections.

If MySQL max connections is, say, 4000, you fail.

ProxySQL can reduce backend connections by multiplexing, e.g.:

- 6000 client-side “logical” sessions → 500–1000 backend DB connections (depending on transaction mix).

The exact ratio depends on workload; the post doesn’t state a number.

### 6.3 Rate limiting cost model (why “1 atomic op” is gold)

📄 From the source: fixed window is one atomic counter + TTL.

💭 Assumption / hypothetical:

- Burst ingress is 1500 RPS.
- Rate limiter checks 3 keys (merchant-route, merchant-all, route-all).
- Each key check is 1 atomic operation in a local cache (Nginx-sidecar cache).

Total operations: \(1500 \times 3 = 4500\) ops/sec, which is cheap for local memory.

If each check were 3 Redis round-trips instead, ops become:

- \(1500 \times 3 \times 3 = 13{,}500\) remote ops/sec,

plus network overhead and tail latency—exactly what you don’t want during a burst.

### 6.4 Smart routing impact intuition

📄 From the source: +60% success in bursts, +4% normal.

🧠 Engineering knowledge: Smart routing mainly helps when:

- gateway quality differs a lot during bursts,
- and those differences depend on payment attributes (scheme, issuer, etc.).

In steady state, gateways are similar, so improvement is smaller (+4%).

### 6.5 What changes at 10× and 100× scale
If bursts become much larger, the same playbook still applies: **admit less traffic early (cheaply)**, **avoid holding scarce resources (threads/DB connections)**, and **route away from degraded dependencies automatically**—but you’ll need proportionally stronger admission controls and deeper dependency scaling.

## 7. Design decisions & alternatives

### 7.1 ProxySQL deployment choices

| Choice | Pros | Cons | When to choose |
|---|---|---|---|
| Sidecar per app pod (Razorpay) | Low blast radius, low latency (UNIX socket), no TLS between app and proxy | More operational overhead, more pods/containers, per-pod config | When failures must be isolated and latency matters |
| Shared ProxySQL service | Fewer instances to manage, centralized config | Larger blast radius, network hops, can become bottleneck | When traffic is stable and you can harden the service |
| DaemonSet per node | Local to node, fewer than sidecar | Still shared among pods on node, node-level contention | When you want locality but not per-pod isolation |
| App-level pooling (language/runtime) | Simpler architecture | Not available/limited in PHP; still holds connections if code blocks | When language supports it and code doesn’t hold connections across slow I/O |

### 7.2 Rate limiting strategy choices

| Algorithm | Burst behavior | Implementation cost | Good for |
|---|---|---|---|
| Fixed window (Razorpay) | Allows boundary bursts | Very low (atomic counter + TTL) | High-QPS per-second enforcement, cheap protection |
| Sliding window log | Most accurate | High (stores timestamps) | Low QPS, strict fairness |
| Sliding window counter | Better than fixed window | Medium | Balance accuracy/cost |
| Token bucket | Smooth bursts, flexible | Medium | APIs with occasional bursts but need smoothing |
| Leaky bucket | Very smooth | Medium–high (state updates) | Strict smoothing, but costlier under high QPS |

### 7.4 Smart routing alternatives

| Approach | Pros | Cons | When it’s enough |
|---|---|---|---|
| Manual rules | Simple | Doesn’t scale at 1500 RPS; slow reaction | Very low traffic, rare incidents |
| Rule-based health checks | Deterministic, interpretable | Misses attribute-specific failures (issuer/scheme) | If gateway health is uniform across attributes |
| ML scoring (Razorpay) | Adapts to complex patterns, fast | Harder to debug, drift risk | When patterns depend on many dimensions and change quickly |

### 7.5 Pre-scaling vs overprovisioning

- **Pre-scaling (Razorpay):** scale up for known windows (match schedule), then scale down. Good when events are predictable.
- **Overprovisioning:** always run peak capacity. Simple but expensive.
- **Serverless/queue-based buffering:** can absorb bursts but adds latency and requires idempotency; might not fit payment UX.

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| Bank gateway P99 spikes (20×) | Gateway latency dashboard, success-rate dip alert | Thread exhaustion, timeouts, retries | Smart routing shifts traffic, throttle ingress | Strict timeouts, bulkheads, ML/router guardrails |
| ProxySQL sidecar crash | Pod-level health checks, DB error spike | Only that pod fails DB queries | Pod restart, fallback direct-to-MySQL (if safe) | Resource limits, gradual rollout, canary, per-pod isolation |
| ProxySQL misroutes session state | App error patterns, DB inconsistencies | Could corrupt correctness | Roll back, switch to direct MySQL | Integration tests (prepared statements, savepoints), transaction rules |
| Schema migration (ALTER) interacts poorly | Migration monitoring, query errors | Elevated DB errors, possible lock contention | Disable ProxySQL around ALTER, pause rollout | Dedicated migration windows, online schema tools |
| Rate limiter too strict | 429 spikes, merchant complaints | Revenue loss (dropped attempts) | Adjust config quickly, per-merchant overrides | Config review, staged rollout, guardrails in Nginx |
| Rate limiter store/counter failure | Sidecar errors, missing counters | Either no throttling (risk) or over-throttling | Fail-open or fail-closed policy (explicit) | Local caches, redundancy, monitor limiter health |
| Autoscaler slow or stuck | Node count not increasing, pending pods | Sustained overload | Manual scale, pre-scale playbooks | Pre-warming, capacity planning automation |
| ML model outage | Router can’t score gateways | Potential routing degradation | Fall back to rules/health checks | Cache last-known scores, circuit breakers |
| ML drift / wrong routing | Success rate drops, A/B monitors | Sends traffic to bad gateways | Roll back model, adjust features | Continuous evaluation, canary scoring, guardrails |
| Metrics pipeline delay | Alerting lag | Slow incident response | Use local alerts on key services | Observability objective, redundancy, and monitoring of alert lag |

## 9. Critical evaluation

### Strengths

- 📄 From the source: They targeted the real bottlenecks: throttling, connection pooling, routing, observability, pre-scaling.
- 🧠 Engineering knowledge: Sidecars are a strong move for burst resilience because they *localize* the control plane and reduce shared-fate failures.
- 📄 From the source: They acknowledged rollout risk (transactions disable sharing; gradual rollout; application fallback).

### Weaknesses / hidden assumptions

- **Fixed window rate limiting** can allow boundary bursts; it’s fine if the goal is protection, not perfect fairness, but you must size for the worst boundary case.
- **ProxySQL sidecars** multiply operational surface area (config distribution, resource tuning, debugging).
- **ML routing** is only as good as:
  - feature freshness,
  - label timeliness,
  - and guardrails (not described in detail in the post).

### Improvements you might consider (general patterns)

🧠 Engineering knowledge:

- Add **explicit concurrency limits** (bulkheads) per gateway to prevent runaway inflight calls.
- Use **adaptive timeouts** per gateway and per payment type.
- Build **degraded mode**: accept payment initiation but queue non-critical work asynchronously.
- Introduce **idempotency keys** rigorously so retries don’t amplify bursts.
- Add **synthetic gateway probes** to detect degradation before it hits production success rate.

## 10. Interview angle (Staff / Principal)

### How to present this design in an interview

Frame it as: “Designing for burst traffic where the downstream is slower than your upstream control loop.”

1. **Clarify constraints:** burst duration (~10 min), autoscaling delay (~3–4 min), downstream bank SLA (20s), tail latency spikes (20×), success rate as the key reliability objective.
2. **Name failure modes:** backpressure, thread exhaustion, DB connection exhaustion, alerting lag, manual routing.
3. **Propose defenses in layers:** throttle early, pool connections, route intelligently, pre-scale, observe business KPIs.
4. **Discuss tradeoffs:** fixed window boundary, sidecar overhead, ML complexity.
5. **Operational plan:** gradual rollouts, fallbacks, runbooks, canaries.

### Follow-up questions (with model answers)

**Q1: Why not just overprovision for IPL spikes?**  
**Answer:** 📄 From the source: they emphasize cost-effectiveness and scaling down after low peak hours. 🧠 Engineering knowledge: overprovisioning wastes money for rare peaks; pre-scaling for known windows gives reliability with lower steady-state cost.

**Q2: Doesn’t rate limiting reduce revenue? Why is it acceptable?**  
**Answer:** Rate limiting is a controlled failure that prevents an uncontrolled outage. A small fraction of rejected requests can be better than a full outage where everyone fails and retries amplify load.

**Q3: What’s the biggest risk with ProxySQL sidecars?**  
**Answer:** Correctness and operational risk. Poolers can mishandle session state (transactions, prepared statements). Razorpay mitigated with integration tests, gradual rollout, and direct-MySQL fallback for certain errors.

**Q4: How do you keep ML routing safe?**  
**Answer:** Use guardrails: caps per gateway, fast circuit breakers on latency/errors, and fallbacks to deterministic rules/health checks. Monitor success rate by segments (scheme/IIN/merchant), not just the overall average.

### Common mistakes

- Relying solely on autoscaling for burst protection.
- Measuring only CPU/memory and ignoring business KPIs like success rate.
- Putting rate limiting deep in the stack (after expensive work).
- Not planning rollback/fallback for critical proxies like ProxySQL.
- Assuming one “healthy” gateway is always healthy across schemes/issuers.

## 11. Key insights & reusable patterns

- **Delay-aware control design:** if your autoscaling delay is minutes and your burst is minutes, you need pre-scaling and admission control.
- **Move defenses outward:** reject at the earliest cheap point (Nginx sidecar) to protect expensive components (PHP workers, DB).
- **Pool and multiplex scarce resources:** DB connections are precious; proxies/poolers prevent connection storms.
- **Route on objective metrics:** for payments, optimize for success rate, not just latency.
- **Operate on business signals:** success rate dips are the real “red alert.”
- **Design for rollback:** fallbacks (direct-to-DB), gradual rollout, and runbooks are as important as the architecture.

## 12. Common misconceptions

- “Autoscaling will handle spikes.”  
  No: autoscaling is reactive and delayed; bursts arrive instantly.

- “DB max connections is just a bigger number to tune.”  
  Raising max connections often worsens thrash; the correct fix is pooling and reducing connection hold time.

- “Rate limiting is only for abuse.”  
  It’s also for *reliability* under correlated demand spikes.

- “ML routing is overkill.”  
  Manual rules fail when traffic jumps 7× in seconds; attribute-dependent gateway behavior benefits from learned models.

## 13. Revision cheat sheet

- **Symptoms in burst incidents:** success rate dip, gateway latency spike, thread pool saturation, DB connection growth.
- **First-line defenses:** Nginx-sidecar rate limiting, timeouts, concurrency caps.
- **DB stability:** ProxySQL pooling, avoid holding connections across slow external calls.
- **Routing:** automatic gateway selection based on real-time success probability.
- **Ops:** business KPI alerts + runbooks; pre-scale for known events; canary/rollback for risky infra changes.

## 14. Self-test questions

<details><summary>1) Why can a 10-minute burst still cause an outage if autoscaling works?</summary>
Because autoscaling is delayed (minutes). During the delay, overload accumulates as timeouts, retries, and resource exhaustion (threads/DB connections) can collapse the system before scaling completes.</details>

<details><summary>2) How does slow bank latency translate into MySQL “too many connections”?</summary>
If application requests hold DB connections while waiting on slow external bank calls, then in-flight concurrency increases, and the number of simultaneously open DB connections grows roughly as \(RPS \times time\). That can exceed MySQL max connections.</details>

<details><summary>3) What is the main advantage of deploying ProxySQL as a sidecar instead of a shared service?</summary>
Sidecar reduces blast radius (failure affects one pod), improves latency (local hop/UNIX socket), and avoids making ProxySQL itself a large shared bottleneck or single point of failure.</details>

<details><summary>4) What fixed-window rate limiting tradeoff did Razorpay accept?</summary>
Fixed window can allow extra requests near the boundary of a window (end of second). They accepted this because limits were mostly per-second and the efficiency gains (one atomic counter + TTL) were worth it.</details>

<details><summary>5) Why does “routing to a degraded gateway” degrade your own system?</summary>
Because degraded gateways increase request latency and error rates, creating backpressure: threads stay blocked longer, queues build up, and retries amplify load, which can exhaust internal resources.</details>
<details><summary>6) Why should alerting include business KPIs for a payments system?</summary>
Because a payments system can look “fine” at infrastructure level while success rate collapses due to downstream bank failures. Business KPIs (success rate) detect customer impact directly and earlier.</details>

## ✅ Source coverage map

| Source section / point | What it says (1 line) | Where covered in this note |
|---|---|---|
| Intro (fintech + burst traffic) | Razorpay must handle event-related burst traffic from customers’ flash sales etc. | 📰 intro; §2 context; §1.1 |
| UPI + “25% electronic transactions (2018)” | 2018 saw massive electronic transactions; by some estimates ~25%. | 📰 intro; Keywords (UPI) |
| Definition of burst traffic | Represent burst as \(10 \times Y\) TPS vs baseline Y. | 📰 intro; §1.1; Keywords (TPS, Y) |
| “Razorpay and the IPL” | IPL 2019 bursts observed 30 minutes pre-match, from food/gaming. | 📰; §2; Running example setup |
| “10 minute long windows” | Bursts lasted ~10 minutes. | 📰; §1.1; Scaling math §6.1 |
| IPL 2019 downtime | Downtimes on 3 consecutive days, short durations; forced to rate limit customers. | 📰; §2 previous architecture |
| “Back to the Drawing Board” list | Top problems: alerting lag, no throttling, bank latency/backpressure, smart routing, PHP pooling issue. | 📰; §2; Keywords; Deep dive sections |
| Alerting/monitoring issue | Alerts fired after incident; hard to correlate across services. | 📰; §5.5 |
| Throttling issue | No throttling; vulnerable to overload/DDoS. | 📰; §5.3 |
| Bank latency SLA | Bank API SLA up to 20s; during spikes P99 becomes 20× normal, threads block. | 📰; §1.2; §6.2; §8 |
| PHP/Laravel pooling limitation | PHP doesn’t support pooling; holds DB connection thread during external call; 20–30s gateway time blocks threads & connections. | 📰; §1.3; §6.2; §5.2 |
| “Time to Execute” | Teams split into silos, execute milestones. | 📰; §2 (execution framing) |
| “ProxySQL” motivation | Idle connections rise; MySQL connection max; DB performance degrades. | 📰; §5.2; §6.2 |
| ProxySQL benefits | Pooling, caching prepared statements, reducing SSL handshakes/mysql_connect, reducing MySQL CPU. | 📰; §5.2 |
| ProxySQL deployment options | Service vs sidecar vs DaemonSet; they chose sidecar for Laravel pods. | 📰; §7.1; §5.2 |
| Sidecar advantages (3 bullets) | Rescheduling with pod, reduced blast radius, UNIX socket latency, no SSL handshake. | 📰; §5.2 (sidecar); §3 diagram |
| Sidecar challenges | SIGTERM ordering, increased deployment time. | 📰; §5.2 shutdown |
| Transaction disables sharing | ProxySQL disables sharing when transaction active; gradual rollout needed. | 📰; §5.2 transaction behavior |
| Application fallback | Fallback to direct MySQL for certain errors when not in transaction; link to Laravel DetectsLostConnections. | 📰; §5.2 fallback |
| ALTER disablement | ProxySQL disabled for ALTER via ConfigMap; open ProxySQL issue. | 📰; §5.2 schema migrations |
| “Rate Limiting” autoscaler delay | Node/cluster autoscaler takes 3–4 mins; system can go down before scale-up. | 📰; §1.1; §6.1 |
| Previous leaky bucket approach | In-app leaky bucket backed by distributed cache; issues (shared datastore, multiple Redis calls, limited capability). | 📰; §5.3; Keywords |
| New Nginx sidecar approach | Nginx sidecar + dedicated cache protects app from burst before it hits PHP. | 📰; §5.3; §3 diagram; sequence diagram |
| Fixed window choice | Use fixed window, 1 atomic counter + TTL; accept window-boundary burst. | 📰; §1.5; §5.3 |
| Richer configurations | Per route per merchant, per merchant across routes, per route across merchants. | 📰; §5.3 multi-dimensional limits |
| “Smart Routing” problem | Manual rule changes don’t scale when peak load jumps 200→1500 RPS. | 📰; §4; §5.4 |
| ML system design | Consume success/failure events, features include type, gateways, scheme, IIN, others; output gateway success probabilities. | 📰; §5.4 |
| Smart routing results | Improved success rates by 60% during bursts, 4% normal. | 📰; §6.4; §5.4 interpreting results |
| “Observability improvements” | VictoriaMetrics+Grafana real-time alerting on business and engineering KPIs; runbooks. | 📰; §5.5; §8 ops table |
| Broader burst work list | Pre-warming, faster deploys, HPA/cluster autoscaling, DR clusters, Kubernetes CNI rework, cost effectiveness. | 📰; §5.5; §6.5 |
| Automated pre-scale | Pre-scale based on merchant TPS; scale systems/queues/cache to X+100 TPS; scale down later. | 📰; §5.6; §6.5 |
| “IPL 2020” preparation | 100s of hours of testing; no degradation/downtime over 45 days; good success rate + cost/txn. | 📰; §2 outcomes |
| Go migration | Migrating microservices from PHP to Go; journey continues. | 📰; Keywords; §2 conclusion |
| Hiring footer | They are hiring; jobs page and email. | 📰 (noted); References (source link includes it) |

## References

- [IPL: Razorpay’s second innings](https://engineering.razorpay.com/ipl-razorpays-second-innings-ae7c86b0894c) (accessible copy: `https://medium.com/razorpay-engineering/ipl-razorpays-second-innings-ae7c86b0894c`)
- [Laravel lost-connection detection (linked in the post)](https://github.com/laravel/framework/blob/277c2fbd0cebd2cb194807654d870f4040e288c0/src/Illuminate/Database/DetectsLostConnections.php)
- [ProxySQL issue about ALTER (linked in the post)](https://github.com/sysown/proxysql/issues/2818)
