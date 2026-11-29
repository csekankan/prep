# Razorpay’s Authentication Revamp: Turbocharging Performance — Explained

> **Source:** [Razorpay’s Authentication Revamp: Turbocharging Performance](https://engineering.razorpay.com/razorpays-authentication-revamp-turbocharging-performance-b8bb9d750fe8) · Razorpay (Akash Patel) · 2023-10-20
> **Concept:** 12-payments-fraud-and-security
> **Related sources used:** [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519) · [Transactional Outbox Pattern](https://microservices.io/patterns/data/transactional-outbox.html)
> **Access notes:** The post was accessible via WebFetch (no Cloudflare 403 in this environment). Inline images are hosted on `miro.medium.com`; this note reconstructs each diagram in Mermaid and explains it.
> **Reading time:** ~55 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

📄 From the source: Razorpay started a “Decomp Initiative” to move from a monolith to microservices. Big flows like payments and orders were already decomposed into services, but requests still had to “detour” through the old monolith because the monolith was acting as a proxy only to do authentication and authorization.

📄 From the source: That extra hop (client → gateway → monolith → service) plus inefficiencies in the old system added substantial latency. The post claims this overhead contributed **up to ~60% of overall latency** in some flows.

📄 From the source: Improving the auth modules *inside* the monolith was hard. The monolith was “aging” and didn’t offer the flexibility to control authentication/authorization behavior at the **resource**, **merchant**, and **decomposed service** level. Razorpay wanted a centralized, modular, scalable alternative that removed the monolith dependency from the request path.

📄 From the source: The plan was to make Razorpay’s API gateway (called **Edge**) the “bouncer” at the door: it should decide who can access which APIs, and it should provide the correct **identity** information to downstream services.

📄 From the source: The key building block is a request token called **Passport**. Edge generates Passport only after a request is successfully authenticated and authorized.

📄 From the source: Passport is a **JWT** enriched with merchant identity and authentication details (which mechanism was used, which credentials were used, etc.). Edge appends Passport to the request when forwarding to microservices. Services then use in-house SDKs to verify and decode the token and extract identity details.

📄 From the source: Passport has three “salient features”:
- **Limited lifespan**: it has a predefined expiration period, so details stay current.
- **Internal use only**: it is added only to proxied requests inside Razorpay infrastructure, so only microservices consume it.
- **Single issuing authority**: Edge is the sole issuer, which standardizes validation and reduces vulnerability points.

📄 From the source: Implementing this required more than rewriting code. Edge needed the same “data” the monolith used for decisions (think: merchants, credentials, permissions, exceptions).

📄 From the source: Razorpay migrated authentication and authorization logic into Edge as **custom plugins**. Plugins can be toggled on/off per API, and each API can have separate configurations to support different authentication schemes.

📄 From the source: Data had to be synchronized in “near real-time” between the monolith and Edge. Razorpay created dedicated services responsible for keeping monolith and Edge data in sync. Some flows were synchronous, some asynchronous; for async they used the **transactional outbox pattern**.

📄 From the source: To avoid breaking live traffic, Razorpay introduced a **shadow mode** / **dual auth strategy**.
- Edge runs authn/authz evaluation, but **does not reject** requests if they “fail”.
- Edge still attaches the “results” as Passport to the monolith.
- The monolith remains the primary decision-maker.
- If the monolith detects deviations between its evaluation and Edge’s evaluation, it reports metrics/logs. Metrics include auth/authz disparities and identity mismatches.

📄 From the source: The end goal was **zero deviations** between Edge and the monolith. Deviations were root-caused and fixed until they reached “absolute zero”.

📄 From the source: Once deviations neared zero, Razorpay gradually disabled shadow mode so Edge became the real decision-maker and started rejecting unauthorized requests.

📄 From the source: This was risky because there were ~**400 APIs** with different auth methods (sometimes multiple). Bugs in migrated logic, missed data sync, or legacy merchant integrations could cause Edge to reject valid requests, leading to revenue loss and a degraded merchant experience.

📄 From the source: Razorpay built a feature to selectively disable shadow mode using criteria like:
1) **Resource being accessed**
2) **Auth scheme being used**
This allowed a cautious rollout: start with low-impact resources, gain confidence, then expand.

📄 From the source: Over about **a month**, Razorpay turned off shadow mode for ~400 APIs handling ~**3000 requests/sec**.

📄 From the source: After Edge became primary, it began rejecting unauthenticated traffic at about **~150 requests/sec** that previously reached the monolith.

📄 From the source: With Edge now providing correct identity, Razorpay could remove the monolith hop and send traffic directly to microservices.

📄 From the source: Sending 100% traffic directly to microservices on day one was too risky. Some APIs weren’t ready, some merchant integrations weren’t equal across auth schemes, and some microservices weren’t ready to support every merchant/use case.

📄 From the source: Razorpay needed selective diversion by:
- which API is being accessed,
- which merchant is calling,
- which auth scheme is used,
- whether the request is in **test** or **live** mode.

📄 From the source: They built a custom plugin on Edge called **`upstream-override`**. It compares request “context values” against pre-configured rules for the API. If it matches, it diverts a certain percentage of traffic to the new microservice. It can be enabled/disabled/updated within “a couple of minutes”, so they can react quickly.

📄 From the source: One of the first migrations was the **order creation API**. The service already existed as a microservice, but still depended on the monolith for authn/authz. The monolith hop was a major source of latency in a “linchpin” API in payment journeys, so removing the hop was valuable.

📄 From the source: They rolled out gradually: start with low-traffic merchants, then higher-volume ones. When merchant integration issues appeared, they used `upstream-override` to quickly redirect problematic traffic away from the new service while they fixed integration issues in parallel. They also communicated with targeted merchants to validate improvements.

📄 From the source: The reported result: overall **P99 latency reduced by 50%**.

