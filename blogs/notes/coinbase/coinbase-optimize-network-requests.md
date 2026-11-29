# Boosting App Performance: Strategies to Optimize Network Requests — Explained

> **Source:** [Boosting App Performance: Strategies to Optimize Network Requests](https://www.coinbase.com/en-in/blog/boosting-app-performance-strategies-to-optimize-network-requests) · Coinbase · Dec 18, 2024
> **Concept:** 09-scalability-performance-and-reliability
> **Related sources used:** none
> **Access notes:** Source text was provided from a local cache (no web fetch). Images were not captured, so diagrams are recreated from the text. The cached text included an unrelated trailing “TL;DR” snippet about a different workflow; it was treated as a teaser and ignored.
> **Reading time:** ~55 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

📄 From the source: Coinbase operates a crypto trading platform where traffic can spike suddenly (for example, during rapid price movement). Those spikes can strain systems, so Coinbase must handle peak load without hurting availability or performance.

📄 From the source: Coinbase already uses several baseline scalability measures:
- Auto-scaling policies for database resources (scale with demand).
- Caching across APIs and frontends using a CDN (reduce load times, reduce server load).
- Load testing (find bottlenecks before users see them).

📄 From the source: But even with those, Coinbase found they also need to continually optimize **network request patterns** in web and mobile apps. The goal is to minimize **unnecessary** requests (not “all requests”), reduce redundant API calls, and improve end-to-end efficiency.

📄 From the source: Why does “number of network requests” matter?
- For end users: fewer requests often means faster loads and faster transaction flows, less data transfer (helpful on lower-end devices), and a smoother experience.
- For Coinbase: fewer unnecessary requests means less server load, easier scaling, and lower infrastructure cost.

📄 From the source: Coinbase’s client data layer uses **Relay + GraphQL**. A client makes a single GraphQL request that is resolved by multiple **resolvers** (functions that fetch/aggregate data by calling other services). That single client request can generate **anywhere between 1 and 100+ upstream requests**, depending on the data requested.

📄 From the source: Coinbase decided to pay close attention to how many requests the client makes during:
- cold start (app launches),
- initial page/screen load,
- critical user journeys (CUJs).

📄 From the source: This work started as part of a load-testing workstream focused on high-traffic events, but Coinbase found they could improve request patterns even outside peak traffic.

📄 From the source: Coinbase grouped improvements into three themes:
1. Limiting over-fetching.
2. High traffic optimization.
3. Establishing guardrails.

📄 From the source: Theme 1, limiting over-fetching, starts with auditing request patterns regularly (and especially when adding new code). They call out common over-fetching causes:
- inefficient API design,
- polling,
- requesting unnecessary data (missed caching/eligibility/pagination opportunities),
- deprecated code that still runs.

📄 From the source: For inefficient API design, Coinbase describes an “asset lists and portfolio details” case. Different product surfaces need asset lists in different contexts (tradable, sendable, owned). Data comes from multiple services and is aggregated in GraphQL.

📄 From the source: Example: showing a detailed portfolio can require **2–3 services**:
- Service 1: asset metadata (name, price, image, etc).
- Service 2: list of assets owned by the user.
- Service 3: balances for owned assets.

📄 From the source: Coinbase labels this an **N+1 query problem**. Even if it feels like “many small requests are faster than one complex one”, that is “rarely the case” because each request often maps to database work and consumes server resources. Coinbase audited critical user journeys and tier-0 services and, in some cases, reduced request counts by **almost 90%** by fixing N+1.

📄 From the source: The solutions they list include:
- updating APIs to accept multiple parameters in one request,
- using data loaders in resolvers,
- adding pagination.

📄 From the source: Polling is another over-fetching pitfall. Polling can be an easy way to reflect changes, but wrong polling patterns waste infrastructure—especially when data changes infrequently. Coinbase highlights two things to be mindful of:
- polling frequency,
- unsubscribing polling when the user leaves a screen.

📄 From the source: Coinbase’s mobile app uses React Native, where screens in navigation stacks can remain mounted even after you navigate deeper. That means a poller from an older screen can keep running unless explicitly cleared when the screen is not focused.

📄 From the source: They give a concrete example: the “Home” screen polls up-to-date balance every **2 seconds**, and each poll triggers **40 upstream requests**. A user navigates from Home → View Accounts → View credit card balance and stays on the last screen for **1 minute**. If the Home screen poller isn’t unsubscribed, it continues polling in the background, producing **1200 upstream requests per minute** in that session—requests that are “unnecessary and easily avoidable”.

📄 From the source: Coinbase recommends challenging whether polling is needed at all by asking:
- how long users stay on the screen (maybe they won’t notice frequent updates),
- what the infra impact is (extra requests during peak times),
- whether UX benefits justify that cost,
- whether alternatives exist (subscriptions, webhooks, WebSockets, push notifications, event-driven updates).

📄 From the source: Coinbase also calls out “requesting unnecessary data”. If you’re not careful, you fetch data that could be cached more efficiently or isn’t relevant for a user type. They list practical strategies:
- choose good TTLs,
- set GraphQL fetch policies/directives,
- cache at the edge with CDNs,
- cache common models (asset info, user info) on the client,
- add eligibility checks,
- memoize React components.

📄 From the source: They give examples:
- If a feature is only for UK users, check the user’s country before fetching. GraphQL directives like `@skip` and `@include` can request fields conditionally.
- Profile info like name/country/native currency changes infrequently; fetching it on all screens is wasteful—use better caching/storage.
- Asset lists can be large (they mention ~300 assets). Usually you don’t need all at once; use pagination to avoid fetching everything.

📄 From the source: Deprecated code cleanup matters too. Coinbase uses static code analyzers to find unused modules, low-traffic experiences, and resolved A/B tests, to remove dead code quickly. They highlight that after an A/B test ends, the unused path’s code must be removed—otherwise data may be fetched for both sides of the experiment and duplicate lookups.

📄 From the source: Theme 2, high traffic optimization: Coinbase must ensure the app stays usable during major price moves. They built a system that **predicts traffic surge**, monitors health of critical services/databases, and triggers optimizations. The goal: dynamically reduce **non-critical** client traffic using a **configuration service API** to relieve backend load.

📄 From the source: The optimizations they list include:
- turning off preloading (optimistic fetching),
- increasing client-side cache TTL,
- making retry logic on error screens less aggressive,
- disabling non-critical features (like promotions),
- launching “lite” versions of features.

📄 From the source: With these, they achieved about **64% reduction in requests during high traffic**.

📄 From the source: Theme 3, guardrails: Coinbase wants to detect request-pattern regressions early and involve the right teams to fix them. Guardrails detect request anti-patterns in multiple places:
1. client → gateway,
2. GraphQL → individual services,
3. traffic to critical services, grouped by client queries and platforms.

📄 From the source: They also add metrics to fill observability gaps.
- Example: request regression debugging was hard because app versions were missing from key GraphQL metrics; adding app version let them spot regressions in newer versions early (before production rollout).
- Example: measure cached percentage per GraphQL operation on the client; this helps identify more aggressive caching opportunities.

📄 From the source: For monitoring, Coinbase uses anomaly detection + threshold monitoring. They monitor:
- number of requests on app initialization,
- number of requests per critical user journey,
- number of requests per screen.

📄 From the source: They describe catching a regression: a new field (still in development) was added to a critical query without proper A/B gating, causing **20+ additional upstream fetches for all users per query**. A monitor tracking “requests per screen” caught it during development. The team fixed gating on the client and also optimized service call patterns to prevent the 20+ upstream requests.

📄 From the source: Results and lessons:
- Since starting early in the year (2024), they reduced requests by **64% during high traffic**, **30% on app initialization**, and **40% across critical user journeys** that make up **20% traffic to critical services**, without compromising user experience/quality.
- They emphasize continuous assessment from feature conception to deployment, challenging request counts, regular code cleanup, monitoring CUJ patterns for regressions, and ensuring traffic is justified to avoid unnecessary scaling.
- Knowledge sharing and automation (code editors, PR checks, AI code reviewers) help sustain improvements.

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| Relay | A GraphQL client framework (commonly used with React) that manages queries, caching, and normalized client state; Coinbase uses it as part of the client data layer. |
| GraphQL | An API query language where clients request exactly the fields they need; a single GraphQL operation can fan out into many backend calls via resolvers. |
| Gateway | The entry layer that receives client requests and routes them to backend systems (here, into the GraphQL layer). |
| Resolver | A server-side function that computes a GraphQL field by fetching data from upstream services (often making network + database calls). |
| Upstream request | A request that GraphQL/resolvers make to another service (or storage layer) while fulfilling a client query. |
| Cold start | The first app launch after the app/process is not already running, typically the most expensive startup path for requests and data loading. |
| Critical user journey (CUJ) | A high-value flow (like “view portfolio” or “place trade”) where regressions have direct business/customer impact. |
| Over-fetching | Making extra requests or fetching data that isn’t needed for the current user/screen/flow (wasted latency and infra). |
| N+1 query problem | A pattern where one “parent” fetch leads to many “child” fetches (e.g., fetch list of assets, then fetch balance per asset), multiplying requests. |
| DataLoader (data loaders on resolvers) | A batching + caching helper used in GraphQL resolvers to combine many per-item fetches into fewer bulk calls. |
| Pagination | Splitting “large list” fetches into pages (e.g., 20 items at a time) to reduce payload sizes and avoid loading rarely-needed items. |
| Polling | Periodically re-fetching data on a timer to stay up to date; easy to implement but can generate high sustained request load. |
| Unsubscribing polling | Stopping a poller when a screen is no longer active to avoid background requests that don’t improve user experience. |
| React Native navigation stack | A UI navigation structure where prior screens can remain mounted in memory; background effects (like pollers) may keep running. |
| Screen focus | The “currently visible” state; using focus/blur events to start/stop side effects like polling. |
| TTL (Time to Live) | How long cached data is considered valid before it must be refreshed; increasing TTL reduces requests but can increase staleness risk. |
| Fetch policy | A GraphQL/client cache rule such as “cache-first” vs “network-only”; affects when requests are sent. |
| GraphQL directive | A query annotation that conditionally includes/excludes fields (e.g., `@skip`, `@include`) to avoid fetching irrelevant data. |
| CDN (edge cache) | A distributed caching layer close to users that can serve cached responses and reduce load on origin services. |
| Client-side cache | Data cached on the device/browser (often normalized) to reuse across screens without refetching. |
| Eligibility check | A gate (for example, “user country is UK”) that prevents requesting data/features users cannot use. |
| Memoization | Reusing previous computed values (e.g., React component results) to avoid redundant work and sometimes redundant fetches. |
| Deprecated / dead code | Code paths no longer used (including ended A/B tests) that can still trigger backend calls unless removed. |
| Static code analyzer | Tooling that scans code to detect unused modules, low-traffic paths, or other cleanup opportunities. |
| A/B test | A controlled experiment with two (or more) variants; if both variants fetch data, you may duplicate lookups unless carefully gated. |
| Tier 0 service | A “most critical” service whose reliability/performance is essential for core platform operation (term used conceptually in many orgs; Coinbase uses “tier 0” to mean critical). |
| Load testing | Simulating traffic (including peak scenarios) to find bottlenecks and regressions before users experience them. |
| Auto-scaling policy | Rules that add/remove capacity (e.g., database or compute) based on load metrics to prevent overload. |
| Configuration service API | A service that clients call to get feature flags/parameters (like TTLs, preloading toggles) so behavior can change quickly during high traffic. |
| Optimistic fetching (preloading) | Preloading data “just in case” a user navigates there; helpful for UX but can waste requests during peak load. |
| Retry logic | Client behavior after errors (how quickly/how often it retries); aggressive retries can amplify outages by increasing load. |
| Lite version | A reduced-feature variant designed to use fewer requests/resources while preserving core usability. |
| Anomaly detection | Monitoring that flags “this metric is behaving unusually” compared to historical patterns. |
| Threshold monitoring | Monitoring that triggers when a metric crosses a fixed limit (e.g., “requests per screen > N”). |
| Request regression | A change that increases requests (or upstream fanout) unexpectedly, often due to new fields/features. |
| Cached percentage per operation | A metric: for a given GraphQL operation, what fraction of data was served from cache; helps target caching improvements. |
| App version dimension | Adding the app version as a metric label so regressions can be tied to a specific release before broad rollout. |
| WebSockets | A persistent connection for server-to-client pushes; an alternative to polling for near-real-time updates. |
| Push notifications | A mechanism to notify clients of changes without polling; not always suitable for in-app real-time data but useful for some events. |
| Event-driven updates | A pattern where changes emit events that propagate to interested consumers (often enabling push/subscription models). |

## TL;DR (5 bullets max)

- **A single GraphQL request can fan out into 1–100+ upstream requests**, so request-count regressions can appear “invisible” unless measured explicitly.  
- **Fix over-fetching first**: eliminate N+1 patterns (batching/DataLoader), reduce polling, add eligibility checks, cache correctly, and paginate large lists.  
- **During traffic surges, dynamically reduce non-critical client traffic** via config-controlled toggles (turn off preloading, raise TTLs, soften retries, disable promotions, ship “lite” UX).  
- **Guardrails + metrics prevent regressions**: monitor requests per init/CUJ/screen, add dimensions like app version, and track cache hit percentage per GraphQL operation.  
- **Coinbase reports reductions**: ~64% fewer requests during high traffic, ~30% fewer on initialization, ~40% fewer across CUJs (covering ~20% of traffic to critical services).  

## 1. Prerequisites — concepts you need first

### GraphQL request fanout (one request → many calls)
**What it is:** A GraphQL server resolves fields by running resolvers. One client query can trigger many resolver calls, each calling upstream services.  
**Why it matters here:** Coinbase says one client request can generate **1–100+ upstream requests**—that multiplier is where “request optimization” lives.  
**How it works (tiny example):** If `portfolio { assets { price balance } }` returns 30 assets and each `balance` resolver makes 1 RPC, that’s ~30 upstream calls just for balances unless you batch them.

### Resolvers as “join code” (and why they create N+1)
**What it is:** A resolver is glue code that fetches the data for a field, often joining data across services.  
**Why it matters here:** Coinbase’s portfolio example aggregates asset metadata + ownership list + balances; naive resolvers lead to “fetch list, then fetch per item”.  
**How it works (tiny example):** Resolver `assetsOwned(user)` returns IDs `[A,B,C]`. Resolver `balance(assetId)` runs 3 times (A, B, C) unless you batch.

### The N+1 query problem and batching
**What it is:** N+1 is “one query to fetch N items, plus N queries to fetch details per item”.  
**Why it matters here:** Coinbase reports fixing N+1 reduced request counts by **almost 90%** in some cases.  
**How it works (tiny example):**
- Bad: `GET /balances?asset=A`, `...B`, `...C` (3 calls)  
- Better: `GET /balances?asset=A,B,C` (1 call), or a batch RPC.

### Client caching + TTL (speed vs staleness)
**What it is:** Reusing previously fetched data instead of hitting the network; TTL controls how long data stays valid.  
**Why it matters here:** Coinbase increases TTL in high traffic and wants higher cached percentage per operation.  
**How it works (tiny example):** If asset metadata TTL = 24h, then “asset name + icon” can be reused across many screens without refetching.

### Polling vs push updates (and “unsubscribe”)
**What it is:** Polling pulls updates repeatedly; push updates deliver changes when they happen (WebSockets, subscriptions).  
**Why it matters here:** Coinbase shows polling can produce **1200 upstream requests/min** if left running on an unfocused screen.  
**How it works (tiny example):** Poll every 2s → 30 polls/min. If each poll triggers 40 upstream calls, that’s \(30 \times 40 = 1200\) upstream calls/min.

### Feature gating with directives and eligibility checks
**What it is:** “Feature gating” means you only fetch (and compute) data for users who can actually see/use the feature (country eligibility, experiment cohort, rollout percentage). In GraphQL this is often done by conditionally including fields/fragments.  
**Why it matters here:** Coinbase’s point is not just “save bandwidth”. If a field is ungated, it can trigger resolver fanout (multiple upstream calls) for *every* user, creating unnecessary load and regressions in request counts. Their concrete example is country-based (UK-only).  
**How it works (tiny example):**
- 💭 Assumption / hypothetical: Field `ukTaxSummary` triggers 8 upstream calls to assemble. Only UK users should see it.
- If you fetch it for everyone, every screen load pays that cost.
- If you gate it, non-UK users skip the entire subtree (no resolver work, no upstream calls).

Example query shape (conceptually):
- `ukTaxSummary @include(if: $isUK)` (or `@skip(if: $isNotUK)`), where `$isUK` is derived from cached user profile.

Quick math: if 90% of users are non-UK, gating avoids \(\approx 0.9 \times 8 = 7.2\) upstream calls *per screen load* on average for this one field alone.

## 2. The problem

📄 From the source: Coinbase needs systems that remain available and fast during sudden crypto market moves that cause traffic surges.

📄 From the source: Even with auto-scaling, CDN caching, and load testing, a big source of load is **unnecessary network requests from clients**:
- They increase user latency (more round trips, more bytes).
- They multiply backend work (each upstream request may create DB work).
- They force scaling earlier, increasing cost.

📄 From the source: Coinbase’s architecture makes the request multiplier explicit:
- Client sends GraphQL query.
- GraphQL resolves via resolvers.
- Resolvers fan out into 1–100+ upstream requests.

The core engineering problem is to prevent request count from growing accidentally as features evolve—especially on cold start, initial loads, and CUJs—while still delivering correct, fresh-enough data.

## 3. The solution at a glance

```mermaid
flowchart TD
  C["Client app (web/mobile)"] -->|"GraphQL operation"| G["Gateway"]
  G --> Q["GraphQL server"]

  Q --> R1["Resolver: portfolio summary"]
  Q --> R2["Resolver: asset list"]
  Q --> R3["Resolver: user profile"]

  R1 -->|"1..100+ upstream calls"| S1["Service: asset metadata"]
  R1 --> S2["Service: owned assets"]
  R1 --> S3["Service: balances"]

  S1 --> DB1["Storage / DB"]
  S2 --> DB2["Storage / DB"]
  S3 --> DB3["Storage / DB"]

  C <-->|"cache reads/writes (TTL)"| CC["Client cache (Relay)"]
  S1 <-->|"cache at edge (CDN)"| CDN["CDN / edge cache"]

  C --> CFG["Config service API"]
  CFG -->|"toggles during surge"| C
```

One-paragraph summary: Coinbase reduces unnecessary requests by (1) fixing over-fetching (N+1, polling, unnecessary data, dead code), (2) dynamically reducing non-critical client traffic during surges through config-driven behavior changes, and (3) adding guardrails and metrics so regressions are detected early (before impacting customers).

## 4. How it works — step by step

### Running example: “Home → Portfolio summary” on mobile

💭 Assumption / hypothetical: The home screen shows (a) top assets with prices and (b) your balances, and it refreshes “balance-ish” data frequently.

#### Step-by-step request flow (normal traffic)

1. Client cold-starts and renders the Home screen.
2. Client issues one GraphQL operation, e.g. `HomePortfolioQuery`.
3. GraphQL runs resolvers that aggregate data across services:
   - asset metadata (names, icons, latest prices),
   - user-owned asset IDs,
   - balances for those asset IDs.
4. Without batching, balances can become an N+1 fanout (per-asset calls).
5. With batching (API that accepts multiple parameters + DataLoader), the resolver converts per-asset calls into a small number of bulk calls.
6. Client stores long-lived data (asset metadata, user profile) in cache with a TTL policy.
7. If the Home screen includes a poller, it should start only when focused and stop on blur (unsubscribe) to avoid background load.

#### Step-by-step request flow (high traffic / surge mode)

📄 From the source: When Coinbase predicts a surge and observes stress on critical services/DBs, clients fetch configuration from a config service and reduce non-critical traffic.

8. Client calls the configuration service API.
9. Config instructs the client to:
   - disable preloading (optimistic fetching),
   - increase TTLs (reduce refresh frequency),
   - reduce retry aggressiveness,
   - disable promotions or non-critical features,
   - use lite variants.
10. Client behavior changes reduce total requests while preserving core usability.

```mermaid
sequenceDiagram
  participant U as User
  participant A as App (client)
  participant C as Config service
  participant G as Gateway
  participant Q as GraphQL
  participant M as Asset svc
  participant O as Owned-assets svc
  participant B as Balances svc

  U->>A: Open app (cold start)
  A->>C: Fetch config for traffic mode
  C-->>A: Mode=normal or surge, TTLs, toggles

  A->>G: HomePortfolioQuery
  G->>Q: Forward GraphQL operation
  Q->>M: Fetch asset metadata (cached if possible)
  Q->>O: Fetch owned asset IDs
  Q->>B: Fetch balances (batched)
  M-->>Q: Asset info
  O-->>Q: Owned IDs
  B-->>Q: Balances
  Q-->>G: GraphQL response
  G-->>A: Response payload
  A-->>U: Render Home screen

  Note over A: If Home uses polling,\nstop polling when screen loses focus
```

## 5. Deep dive — internals

### 5.1 Where the requests multiply: GraphQL + resolver fanout

In simple terms: GraphQL helps clients ask for exactly what they need, but each requested field can trigger server work; if you’re not careful, one “nice” query becomes dozens of upstream calls.

📄 From the source: Coinbase explicitly calls out that one client request can generate **1–100+ upstream requests**.

**What “100+ upstream requests” usually means in practice (mechanism):**  
🧠 Engineering knowledge: The common causes are:
- N+1 patterns (per-item lookups inside a resolver loop).
- Missing batching at the service boundary (APIs that only accept one ID at a time).
- Fragmented schemas (fields resolved by different services with no shared cache).
- Duplicate subtrees requested by multiple components/screens.

**Worked micro-example (N+1 in a resolver loop):**

| Step | Action | Upstream calls |
|---|---|---:|
| 1 | Fetch owned asset IDs (N assets) | 1 |
| 2 | For each asset ID, fetch balance | N |
| 3 | Fetch asset metadata for N assets | N (or 1 if bulk) |

If \(N = 30\), naive approach: \(1 + 30 + 30 = 61\) upstream calls. With bulk endpoints + batching: \(1 + 1 + 1 = 3\).

### 5.2 Limiting over-fetching (theme 1)

In simple terms: Most request bloat comes from a handful of recurring anti-patterns—fixing them yields big wins without changing user-visible features.

#### 5.2.1 Inefficient API design → N+1 at the service boundary

In simple terms: If your upstream API only supports “one ID per request”, GraphQL often ends up calling it once per item, creating N+1.

📄 From the source: Coinbase’s portfolio example needs **2–3 services** (asset info, owned assets, balances). They call out this can become an N+1 problem and report reducing requests by **almost 90%** in some cases after audits.

**How the fixes map to mechanics:**
- 📄 From the source: “Update APIs to accept multiple parameters in one request.”  
  🧠 Engineering knowledge: This transforms per-item lookups into one bulk request, reducing connection overhead and DB query overhead.
- 📄 From the source: “Use data loaders on resolvers.”  
  🧠 Engineering knowledge: DataLoader batches and deduplicates resolver fetches per request, so repeated lookups for the same ID are cached and multiple IDs are fetched together.
- 📄 From the source: “Add pagination support.”  
  🧠 Engineering knowledge: It prevents large list operations from loading everything eagerly, shrinking both payload size and downstream computation.

```mermaid
flowchart LR
  subgraph Bad["Bad: N+1 balance fetch"]
    Q1["GraphQL resolver: portfolio"] --> L1["owned asset IDs = [A,B,C,...]"]
    L1 -->|"loop"| BA1["GET balance(A)"]
    L1 -->|"loop"| BB1["GET balance(B)"]
    L1 -->|"loop"| BC1["GET balance(C)"]
  end

  subgraph Good["Good: batch + DataLoader"]
    Q2["GraphQL resolver: portfolio"] --> L2["owned asset IDs = [A,B,C,...]"]
    L2 -->|"one call"| BULK["GET balances?asset=A,B,C,..."]
  end
```

#### 5.2.2 Polling: when “simple” becomes expensive

In simple terms: Polling is easy to implement, but the cost is “requests per minute forever”; it’s especially bad when screens stay mounted and pollers keep running in the background.

📄 From the source: Coinbase’s concrete example:
- Poll every **2 seconds**.
- **40 upstream requests** per poll.
- User stays on a different screen for **1 minute**.
- Result: **1200 upstream requests per minute** if the Home poller isn’t unsubscribed.

**Re-deriving the number (to build intuition):**
- Polls per minute \(= 60 / 2 = 30\)
- Upstream per minute \(= 30 \times 40 = 1200\)

**Why React Native navigation makes this worse:**  
📄 From the source: older screens remain mounted as you go deeper, so background effects keep running unless explicitly cleared on “not focused”.

**Practical pattern (focus-scoped polling):**

| Event | Action |
|---|---|
| Screen gains focus | Start poll timer |
| Screen loses focus | Stop timer, cancel in-flight request |
| App backgrounded | Stop timer or increase interval dramatically |

🧠 Engineering knowledge: Beyond unsubscribing, “challenge the need for polling” by considering push/subscription models for truly real-time requirements, or opportunistic refresh (refresh on screen entry, pull-to-refresh, refresh on app foreground).

#### 5.2.3 Requesting unnecessary data (cache, directives, eligibility, pagination)

In simple terms: A lot of “extra requests” happen because we fetch data for users who won’t use it, or we refetch data that’s stable and can be cached.

📄 From the source: Coinbase’s strategy list:
- set appropriate TTLs,
- define fetch policies and directives,
- cache at the edge (CDN),
- cache common models on client,
- add eligibility checks,
- memoize React components.

**Worked example: conditional field fetch using directives**

💭 Assumption / hypothetical: A `promoBanner` field requires 5 upstream calls to assemble personalized promotions.

- Without gating: all users incur that cost.
- With gating: only eligible cohort users fetch it.

```mermaid
flowchart TD
  A["Client query: HomePortfolioQuery"] --> B["GraphQL"]
  B --> C1["Resolve core portfolio fields"]
  B -->|"only if eligible"| C2["Resolve promoBanner"]
  C2 --> S["Promo services (multiple calls)"]
```

📄 From the source: Their concrete eligibility example is country-based (UK-only). They mention GraphQL directives `@skip` / `@include` to implement it.

**Pagination example (why it reduces requests and latency):**
📄 From the source: They mention “rarely need to show ~300 assets at once”.  
🧠 Engineering knowledge: Fetching smaller pages:
- reduces payload and parsing,
- reduces resolver work and upstream fanout,
- enables “load more” patterns so most sessions never fetch all pages.

#### 5.2.4 Deprecated code cleanup (A/B tests, dead paths)

In simple terms: Old code can keep calling backends even when users rarely or never see the feature, quietly inflating baseline traffic.

📄 From the source: Coinbase uses static analyzers to find unused modules and low-traffic experiences, and cleans up resolved A/B tests to remove dead code quickly. They note that after a test ends, failing to remove unused paths may duplicate data lookups for both sides of the experiment.

🧠 Engineering knowledge: Treat “dead code” as a production load bug. If it’s deployed, it can still run and cost money even if nobody notices.

### 5.3 High traffic optimization (theme 2): “surge mode” via config

In simple terms: During surges, you don’t want every client doing expensive “nice-to-have” fetches; you want a centrally controlled way to trade off freshness/features for survival.

📄 From the source: Coinbase built a system that predicts traffic surge, monitors health of critical services/DBs, and triggers optimizations with the goal of reducing **non-critical traffic** using a configuration service API.

**What changes in surge mode (and why each helps):**

| Change (from source) | What it does internally | Why it reduces load |
|---|---|---|
| Turn off preloading (optimistic fetching) | Skip speculative queries | Eliminates requests that many sessions would never need |
| Increase client-side TTL | Fewer network refreshes | Converts frequent reads into cache hits |
| Less aggressive retries | Back off on errors | Prevents retry storms that amplify outages |
| Disable non-critical features (promotions) | Remove extra subtrees in UI/query | Cuts request fanout |
| Lite versions | Smaller data needs | Lower upstream calls and smaller payloads |

🧠 Engineering knowledge: This is a common “graceful degradation” pattern: decide ahead of time what can be turned off safely and how fast you can flip the switch.

```mermaid
flowchart LR
  C["Client"] -->|"fetches"| CFG["Config service API"]
  CFG -->|"returns mode + parameters"| C
  C -->|"normal mode"| N["Full queries + preloading"]
  C -->|"surge mode"| S["Lite queries + higher TTL + fewer retries"]
```

📄 From the source: Coinbase reports this yielded about **64% reduction** in requests during high traffic.

### 5.4 Guardrails (theme 3): detect regressions early

In simple terms: If request counts aren’t measured and enforced, they regress silently as features add fields and queries.

📄 From the source: Guardrails detect request anti-patterns at:
1. client → gateway,
2. GraphQL → individual services,
3. traffic to critical services grouped by client queries and platforms.

#### 5.4.1 “Define new metrics” to close observability gaps

In simple terms: You can’t fix what you can’t measure; add the missing dimensions that make regressions attributable.

📄 From the source: Two metrics improvements:
- Add app version to key GraphQL metrics (to spot regressions in newer versions pre-rollout).
- Add “cached percentage per GraphQL operation” (to find caching opportunities).

🧠 Engineering knowledge: A good request-regression metric usually needs:
- **where** (screen / operation / CUJ),
- **who** (platform, app version),
- **how many** (requests, upstream fanout),
- **how expensive** (latency, bytes, DB load),
- **what changed** (build SHA, experiment flag).

#### 5.4.2 Monitoring: anomaly + threshold, focused on user-impactful slices

In simple terms: Monitor the few request-count slices that correlate with real user pain and cost, then route alerts to the owners quickly.

📄 From the source: Coinbase monitors:
- request count on initialization,
- request count per CUJ,
- request count per screen.

📄 From the source: Regression story:
- A dev-phase field was added to a critical query without proper A/B gating.
- It caused **20+ additional upstream fetches per query** for all users.
- A monitor on “requests per screen” caught it during development.
- Fix: correct gating on client + optimize service call patterns to avoid the fanout.

```mermaid
flowchart TD
  A["Change lands: new GraphQL field"] --> B["Requests per screen increases"]
  B --> C["Monitor triggers (threshold or anomaly)"]
  C --> D["Owner team triages quickly"]
  D --> E["Fix gating (limit audience)"]
  D --> F["Fix call pattern (reduce fanout)"]
  E --> G["Regression prevented before rollout"]
  F --> G
```

## 6. Scaling & performance math

This section uses the blog’s reported numbers plus clearly labeled hypotheticals to show why request optimization matters at scale.

### 6.1 Polling math: per-session waste becomes fleet-wide load

📄 From the source: A single session can generate **1200 unnecessary upstream requests/min** if a Home poller continues while the user is on another screen.

💭 Assumption / hypothetical: During a market event, 50,000 concurrent sessions exist, and 5% of them have this bug (poller not unsubscribed).

- Sessions affected: \(50,000 \times 0.05 = 2,500\)
- Unnecessary upstream requests/min: \(2,500 \times 1,200 = 3,000,000\)
- Unnecessary upstream requests/sec: \(3,000,000 / 60 = 50,000\) RPS

Interpretation: a seemingly “small” mobile lifecycle bug can add tens of thousands of upstream RPS under peak conditions—exactly when systems are least able to absorb it.

### 6.2 Request reduction math: what does “64% fewer requests” buy you?

📄 From the source: Coinbase reports **~64% request reduction during high traffic**.

💭 Assumption / hypothetical: Before optimizations, the client fleet generates 200,000 requests/sec into the gateway during a surge window.

- After a 64% reduction: \(200,000 \times (1 - 0.64) = 72,000\) requests/sec
- Requests/sec removed: \(200,000 - 72,000 = 128,000\)

🧠 Engineering knowledge: The real win is not only gateway QPS. If each gateway request fans out to \(k\) upstream calls, the reduction multiplies:
- Upstream load removed \(\approx 128,000 \times k\)

Even with \(k=5\), that’s ~640k upstream calls/sec avoided.

### 6.3 Initialization and CUJ reductions reduce “baseline”

📄 From the source: They report ~**30% reduction** on app initialization and ~**40% reduction** across CUJs (covering **20% traffic to critical services**).

🧠 Engineering knowledge: Reducing baseline traffic matters because:
- it frees headroom so peaks require less autoscaling,
- it reduces queuing (lower tail latency),
- it lowers the chance that a peak causes cascading failures.

### 6.4 The real bottleneck: not “network” but compounded work

🧠 Engineering knowledge: The bottleneck is usually one of:
- **DB saturation** (too many reads per request, poor cache hit rate),
- **RPC fanout latency** (many dependent calls increase tail latency),
- **retry amplification** (clients retrying under partial outages),
- **hot partitions** (one service gets hammered by a popular query).

Coinbase’s approach targets all four by reducing request count, reducing fanout, increasing cache hits, and making retries less aggressive during surges.

## 7. Design decisions & alternatives

### 7.1 Approaches to reduce request count

| Approach | Pros | Cons | When to choose |
|---|---|---|---|
| Batch endpoints + DataLoader (fix N+1) | Large reduction in upstream calls, often improves latency | Requires API changes and careful semantics | When a GraphQL field resolves lists with per-item fetches |
| Pagination | Smaller payloads, fewer resolver calls, lower memory | UX complexity (load more), more client state | When lists can be large (e.g., ~300 assets) |
| Client caching + higher TTL | Big request reduction, better perceived performance | Staleness risk, invalidation complexity | When data changes slowly (asset metadata, profile) |
| Edge/CDN caching | Offloads origin and reduces latency | Harder for personalized data | When responses are cacheable and shared |
| Eligibility checks + directives | Avoids fetching for ineligible users | Requires correct gating logic | When features are segmented (country, experiment cohort) |
| Polling unsubscribe | Easy win, immediate cost reduction | Still polling while focused | When polling is required but should not run in background |
| Replace polling with push | Efficient for real-time | More complex infrastructure and client code | When real-time updates are critical and widely used |
| Dead code cleanup | Removes silent baseline traffic | Requires ongoing discipline/tooling | After A/B tests, deprecated features |

### 7.2 “Surge mode” alternatives

| Strategy | How it works | Tradeoffs |
|---|---|---|
| Client-driven degradation via config (Coinbase) | Clients fetch toggles/TTLs/features to reduce non-critical traffic | Needs reliable config service; clients must implement behavior correctly |
| Server-side rate limiting | Gateway or upstreams shed load by rejecting requests | Can harm UX; risk of blocking critical traffic if rules are wrong |
| Queueing / backpressure | Buffer work, slow down clients | Helps stability but can increase latency |
| Static “lite app” always | Always ship minimal traffic patterns | Leaves performance/UX on the table when not in surge conditions |

📄 From the source: Coinbase uses a config service to dynamically reduce non-critical traffic, enabling fast changes during volatility.

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| Config service API down | Errors fetching config; surge toggles not applied | Clients may keep full traffic during surges | Fail-safe defaults (assume surge mode), cache last good config | Multi-region config service, aggressive caching, circuit breakers |
| TTL increased too much | “Cached percentage” spikes but data freshness complaints rise | Stale balances/prices, reduced trust | Roll back config, reduce TTL for sensitive fields | Separate TTLs per data type; guardrails for freshness SLOs |
| Retry logic too aggressive during partial outage | Elevated request rate + error rate | Retry storm, cascading failures | Push config to back off, add exponential backoff | Test retry policies; set caps, jitter |
| Mis-gated feature field | Requests per screen increases, alert triggers | Unnecessary upstream fetches for all users | Fix gating, rollback | CI checks for gating, feature flag discipline |
| DataLoader batching bug | Incorrect/mixed results across IDs | Wrong balances shown, data integrity issues | Disable batching, revert, add tests | Strong typing, unit tests for batch keys, request-scoped caches |
| Pagination bug | Missing items or duplicates | Broken asset list UI | Hotfix client, improve cursor-based pagination | Contract tests, observability per page |
| Dead code not cleaned | Baseline traffic stays high | Higher infra cost, less headroom | Cleanup sprint, remove paths | Static analyzer checks, PR checklist |
| Monitoring gaps (no app version) | Regressions discovered late | Customers affected before rollback | Add dimensions, backfill dashboards | Define metrics up front; versioned rollout checks |

## 9. Critical evaluation

**Strengths (why this is a solid strategy):**
- 📄 From the source: Coinbase combines product-side improvements (polling, eligibility, pagination) with platform guardrails (metrics/monitors), making improvements durable.
- 🧠 Engineering knowledge: Central config-driven degradation is a practical way to survive unpredictable surges without shipping emergency releases.

**Weaknesses / hidden assumptions:**
- 💭 Assumption / hypothetical: A config service must be extremely reliable and fast; otherwise clients won’t switch modes when needed.
- 🧠 Engineering knowledge: Raising TTLs can trade correctness/freshness for load reduction. For financial UX, you need explicit “freshness budgets” per field.
- 🧠 Engineering knowledge: Some “request count” reductions might increase payload size (batching) or CPU cost per request; you must watch tail latency and memory.

**Improvements you’d consider (general patterns):**
- Add request-cost weighting (not just counts): bytes, CPU, DB reads.
- Add per-field freshness policies (balances vs profile vs asset icons).
- Add “budget tests” in CI: enforce request-count budgets per screen/CUJ in a test environment.

## 10. Interview angle (Staff / Principal)

### How to present this design in an interview

Tell the story as a reliability and scalability problem:
- Peaks are unpredictable and dangerous.
- The architecture (GraphQL) makes request fanout easy to create accidentally.
- The solution must be continuous (guardrails) and elastic (surge mode).

Then walk through the three layers:
- **Reduce baseline waste** (N+1, polling, caching, eligibility, pagination, dead code).
- **Degrade gracefully at peak** (config-driven toggles).
- **Prevent regressions** (metrics + monitors, tied to app version and screen/CUJ).

### Follow-up questions (with answers)

**Q1. How would you detect an N+1 regression in GraphQL?**  
Answer: Instrument per-operation upstream call counts and latency, break down by field/resolver, and alert on request-count increases for critical operations (also slice by app version). Combine with traces to identify which resolver loop creates per-item calls.

**Q2. Why might “fewer requests” not always improve latency?**  
Answer: Batching can create heavier responses and larger DB queries. The win is usually in reduced fanout and reduced tail latency, but you must measure payload size, server CPU, and p99. Sometimes a hybrid (batch some fields, cache others) is optimal.

**Q3. What’s a safe default if config service is unavailable during a surge?**  
Answer: Fail safe toward protection: use last-known-good config with a TTL, and if it expires, enter a conservative “surge mode” profile (disable preloading, increase TTL, reduce retries) until config recovers.

**Q4. How do you decide what is “non-critical” traffic?**  
Answer: Map user journeys to business-critical outcomes and reliability requirements. Non-critical is anything that is not required to complete the top CUJs during volatility (e.g., promotions). Validate by measuring abandonment and customer impact when toggled.

**Q5. How would you replace polling for balance updates?**  
Answer: If real-time is required, push updates via subscriptions/WebSockets. If not, use event-triggered refresh: refresh on screen entry, app foreground, or after a trade completes. Always keep focus-scoped polling as a safe fallback.

**Q6. What guardrails would you put in CI for mobile/web?**  
Answer: Add integration tests that load key screens and record request counts, payload size, and upstream fanout. Fail builds when budgets exceed thresholds, and require explicit approval for budget increases.

### Common mistakes to call out
- Optimizing request counts without measuring tail latency and freshness.
- Fixing N+1 in one place but leaving “per-item APIs” in other services.
- Leaving pollers running in background due to navigation lifecycle misunderstandings.
- Turning on aggressive retries “to be safe”, causing retry storms during incidents.

## 11. Key insights & reusable patterns

- **Request budgets are a reliability tool**: fewer unnecessary requests means more headroom for true peak demand.
- **GraphQL shifts the performance problem** from “endpoint count” to “resolver fanout”, so you must measure upstream call counts.
- **Graceful degradation** (config-driven surge mode) is a scalable alternative to emergency scaling and firefighting.
- **Guardrails beat heroics**: app version tagging + per-screen request monitors catch regressions before they ship.

## 12. Common misconceptions

- “More requests is always bad.”  
  📄 From the source: Coinbase says the problem is **unnecessary** requests; necessary requests are fine if they deliver value.

- “Polling is fine because each poll is small.”  
  📄 From the source: Small polls repeated frequently become massive load, especially if they continue while the user is not on the screen.

- “GraphQL prevents over-fetching automatically.”  
  🧠 Engineering knowledge: GraphQL helps specify fields, but resolver implementation can still over-fetch (N+1, missing caches, redundant upstream calls).

## 13. Revision cheat sheet

- **Where requests multiply**: GraphQL resolvers → upstream fanout (1–100+).  
- **Fixes for N+1**: bulk endpoints, DataLoader batching, pagination.  
- **Polling rules**: poll only when focused, unsubscribe on blur, challenge if polling is needed.  
- **Unnecessary data**: use TTL, cache policies, directives, eligibility checks.  
- **Peak-mode toggles**: disable preloading, increase TTL, soften retries, disable non-critical features, ship lite UX.  
- **Guardrails**: monitor requests per init/CUJ/screen, slice by app version, track cached percentage per operation.  

## 14. Self-test questions

1. Why can one GraphQL request produce 100+ upstream requests?
<details><summary>Answer</summary>
Because each requested field can run a resolver, and resolvers can call other services. With lists, naive per-item resolvers cause N+1 fanout, and multiple subtrees can each generate upstream calls.
</details>

2. In Coinbase’s polling example, how do you get 1200 upstream requests/min?
<details><summary>Answer</summary>
Poll every 2 seconds gives 30 polls/min. If each poll triggers 40 upstream requests, \(30 \times 40 = 1200\) upstream requests/min.
</details>

3. Name three ways to fix N+1 in a portfolio-like flow.
<details><summary>Answer</summary>
Use a bulk balances endpoint that accepts many asset IDs, batch resolver fetches with DataLoader, and paginate large lists to avoid fetching all items at once.
</details>

4. Why does “screen remains mounted” matter for polling in React Native?
<details><summary>Answer</summary>
If older screens stay mounted in the navigation stack, their timers/effects keep running. A poller can continue making requests even when the user isn’t viewing that screen unless you stop it on blur/unfocus.
</details>

5. What changes would you make in “surge mode” to reduce non-critical traffic?
<details><summary>Answer</summary>
Disable preloading, increase TTLs for cacheable data, reduce retry aggressiveness, disable non-critical features like promotions, and use lite variants that fetch less data.
</details>

6. What metric dimension did Coinbase add to make regressions easier to identify?
<details><summary>Answer</summary>
They added app version to key GraphQL metrics so they could detect regressions in newer versions early, even before production rollout.
</details>

7. How can “cached percentage per GraphQL operation” guide optimization?
<details><summary>Answer</summary>
If an important operation has low cached percentage, it suggests repeated network fetches. You can adjust TTL, fetch policies, or caching strategy to increase cache hits and reduce requests.
</details>

## ✅ Source coverage map

| Source section / point | What it says (1 line) | Where covered in this note |
|---|---|---|
| Title | Strategies to optimize network requests for app performance | 📰; overall note |
| TL;DR (intro) | Optimize request patterns via architecture, peak optimizations, guardrails | 📰; §§3, 5.2–5.4 |
| Context: crypto adoption | Adoption increases, traffic surges, price fluctuates quickly | 📰 intro; §2 |
| Peak load goal | Handle peak loads without compromising availability/performance | 📰 intro; §2 |
| Measure: auto-scaling DB | Dynamically scale DB resources with demand | 📰 intro; Keywords (Auto-scaling) |
| Measure: caching via CDN | Deploy caching across APIs/frontends using a CDN | 📰 intro; Keywords (CDN); §5.2.3 |
| Measure: load testing | Identify/mitigate bottlenecks before users | 📰 intro; Keywords (Load testing) |
| Need beyond basics | Keep optimizing request patterns to reduce redundant API calls | 📰 intro; §2 |
| Why request count matters (users) | Faster load times, better low-end device performance, smoother UX | 📰 “Why optimizing”; §2 |
| Why request count matters (Coinbase) | Reduced server load, better scalability, lower costs | 📰 “Why optimizing”; §2 |
| Not all requests are bad | Unnecessary requests should be eliminated | 📰; Misconceptions |
| Architecture overview | Relay & GraphQL data layer, resolvers call multiple APIs | 📰; Keywords; §3 diagram; §5.1 |
| Fanout magnitude | One client request can generate 1–100+ upstream requests | 📰; Prereq 1; §5.1 |
| Focus areas | Measure cold start, initial load, critical user journeys | 📰; Keywords; §4; monitoring in §5.4 |
| Origin story | Started in load testing for high traffic, found broader wins | 📰; §2 |
| Themes | 1) over-fetching 2) high traffic optimization 3) guardrails | 📰; §3 summary; §§5.2–5.4 |
| Over-fetching: audit patterns | Audit regularly and when adding new code | 📰; §5.2 intro |
| Over-fetching pitfalls | Inefficient API design, polling, unnecessary data, dead code cleanup | 📰; §5.2 sub-sections |
| Inefficient API design (assets) | Multiple contexts (tradable/sendable/owned), aggregated in GraphQL | 📰; §5.2.1 |
| Portfolio example: services | 2–3 services: asset info, owned list, balances | 📰; §5.2.1 |
| N+1 claim | Portfolio pattern is an N+1 query problem | 📰; Prereq 3; §5.2.1 |
| “Small queries rarely faster” | Many small requests usually worse due to server/DB cost | 📰; §5.2.1; §6.4 |
| Reported improvement | Reduced request numbers by ~90% in some cases | 📰; §5.2.1 |
| Solutions list | Multi-parameter APIs, DataLoader, pagination | 📰; §5.2.1 |
| Polling caution | Incorrect polling hurts performance and infra | 📰; §5.2.2 |
| Polling mindful points | Frequency; unsubscribe when leaving a screen | 📰; §5.2.2 |
| React Native nav detail | Older screens remain mounted in stacks | 📰; Prereq 5; §5.2.2 |
| Polling worked example | 2s poll, 40 upstream/poll, 1 min on deeper screen → 1200 upstream/min | 📰; Prereq 5; §5.2.2; §6.1 |
| Challenge polling | Analyze user behavior, infra impact, UX value | 📰; §5.2.2 |
| Alternatives to polling | Subscriptions/webhooks/WebSockets/push/event-driven | 📰; Keywords; §1 prereq; Interview Q5 |
| Unnecessary data strategies | TTL, fetch policies/directives, edge/CDN cache, client cache, eligibility, memoization | 📰; §5.2.3 |
| Example: UK-only feature | Eligibility check by country; use @skip/@include | 📰; §5.2.3 |
| Example: profile info | Profile info changes slowly; shouldn’t be fetched on all screens | 📰; §5.2.3 |
| Example: ~300 assets | Rarely need all; pagination avoids fetching everything | 📰; §5.2.3; Keywords (Pagination) |
| Deprecated code cleanup | Static analyzers find unused modules/low-traffic; clean resolved A/B tests | 📰; §5.2.4 |
| A/B test cleanup reason | Unused paths can fetch for both sides and duplicate lookups | 📰; §5.2.4 |
| High traffic need | Ensure seamless access during significant price movements | 📰; §5.3 |
| Predict + monitor + trigger | Predict surge, monitor critical services/DBs, trigger optimizations | 📰; §5.3 |
| Goal of surge mode | Reduce non-critical client traffic via config service API | 📰; §5.3 |
| Surge optimizations list | Disable preloading, increase TTL, soften retries, disable promotions, lite versions | 📰; §5.3 table |
| Reported surge result | ~64% request reduction during high traffic | 📰; §5.3; §6.2 |
| Guardrails purpose | Detect regressions early, engage teams, maintain quality | 📰; §5.4 |
| Guardrail layers | Client→gateway, GraphQL→services, traffic to critical services by query/platform | 📰; §5.4 |
| Add metrics for gaps | Introduce new metrics where observability gaps exist | 📰; §5.4.1 |
| Metric example: app version | Add app version to GraphQL metrics to find regressions pre-rollout | 📰; §5.4.1; Self-test Q6 |
| Metric example: cache % | Cached percentage per operation to find caching opportunities | 📰; §5.4.1; Self-test Q7 |
| Monitoring types | Use anomaly detection and threshold monitoring | 📰; Keywords; §5.4.2 |
| Monitoring areas | Requests on init, per CUJ, per screen | 📰; §5.4.2 |
| Regression story | New field ungated caused 20+ extra upstream fetches per query | 📰; §5.4.2 |
| Regression caught + fixed | Caught in development; fixed gating + optimized service call pattern | 📰; §5.4.2 |
| Overall results | 64% high-traffic, 30% init, 40% CUJ (20% traffic to critical services) | 📰; TL;DR; §6.3 |
| Continuous practice | Optimize from feature conception to deployment, cleanup, monitor CUJs | 📰; §9; §11 |
| Knowledge sharing + automation | Use code editors, PR checks, AI code reviewers | 📰; §11; Critical eval |

## References

- Coinbase blog: “Boosting App Performance: Strategies to Optimize Network Requests” (Dec 18, 2024) — see Source link above.
