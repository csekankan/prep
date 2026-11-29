# How we built the Tinder API Gateway — Explained

> **Concept:** 10-api-design-and-gateways

> **Source:** [How we built the Tinder API Gateway](https://medium.com/tinder/how-we-built-the-tinder-api-gateway-831c6ca5ceca) · Tinder · Oct 24, 2022
> **Related sources used:** none
> **Access notes:** Medium-hosted, fetched directly; images not captured, diagrams recreated from text.
> **Reading time:** ~55 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

📄 From the source: This post is written by **Vijay Vangapandu (Distinguished Software Engineer)**, **Siva Periyasamy (Staff Software Engineer)**, **Nishant Mittal (Senior Software Engineer)**, and **Tejas Nomulwar (Senior Software Engineer)** at Tinder (Oct 24, 2022).

Tinder has **500+ microservices** and serves traffic from **190 countries**, including normal users and hostile actors. In this environment, the “front door” into the backend is the **API gateway**: every externally exposed API endpoint flows through it. Before TAG (Tinder API Gateway), Tinder teams used **multiple different third-party gateway products**, and each application team chose its own gateway tech stack. That created three practical problems:

- **Operational sprawl:** different gateways meant different deployment, maintenance, observability, and failure modes.
- **Inconsistent security & session management:** some APIs handled sessions one way, others another way; security controls were uneven.
- **Slow developer velocity:** reusable gateway logic (auth, bot detection, request transforms, rate limiting, schema scanning) couldn’t be shared easily across disparate stacks.

Tinder’s response was to build **TAG**, a **JVM-based framework** built on **Spring Cloud Gateway**. The key idea is that application teams shouldn’t write gateway code—they should **ship gateway routes as configuration** (TAG calls this **RAC: Route As Configuration**). TAG provides a standardized way to define:

- route predicates (what requests match),
- routing (where to send them),
- and ordered chains of **filters** (pre/post middleware) that implement cross-cutting logic.

This framework is intended to be:

- **Kubernetes-native** (run as a microservice),
- **service-mesh compatible** (Tinder uses Envoy under the hood),
- **security-first** (force public APIs through a consistent review and policy set),
- and **extensible** (teams can add custom filters but still use the shared TAG runtime).

### What Tinder wanted from a gateway (requirements)

**📄 From the source:** TAG was motivated by requirements including:

- Bring all external-facing services under one umbrella.
- Allow any team to “spin up their own gateway instance” (a gateway per application) that can scale independently.
- Run as a Kubernetes microservice.
- Support configuration-driven gateway development (RAC) for velocity.
- Be extensible for Tinder-specific needs.
- Support request/response transformations, including **HTTP→gRPC conversion**.
- Make it easy to add custom middleware like bot detection, schema registry scanning, and more.

They also wanted full control of the gateway platform so they could build and evolve it without external vendors.

### Why not just use an existing API gateway product?

**📄 From the source:** They evaluated products like AWS API Gateway, Apigee, Tyk, Kong, Express API Gateway, and KrakenD. They found these not optimal because:

- some didn’t integrate well with their existing **Envoy mesh**,
- some were configuration-heavy with complex plugin ecosystems (steep learning curve),
- some had weaker language support for Tinder’s stack,
- and Tinder needed flexibility to build custom filters quickly.

The blog emphasizes that these conclusions came from each product’s public documentation, and links the docs in its references.

### TAG architecture: what pieces exist

**📄 From the source:** TAG exposes these conceptual building blocks:

- **Routes**: defined as configuration; they map predicates + filters + destination services.
- **Service discovery**: TAG uses the service mesh to discover backend services for each route.
- **Pre-built filters**: common filters provided by TAG (e.g., setPath, setMethod, weighted routing, transforms).
- **Custom filters (route-level)**: per-route custom logic, enabled via configuration.
- **Global filters (service-level)**: filters applied automatically to all routes (e.g., auth, metrics).

### Startup model: “no config processing latency at runtime”

One of the strongest claims in the blog is: **TAG adds no configuration processing latency at runtime.**

**📄 From the source:** TAG parses and validates configuration at startup, then builds Spring Cloud Gateway’s internal route structures before serving traffic:

1. Gateway Watcher triggers the Config Parser to load the YAML.
2. Parser validates and parses environment-specific YAML.
3. Gateway Manager builds a map from route ID → pre/custom/global filters.
4. Route Locator loads predicates and filters into Spring Cloud Gateway.
5. Gateway Manager finalizes all routes; gateway is ready to serve.

So at request time, TAG just executes the already-built route/filter chains.

### Request path walkthrough: what happens on each request

The blog includes a “real world usage” flow; in words:

1. **Reverse Geo IP Lookup (RGIL)** (global filter) maps client IP to a 3-letter country code. They use it for **rate limiting**, **request banning**, and other controls.
2. **Request/Response scanning** publishes an async event capturing **schema only** (not data attributes). They stream this via **Amazon MSK** (managed Kafka) for downstream uses like automatic schema generation and bot detection.
3. **Session Management filter** validates/updates session state consistently for all routes.
4. **Predicate matching** selects the deployed route based on request path (and other predicates).
5. **Service discovery** uses Envoy to look up the egress mapping for the matched endpoint.
6. **Pre-filters** run in configured order (examples include weighted routing, HTTP→gRPC conversion, trimming headers).
7. **Post-filters** run after response (example: error logging).
8. The gateway returns the response to the client.

Finally, Tinder says TAG is now the standard gateway framework not just for Tinder but for other Match Group brands (Hinge, OkCupid, PlentyOfFish, etc.).

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| **TAG (Tinder API Gateway)** | 📄 A JVM-based API gateway framework Tinder built on Spring Cloud Gateway to standardize external API exposure and gateway policies. |
| **RAC (Route As Configuration)** | 📄 TAG’s model where routes and filter chains are defined in environment-specific YAML/JSON instead of gateway code. |
| **Spring Cloud Gateway (SCG)** | 📄 The underlying gateway framework TAG builds on, providing the route + predicate + filter pipeline model. |
| **Route** | 📄 A configured unit that matches requests (via predicates), runs filters, and forwards to a backend destination. |
| **Predicate** | 📄 A match rule used to select a deployed route for an incoming request (the blog calls out path-based matching). |
| **Filter** | 📄 Middleware that can run before forwarding a request and/or after receiving a response, and can mutate request/response. |
| **Global filter** | 📄 Filter applied to *every* request for uniform behavior (e.g., RGIL, scanning, session management). |
| **Route-level filter** | 📄 Filter attached only to a specific route (pre-built or custom), e.g., transformations, weighted routing. |
| **Pre-filters / post-filters** | 📄 “Before upstream call” vs “after upstream response” phases of filter execution (Figure 4 steps 6–7). |
| **Pre-built filter** | 📄 A generic filter TAG ships for reuse (examples include `setPath`, `setMethod`, weighted routing, HTTP→gRPC). |
| **Custom filter** | 📄 A filter implemented for a specific need but configured per-route (blog example: trimming request headers). |
| **Weighted routing** | 📄 A filter that splits traffic by percentage across upstreams (canary or migration strategy). |
| **Request/response transformations** | 📄 Filters that rewrite paths/methods/headers/bodies, or convert protocols before forwarding. |
| **HTTP→gRPC conversion** | 📄 A transformation that turns an HTTP request into a gRPC call to a backend service. |
| **Service mesh** | 📄 Tinder’s infrastructure for service-to-service networking; TAG integrates with it for routing/discovery. |
| **Envoy** | 📄 Mesh proxy used to “look up egress mapping” for an endpoint in TAG’s service discovery step. |
| **Egress mapping** | 📄 A mesh routing mapping TAG consults to decide where outbound gateway traffic should go (Figure 4 step 5). |
| **RGIL (Reverse Geo IP Lookup)** | 📄 A global filter that maps client IP to a **three-letter alpha country code** used for rate limiting/bans. |
| **Three-letter alpha country code** | 📄 Country identifier output by RGIL (e.g., `USA`), passed to later policy decisions. |
| **Request/Response scanning** | 📄 A global filter that publishes an async event capturing request “semantics” for downstream systems. |
| **Schema-only capture** | 📄 The scan event captures request/response schema, explicitly not the data attributes (privacy/safety boundary). |
| **Amazon MSK** | 📄 Managed Kafka used by TAG to stream scan events to downstream consumers. |
| **Schema registry (Tinder usage)** | 📄 Mentioned as a consumer of scan events, used to help auto-generate API documentation. |
| **Bot detection / real-time traffic detection** | 📄 Mentioned use cases for gateway middleware and downstream consumers of scan signals. |
| **Session management (centralized)** | 📄 A global filter that validates/updates sessions consistently across all APIs (fixes the “inconsistent sessions” issue). |
| **Gateway Watcher** | 📄 Startup component that triggers TAG’s config loading pipeline (Figure 3 step 1). |
| **Gateway Config Parser** | 📄 Validates and parses environment-specific YAML config at startup (Figure 3 step 2). |
| **Gateway Manager** | 📄 Builds routeId→filters mappings and finalizes routes (Figure 3 steps 3 and 5). |
| **Gateway Route Locator** | 📄 Loads predicates and filters into Spring Cloud Gateway’s runtime representation (Figure 3 step 4). |
| **Dynamic routing (future)** | 📄 Pipeline Tinder says they are building to update routes/config without redeploying the application cluster. |
| **API standardization / auditing (future)** | 📄 Initiatives TAG aims to enable by centralizing API exposure and metadata. |

## TL;DR (5 bullets max)

- **📄 Problem:** Tinder’s teams used multiple disparate API gateway products, leading to inconsistent security/session management and high maintenance + slow reuse.
- **📄 Solution:** Build **TAG**, a JVM framework on **Spring Cloud Gateway**, with **Route As Configuration (RAC)** so teams expose public APIs by writing YAML/JSON.
- **📄 Core design:** Parse/validate configs at startup, build route/filter chains ahead of time, and execute them at runtime (no “config processing” latency).
- **📄 Request pipeline:** global filters (GeoIP, scanning→MSK, session), route predicate match, mesh discovery (Envoy), ordered pre/post filters.
- **📄 Outcome:** standard gateway framework for Tinder and other Match Group brands; centralizes security reviews and accelerates routing changes.

## 1. Prerequisites — concepts you need first

### 1.1 API gateway vs reverse proxy (what “policy at the edge” means)
**What it is:** 🧠 A reverse proxy mainly forwards requests to the right upstream. An API gateway is a reverse proxy plus a **policy engine**: auth, rate limits, request/response transforms, logging/metrics, and “guardrails” that should be uniform across public APIs.
**Why it matters here:** 📄 TAG is the “front door” for Tinder’s external APIs, so it’s where they want strict security rules and consistent session behavior.
**How it works (tiny example):** A client asks for `GET /v1/recs`. The gateway can reject unauthenticated traffic *before* it ever reaches microservices, and it can attach derived signals (like country code) used by later filters.

```text
Client -> Gateway: GET /v1/recs
Gateway: auth + session + rate limit + route
Gateway -> Service: GET /internal/recs
```

### 1.2 Spring Cloud Gateway’s mental model: routes + predicates + filters
**What it is:** 🧠 Spring Cloud Gateway (SCG) models a gateway as a set of **routes**. Each route has **predicates** (match conditions) and **filters** (middleware steps) plus a destination.
**Why it matters here:** 📄 TAG is built on SCG and “extends” its filter components. Understanding the route/predicate/filter split makes the TAG architecture diagrams (Figures 2–4) readable.
**How it works (tiny example):** A route might match `/v1/recs/**` (predicate) and then run `setPath` and `weightedRouting` (filters) before forwarding.

```yaml
# 💭 Assumption / hypothetical (shape only, not TAG's exact schema)
routeId: recs_v1
predicate:
  path: /v1/recs/**
filters:
  - setPath: /internal/recs
  - weightedRouting: { stable: 95, canary: 5 }
upstream: recs-service
```

### 1.3 Filter chains and ordering: global vs route-level, pre vs post
**What it is:** 🧠 A filter chain is an ordered list of functions that wrap request forwarding. “Pre” filters run before the upstream call, “post” filters run after a response comes back.
**Why it matters here:** 📄 TAG puts RGIL, scanning, and session management into **global filters** so they run on every request (Figure 4 steps 1–3). Route-specific behavior (like HTTP→gRPC conversion) belongs to route-level filters.
**How it works (tiny example):** If RGIL runs first, later filters can rate-limit by country. If it runs last, it’s useless for rate limiting.

```text
Request
  -> Global pre-filters (RGIL, session, scanning publish)
  -> Route match (predicate)
  -> Route pre-filters (rewrite, weighted routing, protocol conversion)
  -> Upstream call
  -> Route post-filters (error logging)
  -> Response
```

### 1.4 Service mesh discovery in this blog: Envoy “egress mapping”
**What it is:** 🧠 In a service mesh, you typically route to a logical service name, and the mesh (often via Envoy) decides which instances receive traffic.
**Why it matters here:** 📄 TAG’s request path explicitly includes “service discovery via Envoy egress mapping” (Figure 4 step 5). TAG isn’t discovering pods itself; it’s integrating with the mesh’s routing layer.
**How it works (tiny example):** After TAG matches `routeId=recs_v1`, it asks the mesh how to reach the route’s upstream.

| Input | Output |
|---|---|
| `routeId=recs_v1` | `egressCluster=recs-service.prod` |
| `egressCluster=recs-service.prod` | one healthy backend instance (load-balanced) |

### 1.5 Weighted routing: safe rollout at the gateway
**What it is:** 🧠 Weighted routing splits requests across two (or more) upstreams by configured percentages.
**Why it matters here:** 📄 The blog calls out weighted routing as a pre-built filter. This is one of the most common reasons to put routing logic in a gateway: you can canary a backend version without client changes.
**How it works (tiny example):** With weights 95/5, you expect about 5% of requests to hit the canary over a large sample.

```text
If QPS = 10,000 and canaryWeight = 5%,
then expected canary QPS ≈ 10,000 * 0.05 = 500 QPS  (💭 hypothetical)
```

### 1.6 Async schema-only scanning to Kafka (MSK)
**What it is:** 🧠 A request can trigger an async side effect (publish an event) without blocking the main request path.
**Why it matters here:** 📄 TAG’s scanning filter publishes an async event capturing request “semantics”, and it explicitly captures **schema only** (not data attributes). That’s how TAG can feed schema registry / documentation and detection systems without copying user data into logs.
**How it works (tiny example):** The gateway publishes a compact event describing shape, then continues routing the request.

```json
{
  "routeId": "recs_v1",
  "path": "/v1/recs",
  "method": "GET",
  "queryKeys": ["limit"],
  "schemaOnly": true
}
```

## 2. The problem

- **Context and requirements (functional + non-functional)**
  - **📄 From the source:** Centralize external APIs behind one standardized gateway framework.
  - **📄:** Enforce strict authorization and security rules at the gateway.
  - **📄:** Improve developer velocity: expose routes with minimal effort.
  - **📄:** Run as Kubernetes microservice and integrate with Envoy mesh.

- **Previous architecture and why it broke**
  - **📄:** Different teams used different third-party gateway solutions and tech stacks.
  - **📄:** Reusable components weren’t portable, causing release delays and maintenance overhead.
  - **📄:** Session management was inconsistent across APIs.

```mermaid
flowchart LR
  U["Client"] --> G1["Gateway (stack A)"]
  U --> G2["Gateway (stack B)"]
  U --> G3["Gateway (stack C)"]

  G1 -->|"session logic A"| S1["Service"]
  G2 -->|"session logic B"| S2["Service"]
  G3 -->|"session logic C"| S3["Service"]
```

- **Why the new solution is necessary**
  - **📄:** Tinder needs consistent security posture at the edge to handle hostile traffic and avoid vulnerabilities.
  - **📄:** Frequent feature updates to critical APIs demand faster, standardized route deployment.

## 3. The solution at a glance

```mermaid
flowchart LR
  Client["External clients<br/>(mobile, web, partners)"] --> TAG["TAG instance<br/>(Spring Cloud Gateway + RAC)"]

  subgraph TAGI["Inside TAG"]
    CFG["RAC config<br/>(YAML/JSON)"]
    P["Predicates<br/>(path, method, etc.)"]
    GF["Global filters<br/>(auth, RGIL, metrics, scanning, session)"]
    RF["Route filters<br/>(pre, post, custom)"]
    SD["Service discovery<br/>(via Envoy mesh)"]
  end

  CFG --> TAG
  TAG --> P --> RF --> SD --> SVC["Backend microservices<br/>(500+ services)"]
  GF -. applies to all .- TAG
  TAG --> MSK["Amazon MSK<br/>(async scan events)"]
```

**One-paragraph explanation:** TAG is a gateway framework where teams define public API routes declaratively. TAG loads those configs at startup, constructs Spring Cloud Gateway routes (predicates + filter chains), and then at runtime executes global security/session filters plus route-specific pre/post filters before forwarding to mesh-discovered services. TAG also publishes async metadata (schema-only scan events) to Kafka (MSK) for downstream uses like schema registry and bot detection.

```mermaid
flowchart LR
  subgraph F["TAG framework (shared)"]
    Core["SCG runtime + TAG filter library"]
  end

  Core --> GT["Tinder gateway instance"]
  Core --> GH["Hinge gateway instance"]
  Core --> GO["OkCupid gateway instance"]
  Core --> GP["PlentyOfFish gateway instance"]
```

## 4. How it works — step by step

### Running example: expose a new public endpoint safely

💭 Assumption / hypothetical: The blog doesn’t publish real Tinder endpoint paths, so we’ll trace an illustrative public endpoint `GET /v1/recs?limit=20` through TAG, using the same steps the blog describes (RGIL → scanning → session → predicate match → mesh discovery → pre/post filters).

**Concrete request payload**

```text
GET /v1/recs?limit=20 HTTP/1.1
Host: api.gotinder.com
Authorization: Bearer <session_token>
X-Forwarded-For: 203.0.113.7
User-Agent: Tinder/999 (iOS)
```

1. **Write RAC config** for a route: path predicate + destination + ordered filters (auth/session, rate limit, transforms, weighted routing).
2. **TAG startup** parses/validates config and builds route/filter chains in Spring Cloud Gateway.
3. **Client request arrives** at TAG.
4. **Global filters execute** (e.g., GeoIP, scanning, session management).
5. **Predicate matching** selects the configured route.
6. **Service discovery** maps logical service to actual upstream endpoints through Envoy.
7. **Route-level pre-filters execute** (e.g., header trimming, HTTP→gRPC conversion, weighted routing).
8. **Backend service handles request**.
9. **Post-filters execute** (logging/error handling) and response is returned.

```mermaid
sequenceDiagram
  autonumber
  participant Dev as Developer
  participant TAG as TAG (Spring Cloud Gateway)
  participant CFG as RAC config
  participant U as User/client
  participant MSK as MSK (Kafka)
  participant Mesh as Envoy mesh
  participant S as Backend service

  Dev->>CFG: Add/modify YAML route + filter chain
  CFG->>TAG: Startup load, validate, build routes
  U->>TAG: Request /v1/recs
  TAG->>MSK: Publish schema-only scan event (async)
  TAG->>TAG: Global filters (RGIL, session, auth)
  TAG->>TAG: Predicate match + route filters
  TAG->>Mesh: Resolve upstream via mesh egress mapping
  Mesh->>S: Forward request
  S-->>Mesh: Response
  Mesh-->>TAG: Response
  TAG-->>U: Response (after post-filters)
```

## 5. Deep dive — internals

### 5.1 Why RAC (Route As Configuration) improves velocity

In simple terms: RAC turns “add a public API route” into a configuration change instead of a gateway code change, so teams move faster and reuse the same shared filters.

**📄 From the source:** Teams can ship routes using environment-specific YAML/JSON “without writing any code,” reusing shared filters.

**🧠 Engineering knowledge:** This is a platform product: teams avoid building bespoke gateways and instead consume a standardized “gateway runtime.” The tradeoff is you must invest heavily in:

- config schema validation,
- safe rollout (canaries),
- and governance (security review, route ownership, change auditing).

| RAC benefit | What it replaces | New requirement it creates |
|---|---|---|
| Faster changes | gateway code + deploy cycle | strict config schema + CI validation |
| Shared behavior | per-team gateway implementations | a stable filter library + versioning |
| Consistent policy | “did this route remember auth?” | global filters and policy-as-code |

### 5.2 Spring Cloud Gateway under the hood (what TAG is leveraging)

In simple terms: Spring Cloud Gateway is the engine that matches a request to a route and runs a filter pipeline; TAG builds a standardized “configuration + filter library” layer on top.

**📄 From the source:** TAG extends Spring Cloud Gateway’s route and filter components (gateway and global filter) and provides generic pre-built filters.

**🧠 Engineering knowledge:** In SCG:

- A **Route** is `(predicates, filters, URI)`.
- Predicates match on `ServerWebExchange` (headers, path, query, etc.).
- Filters can mutate request/response before/after forwarding.

This maps directly to TAG’s “global vs route-level” filter split. ([SCG docs](https://docs.spring.io/spring-cloud-gateway/docs/current/reference/html/))

```mermaid
flowchart LR
  Req["Incoming request"] --> Pred["Predicates<br/>(match)"]
  Pred --> Pre["Pre-filters<br/>(mutate request)"]
  Pre --> Up["Forward upstream"]
  Up --> Post["Post-filters<br/>(mutate response)"]
  Post --> Resp["Response"]
```

### 5.3 “No config processing latency at runtime” — what that implies

In simple terms: TAG builds the route table and filter chains at startup so requests don’t spend time parsing/validating configuration while serving traffic.

**📄 From the source:** TAG processes config at startup.

**🧠 Engineering knowledge:** That means per-request overhead is dominated by:

- predicate evaluation,
- filter execution,
- and upstream forwarding.

But it also means config changes require a reload mechanism. Tinder hints at “dynamic routing” work: a pipeline to update routes/config without redeploying the cluster.

📄 From the source: Their Figure 3 describes the startup pipeline with named components:

```mermaid
flowchart LR
  W["Gateway Watcher"] --> P["Gateway Config Parser<br/>(validate + parse YAML)"]
  P --> M["Gateway Manager<br/>(routeId -> filters map)"]
  M --> L["Gateway Route Locator<br/>(load into SCG)"]
  L --> B["Gateway Manager<br/>(build routes, ready)"]
```

### 5.4 Global filters: why they should be global

In simple terms: global filters enforce “must-always-run” policies so no route can accidentally skip them, but they must be fast because every request pays their cost.

**📄 From the source:** GeoIP, request scanning, session management are global filters.

**🧠:** Global filters are correct for policies that must be uniform across routes; they prevent “one route forgot auth” failures. The downside is every request pays the cost, so these filters must be very efficient and carefully ordered.

```text
Example ordering (matches Figure 4 intent):
  1) RGIL (derive country)
  2) Scan -> publish schema-only event (async)
  3) Session management
  4) Predicate match + route filters
```

### 5.5 Async scanning to MSK: schema-only events

In simple terms: TAG emits a lightweight “shape-only” record of requests/responses to Kafka so downstream systems can understand APIs without copying user data.

**📄 From the source:** TAG publishes an async event capturing request semantics but “just the schema of the request and not the data attributes,” using Amazon MSK.

**🧠:** This is an important privacy/security boundary. Schema inference can still be sensitive (field names can leak information), so in production you’d treat this pipeline as security-critical:

- encryption in transit and at rest,
- strict access controls,
- and retention policies.

💭 Assumption / hypothetical (schema-only event shape):

```json
{
  "routeId": "recs_v1",
  "path": "/v1/recs",
  "method": "GET",
  "schemaOnly": true,
  "requestSchema": {
    "query": { "limit": "int" },
    "headers": ["Authorization", "User-Agent"]
  }
}
```

### 5.6 Weighted routing: gateway-layer canaries

In simple terms: weighted routing lets TAG split traffic between two backends (stable vs canary) for safe rollouts without client changes.

**📄 From the source:** Weighted routing is a pre-built filter.

**🧠:** Gateway-layer canaries are powerful: you can shift 1% of traffic to a new backend without requiring client changes. You must ensure idempotency and session consistency when splitting traffic.

```text
💭 If total QPS = 10,000 and canary weight = 5%,
then expected canary QPS ≈ 10,000 * 0.05 = 500 QPS.
```

## 6. Scaling & performance math

### 6.1 Why centralization can reduce p99 even if “one gateway” seems like a bottleneck

**💭 Assumption / hypothetical:** Suppose each of 20 application teams runs a distinct gateway with 5 unique filters. That’s 100 filter implementations to maintain, each with a bug risk and performance variability.

Centralizing into TAG reduces:

- duplicated logic (fewer bugs),
- inconsistent retry/timeouts (fewer cascades),
- and operational variance.

The tradeoff is TAG becomes a shared dependency, so it must be engineered as a “tier-0” service with strong SLOs and multi-region redundancy.

### 6.2 Filter cost budgeting

**🧠:** If TAG aims to keep gateway overhead small (say a few ms), then global filters must be extremely fast and non-blocking; expensive work (like scanning) must be asynchronous, which the blog explicitly does (publish event to MSK).

### 6.3 What changes at 10x / 100x scale

💭 Assumption / hypothetical: If one TAG instance can sustainably handle 5,000 requests/sec at target latency, then:

- at **10x** load (50,000 rps), you need ~10x more total capacity across instances/regions, and you must ensure global filters don’t become CPU-bound (because they execute for every request)
- at **100x** load (500,000 rps), TAG must be treated as a tier-0 system with aggressive autoscaling, multi-region failover, and strict abuse controls (rate limiting and banning become essential, which is why RGIL exists)

🧠 Engineering knowledge: In practice, the first bottleneck in a gateway is often “per-request fixed cost” (global filters + routing + TLS) rather than upstream network. TAG’s “compile config at startup” decision eliminates one major fixed cost class (runtime parsing), but you still must measure and budget filter overhead carefully.

## 7. Design decisions & alternatives

### 7.1 Build custom framework vs adopt a gateway product

| Choice | Pros | Cons |
|---|---|---|
| Buy/adopt gateway product | Faster initial adoption; ecosystem | Can mismatch mesh integration needs; plugin ecosystems can be complex; less flexibility |
| Build TAG on Spring Cloud Gateway (**📄**) | Full control; consistent developer UX; rapid custom filters | Platform maintenance burden; must keep up with security/perf requirements |

### 7.2 Config-first gateway (RAC) vs code-first gateway

| Choice | Pros | Cons |
|---|---|---|
| Config-first (**📄**) | Fast changes, shared components, standardization | Requires strong validation, change control, and dynamic reload story |
| Code-first | Flexibility per team | Duplicated effort, inconsistent policies, higher long-term maintenance |

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| Misconfigured route exposes internal service | Config audit alerts; security review checks | Security incident | Disable route quickly; roll back config | Strict route approval + policy as code; config linting |
| Gateway overload (CPU/GC) | p99 latency + error rate; saturation metrics | Wide API degradation | Scale TAG horizontally; shed load; rate limit | Capacity planning; cheap filters; async scanning |
| Bad filter causes outage | Error spikes after deploy | Partial/total outage | Disable filter by config; rollback | Feature flags per filter; staged rollouts |
| MSK publish failures | Publish error metrics | Loss of scan events | Retry with bounded backoff; drop non-critical | Async pipeline resiliency; circuit breaker |
| Service discovery mismatch | Upstream errors | 5xx spikes | Mesh config rollback | Strong integration tests; canary routes |

## 9. Critical evaluation

- **Strengths**
  - **📄** Standardizes gateway policies and makes external API exposure auditable and reviewable.
  - **📄** Startup-time config compilation avoids runtime parsing overhead.
  - **📄** Async schema scanning reduces critical path cost.

- **Potential weaknesses / missing details**
  - **🧠** Dynamic route updates are mentioned as future work; without safe hot-reload, config-first still needs redeploy cycles.
  - **🧠** Centralization concentrates risk: TAG becomes tier-0. The blog doesn’t detail multi-region failover strategy.
  - **🧠** Weighted routing at gateway layer can interact with session stickiness and caching; requires careful design.

## 10. Interview angle (Staff / Principal)

### How to present TAG in an interview

Present TAG as a platform decision:

- Many teams → many gateways → inconsistent policies and slow velocity.
- Build a shared “gateway runtime” with config-driven routes.
- Separate global policies (auth/session/scanning) from route policies (transforms/routing).
- Ensure performance by precompiling config at startup and making expensive work async.

### Follow-up questions with model answers

- **Q: How do you prevent config-driven gateways from becoming unsafe?**  
  **A:** Schema validation + policy as code + mandatory security review + change auditing + safe rollout mechanisms (canary, fast rollback).

- **Q: Why publish schema-only events instead of full payloads?**  
  **A:** It reduces privacy/security risk and decreases bandwidth/storage. Schema is enough for documentation and many detection tasks.

- **Q: What is the biggest operational risk of TAG?**  
  **A:** Centralization makes it tier-0. You need strong SLOs, regional redundancy, and fast rollback mechanisms.

### Common mistakes

- Treating the gateway as “just routing,” then re-implementing auth/rate limits inconsistently downstream.
- Putting heavy synchronous work into filters and destroying tail latency.

## 11. Key insights & reusable patterns

- **Config-first APIs** can accelerate releases *if* config validation and governance are strong.
- **Global filters** are the right place for uniform security/session policies.
- **Async side pipelines** (schema scanning to Kafka) let you add observability and governance without slowing the critical path.

## 12. Common misconceptions

- “A custom gateway means reinventing everything.”  
  **🧠:** TAG is a framework on top of Spring Cloud Gateway; Tinder leverages an existing gateway substrate but standardizes policy and developer UX.

- “Config-driven means no deploys.”  
  **🧠:** Not automatically—unless you implement safe dynamic reload, config changes still require rollout discipline.

## 13. Revision cheat sheet

- **Problem:** many inconsistent gateways → security/session inconsistency + slow reuse.  
- **Solution:** TAG = Spring Cloud Gateway + RAC, global filters + route filters, mesh discovery.  
- **Key flow:** global filters (RGIL, scanning→MSK, session), route match, envoy discovery, pre/post filters.  
- **Key claim:** startup-time config parsing → no runtime config overhead.

## 14. Self-test questions

Q1: Why is an API gateway a security-critical component?
<details><summary>Answer</summary>
It’s the public entry point into internal services. Bugs or misconfiguration can expose internal APIs, bypass auth, or allow abuse. Centralizing auth, rate limiting, and validation at the gateway reduces risk.
</details>

Q2: Why does compiling config at startup help performance?
<details><summary>Answer</summary>
You avoid parsing/validating configuration per request. Requests only need predicate evaluation and filter execution, which can be optimized and measured, improving tail latency predictability.
</details>

Q3: What tradeoff does global filtering introduce?
<details><summary>Answer</summary>
It enforces uniform policy but adds per-request overhead for all routes. Global filters must be extremely efficient and ordered carefully to avoid becoming the p99 bottleneck.
</details>

Q4: What additional engineering is required for config-driven routing to be safe?
<details><summary>Answer</summary>
Schema validation, policy-as-code checks, change approval, auditing/ownership, canary rollouts, and fast rollback. Without these, config becomes a high-risk deployment surface.
</details>

Q5: Why does TAG publish scan events to Kafka (MSK) asynchronously instead of synchronously?
<details><summary>Answer</summary>
📄 The blog describes the scan as an async event publish step (Figure 4 step 2). Async publishing avoids adding the full downstream pipeline cost to the request’s critical path, helping keep gateway latency low even while collecting metadata for schema registry and detection systems.
</details>

Q6: What’s the difference between “config processing latency” and “filter execution latency” in a gateway?
<details><summary>Answer</summary>
📄 “Config processing latency” is time spent parsing/validating/loading configuration. TAG aims to remove this from the request path by doing it at startup (Figure 3). 🧠 “Filter execution latency” is the runtime cost of evaluating predicates and running global + route filters (plus upstream I/O), which still exists and must be measured and budgeted.
</details>

## ✅ Source coverage map

| Source section / point | What it says (1 line) | Where covered in this note |
|---|---|---|
| Title + date | “How we built the Tinder API Gateway”, Oct 24, 2022 | Header (`> **Source:**`) |
| Authors | Lists 4 authors + titles | 📰 plain English first paragraph |
| Intro | TAG is critical for public APIs, strict authorization/security rules | 📰 intro; §2 problem; §3 solution |
| Intro | 500+ microservices + service mesh context | 📰 intro; Keywords (`service mesh`, `Envoy`) |
| Intro | Centralized control, security review before public exposure | 📰; §2 requirements; §7 tradeoffs |
| Intro | Fast updates to Recs/Match/Revenue APIs need streamlined shipping | 📰; §2 why needed |
| Intro | Threat model: 190 countries, bad actors | 📰; §2 why needed; §8 failures/ops |
| Challenges Before TAG | Multiple gateways across teams/stacks, hard to share/maintain | 📰 “Before TAG”; §2 previous architecture |
| Figure 1 | Session management inconsistent across APIs | 📰; Keywords (`session management`); §4 flow; (discussed as a problem) |
| Requirements list | “one umbrella”, per-team artifact, k8s microservice, config-driven, extensible | 📰 requirements bullets; §2 context and requirements |
| Requirements list | Transformations including HTTP→gRPC conversion | 📰; Keywords (`HTTP→gRPC`); §4 and §5.2 |
| Requirements list | Middleware: bot detection, schema registry scanning | 📰; Keywords (`scanning`, `schema-only`, `bot detection`) |
| Existing solutions | Evaluated AWS API GW, Apigee, Tyk, Kong, Express, KrakenD | 📰; §7 alternatives |
| Not optimal reasons | Mesh integration gaps, complexity/plugin ecosystems, language support, less flexibility | 📰; §7 comparison + discussion |
| “Let’s explore TAG” | JVM framework built on Spring Cloud Gateway | 📰; Keywords (`SCG`); §3 diagram; §5.2 |
| TAG capabilities list | Pre-built filters, custom filters, route configs in YAML/JSON | 📰; Keywords; §1 prerequisites; §5.1–5.2 |
| Figure 2 | High-level architecture: routes, discovery, filters | §3 architecture diagram; Keywords; §5.2 |
| Figure 3 | Startup pipeline: watcher → parser → manager → route locator → routes | §5.3 + Mermaid diagram |
| “No runtime config latency” | Runtime executes pre-built routes/filters, no per-request parsing | 📰; §5.3; §6.1 |
| “Real world usage” | Step-by-step request processing | §4 running example + sequence diagram |
| Figure 4 step 1 | RGIL maps IP to 3-letter country code for rate limit/bans | §4 steps; Keywords (`RGIL`); §5.4 |
| Figure 4 step 2 | Scanning publishes async schema-only events to MSK | §4 steps; Keywords; §5.5 |
| Figure 4 step 3 | Session management centralized global filter | §4 steps; Keywords; §5.4 |
| Figure 4 step 4 | Predicate match selects deployed route | §1.2; §4; Keywords (`predicate`) |
| Figure 4 step 5 | Envoy service discovery uses egress mapping | §1.4; §4; Keywords (`egress mapping`) |
| Figure 4 steps 6–7 | Pre-filters and post-filters in configured order | §1.3; §4; Keywords (`pre/post`) |
| Figure 4 step 8 | Gateway returns response to client | §4 sequence diagram |
| “API Gateway at Tinder today” | Teams build their own TAG instances, scale independently | 📰 closing; §6.3 tier-0 scaling; §7 design decisions |
| Figure 5 | API gateways powered by TAG across brands | 📰 closing; §7.1 build vs buy context |
| “Next blog” teaser | Next post will dive into writing route configurations | 📰 closing; §9 open questions |
| References list | Links to SCG docs + gateway vendor docs | References section (noted as from source list) |

## References

- [How we built the Tinder API Gateway](https://medium.com/tinder/how-we-built-the-tinder-api-gateway-831c6ca5ceca)
- 📄 From the source reference list:
  - `https://spring.io/projects/spring-cloud-gateway`
  - `https://cloud.spring.io/spring-cloud-gateway/reference/html/`
  - `https://docs.aws.amazon.com/apigateway/latest/developerguide/welcome.html`
  - `https://cloud.google.com/apigee/docs`
  - `https://tyk.io/blog/what-do-we-mean-by-batteries-included/`
  - `https://tyk.io/docs/plugins/supported-languages/`
  - `https://docs.konghq.com/gateway/latest/`
  - `https://www.express-gateway.io/docs/`
  - `https://www.krakend.io/docs/overview/`