📄 From the source: The post closes by saying this is “just the beginning”: with the framework in place, Razorpay can integrate more services and continue improving performance while keeping security strong.

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| Decomp Initiative | Razorpay’s effort to decompose a monolith into microservices while keeping critical flows working. |
| Monolith | The legacy, centralized application that previously handled many APIs and still performed authn/authz as a proxy. |
| Microservice | A decomposed service that owns a narrower responsibility (e.g., order creation) and can be routed to directly. |
| Proxy hop / extra hop | The added network + compute step of routing through the monolith just for authn/authz. |
| Latency | End-to-end time a request takes; the blog focuses on reducing high-percentile latency. |
| P99 latency | 99th percentile latency (1% slowest requests), often the main user-perceived pain in payment flows. |
| API gateway | The edge-layer reverse proxy that handles authn/authz, routing, and cross-cutting concerns before services. |
| Edge | Razorpay’s API gateway; the system that becomes primary for authn/authz and traffic steering. |
| Authentication (authn) | Proving “who you are” (e.g., verifying Basic Auth credentials or an OAuth token). |
| Authorization (authz) | Deciding “what you can do” (e.g., can this merchant call this API on this resource). |
| Resource | The API endpoint / domain object being accessed; used for config and gradual rollout. |
| Merchant | A Razorpay customer/integration partner whose identity and permissions affect routing and access. |
| Basic Auth | HTTP auth scheme using username/password (or key/secret) in an Authorization header. |
| OAuth | Delegated authorization protocol; here, one of the merchant auth schemes supported. |
| Credential | The secret/material used to authenticate (API key, token, etc.); referenced as part of Passport contents. |
| Identity | The resolved “who” of a request (merchant, user, app, etc.) propagated to downstream services. |
| JWT | A signed token format (RFC 7519) carrying claims; used as Razorpay’s internal Passport token. |
| Claims | Key/value fields inside a JWT (e.g., merchant_id, auth_scheme) that services use as identity/context. |
| Passport | Razorpay’s internal JWT generated by Edge after successful authn/authz, attached to proxied requests. |
| Issuer | The authority that creates/signs a token; Passport has a single issuer (Edge). |
| Expiration (TTL) | Token lifetime; Passport is short-lived to keep identity “fresh” and reduce risk. |
| In-house SDK | Library used by microservices to verify Passport signature and decode claims consistently. |
| Plugin | A gateway extension that runs in the request path (authn/authz, routing decisions, etc.). |
| Config per API | Ability to tune plugins and auth schemes on a per-endpoint basis for flexibility and safe rollout. |
| Data synchronization | Keeping Edge’s decision data consistent with monolith’s data so auth decisions match. |
| Near real-time | Synchronization with low delay; enough that auth decisions stay consistent during migration. |
| Transactional outbox | Pattern that writes “data change” and “event to publish” in one DB transaction, then publishes async. |
| Shadow mode | Running Edge authn/authz logic “for comparison” while the monolith still enforces allow/deny. |
| Dual auth strategy | Both Edge and monolith evaluate authn/authz; deviations are detected and fixed. |
| Deviation | Mismatch between Edge’s evaluation and the monolith’s evaluation (auth result or identity). |
| Metrics | Quantitative measurements (e.g., mismatch rate) emitted to monitor drift and safety during rollout. |
| Logs | Diagnostic event records used to root-cause mismatches and integration problems. |
| Feature / selective disablement | Mechanism to enable enforcement gradually by resource/auth scheme rather than flipping everything. |
| Context values | Request properties (API, merchant, auth scheme, test/live) used to decide routing. |
| `upstream-override` | Edge plugin that overrides routing upstream based on context rules, including percentage rollout. |
| Percentage-based routing | Sending X% of matching traffic to a new service (canary) to reduce blast radius. |
| Test vs live mode | Separation of sandbox/test traffic and production traffic; used as a routing dimension. |
| Merchant integration | A merchant’s specific client behavior; legacy quirks require special handling during migration. |
| Revenue loss risk | Business risk if valid merchant traffic is incorrectly rejected or broken by a rollout. |

## TL;DR (5 bullets max)

- **Razorpay removed a costly “auth proxy hop”** by moving authn/authz out of the monolith and into its API gateway (**Edge**), where it belongs for both security control and latency.
- **A short-lived internal JWT (“Passport”)** becomes the standardized identity envelope: Edge authenticates + authorizes, then attaches Passport to downstream services for consistent identity.
- **They made correctness measurable** via shadow mode (dual auth): Edge evaluates but doesn’t reject; mismatches vs monolith are logged/metric’d until they reach “zero deviations”.
- **They rolled out safely across ~400 APIs / ~3000 RPS** with selective enforcement controls and context-based routing (`upstream-override`) plus quick config changes.
- **Result:** reported **50% P99 latency reduction**, and Edge now rejects ~150 RPS of unauthenticated traffic that previously hit the monolith.

## 1. Prerequisites — concepts you need first

### API gateways and “edge” request processing
**What it is:** An API gateway is a reverse proxy at the boundary of your system. It terminates TLS, validates auth, applies quotas, and routes traffic to internal services.
**Why it matters here:** Razorpay’s whole revamp is “move authn/authz + routing controls to Edge”, so the gateway becomes the single entry policy point.
**How it works (tiny example):** A request to `POST /v1/orders` hits Edge. Edge runs plugins in order: (1) parse headers, (2) authenticate merchant, (3) authorize “can create order”, (4) route to the upstream service. Only then does it forward to the microservice.

### Authentication vs authorization (authn vs authz)
**What it is:** Authn answers “who are you?”; authz answers “are you allowed to do this action on this resource?”
**Why it matters here:** The monolith was acting as proxy solely for authn/authz; Edge must replicate both exactly to avoid breaking merchants.
**How it works (tiny example):** Basic Auth validates key+secret (authn). Authz then checks “merchant X can call order-create in live mode” (policy check).

### JWTs as signed identity envelopes
**What it is:** A JWT is a compact token with JSON “claims” signed by an issuer. Recipients verify the signature and trust the claims.
**Why it matters here:** Razorpay’s Passport is a JWT, so every microservice can safely consume identity without calling back to a central auth service.
**How it works (tiny example):** Edge signs a JWT with claims `{ merchant_id: "m_123", auth_scheme: "basic", mode: "live", exp: ... }`. The order service verifies signature, checks `exp`, then uses `merchant_id`.

### High-percentile latency (P99) and why “one extra hop” hurts
**What it is:** P99 is the 99th percentile latency; slow tails are often caused by queueing, GC pauses, cold caches, or extra network hops.
**Why it matters here:** The blog claims the monolith detour contributed up to 60% of latency and that removing it cut P99 by 50%.
**How it works (tiny example):** If a flow is `Edge → Monolith → Service`, each hop adds (network + serialization + scheduling). Tail latency compounds because the slowest component dominates.

