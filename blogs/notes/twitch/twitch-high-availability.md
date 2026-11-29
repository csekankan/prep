# Defend Your Castle: High Availability for High-Stakes Cloud Services — Explained

> **Source:** [Defend Your Castle: High Availability for High-Stakes Cloud Services](https://blog.twitch.tv/en/2021/11/16/defend-your-castle-high-availability-for-high-stakes-cloud-services/) · Twitch · Nov 16, 2021
> **Concept:** 09-scalability-performance-and-reliability
> **Related sources used:** none
> **Access notes:** Source was provided from local cache (`sources/cache/twitch-high-availability.md`). Original images were not captured; diagrams below are recreated from the text. No other series parts were indicated in the source.
> **Reading time:** ~55 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

📄 From the source: Twitch’s **Client Delivery Platform** team runs the infrastructure that delivers Twitch clients (web, mobile, consoles, TV apps) to users. One critical piece for the web experience is a microservice named **Sage**.

📄 From the source: On a typical day, **30 million** people visit `www.twitch.tv`. For web users, Twitch is delivered as a **single-page application (SPA)**, and Sage’s main job is to serve the browser an `index.html` (the SPA “boot” document).

📄 From the source: Sage does more than “serve a file”. It also supports:
- canary releases
- A/B testing
- policy enforcement
- search engine metadata retrieval

📄 From the source: If Sage fails at initial page load, the user doesn’t reach Twitch at all (no video, chat, etc.). Once the web platform has loaded, Sage is “out of the picture” for the rest of the session. So Sage availability is “high stakes” because you only get one first impression.

📄 From the source: Twitch measured:
- **Availability**: “error-free rate of Sage service load balancers”, reported weekly.
- **Deliverability**: “error-free rate from CDN to browser.”

🧠 Engineering knowledge: This split matters because a service can be “down” at the origin while users still succeed if an edge layer (a CDN) can serve a good-enough response.

📄 From the source: Sage runs in **over a dozen AWS data centers** around the world, fronted by **hundreds of CDN points-of-presence (PoPs)**. Historically it was **highly overprovisioned** to survive denial-of-service and traffic fluctuations. It was considered “reliable until it wasn’t”.

📄 From the source: In March (the year prior to the post), Sage’s availability dropped slightly below **99.9% (3 9s)** in one day. A second occurrence triggered a short-term mitigation: **triple the servers** in affected regions while doing a deep analysis.

📄 From the source: The team believed they could get an **order-of-magnitude** improvement in availability and built “next-generation availability defenses” that raised Sage from **99.9% to 99.99% (4 9s)**.

📄 From the source: The post’s guiding principles (their “castle defense rules”) were:
1. Treat availability like security.
2. Practice defense-in-depth.
3. Use your CDN as a full partner to protect your service.
4. Design failover mechanisms for service unavailability.
5. Overprovision as a standing defense.
6. Be ready to quickly add capacity when you need it.
7. Use proportional provisioning to balance overprovisioning and cost.
8. Regularly profile load and tune service allocation.
9. Consider the impact of availability decisions on other areas such as latency.
10. Invest in alerting, and avoid the extremes of false alarms and unawareness.
11. Don’t rely on standing defenses: respond to attacks.
12. Optimize your service for maximum efficiency.
13. Commit to ongoing innovation and continuous improvement.

📄 From the source: Their core “availability-as-security” move was **threat modeling**. They worked backwards from disruptions (e.g., a DDoS burst exceeding capacity causing 5xx errors) to identify vulnerabilities, then designed mitigations.

📄 From the source: Defense-in-depth means layering multiple independent defenses so that if one layer fails, another layer still prevents customer impact.

📄 From the source: The **CDN** is their first line of defense:
- It can filter known unwanted bots.
- It can still allow “friendly bots” like search engine crawlers.
- During prolonged attacks, if attacker traffic has distinguishing characteristics, the CDN can be configured to intercept it.

📄 From the source: The biggest CDN partnership feature is **Sage Origin Backup**:
- Normally, Sage + CDN **do not cache** `index.html` because releases are frequent.
- But for failover, they **cache the latest** `index.html`.
- If Sage returns a **5xx** (unavailable), the CDN serves the **stale (cached)** `index.html` instead.
- Users are “completely unaware” of the disruption.
- This bypasses Sage’s business logic, but only briefly.

📄 From the source: They track **Deliverability** (how often users get **200** vs **5xx** from CDN). Thanks to Origin Backup, “most weeks we hit **5 9’s** of deliverability”.

📄 From the source: Standing defense is **overprovisioning**. But their old provisioning model was “fixed”: each region had the same capacity. That stopped being correct as traffic patterns changed.

📄 From the source: They discovered huge regional variance:
- busiest region saw **24×** the traffic of the least-busy region
- **45% of all traffic** was routed through just **two data centers**

📄 From the source: They profiled traffic:
- requests per hour frequency distribution by region (described as a “heap map” / heatmap)
- requests per minute to understand surge intensity

📄 From the source: They replaced fixed provisioning with **proportional provisioning**:
- allocate per-region capacity based on measured load × an overprovisioning factor
- added more regions in Europe to spread the load
- despite new regions, monthly cost increased only **1.5%**, because many regions got reduced allocations

📄 From the source: Inner defense is **added capacity**:
- autoscaling can add instances in minutes, but many DDoS attacks last only minutes, so autoscaling alone can be too slow to protect availability
- autoscaling still helps for longer-duration load increases (unexpected growth, seasonal shifts)
- Twitch sometimes gets an “advance scaling advisory” for big events and can scale ahead
- for prolonged load challenges, they temporarily increase capacity after a threshold of service errors is reached
- any errors before new capacity arrives are masked from customers by Origin Backup at the CDN

📄 From the source: Another major win was **efficiency**. Sage is a C# .NET Core service on Linux. An engineer removed redundant layers and added response compression “in chunks”. He predicted 100% improvement; actual improvement was **5000%** (a **50×** capacity gain).

📄 From the source: Finally, availability decisions were made jointly with latency considerations. When adding AWS regions in Europe, they chose:
- **Paris** to improve connectivity for France
- **Stockholm** to be closer to Russia

📄 From the source: Latency improvements were large:
- Europe latency decreased **27%**
- Russia latency decreased **52%**

📄 From the source: Results and lessons:
- they iterated from consistent 3 9’s → 3.5 9’s → 4 9’s
- they did this incrementally because their “availability foundation” was effective
- keys: efficient microservices, minimal dependencies, failover behavior, and not compromising AWS underlying availability
- instead of a quick “add servers and move on”, they built: better alerting, CDN failover, 50× service capacity increase, lower cost, and latency improvements

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| Sage | Twitch microservice that serves `index.html` for the Twitch web SPA, plus release/testing/policy features. |
| Client Delivery Platform (team) | Twitch team responsible for delivering clients (web, mobile, consoles, TV apps), including Sage for the web platform. |
| Single-page application (SPA) | Web app whose first load fetches an `index.html` “shell” and JS bundles, then navigation happens mostly client-side. |
| `index.html` | The boot document for the SPA; if this fails to load, the user never reaches the app. |
| Canary release | Deploy strategy where only a small fraction of traffic gets the new version first, to reduce blast radius. |
| A/B testing | Experiment where different users get different variants (e.g., different boot HTML or config) to measure impact. |
| Policy enforcement | Logic that can block/allow requests based on rules (e.g., compliance/regional behavior), applied at the service edge. |
| Search engine metadata retrieval | Serving bot-friendly metadata (e.g., for previews/SEO) at initial page load. |
| Load balancer (LB) error-free rate | How Twitch measured Sage “availability” (weekly): fraction of requests through Sage LBs that succeed without errors. |
| Availability (as used by Twitch) | Service-side success rate at Sage load balancers (weekly). |
| Deliverability | Customer-experience success rate from CDN to browser (weekly). |
| CDN (Content Delivery Network) | Distributed edge layer (hundreds of PoPs) in front of Sage that can cache, filter, and serve content closer to users. |
| Point of presence (PoP) | A CDN edge location near users that terminates connections and can serve cached content. |
| DDoS (distributed denial of service) | Attack (or load pattern) that floods a service with more requests than it can handle, often across many regions. |
| 5xx errors | Server-side error responses indicating failures (used here as the signal of Sage unavailability). |
| Threat modeling | Security-style method: start from failure outcomes, identify causes, then design mitigations. |
| Attack tree | Diagram form of threat modeling: root “impact” node with branching causes and sub-causes. |
| Defense-in-depth | Layered defenses so that breaking one layer doesn’t immediately cause customer impact. |
| Standing defense (capacity wall) | Baseline provisioned capacity intended to survive “standard attack load”, not just average demand. |
| Overprovisioning | Provisioning more capacity than typical load to absorb spikes and attacks without immediate scaling. |
| Fixed provisioning | Old model: each AWS region had the same number of Sage servers regardless of its load. |
| Proportional provisioning | New model: per-region capacity proportional to measured load (and risk) times a protection factor. |
| Regional load variance | Observation that some regions see dramatically more traffic (busiest was 24× least-busy). |
| Regional concentration risk | Observation that 45% of traffic routed through two data centers increases impact of a regional outage. |
| Load profiling | Measuring traffic distribution (hourly and per-minute) to set capacity and detect surge patterns. |
| Heatmap / “heap map” | Visualization of request frequency by hour/region to see load shape and peaks. |
| Autoscaling | Mechanism to add instances automatically, usually over minutes, based on metrics. |
| Scaling advisory | Advance warning about anticipated load spikes (e.g., big Twitch events) to pre-scale capacity. |
| Sage Origin Backup | Twitch mechanism where the CDN serves a cached `index.html` if Sage returns 5xx, masking origin outages. |
| Stale content (for failover) | Previously cached `index.html` served temporarily to preserve initial page load during failures. |
| C# .NET Core on Linux | Sage’s implementation platform (not unique, but relevant to performance tuning described). |
| Response compression (chunked) | Optimizing responses by compressing output in chunks to reduce bytes transferred and improve throughput. |
| Eliminating redundant layers | Simplifying software stack to reduce overhead and increase throughput. |
| 5000% performance improvement | Reported result: 50× improvement in performance/capacity from optimizations. |
| AWS data center / region | Where Sage runs; Twitch added regions in Europe for load distribution and latency. |
| Latency impact | Reported outcomes: 27% reduction in Europe, 52% reduction for Russia after regional changes. |
| Minimal dependencies | Design choice credited for availability gains: fewer downstream calls means fewer ways to fail. |

## TL;DR (5 bullets max)

- **Twitch treated availability like security**: threat model the ways you fail, then layer mitigations (defense-in-depth) instead of betting on one mechanism.
- **CDN as a full partner**: the key move was **Sage Origin Backup**, where the CDN serves a cached `index.html` when the origin returns 5xx, driving “5 9s deliverability” most weeks.
- **Capacity strategy matters**: fixed per-region provisioning was wrong once load diverged (busiest region **24×** least-busy); proportional provisioning improved protection and only raised cost **1.5%**.
- **Autoscaling isn’t instant**: it helps for long surges, but short attacks can be over before new instances boot—so you need standing defenses plus fast failover.
- **Efficiency is an availability lever**: simplifying layers and chunked compression produced **5000% (50×)** performance improvement, increasing effective capacity while lowering cost.

## 1. Prerequisites — concepts you need first

### Availability vs deliverability (and what “nines” really buy you)

**What it is:** Availability is a *service-side* success rate; deliverability is an *end-to-end* success rate seen by users (here, from CDN to browser).

**Why it matters here:** Twitch could keep user-visible success high even when Sage itself returned errors, by letting the CDN serve a cached fallback.

**How it works (worked example):** Suppose over a week a region sees 10,000,000 page-load requests.
- If Sage returns 99.9% success, that’s \(10{,}000\) failures (5xx).
- If the CDN can turn 9,900 of those failures into cached 200s, user-visible deliverability becomes 99.999% (only 100 visible failures).
💭 Assumption / hypothetical: numbers for illustration; the blog does not publish request counts.

### CDN edge behavior: “origin”, caching, and request filtering

**What it is:** A CDN sits between users and your service. It can terminate connections at a nearby PoP, apply filtering rules, and optionally cache responses so future requests don’t hit the origin.

**Why it matters here:** The CDN is both the first defense (filtering) and the last safety net (Origin Backup serving stale `index.html`).

**How it works (worked example):** A browser asks `GET /index.html`.
- On a cache miss, the CDN forwards to origin (Sage).
- On a cache hit, the CDN serves from edge immediately.
- If origin returns 5xx and you’ve configured a “serve-stale-on-error” policy, the CDN can return a cached copy instead of propagating the error.
🧠 Engineering knowledge: Most CDNs support variants of “stale if error” / “stale while revalidate”; product names differ.

### DDoS and surge timescales vs autoscaling latency

**What it is:** A DDoS or sudden popularity spike can multiply requests instantly. Autoscaling reacts based on metrics, then launches instances, which often takes minutes.

**Why it matters here:** Twitch explicitly calls out that an attack can be “over and done within a few minutes,” so you need defenses that work *immediately*.

**How it works (worked example):**
- At 12:00, traffic jumps 5×.
- Autoscaler detects high CPU at 12:01, decides to scale, launches instances.
- Instances become ready at 12:04.
If the attack ends at 12:03, users saw errors for 3 minutes unless you had spare capacity or edge failover.
💭 Assumption / hypothetical: timings; the blog only states autoscaling can take “minutes”.

### Overprovisioning vs proportional provisioning

**What it is:** Overprovisioning = run extra capacity all the time. Proportional provisioning = allocate different capacity per region based on measured load (and a safety factor), instead of making every region identical.

**Why it matters here:** Twitch found the busiest region had 24× the load of the least-busy. Equal server counts by region meant unequal protection.

**How it works (worked example):** If Region A averages 240k rph and Region B averages 10k rph, and you want “3× attack headroom” everywhere:
- Fixed provisioning might give both regions 100 instances, wasting capacity in B and underprotecting A.
- Proportional provisioning targets \(capacity = load \times factor\), so A gets 24× more base capacity than B (before tuning).
💭 Assumption / hypothetical: loads; the blog gives only the 24× ratio.

### Why `index.html` delivery is “critical path” (SPA boot)

**What it is:** For an SPA, `index.html` is the entrypoint. It typically references JS bundles and config that bootstrap the app.

**Why it matters here:** Twitch says Sage being down means the user “doesn’t reach Twitch.” There’s no second chance to “recover later”; the page load either happens or it doesn’t.

**How it works (worked example):** If `index.html` includes:
```html
<script src="/static/app.123.js"></script>
```
then failing to fetch `index.html` blocks fetching the JS bundle at all. Serving a slightly stale `index.html` is often better than a hard failure.
🧠 Engineering knowledge: stale HTML can still work if referenced assets remain available and compatible.

### Efficiency as a reliability tool (fewer cycles → more headroom)

**What it is:** For a CPU-bound service, reducing work per request (fewer layers, better compression strategy) increases throughput per instance.

**Why it matters here:** Twitch reports a 50× performance improvement, which directly increases “standing defense” without adding servers.

**How it works (worked example):** If one instance can handle 200 rps before and 10,000 rps after optimization, then:
- For the same traffic, you need far fewer instances (cost down), or
- With the same instance count, you can withstand far bigger surges (availability up).
💭 Assumption / hypothetical: rps numbers; the blog only states the 50× result.

## 2. The problem

- **Context (what Sage does)**  
  📄 From the source: Sage serves `index.html` for Twitch’s web SPA and supports canary releases, A/B testing, policy enforcement, and SEO metadata.

- **Reliability bar (what “good enough” means)**  
  📄 From the source: 3 9s (99.9%) is the minimum expectation for critical Twitch services.

- **What broke (trigger event)**  
  📄 From the source: Sage dipped slightly below 99.9% availability one day in March; it happened again later.

- **Short-term mitigation (stop the bleeding)**  
  📄 From the source: Twitch tripled servers in affected regions while analyzing root causes and long-term defenses.

- **Why old architecture/assumptions no longer held**  
  📄 From the source: Sage had equal capacity per region, but load wasn’t equal anymore. Busiest region was 24× least-busy, and 45% of traffic flowed through two data centers.

- **Goal (new bar)**  
  📄 From the source: Achieve an order-of-magnitude improvement, from 99.9% (3 9s) to 99.99% (4 9s), without blowing up cost or harming latency.

## 3. The solution at a glance

```mermaid
flowchart LR
  U["User browser"] -->|"GET /index.html"| CDN["CDN PoP (edge)"]
  CDN -->|"forward on miss"| LB["Sage Load Balancer"]
  LB --> S["Sage service instances"]

  %% Failover path
  CDN -->|"serve cached index.html on origin 5xx"| Cache["Edge cache (latest release)"]

  %% Observability/control loops
  S -->|"metrics (5xx rate, latency)"| Mon["Monitoring + alerting"]
  Mon -->|"capacity actions"| Cap["Provisioning decisions (proportional + add capacity)"]
  Cap --> S
```

📄 From the source: The design is “defense-in-depth” for availability:
- The CDN filters and can serve failover content.
- Sage capacity is overprovisioned, but tuned per region (proportional provisioning).
- For longer events, capacity can be increased (autoscaling/manual).
- Sage is optimized for much higher throughput (50×), giving more headroom.
- Strategic region placement improves both availability (less concentration) and latency.

## 4. How it works — step by step

We’ll trace one concrete request path end-to-end.

### Running example

💭 Assumption / hypothetical: A viewer in France opens Twitch. Their nearest CDN PoP routes to a Sage deployment in AWS Paris. The current web release is `r2021.11.16.1`, and Sage normally applies canary and A/B logic before responding with the correct `index.html`.

### Numbered flow (normal + failure)

1. **Browser requests the app shell**  
   Browser sends `GET https://www.twitch.tv/` → which requires `index.html`.

2. **CDN receives request at a PoP**  
   CDN decides if the request looks like a known bad bot (filter) or a normal user/bot.

3. **CDN forwards to Sage (normal path)**  
   If there is no usable cached failover copy (or you choose not to serve it on success), CDN forwards to Sage’s load balancer.

4. **Sage applies “business logic”**  
   📄 From the source: Sage supports canary releases, A/B testing, policy enforcement, and SEO metadata.  
   Sage chooses which `index.html` variant to return (and potentially which metadata to include).

5. **Success path: Sage returns 200**  
   CDN returns the 200 response to the browser; the SPA boots, and Sage is “out of the picture.”

6. **Failure path: Sage returns 5xx (unavailable)**  
   CDN observes origin error.

7. **Origin Backup: CDN serves cached `index.html`**  
   📄 From the source: CDN serves a stale `index.html` (cached latest release for failover).  
   User still sees a working page load; they are “unaware” of the origin disruption.

8. **Control loops kick in**  
   - If the incident is short: standing overprovisioning + CDN failover absorbs it.
   - If prolonged: engineers/autoscaling add capacity after an error-rate threshold is hit.
   - Long-term: traffic profiling drives proportional provisioning changes and efficiency work.

### Sequence diagram: request + failover

```mermaid
sequenceDiagram
  participant B as Browser
  participant E as CDN Edge PoP
  participant L as Sage Load Balancer
  participant S as Sage Instances

  B->>E: GET / (needs index.html)
  alt Request allowed by edge filters
    E->>L: Forward request
    L->>S: Route to instance
    alt Sage healthy
      S-->>L: 200 index.html (with canary or A/B logic applied)
      L-->>E: 200
      E-->>B: 200 index.html
    else Sage unhealthy
      S-->>L: 5xx
      L-->>E: 5xx
      E-->>B: 200 cached index.html (Origin Backup)
    end
  else Request blocked
    E-->>B: 403 or challenge
  end
```

🧠 Engineering knowledge: The exact block/challenge responses depend on CDN/WAF configuration; Twitch’s post focuses on filtering and failover, not specific response codes.

## 5. Deep dive — internals

### Threat modeling availability “like security”

In simple terms: Start from “users can’t load Twitch” and work backward to all plausible technical causes; then add mitigations for each cause.

📄 From the source: Twitch used threat modeling (a security tool) to reason about availability threats such as DDoS and traffic surges.

```mermaid
flowchart TD
  Impact["Impact: users cannot load Twitch web app"] --> Seen["CDN delivers 5xx to browser"]
  Seen --> OriginDown["Origin (Sage) returns 5xx"]
  OriginDown --> LoadExceed["Capacity exceeded (too many requests)"]
  LoadExceed --> DDoS["DDoS hits one or many regions"]
  LoadExceed --> Event["Unexpected popular event surge"]
  LoadExceed --> Growth["Long-term traffic growth"]

  OriginDown --> Dep["Dependency failure or internal bug"]
  Dep --> Deploy["Bad deploy / release"]
  Dep --> Infra["Regional infrastructure issues"]

  Seen --> EdgeFail["CDN cannot serve failover"]
  EdgeFail --> NoCache["No cached index.html available for fallback"]
  EdgeFail --> Misconfig["CDN rules misconfigured during incident"]
```

🧠 Engineering knowledge: This tree is intentionally incomplete; the point of the exercise is to enumerate *your* service’s realistic failure paths and ensure each path has at least one mitigation layer.

### Defense-in-depth: “multiple layers” for one user-visible outcome

In simple terms: Don’t let one control determine success or failure. Layer independent controls so failures don’t line up.

📄 From the source: Twitch compared this to castles: outer walls, inner walls, hidden defenses, and a “keep” behind them.

Recreated “layers” for Sage, mapping blog concepts to an availability stack:

```mermaid
flowchart LR
  A["Layer 0: Internet reality<br/>traffic spikes, bots, outages"] --> B["Layer 1: CDN filtering<br/>block known bad bots"]
  B --> C["Layer 2: Standing capacity<br/>overprovisioned per region"]
  C --> D["Layer 3: CDN Origin Backup<br/>serve cached index.html on 5xx"]
  D --> E["Layer 4: Added capacity<br/>autoscaling or manual scale-up"]
  E --> F["Layer 5: Efficiency improvements<br/>50× throughput headroom"]
  F --> G["Layer 6: Operations<br/>alerting, incident response, weekly review"]
```

🧠 Engineering knowledge: The point isn’t the exact order. The point is independence: you want layers that fail in different ways (e.g., caching doesn’t fail the same way as autoscaling).

### End-to-end thinking: CDN as a “full partner” (filtering + failover)

In simple terms: Put the first line of defense at the edge, and design the edge to keep users working when the origin is unhealthy.

📄 From the source: The CDN filters known unwanted bots and can be configured to intercept attacker traffic during prolonged attacks.

📄 From the source: Sage Origin Backup caches the latest `index.html` for failover and serves it when Sage returns 5xx.

```mermaid
flowchart TD
  Req["Incoming request: GET /index.html"] --> Edge["CDN edge (PoP)"]
  Edge --> Bot["Bot filtering rules"]
  Bot -->|allowed| Origin["Forward to Sage"]
  Bot -->|blocked| Block["Return block/challenge"]

  Origin -->|200 OK| Ok["Return origin response"]
  Origin -->|5xx error| Failover["Origin Backup decision"]
  Failover -->|cached copy exists| Stale["Return cached latest index.html"]
  Failover -->|no cached copy| Prop["Propagate 5xx to browser"]
```

What “caching the latest release for failover” implies operationally:
- **Cache population:** you need a way to ensure a “known-good” `index.html` is present at the edge before you rely on it.
- **Staleness window:** during failover, you accept serving an older boot document temporarily.
- **Correctness tradeoff:** you may bypass policy enforcement / canary / A/B logic while in failover mode.

📄 From the source: Twitch explicitly accepts the business-logic bypass “only for a short while” to preserve the critical task: serving `index.html`.

### Measuring what matters: availability vs deliverability

In simple terms: Measure both the origin’s health and the user’s actual experience; improvements at the edge can raise user experience even when the origin is imperfect.

📄 From the source:
- Availability: error-free rate of Sage load balancers, weekly.
- Deliverability: error-free rate from CDN to browser, weekly.
- Most weeks hit 5 9’s deliverability thanks to Origin Backup.

A practical interpretation:
- **Availability** tells you whether Sage is stable and scalable as a service.
- **Deliverability** tells you whether users can load the site, which is the business-critical metric for Sage’s job.

🧠 Engineering knowledge: For incident management, you often want both. It’s possible to have “green deliverability” while a serious origin issue is masked—useful, but it can hide technical debt if you stop investigating.

Concrete “metric contract” table (what each metric is actually saying):

| Metric | Measured where | Counts as “success” | Primary use |
|---|---|---|---|
| Availability | Sage load balancers | Origin returns non-error response (error-free rate) | Detect origin health/scaling issues and regressions |
| Deliverability | CDN → browser | Browser receives 200 (error-free rate) | Detect real customer impact at page load |

💭 Assumption / hypothetical: If availability dips but deliverability stays flat, a likely explanation is edge failover masking origin errors (exact behavior depends on CDN rules).

### Outer wall: standing defense via overprovisioning (and why fixed per-region failed)

In simple terms: Always run enough servers so you don’t need to scale before you survive the first wave.

📄 From the source: Sage is overprovisioned to handle denial-of-service attacks and load fluctuations. The team allocates “not for standard load but for standard attack load.”

📄 From the source: The old model gave every region the same capacity. With growth and uneven regional demand, this became risky.

What they discovered:
- 📄 From the source: busiest region 24× least-busy region.
- 📄 From the source: 45% of all traffic routed through two data centers.

Why “equal servers per region” is brittle:
- A 24× heavier region will hit saturation earlier, yielding 5xx even if total fleet capacity is high.
- Concentrating 45% traffic in two regions increases blast radius of a region outage.

Worked example: how fixed provisioning creates unequal protection (illustrative numbers).

💭 Assumption / hypothetical:
- Two regions, same fixed capacity: 100 instances each.
- Region Hot gets 24× more requests than Region Cold.
- Each instance has the same per-instance throughput limit.

| Region | Relative load | Fixed capacity | Effective headroom (capacity / load) |
|---|---:|---:|---:|
| Hot | 24 | 100 | \(100/24 \approx 4.2\) |
| Cold | 1 | 100 | \(100/1 = 100\) |

Interpretation: the “hot” region is ~24× closer to saturation under fixed provisioning, so it will be the first to spill 5xx during spikes/attacks.

### Proportional provisioning: allocating “equal protection”, not equal server counts

In simple terms: Give each region capacity based on how much traffic it actually sees (and how much surge you want to survive), so every region has similar safety margin.

📄 From the source: Twitch moved to proportional provisioning: regional allocations based on measured load × overprovisioning factor, and added more regions in Europe.

📄 From the source: Despite adding regions, monthly cost increased only 1.5% due to redistribution.

Worked example (illustrative math, not Twitch’s numbers):

💭 Assumption / hypothetical:
- Regions have these typical hourly request rates (rph):  
  `us-east = 240`, `eu-west = 120`, `ap-south = 60`, `sa-east = 10` (note the 24× ratio).
- One “server unit” handles 10 rph at target utilization.
- Overprovisioning factor \(F = 5\) for “standard attack load”.

Then target server units per region:

| Region | Load (rph) | Baseline units (load/10) | Provisioned units (baseline × \(F\)) |
|---|---:|---:|---:|
| us-east | 240 | 24 | 120 |
| eu-west | 120 | 12 | 60 |
| ap-south | 60 | 6 | 30 |
| sa-east | 10 | 1 | 5 |

What this buys you:
- Similar headroom per region (each can take ~5× baseline).
- Lower waste than giving every region 120 units “just in case.”
- Cost control: you can add regions for distribution without exploding total instance count.

### Load profiling: why they used hourly distributions and per-minute views

In simple terms: “Average load” hides spikes. You need to see the shape of traffic over time to provision for real peaks and attack bursts.

📄 From the source: Twitch studied:
- requests per hour frequency distribution by region (heatmap/“heap map”)
- requests by minute to understand intensity of surges

Recreated “heatmap concept” (ASCII sketch):

```
Hours →   00  01  02  ...  22  23
Region A  ██  ██  █   ...  ███ ████   (busy, peaky)
Region B  ░   ░   ░   ...  ░   ░      (light, flat)
Region C  █   ██  ██  ...  ██  █      (moderate)
```

🧠 Engineering knowledge: In practice you’d pair this with percentiles (p95/p99 rph) and “burst factor” metrics (p99 per-minute / p50 per-minute) to quantify surge intensity.

### Inner wall: added capacity (autoscaling + manual scale-up + advisories)

In simple terms: Your baseline defenses handle the first hit; scaling handles the “siege” that lasts longer.

📄 From the source:
- autoscaling is useful, but takes minutes
- some DDoS attacks last only minutes, so autoscaling alone is insufficient
- Twitch can pre-scale with “advance scaling advisories” for big events (million+ viewers)
- for prolonged challenges, Sage increases capacity after an error-threshold is reached
- any errors before new capacity is ready are masked by CDN Origin Backup

Operational implication:
- **Trigger criteria:** you need a clear threshold (e.g., 5xx rate, saturation) that prompts scaling or human intervention.
- **Runbooks:** responders should know exactly what knobs exist (add instances, add regions, adjust edge filters).

### Efficiency: 50× performance improvement as “free capacity”

In simple terms: Make each server do more useful work per second, so you need fewer servers for the same load and have more spare headroom during spikes.

📄 From the source: Sage is a C# .NET Core service on Linux. An engineer improved performance by:
- eliminating redundant software layers
- applying response compression in chunks

📄 From the source: Expected ≥100% improvement; actual improvement was 5000% (50×).

Recreated “before vs after” capacity math (to make the 50× tangible):

💭 Assumption / hypothetical: Peak demand is 100,000 requests/sec (across a region), and each instance used to handle 200 requests/sec.

| Case | Per-instance throughput | Instances needed for 100k rps |
|---|---:|---:|
| Before optimization | 200 rps | \(100{,}000 / 200 = 500\) |
| After 50× optimization | 10,000 rps | \(100{,}000 / 10{,}000 = 10\) |

Why this is an availability story, not just a cost story:
- With fewer instances required, you can keep the *same* instance count and get dramatically more headroom for attacks.
- Or you can keep the same headroom at lower cost and invest the savings into other defenses.

Recreated “simplification” sketch (generic, not Twitch-specific internals):

```
Before: request -> proxy/middleware -> transforms -> buffering -> (compress whole body) -> response
After:  request -> lean handler -> stream -> (compress in chunks) -> response
```

Why this can happen (what “redundant layers” often means):
- extra per-request middleware or transformations
- unnecessary allocations/copies of response bodies
- repeated work on every request that can be precomputed

Why compression can be tricky:
- Compressing an entire payload might require buffering (memory) before sending.
- Chunked compression can overlap compute and I/O and reduce peak memory.
🧠 Engineering knowledge: The exact tradeoffs depend on implementation details (streaming APIs, buffer sizes, gzip/deflate/brotli, etc.).

### Strategic region decisions: reliability and latency are coupled

In simple terms: Adding regions can reduce concentration risk and improve user latency, but it increases operational surface area.

📄 From the source: Twitch added AWS regions in Europe for load distribution and chose:
- Paris to improve France experience (good internal connectivity, poorer connectivity to other countries)
- Stockholm to be nearer Russia

📄 From the source: Latency improved by 27% in Europe and 52% for Russia.

Concrete “decision log” table (directly reflecting the blog’s claims):

| Change | Motivation (from the source) | Reported impact (from the source) |
|---|---|---|
| Add Sage in AWS Paris | Improve viewer experience in France (good internal connectivity, poorer to other countries) | Europe latency decreased 27% |
| Add Sage in AWS Stockholm | Be nearer Russia (large Twitch viewership) | Russian latency decreased 52% |

Tradeoff checklist (general):
- More regions reduces the % of users affected by one region outage.
- But more regions means more deployments, more config, more things to keep consistent.

### Alerting and “don’t rely on standing defenses”

In simple terms: Overprovisioning and caching buy time, but you still need to detect attacks/incidents quickly and actively respond.

📄 From the source:
- invest in alerting
- avoid extremes of false alarms and unawareness
- don’t rely on standing defenses, respond to attacks
- review operations weekly, and analyze disruptive incidents fully

🧠 Engineering knowledge: For systems like Sage, high-signal alerts often include:
- edge deliverability dip (user impact)
- origin 5xx rate spike (service health)
- saturation signals (CPU, queueing, connection counts)
- per-region anomalies (one region suddenly diverges)

Recreated “alert design” table (example alerts; tune to your system):

| Alert | Signal | Why it’s high-signal | Likely action |
|---|---|---|---|
| Deliverability drop | CDN 200-rate drops | Direct user impact at page load | Confirm Origin Backup working, mitigate fast |
| Origin error spike | Sage LB 5xx rises | Indicates real service stress/failure | Scale up, roll back, isolate dependency issues |
| Regional anomaly | One region deviates sharply | Catches hot partitions/attacks/outages | Shift traffic, add capacity, tighten edge rules |

```mermaid
flowchart LR
  Detect["Detect (alerts)"] --> Triage["Triage (user impact vs masked)"]
  Triage --> Mitigate["Mitigate (edge rules, capacity, rollback)"]
  Mitigate --> Review["Weekly review and improvement"]
  Review --> Detect
```

## 6. Scaling & performance math

### What “3 9s → 4 9s” means in error budget

🧠 Engineering knowledge: Converting nines to allowable error time (or error rate) helps reason about how hard each extra nine is.

If you treat “availability” as a fraction of requests that succeed:
- 99.9% allows 0.1% errors
- 99.99% allows 0.01% errors  
That’s **10× fewer** allowed errors.

If you (loosely) interpret availability as “uptime” over a year:
- 99.9% ≈ 8.76 hours downtime/year
- 99.99% ≈ 52.6 minutes downtime/year
💭 Assumption / hypothetical: Twitch’s metric is “weekly error-free rate at LBs”, not strict uptime; this conversion is for intuition.

### Why CDN Origin Backup is powerful for user experience

Let:
- \(R\) = total user requests for `index.html`
- \(e\) = fraction of origin requests that would be 5xx without mitigation
- \(c\) = fraction of origin 5xx that the CDN successfully masks with cached `index.html`

Then user-visible failures = \(R \times e \times (1 - c)\).

Even with a modest origin error rate, high \(c\) can make user-visible errors tiny.

Worked numbers:
- 💭 Assumption / hypothetical: \(e = 0.1\%\) (3 9s at origin), \(c = 99\%\)
- Then visible error rate becomes \(0.1\% \times (1 - 0.99) = 0.001\%\) = **99.999% deliverability** (5 9s)

📄 From the source: Twitch reports “most weeks we hit 5 9’s of Deliverability thanks to this mechanism.”

### Proportional provisioning and cost: how +regions can be only +1.5%

📄 From the source: Twitch added European regions and shifted from fixed to proportional provisioning; monthly costs increased only 1.5% due to redistribution.

Intuition:
- Fixed provisioning wastes capacity in low-traffic regions.
- When you redistribute capacity proportionally, you can “fund” new regions by reducing unnecessary capacity elsewhere.

💭 Assumption / hypothetical: If you had 12 regions × 100 servers = 1200 servers, but half the regions only need 30 servers for equivalent protection, you can reallocate the savings to add 2 new regions without increasing totals much.

### Efficiency: 50× throughput changes your entire capacity equation

📄 From the source: Sage got a 5000% (50×) improvement.

If one instance used to handle \(X\) requests/sec and now handles \(50X\):
- For the same load, you need \(1/50\) the instances (big cost reduction), or
- For the same instance count, you can survive much larger spikes (availability increase).

Why this matters for DDoS:
- Overprovisioning factor is effectively multiplied by 50 for the same spend, if the bottleneck was in Sage processing.
💭 Assumption / hypothetical: Only true if Sage was the limiting resource; attacks can also saturate other resources (network, CDN limits, upstream dependencies).

### What changes at 10× / 100× scale

- **10× traffic growth**  
  - Proportional provisioning scales your fleet where needed instead of over-building everywhere.  
  - Efficiency wins delay when you need new hardware/instances.
  - You likely need more sophisticated edge filtering as baseline bot volume grows.

- **100× traffic growth**  
  - CDN strategy becomes existential: origin cannot see every request.  
  - You may need multi-CDN, stronger request authentication, and more aggressive caching/edge computation.
  - Operational complexity rises fast: more regions, more deployments, more failure modes.

## 7. Design decisions & alternatives

### Key tradeoffs in Twitch’s approach

| Decision | Why it helps | What it risks / costs | Alternatives |
|---|---|---|---|
| CDN serves stale `index.html` on origin 5xx (Origin Backup) | Keeps page loads working even if origin is erroring; can yield huge deliverability gains | May bypass business logic (policy, A/B, canary); stale HTML could mismatch assets; requires careful cache management | Service worker offline cache; “static fallback page”; multi-region origin failover; multi-CDN |
| Heavy standing overprovisioning | Immediate protection against minute-scale spikes | Ongoing cost; can mask inefficiencies if never revisited | Lower baseline + faster scaling; upstream rate limiting; aggressive bot blocking |
| Proportional provisioning | Equalizes protection across uneven regions; avoids waste | Needs good measurement; can create mis-sizing if load shifts fast | Fixed provisioning; per-region manual tuning without a formula |
| Add more regions (Europe) | Reduces concentration risk; improves latency | More operational surface; more configuration; more places to fail | Fewer “mega regions” with stronger cross-region failover |
| Optimize service for maximum efficiency | More throughput, lower cost; increases effective headroom | Requires deep profiling; risk of subtle performance regressions | Scale hardware; rewrite in a different stack; offload work to CDN |

🧠 Engineering knowledge: Many orgs underuse the “edge fallback” option because it feels like “serving wrong data.” Twitch’s framing is practical: for SPA boot, “a bit stale” is usually better than “down.”

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| DDoS burst exceeds regional capacity | Origin 5xx spike, edge traffic anomaly | Without mitigation: user 5xx; with Origin Backup: masked | Increase capacity (manual/autoscale), tighten edge filtering rules | Standing overprovisioning; edge bot filtering; proportional provisioning |
| Prolonged surge (event) | Sustained high QPS, saturation metrics | Possible origin errors until scaling catches up | Pre-scale from advisories; manual scale-up; keep Origin Backup active | Capacity planning, rehearsal, automated scaling policies |
| Full regional outage | Health checks fail; traffic drops; edge re-routes | Large user segment impacted if too much concentrated | Shift traffic to other regions; rely on edge fallback | Reduce concentration (add regions), multi-region routing strategy |
| CDN misconfiguration disables Origin Backup | Deliverability dips even if origin failing | Users see 5xx instead of cached 200 | Roll back config; re-enable fallback | Config testing, canarying edge rules, runbooks |
| Cached `index.html` too stale or incompatible | Frontend errors after load (JS mismatch) | Page loads but app may break or degrade | Refresh cached latest release; rollback frontend | Compatibility discipline (don’t break older boot HTML), cache warming |
| Over-aggressive bot filtering blocks legitimate traffic | Edge 4xx/challenges rise | User impact despite healthy origin | Relax rules quickly | Monitoring false positives, staged rule rollouts |
| Autoscaling too slow for short attacks | Metrics show error spike, then recover | Short windows of origin errors | Rely on standing overprovisioning + edge fallback | Keep baseline headroom; reduce per-request cost |
| Alert fatigue (too many false alarms) | Pager volume high, low signal | Slow response to real incidents | Tune alerts, focus on user-impact signals | Alert reviews, weekly ops review (as Twitch describes) |

📄 From the source: Twitch emphasizes alerting quality (avoid false alarms and unawareness), and ongoing weekly review/innovation.

## 9. Critical evaluation

- **Strengths**  
  - 📄 From the source: Origin Backup is a high-leverage mechanism: it transforms many origin failures into user successes.  
  - Proportional provisioning directly addresses real-world uneven load (24× spread).  
  - Efficiency work (50×) increases reliability headroom and reduces cost simultaneously.

- **Weaknesses / hidden assumptions**  
  - 📄 From the source: Serving cached `index.html` bypasses Sage logic (policy, A/B, canary). That’s acceptable only if the temporary behavior is safe (e.g., compliance policies still satisfied elsewhere).  
  - “Stale index.html works” assumes frontend assets and APIs remain compatible across the failover window.  
  - If the failure is not Sage compute capacity (e.g., network saturation, CDN issues), a 50× origin optimization may not help.

- **Improvements you could consider (general)**  
  - Make failover mode explicit and observable (a header/metric), so teams don’t miss masked incidents.  
  - Add automated cache warming for the “latest release” and continuous tests that simulate origin 5xx to verify Origin Backup still works.  
  - Consider multi-CDN and documented cutover drills (the blog mentions “have an alternative CDN ready” in take-aways, but doesn’t describe implementation).

## 10. Interview angle (Staff / Principal)

### How to present this design in an interview

Tell it as: **user-critical path** → **metrics** → **threat model** → **layered defenses** → **measured results**.

Key framing:
- The “service” metric (availability) is necessary but not sufficient; the business metric (deliverability) is the true goal.
- Defensive layers should be intentionally *independent* and cover different timescales (seconds/minutes/hours).

### Follow-up questions (with model answers)

**Q1: Why is a CDN-based stale fallback acceptable? Aren’t you serving the wrong thing?**  
**Answer:** For an SPA, the “wrong” `index.html` can still boot a usable app, while a 5xx is a hard failure. The tradeoff is bounded: use it only on origin 5xx, keep the cached copy close to the latest release, and monitor/limit the bypass window. (📄 Twitch explicitly says bypassing business logic is acceptable briefly to preserve serving `index.html`.)

**Q2: How would you validate that Origin Backup really works during an incident?**  
**Answer:** Continuously test it. Inject synthetic origin 5xx (in a canary region or staging) and verify the CDN serves the cached `index.html` with correct headers and acceptable staleness. Monitor deliverability separately from origin availability so you can see both “masked” and “unmasked” failures.

**Q3: Why isn’t autoscaling enough?**  
**Answer:** Because reaction time is minutes, while attacks can last minutes. You need baseline headroom to avoid initial errors, plus failover to cover the gap, plus scaling for prolonged events. (📄 Twitch makes this exact point.)

**Q4: How do you pick an overprovisioning factor for proportional provisioning?**  
**Answer:** Base it on measured peak distributions and desired protection level: e.g., p99 per-minute burst × threat model. Then iterate with real incidents and profiling. Twitch describes using hourly frequency distributions and per-minute analysis to size regions.

**Q5: What’s the risk of “45% of traffic through two data centers”?**  
**Answer:** A single regional outage or routing issue can impact nearly half of users. Even if those regions are overprovisioned, you’ve concentrated blast radius. Adding regions and distributing load reduces worst-case impact.

**Q6: How can performance optimization improve availability?**  
**Answer:** If the bottleneck is per-request CPU or overhead, making each instance handle more requests reduces saturation-driven errors and increases headroom during spikes—effectively a multiplicative improvement in “standing defense.” Twitch reports 50× improvement from removing redundant layers and chunked compression.

### Common mistakes candidates make

- Only proposing one defense (e.g., autoscaling) and ignoring timescales.
- Measuring only origin availability and missing user impact (deliverability).
- Assuming equal provisioning across regions is fair, even with uneven load.
- Treating latency, security, and availability as separable; Twitch shows the coupling.

## 11. Key insights & reusable patterns

- **Availability is a security problem:** threat modeling + layered defenses apply directly.
- **Design to protect the critical path:** for an SPA, protect `index.html` delivery above all else.
- **Measure both origin health and user experience:** availability + deliverability.
- **Use the edge deliberately:** filtering + “serve stale on error” can deliver huge practical wins.
- **Capacity and efficiency are first-class reliability tools:** provisioning strategy and performance tuning can buy entire “nines.”

## 12. Common misconceptions

- **“Autoscaling guarantees availability.”**  
  No. It reacts too slowly for minute-scale spikes; it is only one layer.

- **“Caching is only for static websites.”**  
  Even when content changes frequently, a carefully-scoped cached fallback can be the difference between “down” and “usable.”

- **“Equal capacity per region is simplest and safest.”**  
  It can be *less* safe when load is uneven; you may underprotect high-load regions and waste money in low-load regions.

- **“More regions always improves reliability.”**  
  It reduces blast radius, but adds operational complexity. You need strong automation and observability to avoid new failure modes.

## 13. Revision cheat sheet

- **Goal metric:** deliverability (CDN → browser) for user experience, plus origin availability for service health
- **Threat model:** DDoS bursts, organic surges, growth, regional outages, deploy/bug, CDN misconfig
- **Layered defenses:** CDN filtering → standing overprovisioning → CDN stale-on-error → added capacity → efficiency → alerting/response
- **Provisioning rule of thumb:** allocate per region proportional to measured load × protection factor; revisit regularly with profiling
- **High-leverage idea:** cache “latest known-good `index.html`” at the edge only for failover

## 14. Self-test questions

1) Why did Twitch separate “availability” from “deliverability”?  
<details><summary>Answer</summary>
Availability measured Sage’s load-balancer success rate (service health). Deliverability measured what users actually got from the CDN to the browser. CDN failover can keep deliverability high even if origin availability dips.
</details>

