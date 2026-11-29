# Migrating Netflix to GraphQL Safely (and Migrating Critical Traffic) — Explained

> **Source:** [Migrating Netflix to GraphQL Safely](https://netflixtechblog.com/migrating-netflix-to-graphql-safely-8e1e4d4f1e72) · [Migrating Critical Traffic At Scale with No Downtime — Part 1](https://netflixtechblog.com/migrating-critical-traffic-at-scale-with-no-downtime-part-1-ba1c7a1c7835) · [Migrating Critical Traffic At Scale with No Downtime — Part 2](https://netflixtechblog.com/migrating-critical-traffic-at-scale-with-no-downtime-part-2-4b1c8c7155c1) · [Ensuring the Successful Launch of Ads on Netflix](https://netflixtechblog.com/ensuring-the-successful-launch-of-ads-on-netflix-f99490fdf1ba) · Netflix TechBlog · 2023
> **Concept:** 10-api-design-and-gateways
> **Related sources used:** none
> **Access notes:** All sources fetched successfully.
> **Reading time:** ~55 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

Netflix describes a “migrating critical traffic” toolkit: safely changing major backends (including edge APIs) for **hundreds of millions of customers** without downtime or customer impact. The GraphQL migration post is one concrete example that reuses the same toolkit.

### 📰 Part 1 (May 4, 2023) — Replay traffic testing

📄 From the source: Migrations have a **validation phase** (prove correctness/performance/resilience safely) and a **migration phase** (move traffic while monitoring QoE/SLAs/KPIs). Netflix’s main validation tool is **replay traffic testing**: clone real requests to a new path/cluster and diff responses offline (often with **Mantis**, cold storage like **Apache Iceberg**, plus **normalization** and **lineage** to reduce noise). Replay is also useful for load testing but is harder for stateful systems.

### 📰 Part 2 (May 23, 2023) — Sticky canaries, A/B tests, and traffic “dials”

📄 From the source: After replay, Netflix migrates traffic with **sticky canaries**, longer **A/B tests**, and real-time **traffic dials** (fast rollback). For some persistent stores they use an ETL + **dual-write** + verify + cutover playbook and emphasize **cleanup** afterward.

### 📰 Ensuring the Successful Launch of Ads (Jun 1, 2023) — Replay as launch rehearsal

📄 From the source: For **Basic with ads** (worldwide **Nov 3rd**, 2022), Netflix used real-traffic replay as a launch rehearsal, ramped to **100% replay** running **24/7**, validated spikes during **region evacuation** exercises, and ran **ChAP** chaos experiments to test fallback behavior.

### 📰 Migrating Netflix to GraphQL Safely (Jun 14, 2023)

📄 From the source: In 2022, Netflix migrated iOS/Android from **Falcor** to **GraphQL** with **zero downtime**, using two phases: **Phase 1** shipped a **GraphQL shim** on the Falcor monolith launched via A/B testing (they cite a 1M-user segment; 100% homepage canvas traffic in 6 months). **Phase 2** moved to **federated GraphQL** domain services using **replay testing** (shim vs new **Video API Service**, routed via `@override`, avoiding **PII**) plus **sticky canaries** (baseline vs experiment gateway schemas routed by **Zuul** to validate tails, errors, resources, QoE, and streaming health).

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| GraphQL | Typed API query language where clients specify the response shape, and servers resolve fields from backing systems. |
| GraphQL schema / query / mutation | The type system and operations; queries read, mutations commonly change state (often non-idempotent). |
| Federated GraphQL / gateway | Multiple domain services compose into one API behind a gateway that routes field resolution. |
| Directive / `@override` | Schema annotations that affect federation composition/routing, used to move a field from one service to another. |
| Falcor | Netflix’s earlier internal API framework backing mobile apps before GraphQL (described as a monolithic API layer). |
| Shim service | Transitional adapter layer that implements the new contract on top of the old backend. |
| Video API Service | Netflix’s GraphQL-first implementation of video-domain logic used to replace shim/legacy behavior (as described). |
| Zuul | Netflix’s edge gateway that routes traffic to baseline vs experiment clusters (as described). |
| Migration (validation vs migration) | Prove safety/correctness first, then gradually move traffic with guardrails and rollback. |
| Functional vs non-functional | “Is the data correct?” vs performance/latency/caching/logging and user-experience effects. |
| Idempotent / deterministic | Safe to replay-compare when same inputs and dependency versions yield stable results. |
| Non-idempotent | Time/state dependent operations that break replay parity assumptions. |
| Replay traffic testing / shadow traffic | Clone real traffic to a new path and compare outputs without affecting user-visible responses. |
| Correlation ID | Key used to join baseline and replay responses for “the same request” in offline analysis. |
| Diff / flattened JSON paths | Structured differences represented as nested JSON field paths (useful for debugging mismatches). |
| Normalization (diffing) | Scrub known-irrelevant differences so diffs reflect real regressions. |
| Lineage | Capturing dependency versions/checksums to filter mismatches caused by upstream data drift. |
| Microservices call graph | The service-to-service dependency graph that amplifies migration blast radius. |
| QoE / SLA / KPI | Device quality metrics, service reliability/latency targets, and business outcome metrics. |
| Canary / sticky canary | Controlled real-user rollout; “sticky” pins devices to baseline vs canary to observe lifecycle effects. |
| A/B test (control/experiment) | Population split to compare QoE/KPIs over longer windows and segmented cohorts. |
| Dial / traffic dialing / dynamic property | Runtime-controlled percentage router for gradual rollout and instant rollback. |
| Tail latency | High-percentile latency that often dominates user experience. |
| Resource utilization | CPU/network/memory/disk comparisons between baseline and experiment clusters. |
| PII | Personally identifiable information; explicitly excluded from Netflix’s GraphQL replay tests. |
| Localization | Locale/encoding differences that can show up as “diff noise” during parity checks. |
| Mantis | Netflix stream processor used to sample/capture/replay production traffic (as described). |
| Event stream | Append-only request/response stream used for replay and offline comparison. |
| Apache Iceberg / cold storage | Storage format used to hold large replay datasets for offline diffing/analytics (as described). |
| Basic with ads | Netflix plan tier whose launch added ads systems into playback and required rehearsal testing. |
| Playback manifest | JSON document devices use to start playback, extended with ads metadata in the ads tier. |
| Ads metadata / impression events | Placement and tracking events generated/validated during the ads rehearsal. |
| Keystone stream | Streaming pipeline for replay outputs, fanning out to analytics and processing sinks (as described). |
| Kafka | Log/queue feeding consumers that simulate device playback and trigger events (as described). |
| Elasticsearch | Analytics store used for dashboards to analyze replay outputs (as described). |
| Lumen dashboards | Dashboards used to monitor replay rollout success/error metrics (as described). |
| Region evacuation | Region/data-center traffic shift exercises that create abrupt traffic spikes (as described). |
| ChAP / chaos experiments | Failure injection to validate fallback behavior and resilience under faults (as described). |
| ETL / dual writes | Migration method for some stores: initial load + writing to old+new during cutover. |
| Cleanup | Removing migration-only code/config after successful cutover. |

## TL;DR (5 bullets max)

- **Netflix treated GraphQL migration as “critical traffic migration”** and used a toolkit: replay traffic testing for correctness, sticky canaries and A/B tests for behavior/metrics, and traffic dials for safe rollouts.  
- **Phase 1 (GraphQL shim) used A/B testing** (including a 1M-user experiment) to validate client behavior and QoE while keeping the legacy Falcor backend intact.  
- **Phase 2 (federated GraphQL) used federation routing + replay diffing** to prove field-level parity between shim and new domain services, avoiding PII and non-idempotent fields.  
- **Sticky canaries validated end-to-end user experience** (latency tails, resource usage, QoE, streaming health) by persistently routing the same devices/profiles to baseline vs experiment gateways.  
- **Replay traffic also powered ads launch rehearsal**: replay real playback requests into an isolated environment, ramp to 100% replay, test region-spike scenarios, and run chaos experiments.  

## 1. Prerequisites — concepts you need first

### GraphQL requests vs REST responses

**What it is:** In GraphQL, the client sends a query describing the exact shape it wants. In REST, the server chooses a fixed response shape per endpoint.  
**Why it matters here:** Netflix’s migration compares “the same query” across shim vs new GraphQL services, so query shape stability matters.  
**How it works (tiny example):** A mobile homepage might request:

```graphql
query Home($profileId: ID!) {
  profile(id: $profileId) {
    home {
      hero { id title certificationRating }
    }
  }
}
```

The response shape mirrors the query. Replay tests diff that JSON subtree for parity.

### Idempotency and determinism (why replay works or fails)

**What it is:** A call is idempotent if repeating it with the same inputs doesn’t change results/effects. Determinism means results are stable given identical inputs and dependency versions.  
**Why it matters here:** Netflix’s replay testing relies on “same inputs → same output,” which breaks for time-dependent or state-mutating fields.  
**How it works (tiny example):**

- Idempotent: `certificationRating` for a title (usually) returns the same value.
- Non-idempotent: `playbackSessionStart()` mutation or a `viewCount` field that increments.

Replay testing focuses on idempotent reads and avoids non-idempotent behavior.

### Federated GraphQL and field routing

**What it is:** Multiple services define parts of one schema; a gateway composes them and decides where each field is resolved.  
**Why it matters here:** Netflix needed to “swap” field implementations from shim to new domain services without changing clients.  
**How it works (tiny example):** Both Shim and VideoService define `Video.certificationRating`. With an override, the gateway resolves that field from VideoService for the experiment schema.

### Replay traffic vs canaries vs A/B tests

**What it is:** Three different validation layers:

- Replay: compare outputs without affecting users.
- Canary: send real users to new path; monitor metrics.
- A/B: statistically compare user-level outcomes across populations.

**Why it matters here:** Netflix uses replay for correctness, sticky canaries/A-B for non-functional and business metrics.  
**How it works (tiny example):**

- Replay: fork traffic to new path, don’t affect response returned to device.
- Sticky canary: same device always hits baseline or experiment gateway during the test.
- A/B: compare time-to-render across control vs experiment buckets over weeks.

### Traffic “dials” (gradual ramp + fast rollback)

**What it is:** A dial is a runtime-controlled percentage router based on consistent hashing/sampling.  
**Why it matters here:** After tests pass, Netflix still wants a step-wise ramp with an “instant off switch.”  
**How it works (tiny example):** Compute \(h = hash(deviceId) \bmod 100\). If \(h < p\), route to new path, where \(p\) is the dial percentage set by a dynamic property.

### Privacy boundaries in replay systems (PII)

**What it is:** Replay tools can accidentally exfiltrate sensitive payloads if you record everything.  
**Why it matters here:** Netflix explicitly states they do not replay test PII in their GraphQL replay tool.  
**How it works (tiny example):** A replay pipeline can enforce allow-lists: only replay queries tagged “non-sensitive UI” and redact or drop fields before storing to streams/cold storage.

## 2. The problem

📄 From the source: Netflix wanted to migrate mobile apps from Falcor to GraphQL, then from a shim-backed GraphQL implementation to federated domain-owned GraphQL services, with **zero downtime** and without disrupting hundreds of millions of customers.

The core engineering problems were:

- **Huge blast radius**: client behavior (cache normalization, assumptions) and server behavior changed.
- **Multi-dimensional correctness**: “does the data match?” plus “does the app still feel fast and reliable?”.
- **Hard-to-observe regressions**: some issues show only in tail latency, specific locales, or rare input combinations.
- **Unsafe testability**: you can’t replay non-idempotent operations or validate business metrics with offline diffs.
- **Migration tech debt risk**: shims, dials, and experiments can linger unless intentionally cleaned up.

## 3. The solution at a glance

Netflix’s approach is a layered confidence pipeline: start with replay/shadow validation, then use sticky canaries and A/B tests for real-user behavior, and finally dial traffic in controlled steps.

```mermaid
flowchart LR
  D["Mobile device (iOS/Android)"] --> Z["Zuul (edge gateway)"]

  subgraph G["GraphQL Gateway (federation)"]
    GB["Baseline gateway schema"]
    GE["Experiment gateway schema"]
  end

  Z -->|"sticky-canary / A-B assignment"| GB
  Z -->|"sticky-canary / A-B assignment"| GE

  GB --> S["GraphQL Shim service"]
  GE --> S
  GE --> V["Video API Service (domain-owned)"]

  subgraph RT["Replay testing pipeline"]
    M["Mantis streams (sampled prod requests)"] --> R["Replay tester"]
    R -->|"query against shim"| S
    R -->|"query against video"| V
    R --> C["Diff + report (flattened JSON paths)"]
  end

  subgraph OBS["Metrics + ops validation"]
    Q["QoE / SLAs / KPIs"]:::m
  end

  GB --> Q
  GE --> Q

  classDef m fill:#f5f5f5,stroke:#999,color:#111;
```

## 4. How it works — step by step

We’ll trace one running example end-to-end: **the mobile homepage asks for the “hero” video and its certification rating**, and Netflix wants to move that field’s resolution from the legacy shim to the new Video API service.

💭 Assumption / hypothetical: The query is executed for `profileId = "P123"` and returns a list of videos, each with `id`, `title`, and `certificationRating`.

### Step-by-step flow (migration + validation)

1. **Client sends GraphQL query** to the gateway (after Phase 1, the app speaks GraphQL).
2. **Gateway composes schema** and decides which backend resolves each field.
3. **Baseline schema** routes `certificationRating` to the shim.
4. **Experiment schema** routes `certificationRating` to Video API Service (using `@override` as described).
5. **Replay tester samples a real production request** from a Mantis stream, then executes the query twice:
   - Once against shim implementation
   - Once against Video API implementation
6. **Replay tester diffs responses** and produces flattened JSON-path diffs for engineers to fix.
7. **Sticky canary runs two gateway clusters** (baseline vs experiment) for a persistent set of devices, monitoring latency tails, error rate, resource usage, QoE, and streaming health.
8. If metrics look good, **traffic dialing** gradually increases experiment percentage with fast rollback.
9. After successful migration, **cleanup** removes shim routes, dials, and test code.

### Sequence diagram (request + replay)

```mermaid
sequenceDiagram
  participant Dev as Device
  participant Zuul as Zuul
  participant GwB as GatewayBaseline
  participant GwE as GatewayExperiment
  participant Shim as GraphQLShim
  participant Vid as VideoAPI
  participant Man as Mantis
  participant Rep as ReplayTester

  Dev->>Zuul: GraphQL query Home(profileId=P123)
  Zuul->>GwB: Route control device to baseline
  GwB->>Shim: Resolve certificationRating via shim
  Shim-->>GwB: Response JSON
  GwB-->>Dev: Response JSON

  Man->>Rep: Sampled request event
  Rep->>Shim: Execute same query
  Shim-->>Rep: Shim JSON
  Rep->>Vid: Execute same query
  Vid-->>Rep: Video JSON
  Rep-->>Rep: Diff and report mismatches

  Zuul->>GwE: Route canary device to experiment
  GwE->>Vid: Resolve certificationRating via video
  Vid-->>GwE: Response JSON
  GwE-->>Dev: Response JSON
```

## 5. Deep dive — internals

### GraphQL shim (Phase 1 bridge)

In simple terms: the shim let Netflix ship a GraphQL client quickly while still using the legacy Falcor backend.

📄 From the source: Netflix built a GraphQL shim on top of the monolithic Falcor API so UI engineers could move to GraphQL without waiting for server migration work.

**What it buys you**

- **Decouples client migration from server migration**: clients learn GraphQL, normalization, caching, and performance characteristics early.
- **Limits change surface**: backend logic stays mostly the same at first.

**Why it still needs careful testing**

📄 From the source: A/B test results suggested GraphQL correctness was initially not on par; issues included cache TTLs and flawed client assumptions.

💭 Assumption / hypothetical example: A normalized cache might treat `Video{id}` objects as globally unique. If the legacy system sometimes returns the same `id` with context-dependent fields, normalization can cause “cross-talk” between views unless the schema is designed for it.

### Federated GraphQL gateway + `@override` routing (Phase 2 lever)

In simple terms: federation let Netflix move field implementations from shim to domain services without changing the client query.

📄 From the source: Netflix leaned into federated GraphQL so domain teams own and manage sections of the API, composed into one gateway API.

**How field swapping works conceptually**

The GraphQL gateway composes multiple subgraphs. If multiple services define the same field, federation needs a rule for which one resolves it.

📄 From the source: Netflix used the `@override` directive so the gateway routes a field to the new service.

**Worked example (schema sketch)**

💭 Assumption / hypothetical (schema-like pseudocode for illustration):

- Shim defines:
  - `type Video { certificationRating: String }`
- Video service defines the same field and marks it as override.

Operationally, the gateway can run two schema compositions:

- **Baseline composition**: no override, or override disabled, so shim resolves.
- **Experiment composition**: override enabled, so Video service resolves.

This is powerful because you can validate field-by-field rather than requiring a “big bang” cutover.

### Replay Testing tool (GraphQL migration)

In simple terms: replay testing runs the same query against two implementations and diffs the JSON responses.

📄 From the source: Netflix built a replay tool that samples raw traffic streams from Mantis, replays identical GraphQL queries against the shim and the new Video API service, and compares results.

📄 From the source: They do not replay test PII and use this tool for non-sensitive UI features.

**Key internal design choices (and why)**

- **Sampling**: You rarely need to replay 100% to find many classes of bugs; you need diversity. Sampling from production captures rare locales/devices/input combos.
- **Isolation**: Replay should not affect user-visible output (shadow), and for stateful paths should not mutate state.
- **Comparison semantics**: not all diffs are meaningful. You need rules (normalization + allow-lists + contracts).

**Worked example (toy flattened diff)**

💭 Assumption / hypothetical: baseline vs experiment diff output:

```text
/data/video/tags/0/id: (t1, null)
/data/video/tags/0/displayName: ("Série", "S\\303\\251rie")
```

**Flattened diff format (from the source)**

📄 From the source: They display diffs as flattened JSON nodes, e.g.:

- Missing data: `/data/videos/0/tags/3/id: (81496962, null)`
- Encoding difference: `/data/videos/0/tags/5/displayName: (Série, value: “S\303\251rie”)`

**Where replay gets tricky**

📄 From the source: They saw diffs in localization, date precision, and floating point accuracy.

🧠 Engineering knowledge: In large systems, “the same value” can differ due to:

- Unicode normalization (NFC vs NFD), encoding/escaping differences
- Locale-specific formatting differences
- Floating-point rounding differences across languages/libraries
- Timestamp precision differences (seconds vs milliseconds)

You often need a normalization layer or domain-specific equality rules.

### Replay traffic testing framework (series Part 1)

In simple terms: replay traffic is a general migration pattern, not specific to GraphQL.

📄 From the source: Netflix uses replay traffic to validate correctness, load test, and tune scaling using real production traffic.

📄 From the source: They describe three replay-generation patterns—device-driven, server-driven, and dedicated replay service (often stream-based, e.g., with Mantis)—that trade off isolation, coupling to production code, and device cost.

🧠 Engineering knowledge: A common offline replay pipeline is: stream capture → cold storage → normalize/join/diff → aggregate metrics → triage mismatches. “Lineage” (dependency version/checksum metadata) helps filter mismatches caused by dependency drift.

| Replay pattern | Who generates the replay | Pro | Con |
|---|---|---|---|
| Device-driven | The client sends the request to both old and new paths | Tests the real client path end to end | Costs device CPU, battery, and bandwidth |
| Server-driven | The production service duplicates the request | No client change needed | Replay code is coupled to production code |
| Dedicated replay service | A separate service taps the request stream (e.g., Mantis) | Isolated from production code | Another system to build and run |

```mermaid
flowchart LR
  P["Production requests"] --> OLD["Old path (Falcor)"]
  P -->|"tap / duplicate"| R["Replay service"]
  R --> NEW["New path (GraphQL)"]
  OLD --> C["Capture responses"]
  NEW --> C
  C --> D["Normalize + diff"]
  D --> M["Mismatch metrics + triage"]
```

### Sticky canaries (series Part 2 + GraphQL Phase 2)

In simple terms: sticky canaries validate end-to-end behavior by pinning devices to baseline vs experiment for the test’s duration.

📄 From the source: Netflix ran two instances of the GraphQL gateway, baseline schema routing to shim and experiment schema routing to the new Video API service. Zuul assigned traffic based on device/profile.

**Why pinning matters**

📄 From the source: For features with multi-step lifecycles (e.g., playback), a per-request canary may miss end-to-end regressions.

💭 Assumption / hypothetical: A bug only appears when the same device makes a sequence of calls over minutes (cache warm-up, token refresh, retries). Sticky assignment makes it more likely to reproduce.

**What to monitor (from the source)**

- Median and tail latencies
- Error rates
- Logs
- Resource utilization (CPU/network/memory/disk)
- Device QoE metrics
- Streaming health metrics

**Worked example (sticky assignment + side-by-side metrics)**

💭 Assumption / hypothetical: Assign a device to baseline vs experiment once, and keep it stable:

```text
bucket = hash(deviceId) mod 100
if bucket < 1: experiment
else: baseline
```

Then compare the same KPIs across the pinned device pool:

| Metric | Baseline | Experiment | What you look for |
|---|---:|---:|---|
| p50 latency | 45 ms | 47 ms | small shifts ok |
| p99 latency | 220 ms | 350 ms | tail regressions are scary |
| Error rate | 0.10% | 0.12% | unexpected increases |
| CPU / req | 2.0 ms | 3.5 ms | cost + saturation risk |

**How Netflix ramped experiments (from the source)**

Start small (tiny allocation, ~hour), then increase scope, add multi-region, then 12-hour/day-long tests.

### A/B tests for backend migrations (series Part 2 + GraphQL Phase 1)

In simple terms: A/B tests are for “does the product experience improve or regress,” not “does this JSON match.”

📄 From the source: Netflix used A/B testing in Phase 1 to compare Falcor vs GraphQL at the client level, using a 1 million user segment split across control/experiment.

🧠 Engineering knowledge: A/B tests complement replay tests:

- Replay catches “this field is wrong.”
- A/B catches “users abandon the page because it’s slower” or “play clicks change.”

But A/B tests often don’t tell you *why* (hard diagnosis), as Netflix notes.

**Worked example (what an A/B result “means”)**

💭 Assumption / hypothetical: In a 1M-user test, you observe:

- Control median time-to-render: 420 ms
- Experiment median time-to-render: 470 ms

Even if replay diffs show “data matches,” this \(+50\) ms shift is a product regression signal. You then need deeper debugging tools (field-level tracing, cache hit rates, tail breakdowns) to localize the cause.

### Traffic dialing (series Part 2)

In simple terms: even after validation, you still need a safe, controllable rollout.

📄 From the source: Netflix’s “dial” uses consistent sampling (optionally sticky) and a dynamic runtime knob to adjust rollout percentage instantly.

**Worked example (pseudo)**

```text
bucket = hash(deviceId) mod 100
if bucket < dialPercent:
  route to new gateway or new backend
else:
  route to old
```

The key is the dynamic property: set `dialPercent` from 0 → 1 → 5 → 10 → 25 → 50 → 100 while monitoring, and drop back to 0 if needed.

### Ads launch rehearsal via replay traffic (ads post)

In simple terms: Netflix replayed real playback requests into a safe duplicate environment to validate the ads launch at scale (including ramp to 100% replay and chaos testing).

```mermaid
flowchart LR
  U["Real member playback requests"] --> PROD["Production playback stack"]
  U -->|"replayed copy"| DUP["Duplicate ads-enabled environment"]
  DUP --> OBS["Metrics: errors, latency, capacity"]
  CH["Chaos experiments"] --> DUP
```

💭 Assumption / hypothetical ramp, showing why it is done in steps:

| Step | Replay share | What you learn before going further |
|---|---|---|
| 1 | 1% | Functional bugs, missing fields |
| 2 | 10% | Latency regressions under realistic mix |
| 3 | 50% | Autoscaling and cache warm-up behavior |
| 4 | 100% | Full launch-day capacity, then chaos tests on top |

🧠 Engineering knowledge: Because replayed traffic hits a duplicate environment, failures never reach members, but the load and request mix are real. That is what makes it a rehearsal rather than a synthetic load test.

### Migrating persistent stores (series Part 2)

In simple terms: for stateful systems, Netflix describes an ETL + dual-write + verify + cutover playbook (when the data model allows).

📄 From the source: Their steps: initial ETL load, continuous dual writes (dial-controlled), continuous verification (read both and compare), completeness evaluation (periodic dumps), then cutover and cleanup.

🧠 Engineering knowledge: The hard part is correctness + consistency:

- Dual writes must be idempotent and ordered per entity (to avoid divergence).
- Verification must handle eventual consistency and compare “equivalent” states, not necessarily byte-identical representations.

**Worked example (migration checklist as a table)**

| Step | Purpose | Typical pitfall |
|---|---|---|
| ETL initial load | Seed new store with transformed historical data | missing backfill filters |
| Dual writes | Keep old/new in sync during rollout | write ordering/idempotency bugs |
| Read compare | Detect functional mismatches early | adds latency if done inline |
| Completeness checks | Ensure no entities are missing | drift due to partial writes |
| Cutover + cleanup | Stop writing old store, remove migration code | lingering dual-write tech debt |

## 6. Scaling & performance math

These posts don’t provide full numeric throughput, so we’ll do back-of-envelope sizing to understand the pressure points.

💭 Assumption / hypothetical:

- Mobile homepage GraphQL QPS: 50k queries/s peak globally.
- Average response payload relevant to diffing: 8 KB JSON.
- Replay sampling rate: 0.1% of traffic during validation.

### Replay volume

Replay QPS \(= 50{,}000 \times 0.001 = 50\) q/s.  
Replay bytes/s \(= 50 \times 8\text{ KB} = 400\text{ KB/s}\) per side.  
Two sides (baseline + experiment) \(= 800\text{ KB/s}\) of raw payloads.

Over a day:

- Requests/day \(= 50 \times 86{,}400 \approx 4.3\) million.
- Payload/day \(= 800\text{ KB/s} \times 86{,}400 \approx 69\) GB/day.

This is feasible, but:

- If you sample 1% instead of 0.1%, it becomes ~690 GB/day.
- If payloads are 50 KB, it becomes ~430 GB/day even at 0.1%.

**Real bottleneck (often):** storing and diffing large nested payloads, plus joining/correlating at scale. This is why normalization, lineage filtering, and selective logging matter.

### Sticky canary capacity

💭 Assumption / hypothetical:

- Canary alloc: 0.5% of devices for 2 hours.
- Gateway baseline and experiment both need enough headroom for their assigned share.

If total gateway capacity must handle 50k q/s:

- Experiment load \(= 250\) q/s.
- Baseline load \(= 49{,}750\) q/s.

But sticky canaries often run **two parallel stacks**, so you may need duplicated infra and careful autoscaling for experiment clusters. The real risk is not steady-state QPS, but:

- **Tail latency under load**
- **Resource utilization differences** (CPU/memory) that change cost profiles

### 10x / 100x considerations

- At 10x QPS, replay sampling must usually go down or your offline diff pipeline must scale massively.
- At 100x, you need stronger **sampling strategies** (stratified by locale/device/version), more aggressive **field-level replay**, and likely **stream backpressure controls** (drop policies, quotas) to avoid replay infrastructure impacting production telemetry pipelines.

## 7. Design decisions & alternatives

### Why a shim first vs “big bang” GraphQL

| Approach | Pros | Cons | When to choose |
|---|---|---|---|
| Shim on legacy backend (Netflix Phase 1) | Fast client migration, decouples client/server work, reduces initial backend risk | Shim can become another layer to maintain | When client changes are urgent and backend migration is large |
| Big bang new GraphQL backend | One clean architecture | High risk, hard rollback, long time-to-first-value | When legacy backend is small and you can cut over quickly |

### Replay testing vs synthetic load tests

| Approach | Pros | Cons |
|---|---|---|
| Replay real traffic (Netflix) | Real distributions, rare edge cases, realistic dependencies | Privacy risks, can be expensive, hard for non-idempotent paths |
| Synthetic tests | Safe, controllable, easier to target | Often misses real-world diversity and long-tail behaviors |

### Sticky canaries vs regular canaries vs A/B tests

| Technique | Best for | Weak for |
|---|---|---|
| Regular canary (per-request) | Quick service-level smoke tests | Lifecycle regressions, user-level persistence effects |
| Sticky canary (Netflix) | End-to-end behavior across request lifecycles | Risk of persistent bad experience for assigned users |
| A/B test | Business KPI + QoE comparisons at scale/time | Debugging exact root cause; requires instrumentation discipline |

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| Replay diffs explode due to timestamps/order | Spike in mismatch rate, diff patterns | Engineers chase noise, slowed migration | Add normalization rules, lineage filtering | Treat diff semantics as a product, with tests and allow-lists |
| Replay accidentally includes PII | Privacy alerts, audit logs | Compliance incident | Stop pipeline, purge storage, incident response | Strict allow-lists, redaction at capture, separate sensitive streams |
| Non-idempotent fields replayed | High mismatch variance | False negatives/positives | Exclude fields, redesign tests | Tag fields by idempotency, schema linting |
| Sticky canary harms real users | QoE/KPI anomaly triggers, auto-cancel | User frustration, churn risk | Auto-cancel, roll back, dial down | Start tiny, short duration, strong guardrails |
| Dial misconfigured (too fast) | SLO burn, error spike | Incident | Set dial to 0, revert | Rate limits on dial changes, pre-flight checks |
| Federation routing mistake | Wrong backend serves field | Incorrect data | Roll back schema composition | Contract tests per field + replay validation |
| Stream backpressure (Mantis/Kafka) | Lag metrics increase | Dropped/late replay validation | Reduce sampling, scale consumers | Quotas, shed load, separate clusters for replay |
| Chaos tests mis-scoped | Unexpected real impact | Incident | Abort experiments | Hard isolation boundaries, CHAP guardrails |

## 9. Critical evaluation

- **Strength:** Netflix combines complementary confidence tools: replay (correctness), sticky canaries (end-to-end behavior), A/B (business outcomes), and dials (safe rollout control).  
- **Weakness:** Replay correctness depends on defining “equality” well. The posts highlight real ambiguity (e.g., `null` vs empty array). Without a contract, teams can get stuck debating diffs.  
- **Hidden assumption:** For replay, “same request” must be reproducible. In practice, auth context, geo, plan, and dependency versions all shape results, so capturing/rehydrating context is critical (lineage helps, but only partially).  
- **Operational cost:** Running parallel gateways/clusters (baseline + experiment) and replay pipelines is expensive and demands strong observability and privacy controls.  
- **Improvement idea:** Encode idempotency/PII classification as schema metadata and enforce it automatically in replay tooling, so unsafe fields/queries can’t be replayed by accident (Netflix notes this would be valuable).  

## 10. Interview angle (Staff / Principal)

How to present this in an interview: “I’ll migrate a critical API without downtime by separating correctness validation from behavioral validation, using replay diffing plus canary experiments, then dialing traffic with instant rollback.”

### Follow-up questions (with answers)

**Q1: Why can’t replay testing replace A/B testing?**  
**Answer:** Replay validates functional parity for idempotent outputs. It doesn’t tell you if caching behavior, logging, or user interactions changed, and it can’t measure business KPIs. A/B tests and sticky canaries measure real-user outcomes.

**Q2: How do you prevent replay from causing side effects?**  
**Answer:** Use shadow paths that don’t write state, isolate replay environments, and enforce allow-lists for safe operations. For stateful systems, either block mutations or build a replay mode that routes writes to a sandboxed store.

**Q3: How do you handle “diff noise”?**  
**Answer:** Normalize known-different fields (timestamps, ordering), use lineage checksums to filter dependency drift, and define contract-level equivalence rules (e.g., treat empty vs null as equivalent only if clients handle both).

**Q4: Why is sticky canary better than per-request canary for some features?**  
**Answer:** Sticky canaries preserve user/device assignment so you can observe multi-step lifecycles (cache warmup, retries, playback sequences) and user-level effects that random sampling can miss.

**Q5: What’s your rollback plan?**  
**Answer:** Keep baseline path intact, use a dial to instantly route traffic back, and design migrations so schema/routing changes are reversible. Auto-cancel canaries on impact signals.

**Q6: How would you extend this to a database migration?**  
**Answer:** Use ETL initial load, dual writes with per-entity stickiness, read-compare verification, periodic dump comparisons for completeness, then cut over and remove dual-write logic.

### Common mistakes

- Treating replay mismatches as “bugs” without defining correctness semantics.
- Replaying non-idempotent operations and drawing wrong conclusions.
- Running sticky canaries too large or too long without auto-cancel guardrails.
- Forgetting cleanup, leaving permanent shims/dials that become tech debt.

## 11. Key insights & reusable patterns

- **Layer confidence tools by what they measure**: replay for correctness, canaries for performance/reliability, A/B for product outcomes.  
- **Make routing reversible**: schema composition toggles + dials turn dangerous migrations into incremental ones.  
- **Treat diffing as an engineering system**: normalization, lineage, and equivalence rules are first-class.  
- **Protect privacy by construction**: the replay pipeline must prevent sensitive data from entering storage/analysis paths.  
- **Use real traffic when realism matters**: ads launch rehearsal shows replay’s value for scale + operational readiness.  

## 12. Common misconceptions

- “If replay matches, we’re done.” (No, you still need latency/QoE/KPI validation.)  
- “Canaries are always safe.” (Sticky canaries can persist bad experience; you need auto-cancel and tiny starts.)  
- “GraphQL migrations are mainly schema work.” (Client caches, normalization, and assumptions can be the hardest part.)  
- “Null vs empty is just a trivial difference.” (Clients can behave differently; semantics must be explicit.)  

## 13. Revision cheat sheet

- **Replay testing**: clone prod traffic → execute old + new → normalize + lineage → diff → fix mismatches.  
- **Sticky canary**: pin devices to baseline vs canary clusters → monitor QoE, tail latency, errors, resources → auto-cancel on impact.  
- **A/B test**: split population → compare KPIs/QoE over longer windows → diagnose with additional instrumentation.  
- **Dial**: consistent sampling + runtime knob → step-wise ramp + instant rollback.  
- **Cleanup**: remove shims/dials/tests after cutover.  

## 14. Self-test questions

<details><summary>1) Why is idempotency a key criterion for replay testing?</summary>
Replay assumes the same inputs should produce the same output/effect. Non-idempotent/time/state-dependent operations create expected differences that look like regressions.</details>