### Shadow mode (dual run) as a migration safety technique
**What it is:** You run the new logic in parallel, but do not enforce it yet. You compare outputs against the old system until mismatch rates are effectively zero.
**Why it matters here:** Razorpay uses shadow mode so Edge can be proven equivalent to monolith before it starts rejecting traffic.
**How it works (tiny example):** Edge computes `allow/deny` and identity claims, but forwards anyway. Monolith computes its own decision. If they differ, emit a mismatch metric with a diagnostic log record.

### Transactional outbox pattern for reliable async data sync
**What it is:** Instead of publishing an event directly from business code, you write an outbox row in the same DB transaction as the state change. A separate publisher reads the outbox and sends events.
**Why it matters here:** Razorpay needed near real-time data sync from monolith to Edge without missing updates; the blog explicitly calls out transactional outbox for async flow.
**How it works (tiny example):** Monolith updates merchant permissions and writes an outbox event `merchant_permissions_updated(m_123)` in one transaction. A relay publishes it; Edge consumes and updates its cache/store.

## 2. The problem

📄 From the source: Razorpay had already decomposed key flows (payments, orders) into microservices, but requests still routed through the monolith because the monolith provided authentication and authorization.

### Requirements (what the new design must achieve)
- **Functional**
  - Authenticate merchants using multiple schemes (Basic Auth, OAuth).
  - Authorize at multiple “levels”: per API/resource, per merchant, and per downstream service needs.
  - Support legacy exceptions and merchant-specific integrations without weakening security.
  - Provide downstream services a consistent identity object for request handling and auditing.
- **Non-functional**
  - Reduce latency, especially tail latency (P99) in payment journeys.
  - Support ~400 APIs with mixed auth schemes, safely.
  - Roll out gradually with minimal revenue-risk blast radius.
  - Keep auth decisions consistent during migration (goal: zero deviations).
  - Maintain operational agility: enable/disable quickly, observe mismatches, and recover fast.

### Previous architecture (why it broke)
📄 From the source: The monolith became an “auth proxy”. Even if order creation lived in a microservice, the request took a detour:
- Client → Edge → **Monolith (auth proxy)** → Order service

📄 From the source: This extra hop and the monolith’s inefficiencies contributed significant latency—up to **~60%** of overall latency in some cases.

📄 From the source: Upgrading auth modules in the monolith was “monumental” and lacked flexibility for fine-grained, per-resource/per-merchant/per-service control.

### Why the new solution is necessary
🧠 Engineering knowledge: If the gateway can authenticate/authorize and attach an identity envelope, downstream services can rely on it without calling a central monolith. This removes hop latency, reduces coupling, and concentrates security policy where it’s observable and controllable.

## 3. The solution at a glance

📄 From the source: Make **Edge** the primary authn/authz system and identity provider. Introduce **Passport** (internal JWT) as the standard identity token. Use shadow mode to reach “zero deviations”. Then route traffic directly to microservices using a context-based routing plugin (`upstream-override`).

```mermaid
flowchart LR
  C[Merchant client] -->|HTTPS request| E["Edge (API gateway)"]

  subgraph EDGE["Edge: request pipeline"]
    A1["AuthN plugin(s)\n(Basic Auth, OAuth, legacy exceptions)"]
    A2["AuthZ plugin(s)\n(resource & merchant rules)"]
    P["Passport issuer\n(short-lived JWT)"]
    R["upstream-override\n(context-based routing)"]
    A1 --> A2 --> P --> R
  end

  E --> EDGE

  R -->|route| S1["Microservice (e.g., Orders)"]
  R -->|fallback route| M["Legacy monolith\n(auth proxy + legacy behaviors)"]

  S1 -->|verify Passport via SDK| V1["Passport verification\n(in-house SDK)"]
  M -->|during migration| S1
```

One-paragraph explanation: Edge becomes the single entry point that both (1) makes the allow/deny decision and (2) attaches a signed identity (Passport). During migration, Edge runs in shadow mode to compare decisions vs the monolith. Once correct, Edge enforces auth and can route selected traffic directly to microservices using `upstream-override`, while retaining the ability to quickly fall back.

## 4. How it works — step by step

### Running example: `POST /v1/orders` from merchant `m_123` (Basic Auth, live mode)

💭 Assumption / hypothetical: The merchant calls Razorpay’s order creation API using Basic Auth (API key + secret) and expects a JSON response with an `order_id`. This is consistent with the blog choosing “order creation API” as an early migration target but the exact request/response fields are illustrative.

Example request (illustrative):

```http
POST /v1/orders
Authorization: Basic <base64(key:secret)>
X-RZP-Mode: live
Content-Type: application/json

{"amount": 12500, "currency": "INR", "receipt": "rcpt_001"}
```

### Numbered flow (steady state, Edge enforcing + direct-to-service routing)

1. **Client → Edge**
   - The merchant client sends `POST /v1/orders` to Edge.
2. **Edge authenticates (authn)**
   - Edge’s authn plugin validates Basic Auth credentials.
   - It resolves identity context (merchant id, auth scheme used, etc.).
3. **Edge authorizes (authz)**
   - Edge’s authz plugin checks whether `m_123` is allowed to call `orders.create` in live mode.
4. **Edge issues Passport**
   - Edge generates a short-lived JWT (Passport) with identity claims (merchant id, auth scheme, possibly credential id, mode).
   - Edge appends Passport to the proxied request (internal header).
5. **Edge routes to the correct upstream**
   - `upstream-override` evaluates context (API, merchant, auth scheme, mode) against configured rules.
   - If the canary rule matches, route to Orders microservice; otherwise route to monolith (fallback).
6. **Orders service verifies Passport**
   - The service uses an in-house SDK to verify JWT signature and decode claims.
   - It uses `merchant_id` to enforce domain rules (separate from gateway authz), to tag logs, and to record audits.
7. **Response**
   - Orders service creates the order and returns response to Edge, which forwards to client.

### Sequence diagram: shadow mode (dual auth) vs steady state