2) Why can “fixed provisioning” across regions reduce availability?  
<details><summary>Answer</summary>
If one region has 24× the traffic of another, equal server counts mean the busy region has far less headroom and hits saturation first, causing 5xx even if the fleet-wide capacity is high.
</details>

3) What problem does Sage Origin Backup solve?  
<details><summary>Answer</summary>
It masks origin 5xx by serving a cached `index.html` at the CDN edge, preserving the critical first page load so users aren’t impacted by short-lived origin disruptions.
</details>

4) Why is autoscaling insufficient for short DDoS attacks?  
<details><summary>Answer</summary>
Autoscaling takes minutes to add instances, but some DDoS attacks last only minutes. You need standing capacity and edge failover to cover the immediate window.
</details>

5) How can a 50× performance improvement translate into better availability?  
<details><summary>Answer</summary>
Higher throughput per instance reduces saturation-driven errors and increases headroom, so the service can absorb larger spikes without failing, and/or run fewer instances for the same load.
</details>

6) What’s the main tradeoff of serving stale `index.html` on failover?  
<details><summary>Answer</summary>
You may bypass origin business logic (policy, canary, A/B) and risk compatibility issues if stale HTML references assets that have changed. You must scope and observe this mode carefully.
</details>

7) Why did adding regions help latency in Twitch’s case?  
<details><summary>Answer</summary>
They chose regions strategically: Paris improved France connectivity and Stockholm reduced distance to Russia, leading to measured latency reductions (27% Europe, 52% Russia).
</details>