<details><summary>2) What problem do sticky canaries solve vs per-request canaries?</summary>
They keep devices/profiles pinned to baseline vs experiment, making it possible to observe lifecycle and tail issues that random sampling can miss.</details>

<details><summary>3) Name two sources of replay diff noise and one mitigation for each.</summary>
Timestamps/ordering → normalization. Dependency drift → lineage/version metadata and filtering.</details>

<details><summary>4) Why did Netflix use a GraphQL shim instead of migrating the whole backend at once?</summary>
It let clients adopt GraphQL quickly while deferring backend re-architecture, reducing coupling and risk.</details>

<details><summary>5) What makes “correctness” ambiguous in API migrations?</summary>
Different but acceptable outputs exist (e.g., `null` vs empty array). Correctness must be defined as a client-facing contract, not byte equality.</details>

## ✅ Source coverage map

| Source section / point | What it says (1 line) | Where covered in this note |
|---|---|---|
| GraphQL post: context | Zero-downtime iOS/Android Falcor → GraphQL migration | 📰 GraphQL section; §2 |
| GraphQL post: Phase 1 | GraphQL shim on Falcor launched via A/B testing (1M users), 6-month 100% rollout | 📰 GraphQL section; §5 shim; §5 A/B |
| GraphQL post: test strategy | Functional vs non-functional + idempotency decides replay vs metrics-based tests | 📰 GraphQL section; §1; §5 replay/A-B |
| GraphQL post: Phase 2 replay | Replay shim vs new Video API Service, diff responses, avoid PII | 📰 GraphQL section; §5 replay tool |
| GraphQL post: federation routing | Use federation composition and `@override` to route fields to new service | 📰 GraphQL section; §5 federation |
| GraphQL post: Phase 2 canary | Sticky canary baseline vs experiment gateway schemas, routed by Zuul | 📰 GraphQL section; §5 sticky canaries |
| Part 1: phases + metrics | Validation vs migration phases, monitor QoE/SLAs/KPIs | 📰 Part 1; §2 |
| Part 1: replay concept | Clone production traffic to a new path for safe correctness + scale testing | 📰 Part 1; §5 replay framework |
| Part 1: replay generation | Device-driven vs server-driven vs dedicated replay service and tradeoffs | 📰 Part 1; §5 replay framework |
| Part 1: offline diffing | Cold storage (e.g., Iceberg), normalization, and lineage to reduce noise | 📰 Part 1; §5 replay framework |
| Part 1: stateful caution | Stateful replay needs isolated stores + state parity checks | 📰 Part 1; §5 persistent stores |
| Part 2: sticky canaries | Pin devices to detect lifecycle/tail regressions, mitigate risk with auto-cancel | 📰 Part 2; §5 sticky canaries |
| Part 2: A/B tests | Longer, cohort-targeted experiments to catch QoE/KPI impact | 📰 Part 2; §5 A/B tests |
| Part 2: dials | Runtime-controlled rollout percentage with consistent sampling + fast rollback | 📰 Part 2; §5 dials |
| Part 2: store migration | ETL + dual writes + verification + cutover + cleanup | 📰 Part 2; §5 persistent stores |
| Ads post: goal | Rehearse Basic-with-ads launch with realistic traffic and spikes | 📰 Ads; §5 ads rehearsal |
| Ads post: pipeline | Mantis capture/replay into duplicate env, outputs to Keystone/Kafka/ES | 📰 Ads; §5 ads rehearsal |
| Ads post: rollout + resilience | Ramp to 100% replay (24/7), region evacuation spikes, ChAP chaos tests | 📰 Ads; §8 |

## References

- Netflix TechBlog — Migrating Netflix to GraphQL Safely (Jun 14, 2023): [source](https://netflixtechblog.com/migrating-netflix-to-graphql-safely-8e1e4d4f1e72)
- Netflix TechBlog — Migrating Critical Traffic At Scale with No Downtime — Part 1 (May 4, 2023): [source](https://netflixtechblog.com/migrating-critical-traffic-at-scale-with-no-downtime-part-1-ba1c7a1c7835)
- Netflix TechBlog — Migrating Critical Traffic At Scale with No Downtime — Part 2 (May 23, 2023): [source](https://netflixtechblog.com/migrating-critical-traffic-at-scale-with-no-downtime-part-2-4b1c8c7155c1)
- Netflix TechBlog — Ensuring the Successful Launch of Ads on Netflix (Jun 1, 2023): [source](https://netflixtechblog.com/ensuring-the-successful-launch-of-ads-on-netflix-f99490fdf1ba)