```mermaid
sequenceDiagram
  participant C as Client
  participant E as Edge gateway
  participant M as Monolith (legacy auth)
  participant S as Orders service
  participant O as Observability

  rect rgb(245,245,245)
    note over C,E: Shadow mode (Edge evaluates but does not reject)
    C->>E: POST /v1/orders (Basic Auth)
    E->>E: Evaluate authn/authz (shadow)
    E->>M: Forward request + Passport (shadow result)
    M->>M: Evaluate authn/authz (enforced)
    M->>O: Emit metrics/logs if mismatch vs Edge
    M->>S: Forward to Orders service (during migration)
    S->>S: Business logic (create order)
    S-->>M: Response
    M-->>E: Response
    E-->>C: Response
  end

  rect rgb(235,255,235)
    note over C,E: Steady state (Edge enforces + routes directly)
    C->>E: POST /v1/orders (Basic Auth)
    E->>E: Authenticate + authorize (enforced)
    E->>E: Issue Passport (JWT)
    E->>S: Route directly (upstream-override)
    S->>S: Verify Passport (SDK), create order
    S-->>E: Response
    E-->>C: Response
  end
```

## 5. Deep dive — internals

### Edge as a “policy enforcement point”
In simple terms: Edge becomes the place where “is this request allowed?” is decided, so downstream services don’t depend on the monolith for security gates.

📄 From the source: Edge is responsible for deciding who can “get in”, ensuring only authorized traffic reaches Razorpay APIs, and providing correct user identity.

What runs where (conceptual):
- **At Edge (synchronous, on request path):**
  - parse request
  - authenticate
  - authorize
  - issue Passport
  - route to upstream (service or monolith)
- **In services (synchronous, on request path):**
  - verify Passport (signature + expiration)
  - use identity claims for domain-level decisions and observability

Visual: request pipeline stages (generic gateway plugin chain).

```mermaid
flowchart TD
  IN["Incoming request"] --> P1["Parse + normalize\n(path, headers, mode)"]
  P1 --> P2["AuthN plugin\n(Basic/OAuth/legacy)"]
  P2 --> P3["AuthZ plugin\n(resource/merchant rules)"]
  P3 --> P4["Passport issuer\n(sign JWT + attach)"]
  P4 --> P5["Routing plugin\n(upstream-override)"]
  P5 --> OUT["Forward to upstream\n(service or monolith)"]
```

🧠 Engineering knowledge: This structure gives you a single chokepoint for security controls and measurement. It also reduces “auth library sprawl” where each microservice implements auth slightly differently.

### Passport (internal JWT) design: claims, TTL, issuer, and verification
In simple terms: Passport is a short-lived signed token that tells downstream services “Edge already authenticated+authorized this request, and here is the identity context.”

📄 From the source: Passport is a JWT token enriched with merchant identity and auth mechanism details; it is generated by Edge and appended to the request.

#### What Passport likely contains (illustrative claims model)
💭 Assumption / hypothetical: The blog does not list exact JWT claim names. A minimal model that matches the stated intent could look like:

| Claim | Example | Why it exists |
|---|---|---|
| `iss` | `edge` | Allows services to ensure the token was issued by Edge (single issuing authority). |
| `exp` | epoch seconds | Enforces limited lifespan. |
| `merchant_id` | `m_123` | Primary identity used by services. |
| `auth_scheme` | `basic` | Lets services understand which auth method was used (useful for auditing and routing). |
| `mode` | `live` | Supports test/live routing and policy differences. |
| `credential_id` | `cred_789` | Identifies which key/token was used without exposing the secret. |
| `scopes` / `capabilities` | `["orders.create"]` | Optional: helps services enforce finer permissions without DB lookups. |

🧠 Engineering knowledge: JWTs are not magical “authorization”; they are a *signed assertion*. You still need to choose:
- what claims are trusted,
- how short the TTL is,
- how signing keys rotate,
- what to do on verification failures.

#### Verification in microservices (in-house SDK)
📄 From the source: services use in-house SDKs to verify and decode the token.

How verification generally works:
1. **Extract Passport** from internal header.
2. **Verify signature** against Edge’s public key(s) / shared secret (depending on algorithm).
3. **Validate token invariants**: `exp` not expired, `iss` matches expected, required claims present.
4. **Construct identity context** for application code and observability.

Worked example (simplified):
- If Passport expires after 60 seconds (💭 hypothetical TTL), and a request arrives with `exp < now`, the service rejects with 401/403 and emits a metric “passport_expired”.

Why “single issuing authority” matters:
- Services do not need to trust multiple issuers, which reduces confusion and limits attack surface.
- Rotation can be centralized.

### Migrating authn/authz logic into Edge via plugins
In simple terms: Razorpay moved the code that used to live inside the monolith into Edge as modular plugins so they can configure and roll out behavior per API.

📄 From the source: They decomposed authn/authz into separate custom plugins on Edge, toggleable per API and configurable per API to support different auth schemes.

Why plugins are operationally useful:
- You can enable a plugin for `POST /v1/orders` without affecting `GET /v1/payments`.
- You can keep legacy exception handling close to the edge, instead of duplicating it across services.

Configuration model (illustrative):

```text
api: POST /v1/orders
plugins:
  authn:
    schemes: [basic, oauth]
    legacy_exceptions: [merchant_allowlist: m_legacy_42]
  authz:
    policy: orders.create
  passport:
    ttl_seconds: 60
  upstream_override:
    rules:
      - match: {merchant_id: m_123, auth_scheme: basic, mode: live}
        route_to: orders_service
        percent: 25
```

💭 Assumption / hypothetical: The exact knobs differ, but the blog’s described “resource/auth-scheme based selective disablement” and “context-based routing” imply a configuration structure like this.

### Data synchronization between monolith and Edge (and why it’s hard)
In simple terms: Edge can’t make correct auth decisions unless it has the same facts the monolith used (merchants, keys, permissions, exceptions), and those facts change all the time.

📄 From the source: To make informed decisions, Edge needed access to the same data as the monolith. Dedicated services maintain near real-time sync. Sync vs async depends on use case; async uses the transactional outbox pattern.

#### What kinds of data need sync (typical authn/authz inputs)
🧠 Engineering knowledge (generic):
- merchant record (status: active/suspended)
- API keys / token metadata (revoked, rotated)
- permissions, feature flags, allowlists/denylists
- merchant-specific integration settings and exceptions