## ✅ Source coverage map

| Source section / point | What it says (1 line) | Where covered in this note |
|---|---|---|
| Intro | Client Delivery Platform improved Sage from 99.9% to 99.99% | 📰, TL;DR, §6 |
| Intro | Sage is critical; “one chance to make a first impression” | 📰, §1 (SPA boot), §2 |
| Guiding Principles (13 items) | Availability like security, defense-in-depth, CDN partner, failover, overprovision, added capacity, proportional provisioning, profiling, alerting, respond to attacks, efficiency, continuous improvement | 📰 (principles list), §§5–12 throughout |
| Delivering the Web Platform | 30M visit `www.twitch.tv` daily; Sage serves `index.html` and more | 📰, Keywords, §2 |
| Metrics definition | Availability = LB error-free rate; deliverability = CDN→browser | 📰, §1, §5 (measuring) |
| Deployment footprint | Sage runs in > dozen AWS data centers; CDN has hundreds of PoPs | 📰, Keywords, §3 diagram |
| Incident trigger | Availability dipped below 99.9% twice; tripled servers short-term | 📰, §2 |
| Threat modeling section | DDoS burst can exceed capacity and cause 5xx; DDoS hits multiple regions; surges can be minutes or prolonged | 📰, §1, §5 (attack tree) |
| Defense-in-depth analogy | Castles layer defenses; availability should too | 📰, §5 (defense layers) |
| CDN defenses | CDN filters unwanted bots; passes friendly bots; can intercept prolonged attacks | 📰, §4 step flow, §5 CDN deep dive |
| Sage Origin Backup | CDN caches latest `index.html` for failover; serve stale on origin 5xx; user unaware; bypass business logic briefly | 📰, §4, §5 (Origin Backup) |
| Deliverability result | Most weeks 5 9s deliverability thanks to Origin Backup | 📰, §5 (measuring), §6 math |
| Overprovisioning section | Provision for standard attack load; fixed provisioning used historically | 📰, §5 outer wall |
| Load variance finding | Busiest region 24× least-busy; 45% traffic through 2 data centers | 📰, §5 outer wall, §10 Q&A |
| Profiling work | Hourly frequency distribution heatmap; per-minute analysis for surges | 📰, §5 (profiling) |
| Proportional provisioning change | Allocate by measured load × factor; added EU regions; cost +1.5% | 📰, §5 proportional, §6 cost intuition |
| Added capacity section | Autoscaling takes minutes; DDoS can be over in minutes; still useful for long surges; scale advisories | 📰, §5 added capacity |
| Efficiency section | Remove redundant layers; chunk compression; predicted 100% but got 5000% | 📰, §5 efficiency, TL;DR |
| Strategic decisions section | Added Paris + Stockholm for latency goals; latency -27% Europe, -52% Russia | 📰, §5 strategic regions, §14 Q7 |
| Take-Aways | Use threat modeling; defense-in-depth; CDN failover; alternative CDN; test failover; overprovision; proportional provisioning; alerting; respond to attacks; optimize efficiency | 📰, §7, §8, §9, §11 |
| Results | Iterated 3 9s → 3.5 → 4; “10× cost per nine” not strictly; credited efficient microservices, minimal deps, failover; AWS base availability matters | 📰, §6 (nines), §11, §9 |

## References

- [Defend Your Castle: High Availability for High-Stakes Cloud Services](https://blog.twitch.tv/en/2021/11/16/defend-your-castle-high-availability-for-high-stakes-cloud-services/) (Twitch Engineering Blog, Nov 16, 2021)