If Edge lacks fresh data, you get one of two bad outcomes:
- **False reject:** Edge rejects a valid request (revenue + trust loss).
- **False allow:** Edge allows an invalid request (security incident).

#### Transactional outbox in this context (worked example)
Assume the monolith is source-of-truth for merchant auth config.

Step-by-step (async sync path):
1. Monolith updates `merchant_permissions` table for `m_123`.
2. In the **same DB transaction**, it inserts an outbox row:
   - `event_type = merchant_permissions_updated`
   - `payload = {merchant_id: m_123, version: 778}`
3. A relay process reads outbox rows and publishes events to a bus/queue.
4. The Edge sync service consumes the event and updates Edge’s data store/cache.
5. The outbox row is marked published (or deleted) after successful publish.

Why this helps:
- You never have “DB commit succeeded but event publish failed” without a recovery path.
- You can replay from outbox offsets to re-sync after downtime.

Visual: outbox-based sync.

```mermaid
flowchart LR
  subgraph MONO["Monolith DB"]
    T1["merchant_* tables"]
    O1["outbox table"]
  end
  APP["Monolith app"] -->|"tx: update merchant_* + insert outbox"| MONO
  RELAY["Outbox relay"] -->|"poll + publish"| BUS["Event bus / queue"]
  BUS -->|"consume"| ESYNC["Edge sync service"]
  ESYNC -->|"update"| EDGEDB["Edge data store/cache"]
```

### Shadow mode + dual auth: measuring correctness before enforcing
In simple terms: Razorpay didn’t “flip the switch”. They ran Edge and monolith in parallel and treated mismatches as bugs until they hit zero.

📄 From the source: In shadow mode, Edge authenticates/authorizes but doesn’t reject failures; it propagates results (Passport) to the monolith which enforces. Deviations are reported via metrics/logs; key metrics include auth/authz disparities and identity mismatches.

#### What counts as a “deviation” (concrete examples)
🧠 Engineering knowledge (typical):
- Edge says “allow” but monolith says “deny” (or vice versa).
- Edge and monolith agree “allow”, but identity differs (Edge thinks merchant is `m_123`, monolith thinks `m_124`).
- Edge recognizes auth scheme as `basic`, monolith interprets as `oauth` due to parsing quirks.

#### Instrumentation pattern (illustrative)
When both evaluations exist, you can emit:
- `mismatch_total{api, auth_scheme, mode, mismatch_type}`
- `identity_mismatch_total{api, field}`
- sampled logs with request identifiers and both computed identities (redacting secrets)

Visual: mismatch detection loop.

```mermaid
flowchart TD
  REQ["Request"] --> EDGEVAL["Edge evaluates\n(authn/authz + identity)"]
  REQ --> MONOVAL["Monolith evaluates\n(authn/authz + identity)"]
  EDGEVAL --> COMP["Compare results"]
  MONOVAL --> COMP
  COMP -->|match| OK["No action"]
  COMP -->|mismatch| OBS["Metrics + logs"]
  OBS --> RC["Root-cause + fix"]
  RC --> EDGEVAL
```

📄 From the source: Their target was “absolute zero” deviations before Edge started rejecting requests.

### Selective shadow-mode disablement (resource + auth scheme)
In simple terms: they built a “safety lever” to enable enforcement in slices, not all at once.

📄 From the source: They could selectively disable shadow mode by resource being accessed and auth scheme being used. They started with low-impact resources.

Why these dimensions help:
- **Resource**: lets you avoid flipping enforcement on critical payments APIs before confidence.
- **Auth scheme**: lets you isolate tricky legacy Basic Auth integrations from simpler OAuth cases (or vice versa).

💭 Assumption / hypothetical: An internal config might resemble:
- disable shadow mode for `GET /v1/merchants/*` using OAuth
- keep shadow for `POST /v1/orders` using Basic Auth until mismatch rate is near zero

Worked example (illustrative enforcement matrix):

| Resource / API slice | Auth scheme | Shadow mode? | What actually happens | Why you start here |
|---|---:|---:|---|---|
| `GET /v1/merchants/*` | OAuth | Off | Edge enforces allow/deny | Lower blast radius, simpler identity mapping |
| `POST /v1/orders` | OAuth | On | Edge evaluates, monolith enforces | Gather mismatch data on a high-value API first |
| `POST /v1/orders` | Basic | On | Edge evaluates, monolith enforces | Basic Auth often has more legacy quirks, defer enforcement |
| `POST /v1/payments/*` | Any | On | Edge evaluates, monolith enforces | Very high impact, wait until confidence is highest |

### `upstream-override`: context-based routing + fast rollback
In simple terms: this plugin decides whether a request should go to the new microservice or still go through the monolith, based on who is calling and how.

📄 From the source: Edge’s custom plugin `upstream-override` compares request context to pre-configured rules and diverts a percentage of traffic to the new microservice; context includes API, merchant identity, auth scheme, and test/live mode. Config changes take “a couple of minutes”.

#### Why context-based routing is the right tool here
🧠 Engineering knowledge:
- Different merchants can have different client behaviors, retries, header quirks, or legacy expectations.
- Some auth schemes might not be fully supported by new services yet.
- Some services may lag in feature parity.

By routing on context, you get:
- **Canary by merchant**: pick low-traffic merchants first.
- **Canary by mode**: route test mode first, then live.
- **Canary by scheme**: route OAuth first if Basic Auth has more legacy quirks.
- **Fast rollback**: flip config to route back to monolith immediately if errors spike.

#### Worked example rule set (illustrative)

| Rule | Match | Route | Percent |
|---|---|---|---|
| R1 | API=`POST /v1/orders`, mode=`test` | orders microservice | 100% |
| R2 | API=`POST /v1/orders`, mode=`live`, merchant=`m_123` | orders microservice | 25% |
| R3 | API=`POST /v1/orders`, mode=`live`, auth_scheme=`basic` | monolith | 100% (default until ready) |

📄 From the source: They started with low-traffic merchants and progressed to higher volumes, using the plugin to redirect problematic traffic away from migration while fixing integrations.

### Putting it together: eliminating the monolith proxy hop
In simple terms: once Edge can (1) authenticate and (2) provide identity, the monolith is no longer required as an auth proxy, and traffic can be routed directly to the target service.

📄 From the source: After Edge could effectively authenticate and provide correct identity, the next step was letting traffic flow directly to microservices; order creation API was an early target.

Visual: before vs after.

```mermaid
flowchart LR
  subgraph BEFORE["Before: monolith as auth proxy"]
    C1[Client] --> E1["Edge"] --> M1["Monolith (auth proxy)"] --> S1["Orders microservice"]
  end

  subgraph AFTER["After: Edge as auth + router"]
    C2[Client] --> E2["Edge (authn/authz + Passport)"] --> S2["Orders microservice"]
  end
```

## 6. Scaling & performance math

📄 From the source: Turning off shadow mode for ~400 APIs handled ~3000 requests/sec. Edge began rejecting unauthenticated traffic at ~150 requests/sec. They report a 50% P99 reduction after migrating order creation traffic (and more generally removing the proxy hop).

### Where the latency likely came from (conceptual)
📄 From the source: The monolith hop could contribute up to 60% of overall latency in some flows.

🧠 Engineering knowledge: An extra hop typically adds:
- network RTT + TLS overhead (if not reused)
- serialization/deserialization and request copying
- thread scheduling + queueing inside the proxy service
- extra DB/cache lookups if the proxy performs heavy logic

### Back-of-envelope: impact of removing one hop
💭 Assumption / hypothetical: Suppose a P99 request previously looked like:
- Edge processing: 10 ms
- Monolith auth proxy hop: 40 ms
- Orders service: 30 ms
Total: 80 ms P99

If you remove the monolith hop (40 ms), you get 40 ms total, a 50% reduction. This aligns with the blog’s reported 50% P99 improvement and the claim that the hop could be a dominant portion of latency.

Key point: you don’t need every request to be “faster”. Improving the slow tail often comes from removing the noisiest component (the monolith proxy) which might have GC pauses, saturated pools, or lock contention.

### Throughput math around “rejecting earlier”
📄 From the source: Edge rejects ~150 requests/sec of unauthenticated traffic that used to land on the monolith.

💭 Assumption / hypothetical: If each unauthenticated request previously consumed ~5 ms of monolith CPU time (parsing + auth checks + logging), then:
- saved CPU = \(150 \times 5\text{ ms} = 750\text{ ms CPU/sec}\) ≈ 0.75 CPU cores

Even if the actual CPU cost differs, the direction is reliable: rejecting at the edge reduces wasted downstream work and frees capacity for real traffic.

### What changes at 10× / 100× scale
🧠 Engineering knowledge:
- At higher RPS, the monolith proxy hop becomes a scalability choke point (connection pools, thread pools, DB hot rows).
- Centralizing auth at Edge can also become a bottleneck if Passport verification/signing is expensive or if policy lookups require synchronous DB calls.

Design implications:
- Cache authz inputs at Edge (with safe invalidation) to keep request-path DB hits low.
- Use efficient JWT signing/verification (keys + algorithms) and rotate keys without outages.
- Keep Passport TTL short but not so short that clock skew causes false rejects.

## 7. Design decisions & alternatives

### Why “Edge issues Passport” instead of “each service authenticates”
📄 From the source: Services rely on Edge for correct identity; Edge issues a standardized Passport.

Comparison:

| Approach | Pros | Cons | When to choose |
|---|---|---|---|
| **Gateway-centric auth + Passport** (Edge) | Single policy point, consistent identity, removes monolith hop, simpler services | Edge becomes critical component, needs strong correctness + key management | Many services, many auth schemes, need centralized control and routing |
| Service-level auth everywhere | No single bottleneck, each service can evolve | Inconsistent behavior, duplicated security logic, harder rollouts | Very small system, few services, uniform auth scheme |
| Dedicated auth service (introspection) | Central decision engine, easier revocation | Adds network call per request unless cached, can become another hop | When tokens must be revocable instantly or policy is complex and centralized |
| Keep auth in monolith | No migration work | Latency + coupling + limited flexibility | Only as a temporary compatibility strategy |

### Why shadow mode first (vs big-bang cutover)
📄 From the source: They ran Edge in shadow mode until deviations were zero.

🧠 Engineering knowledge: For authn/authz, correctness is binary and failures are expensive. Shadow mode converts “unknown correctness” into “measured correctness” before enforcement.

### Why context-based routing (merchant + scheme + mode) is better than API-only routing
📄 From the source: They route based on API, merchant, auth scheme, and test/live mode.

🧠 Engineering knowledge: API-only routing assumes all merchants behave the same. In payments, that’s rarely true. Context routing lets you isolate fragile integrations and reduce blast radius.

## 8. Failure scenarios & operations

The table below combines the blog’s migration risks with common gateway-auth operational issues.

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| Edge authn bug rejects valid merchants | Spike in 401/403, mismatch metrics (during shadow), merchant complaints | Revenue loss, broken checkouts/integrations | Roll back enforcement for affected resource/scheme, route back to monolith | Shadow mode, per-resource/per-scheme rollout, automated canary guardrails |
| Data sync lag or misses (Edge sees stale permissions) | Mismatch metrics, audit logs, sync consumer lag metrics | False reject or false allow | Force resync, replay outbox/events, temporarily fall back to monolith | Transactional outbox, idempotent consumers, versioned updates |
| Passport verification failures in services | Service metrics `passport_invalid`, elevated 5xx/4xx | Requests fail at service even if Edge allowed | Rotate keys correctly, roll back key, fallback to monolith path temporarily | Central key management, staged key rotation, tight SDK versioning |
| Clock skew causes Passport `exp` failures | Increase in expired-token errors concentrated on certain hosts | Intermittent auth failures | NTP fix, temporarily widen leeway, adjust TTL | Time sync enforcement, bounded TTL + leeway |
| `upstream-override` misconfiguration routes wrong traffic | Error spikes for specific merchants/schemes, routing logs | Incorrect behavior, integration breakage | Revert config within minutes (as blog notes), route back to monolith | Config validation, “dry run” mode, guardrails per merchant |
| Edge capacity saturation (CPU) | Increased gateway latency, queueing metrics | Tail latency worsens, possible outages | Scale Edge horizontally, shed load, reduce heavy checks | Efficient auth checks, caching, rate limiting, protect signing operations |
| Legacy merchant exception missed during migration | Mismatch logs show specific merchant patterns | Breaks a subset of merchants | Add exception handling in plugin config, route that merchant to monolith until fixed | Merchant allowlists, exhaustive test suites + replay traffic |

## 9. Critical evaluation

### Strengths
- **Correctness-first migration:** Shadow mode with mismatch metrics is the right pattern for auth migrations.
- **Centralized identity envelope:** Passport makes downstream services simpler and more consistent.
- **Operational agility:** The post emphasizes config-driven plugins and minute-level routing changes, critical for payments.
- **Business-aware rollout:** Merchant-level canaries and communication acknowledge real-world integration variance.

### Weaknesses / hidden assumptions
- **Edge becomes a critical trust anchor:** If Edge is compromised or misconfigured, the whole system is impacted.
- **Key management is non-trivial:** The blog doesn’t discuss JWT signing algorithms, key rotation, or replay resistance.
- **Policy drift risk:** Over time, policies in Edge vs service-level expectations can diverge unless continuously tested.
- **“Internal use only” depends on network boundaries:** If Passport is in a header, you must ensure it cannot be injected by external clients (strip external headers, mTLS between hops, etc.).

### Improvements (practical next steps)
🧠 Engineering knowledge (generic improvements):
- Add **formal contract tests**: replay real traffic samples through both Edge and monolith eval engines and assert equivalence.
- Build a **policy simulator**: given context (merchant, scheme, resource), show allow/deny and the reason chain.
- Harden Passport transport: strip incoming Passport headers at the edge; use internal-only header names; enforce mTLS.
- Emit “reason codes” for denies so merchant support can debug quickly without log-diving.

## 10. Interview angle (Staff / Principal)

### How to present this design
Tell the story as: “We removed a legacy choke point by shifting auth to the gateway and standardizing identity propagation, while guaranteeing correctness with shadow mode and safe rollout via context routing.”

Highlight:
- why the monolith proxy hop hurt P99,
- how Passport changes the downstream contract,
- how shadow mode made correctness measurable,
- how routing rules limited blast radius and enabled fast rollback.

### Follow-up questions (with model answers)

1) **Q: How do you prevent an external client from forging Passport?**  
<details><summary>Answer</summary>
Strip any incoming Passport header at the edge, then re-add it internally. Use a signature scheme with keys only Edge possesses. Optionally use mTLS between Edge and services and validate `iss`/audience claims. Treat Passport as internal-only by enforcement, not by convention.
</details>

2) **Q: What does “zero deviations” actually mean, and how do you measure it?**  
<details><summary>Answer</summary>
It means Edge and monolith produce identical allow/deny and identity outputs for the same request contexts. Measure with mismatch metrics keyed by API, merchant, auth scheme, and mode; sample logs with both computed identities; drive mismatch rate to (near) 0 before enforcement. Keep ongoing monitoring after cutover to catch regressions.
</details>

3) **Q: Why not just do token introspection via a centralized auth service?**  
<details><summary>Answer</summary>
Introspection adds a network dependency per request unless aggressively cached and is itself a new hop. In this design, Edge is already on the path, so generating a signed Passport avoids extra calls. If instant revocation is needed, you can combine Passport with short TTL + revocation lists at Edge.
</details>

4) **Q: How would you handle key rotation for Passport safely?**  
<details><summary>Answer</summary>
Publish a key set (JWKs) that services/SDK can use to verify. Roll out rotation in stages: add new verification key first (accept both), then start signing with new key, then remove the old verification key after TTL window. Monitor verification errors during rollout.
</details>

5) **Q: What are the biggest operational risks in moving auth to the gateway?**  
<details><summary>Answer</summary>
Gateway becomes a single point of failure and a bottleneck; auth bugs have revenue impact; misconfigurations can route or deny incorrectly; data sync correctness is crucial; and identity headers must be protected from injection/replay.
</details>

6) **Q: If a merchant reports failures after rollout, what’s your first move?**  
<details><summary>Answer</summary>
Use context-based routing to immediately route that merchant back to the monolith (or disable enforcement for the relevant resource/scheme). Then inspect mismatch logs (if still in dual-run) and gateway logs/metrics to root-cause. Restore gradual rollout once fixed.
</details>

### Common mistakes candidates make
- Treating JWTs as “secure by default” without discussing key rotation, injection, or transport boundaries.
- Ignoring migration safety: not explaining shadow mode and rollback levers.
- Optimizing average latency instead of tail latency (P99) and business impact.

## 11. Key insights & reusable patterns

- **Move auth to the edge, but prove equivalence first.**
- **Standardize identity propagation** (Passport) so microservices don’t re-implement auth.
- **Use shadow mode + mismatch metrics** as a correctness harness for sensitive rewrites.
- **Route by context (merchant/scheme/mode)** to limit blast radius in heterogeneous payment ecosystems.
- **Prefer config-driven control planes** (enable/disable in minutes) for operational resilience.

## 12. Common misconceptions

- “If it’s internal, header-based identity is safe.”  
  Not automatically. You must strip external headers and enforce trusted boundaries.
- “JWT means authorization is solved.”  
  JWT is a container. Your system still defines what claims mean and when to trust them.
- “If average latency improves, users feel it.”  
  In payments, tails dominate perceived slowness. P99 is often the real UX driver.
- “You can migrate auth like any other feature.”  
  Auth failures directly cause revenue + security impact; you need stricter safety rails.

## 13. Revision cheat sheet

- **Goal:** remove monolith from request path by moving authn/authz to Edge.
- **Core artifact:** Passport = short-lived JWT issued by Edge, verified by services via SDK.
- **Safety method:** shadow mode (dual auth) → measure mismatches → fix until “zero deviations”.
- **Rollout levers:** selective enforcement by resource + auth scheme; traffic routing by merchant + scheme + mode.
- **Routing tool:** `upstream-override` plugin; canary + fast rollback.
- **Numbers (from source):** up to 60% latency from monolith hop; ~400 APIs; ~3000 RPS; ~150 RPS rejected; 50% P99 reduction.

## 14. Self-test questions

1) Why does removing one proxy hop often improve P99 more than P50?  
<details><summary>Answer</summary>
Because tail latency is dominated by the slowest component and queueing effects. A monolith proxy can add variable delay (GC, contention). Removing it eliminates a major tail contributor even if medians are already acceptable.
</details>

2) In shadow mode, what is the “ground truth” for allow/deny? Why?  
<details><summary>Answer</summary>
The legacy monolith is the ground truth initially because it’s what production traffic historically depended on. Shadow mode compares Edge to monolith to find and fix mismatches before switching enforcement.
</details>

3) What does the transactional outbox protect you from in data sync?  
<details><summary>Answer</summary>
It protects against losing events when the DB commit succeeds but event publishing fails (or vice versa). The outbox creates a durable record that can be retried/replayed until published.
</details>

4) Name three context keys used for routing in `upstream-override`.  
<details><summary>Answer</summary>
API being accessed, merchant identity, auth scheme, and test/live mode (the blog lists these).
</details>

5) What are two concrete ways Passport could be abused if not protected?  
<details><summary>Answer</summary>
External clients could inject a fake Passport header if Edge doesn’t strip it. Attackers could replay a stolen Passport if TTL is too long or internal traffic isn’t protected.
</details>

6) Why is “single issuing authority” a security and operability win?  
<details><summary>Answer</summary>
Services only need to trust one issuer and one validation process. Key rotation, claim conventions, and verification behavior are centralized, reducing mismatch and attack surface.
</details>

7) During rollout, why route low-traffic merchants first?  
<details><summary>Answer</summary>
It limits blast radius: fewer affected requests if there is a bug or integration mismatch. It also gives you time to observe issues before scaling to higher volume merchants.
</details>

## ✅ Source coverage map

| Source section / point | What it says (1 line) | Where covered in this note |
|---|---|---|
| Intro: Decomp Initiative | Decompose monolith to microservices; payments/orders moved | 📰 (opening) · §2 |
| Monolith as auth proxy | Decomposed flows still detour via monolith for auth | 📰 · §2 · Diagram “Before vs After” |
| Latency claim | Extra hop + monolith inefficiencies add latency, up to 60% | 📰 · §2 · §6 |
| Need for new solution | Monolith hard to upgrade; lacks flexibility at resource/merchant/service level | 📰 · §2 |
| Claim: 50% reduction | Using API gateway unlocks transformation; latencies reduced by 50% | 📰 · TL;DR · §6 |
| Diagram: monolith proxy | Visual of monolith acting as proxy for auth | Recreated in Mermaid in §5 “Before vs After” |
| Vision: Auth@Razorpay | Blueprint: Edge as decision-maker for authn/authz | 📰 · §3 · §5 |
| Role of Edge | Edge decides who can access and provides correct identity | 📰 · §5 “policy enforcement point” |
| Diagram: Edge primary | Visual of Edge as primary auth layer | Mermaid architecture diagram in §3 |
| Passport concept | Token assigned after successful authn/authz | 📰 · §5 “Passport design” |
| Passport is JWT | JWT with merchant identity/auth mechanism/credentials | 📰 · §5 “claims model” |
| Passport features | Limited lifespan, internal-only, single issuer | 📰 (Passport bullets) · §5 |
| Diagram: Passport forwarding | Edge appends Passport and forwards to services | §3 diagram · §4 flow · §5 verification |
| Migration: plugins | Authn/authz moved into Edge as custom plugins, configurable per API | 📰 · §5 “plugins” |
| Data sync requirement | Edge needs same data as monolith; near real-time sync | 📰 · §5 “data synchronization” |
| Transactional outbox | Async sync uses transactional outbox pattern | 📰 · §1 prerequisite · §5 outbox diagram |
| Shadow mode | Edge evaluates but doesn’t reject; monolith enforces; Passport propagated | 📰 · §4 sequence (shadow) · §5 |
| Metrics & logs | Monolith reports auth/identity mismatches vs Edge | 📰 · §5 “instrumentation pattern” |
| Goal: zero deviations | Fix until absolute zero | 📰 · §5 “zero deviations” |
| Gradual disablement need | ~400 APIs, multiple auth methods, risk of false rejects and revenue loss | 📰 · §2 requirements · §5 selective disablement |
| Selective disablement criteria | Disable shadow mode by resource and auth scheme | 📰 · §5 “selective disablement” |
| Rollout scale and timing | Over a month, shadow off for ~400 APIs at ~3000 RPS | 📰 · §6 |
| Early rejection rate | Edge rejects unauthenticated traffic at ~150 RPS | 📰 · TL;DR · §6 |
| Bypass monolith | After Edge provides identity, route directly to services | 📰 · §5 “eliminating hop” |
| Gradual rollout dilemma | 100% direct migration risky; unknown bugs/integrations | 📰 · §5 routing rationale |
| Need selective diversion | Some APIs ready, others not | 📰 · §5 context routing |
| Merchant + scheme routing | Not all merchants equal; not all schemes equal | 📰 · §5 context routing |
| `upstream-override` plugin | Routes based on request context with pre-configured rules; percent traffic | 📰 · §5 upstream-override |
| Context values list | API, merchant identity, auth scheme, test/live | 📰 · §5 upstream-override |
| Fast config changes | Enable/disable/update configurations in minutes | 📰 · §5 upstream-override |
| Order creation API target | Order create service existed but depended on monolith for auth | 📰 · §4 running example · §5 |
| Why order create | Proxy hop hurt a linchpin API in payment journeys | 📰 · §2 · §6 |
| Migration strategy | Start with low-traffic merchants → higher volume | 📰 · §5 upstream-override · §4 |
| Handling merchant issues | Redirect problematic traffic quickly; fix in parallel | 📰 · §5 upstream-override |
| Merchant comms | Communicate with targeted merchants to validate improvements | 📰 · §5 upstream-override |
| Results chart | P99 latency reduction by 50% | 📰 · TL;DR · §6 |
| Closing | Framework enables future improvements; security + performance | 📰 (end) · §11 |

## References

- Akash Patel, Razorpay Engineering: “Razorpay’s Authentication Revamp: Turbocharging Performance” (2023-10-20). Source link above.
- RFC 7519: JSON Web Token (JWT). https://www.rfc-editor.org/rfc/rfc7519
- microservices.io: Transactional Outbox Pattern. https://microservices.io/patterns/data/transactional-outbox.html
