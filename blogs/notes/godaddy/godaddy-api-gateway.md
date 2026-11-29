# API Gateway at GoDaddy — Explained
> **Source:** [API Gateway at GoDaddy](https://www.godaddy.com/resources/news/api-gateway-at-godaddy) · GoDaddy · 2023
> **Concept:** 10-api-design-and-gateways
> **Related sources used:** none
> **Access notes:** fetched directly from local cache; images not captured, diagrams recreated from text
> **Reading time:** ~45 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

📄 From the source: GoDaddy serves not only end-users on godaddy.com, but also a “large but lesser-known” ecosystem of **resellers and partners**. Those partners integrate with GoDaddy via APIs to build their own niche products.

📄 From the source: In 2021, GoDaddy built a **unified commerce platform** by consolidating and optimizing multiple commerce services so they behave like “a single, unified platform” across channels (web, mobile, partner integrations).

📄 From the source: As part of that work, they standardized how services are modeled and exposed using **domain-driven design (DDD)** and an **API-first approach**. That helped them standardize API shapes and establish consistent **authentication (authn)** and **authorization (authz)** patterns.

📄 From the source: Once many services follow common patterns, the next problem becomes enforcement and operational control. GoDaddy decided they needed **one common entry point** for all APIs to:
- enforce consistent authn/authz and policy controls,
- apply usage policies like rate limiting,
- route requests to the right upstream service, and
- provide observability for API traffic from one place.

📄 From the source: They defined concrete goals for the gateway:
- **Consistent API user experience**: one customer-facing endpoint that exposes a “service zoo” as one coherent API surface.
- **Policy-control enforcement**: centrally enforce mandated policies (authn/authz method, rate limits, security controls).
- **Self-service for service owners**: service teams should be able to expose and manage their APIs through the gateway themselves, with minimal centralized admin overhead.
- **Future-proof**: evolve the gateway stack over time, including modern protocols like HTTP/2 and gRPC.

📄 From the source: The biggest early decision was **build vs buy** for an API gateway. They evaluated options using a “lightweight architecture alternative assessment method” and chose a solution based on **Envoy proxy**.

📄 From the source: Why Envoy?
- Good runtime behavior: stability and memory use.
- Strong **dynamic configuration** interfaces so a new service can be configured **without deploying or restarting components** (a major advantage over other off-the-shelf L7 proxies, in their assessment).
- Ability to **externalize authn/authz** via an interface, which let them support standard OAuth 2.0 plus “a myriad of legacy GoDaddy-specific authn approaches.”
- GoDaddy already used Envoy as an internal edge proxy (“**Front Door**”) for godaddy.com, serving **millions of requests per day**, so they had internal expertise.

📄 From the source: Feature-wise, the gateway needed to:
- Support multiple authn methods (legacy proprietary protocols + OAuth 2.0).
- Support OAuth 2.0 scope authorization (so the gateway can enforce scopes).
- Implement mandated **API rate limiting**, both:
  - **service-level** limits to protect upstream services from overload (tunable by service owners via a UI), and
  - **client-level** limits (primarily by OAuth `client_id`) to prevent one client from hogging capacity and to “lay the foundations for metering” and potential monetization.

📄 From the source: To achieve “self-service”, they built an internal **service developer portal** called the **service registry**. Service owners register services and configure routing + security properties, primarily via a GUI (React app) and also via a REST API (built “API-first” to support automation/CI/CD).

📄 From the source: They show a sample `POST /services` registration for a demo service called `nerftoy-service`, including:
- the upstream endpoint (`routeEndpoint`),
- matching rules (`criteria` such as `pathRegex`),
- rate limit parameters (`limitUnit`, `limitCount`),
- a Swagger/OpenAPI doc path (`swaggerDocPath`),
- an ownership hint (`serviceSlackChannel`), and
- a rewrite prefix (`pathRewritePrefix`).

📄 From the source: Architecturally, the gateway runs **Envoy inside AWS EKS (Kubernetes)**. For dynamic API management they used **Gloo Edge** (open source) to map complex Envoy config into Kubernetes custom resources and then push updates to Envoy via the **xDS APIs** (Envoy’s dynamic configuration APIs).

📄 From the source: For rate limiting they used Envoy’s standard **rate limiting server**.

📄 From the source: For availability they deploy in **two AWS regions** in an **active–active** setup. **Akamai** provides traffic failover. They report availability “approaching our goal of five nines”.

📄 From the source: Each region has a Kubernetes cluster backed by an AWS auto-scaling group, with autoscaling via the cluster autoscaler. They run **three nodes in three availability zones** for availability. Every **24 hours** those nodes are rotated to comply with corporate security policy.

📄 From the source: They operate the gateway across five environments:
- Experimental (gateway development),
- Development (initial service integration),
- Test (service owners run automated integration tests),
- Staging (also called **OTE**) (load and end-to-end tests in production-like performance),
- Production (live traffic).

📄 From the source: Authn/authz is handled by a GoDaddy-specific **auth plugin** using Envoy’s **external authorization** interface (gRPC). The plugin reads the auth header token, determines the auth scheme, pulls verification material from a remote server (for OAuth 2.0, this includes retrieving **JWKS** keys), verifies the token and its scopes, and then injects identifying headers (for OAuth 2.0 they add `GODADDY_CLIENT_ID` and `GODADDY_CLIENT_TIER`) to simplify rate limiting decisions.

📄 From the source: The plugin caches verification material in a **local cache** with TTL refresh. They plan to replace it with a **distributed cache** later to avoid duplicating cached material across gateway instances.

📄 From the source: For rate limiting, they implemented two schemes so far:
- route-level (per service) limits to protect upstream services,
- OAuth client-ID based limits across all services, using the “client tier” header to determine supported rates per tier.
They also have a future goal for route + client-ID specific rate limits.

📄 From the source: Configuration is owned by service teams and stored in DynamoDB:
- The **service registry** is a REST app running inside the cluster.
- It is exposed via a separate proxy and only accessible to internal GoDaddy users.
- Service registration data is stored in **Amazon DynamoDB** and automatically replicated to the other active region (so configuration stays synchronized and durable).

📄 From the source: Observability is split into two consumption modes:
- For dev/SRE operational view: Fluent Bit scrapes logs and sends them to **Prometheus** for time snapshots, which feed **Grafana dashboards** (traffic + cluster resource stats like CPU/memory/storage).
- For service-owner analytics: selected logs (Envoy web logs + auth plugin logs) also flow into **Elasticsearch**, and GoDaddy provides per-service shareable **Kibana dashboards** (requests over time, latency, error rates). Elasticsearch retention supports longer-term trend analysis.

📄 From the source: For deployment automation, they use **GitHub workflows**:
- unit tests run automatically on check-ins,
- PRs run unit tests and publish output,
- after approval, tests run again and successful builds deploy to lower environments automatically,
- deploying to upper environments requires manual kickoff, in part due to extra testing (including staging load tests).
They run a “sample” service and use a **Locust** load client to understand impact of changes.

📄 From the source: The gateway has been in production since the beginning of summer 2023, proxying **millions of requests per day** to commerce services like Orders, Product Catalog, Customers, Payments, and more. Other GoDaddy domains are migrating/integrating, aiming for one unified entry point for partners and developers.

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
| --- | --- |
| API gateway | A centralized reverse proxy layer that enforces cross-cutting policies (auth, rate limits, routing, observability) for many upstream APIs. |
| API management | The operational and policy surface around APIs: access control, quotas, billing/metering, SLO/SLA enforcement, routing, logging/metrics. |
| Omnichannel commerce | One commerce backend platform serving multiple channels (web, mobile, partners) so experiences are consistent. |
| Domain-driven design (DDD) | A modeling approach where services/APIs align to business domains and bounded contexts, improving API consistency and ownership. |
| API-first | Designing the API contract (routes/schemas) before the service implementation, enabling tooling and consistency. |
| Authn / authz | Authentication verifies who/what a caller is, authorization verifies what they’re allowed to do (e.g., scopes). |
| OAuth 2.0 | An authorization framework; here used for partner/client access, with tokens tied to a `client_id` and scopes. |
| Scope | A named permission in OAuth 2.0; the gateway needs to validate required scopes for requests. |
| JWT | A signed token format; often used as OAuth access tokens and verified via public keys. |
| JWKS | A JSON document publishing public keys used to verify JWT signatures; fetched by the auth plugin for OAuth token verification. |
| Envoy | A high-performance L7 proxy used as the gateway data plane, chosen for runtime stability, memory use, and dynamic config. |
| L7 proxy | A proxy that understands application-layer protocols like HTTP, and can route based on paths/headers/methods. |
| Dynamic configuration | Updating routing/policy without restarting proxies; in Envoy this is via xDS APIs. |
| xDS APIs | Envoy’s set of discovery APIs (over gRPC) that let a control plane push listeners/routes/clusters at runtime. |
| Gloo Edge | An open-source API gateway/control plane that represents Envoy config as Kubernetes custom resources and pushes updates via xDS. |
| External authz (Envoy) | An Envoy feature where each request can be checked by an external gRPC service before routing upstream. |
| gRPC | A high-performance RPC protocol (HTTP/2-based) used here between Envoy and the external auth plugin and xDS control plane. |
| Auth plugin | GoDaddy’s external authorization component implementing multiple auth schemes and token verification for Envoy. |
| `GODADDY_CLIENT_ID` | A header injected by the auth plugin after OAuth authn, identifying the client for rate limiting/metering. |
| `GODADDY_CLIENT_TIER` | A header injected by the auth plugin indicating the client’s usage tier, used to select rate limits. |
| Rate limit server | A shared service Envoy calls to decide whether a request should be allowed given configured limits. |
| Route-level rate limiting | Limits applied per route/service to protect upstream capacity (service-level protection). |
| Client-level rate limiting | Limits applied per client identity (e.g., OAuth `client_id`) to prevent one consumer from hogging capacity. |
| Service registry | GoDaddy’s internal developer portal/API where service owners register services and manage gateway config. |
| Gasket | A GoDaddy-created open-source framework used to build the service registry GUI (React application). |
| EKS | AWS’s managed Kubernetes; used to run Envoy, registry, plugin, and supporting services. |
| Active–active multi-region | Running the gateway in two regions serving traffic simultaneously, with failover at the edge. |
| Akamai | The edge provider used for traffic failover between regions. |
| DynamoDB replication | Storing config in DynamoDB and replicating it cross-region so both regions share the same service registry state. |
| CRDs (Custom Resource Definitions) | Kubernetes extension objects; Gloo Edge uses them to model gateway config. |
| Fluent Bit | A log collector running in Kubernetes; scrapes logs and forwards them to backends. |
| Prometheus / Grafana | Metrics storage + dashboards for operational monitoring (dev/SRE view). |
| Elasticsearch / Kibana | Log analytics + dashboards for per-service traffic/latency/error analysis (service-owner view). |
| OTE | GoDaddy’s name for the staging environment used for load and end-to-end tests (production-like). |
| Cluster autoscaler | A Kubernetes component that adds/removes nodes based on pod scheduling needs. |
| Node rotation | Replacing cluster nodes periodically (here every 24h) for security and hygiene. |
| GitHub workflows | CI/CD pipelines used to test and deploy gateway components across environments. |
| Locust | A Python load testing tool; used for staging load tests against a sample service. |

## TL;DR (5 bullets max)

- **Envoy + dynamic config**: GoDaddy built an API gateway on Envoy, emphasizing xDS-driven updates so services can be added/changed without restarts.
- **Externalized auth**: A GoDaddy auth plugin (gRPC external authz) supports both OAuth 2.0 and legacy auth schemes, and injects identity/tier headers for downstream policy.
- **Self-service onboarding**: A service registry portal/API lets service owners register routes, limits, and metadata; config is stored in DynamoDB and propagated to Envoy via Gloo Edge.
- **Two-tier rate limiting**: service-level limits protect upstreams; client-level limits (mainly by OAuth `client_id`) prevent abuse and enable future metering.
- **Multi-region operations**: active–active in two AWS regions with Akamai failover, strong observability pipelines, and CI/CD via GitHub workflows and load tests.

## 1. Prerequisites — concepts you need first

### 1.1 API gateway vs “many direct APIs”

**What it is:** An API gateway is a reverse proxy that sits in front of many services and enforces shared behavior (auth, rate limits, routing, logging) centrally.

**Why it matters here:** GoDaddy wants one “common entry point” so partners see a consistent API surface and policies are enforced in one place.

**How it works (tiny example):** Suppose partners call:
- `GET /v1/commerce/stores/123/nerftoy`
- `POST /v1/commerce/orders`

The gateway matches the path to a route rule and forwards to the right upstream host. If route `/v1/commerce/stores/.*/nerftoy` maps to `nerftoy.api.commerce.dev-godaddy.com`, the gateway can also rewrite the path before sending upstream.

### 1.2 Envoy’s split: data plane vs control plane

**What it is:** Envoy is the **data plane** (it handles each request fast). A separate **control plane** pushes configuration (routes, clusters, policies) to Envoy dynamically.

**Why it matters here:** “Self-service onboarding” requires updating routes without restarting proxies. That is exactly what xDS enables.

**How it works (tiny example):**
- A service owner registers `nerftoy-service` with a `pathRegex`.
- The control plane translates that into Envoy route config and pushes it over **xDS**.
- Envoy starts matching that regex immediately, with no restart.

### 1.3 OAuth 2.0 tokens, JWT signatures, and JWKS

**What it is:** OAuth 2.0 uses tokens. A common token format is JWT, which is signed by an authorization server. To verify a JWT, you need the signer’s public keys, commonly published as **JWKS**.

**Why it matters here:** GoDaddy’s auth plugin retrieves JWKS and verifies OAuth tokens and scopes before Envoy routes requests.

**How it works (tiny example):**
- Request includes `Authorization: Bearer <jwt>`.
- Auth plugin fetches JWKS (public keys), validates JWT signature, then checks the `scope` claim contains (say) `commerce.read`.
- Only then does Envoy forward upstream.

### 1.4 Envoy external authorization (gRPC “check”)

**What it is:** External authz is a hook where Envoy asks a separate service: “Is this request allowed?” via gRPC.

**Why it matters here:** GoDaddy wants tight control over authn/authz, plus support for legacy auth schemes, without rebuilding Envoy every time.

**How it works (tiny example):**
- Envoy receives request.
- Envoy calls auth plugin: includes headers/path/method.
- Plugin returns “allow” (optionally with extra headers to add) or “deny” with a status code.

### 1.5 Rate limiting as a policy system (token-bucket intuition)

**What it is:** Rate limiting enforces a maximum request rate. A common mental model is a **token bucket**: tokens refill at a steady rate; each request consumes one token; if no token is available, you reject or delay.

**Why it matters here:** GoDaddy enforces policy-mandated rate limits at both service and client levels.

**How it works (tiny example):**
💭 Assumption / hypothetical: `limitCount=10`, `limitUnit=second` means 10 tokens refill per second. If a client sends 25 requests in 1 second, ~15 get rejected (or throttled) once the bucket empties.

### 1.6 Active–active multi-region and edge failover

**What it is:** Active–active means multiple regions serve traffic concurrently. An edge provider (Akamai here) decides which region a client hits and can fail traffic over if a region is unhealthy.

**Why it matters here:** GoDaddy targets very high availability and already runs gateway clusters in two regions.

**How it works (tiny example):**
- If region A starts failing health checks, Akamai routes new traffic to region B.
- Both regions must have consistent gateway configuration (hence DynamoDB replication).

## 2. The problem

📄 From the source: GoDaddy has many commerce services and many APIs used by resellers and partners. As the API surface grows, partners need a coherent, consistent experience, and GoDaddy needs consistent policy enforcement.

- **Functional requirements (from goals):**
  - One stable customer endpoint that routes to many services.
  - Enforce authn/authz consistently (support OAuth 2.0 + legacy schemes).
  - Enforce rate limits (service-level and client-level).
  - Allow service teams to onboard/manage their own APIs (self-service).
  - Support modern protocols (HTTP/2, gRPC) going forward.

- **Non-functional requirements (implied + stated):**
  - High availability (active–active multi-region; approaching five nines).
  - Operational safety: config updates without restarts, observability, CI/CD.
  - Scalability: “millions of requests per day” through the gateway.

**Why a new design is needed:** Without a gateway, every service tends to reinvent auth and rate limiting, partner experience becomes inconsistent, and adding enforcement later requires coordinated changes across many service codebases. A gateway centralizes those cross-cutting concerns.

## 3. The solution at a glance

In simple terms: GoDaddy runs Envoy as a scalable API proxy in Kubernetes, and uses a service registry + Gloo Edge to push dynamic routing/policy config; an external auth plugin and a rate limit server enforce security and quotas consistently.

```mermaid
flowchart LR
  %% Data plane (request path)
  C[Partner / reseller client] -->|HTTPS requests| A[Akamai edge]
  A -->|routes to region| RG1["Region 1: EKS cluster"]
  A -->|routes to region| RG2["Region 2: EKS cluster"]

  subgraph Region1["Region 1 (active)"]
    E1[Envoy Gateway pods] -->|ext authz gRPC| P1[Auth plugin]
    E1 -->|rate limit check| L1[Rate limit server]
    E1 -->|routes to| S1[Upstream commerce services]
    O11[Fluent Bit] --> M11[Prometheus] --> G11[Grafana]
    O11 --> ES11[Elasticsearch] --> K11[Kibana dashboards]
  end

  subgraph Region2["Region 2 (active)"]
    E2[Envoy Gateway pods] -->|ext authz gRPC| P2[Auth plugin]
    E2 -->|rate limit check| L2[Rate limit server]
    E2 -->|routes to| S2[Upstream commerce services]
    O21[Fluent Bit] --> M21[Prometheus] --> G21[Grafana]
    O21 --> ES21[Elasticsearch] --> K21[Kibana dashboards]
  end

  %% Control plane (configuration path)
  SO[Service owner] -->|"GUI (Gasket) or REST"| SR[Service registry]
  SR -->|stores registrations| DDB[(DynamoDB<br/>cross-region replication)]
  SR --> GE[Gloo Edge control plane]
  GE -->|xDS| E1
  GE -->|xDS| E2
```

## 4. How it works — step by step

Running example (from the source’s sample payload): a service team wants to expose `nerftoy-service` through the gateway.

### 4.1 Onboard a service (control-plane flow)

1. **Service owner registers** `nerftoy-service` via the service registry (GUI or REST).
2. The registry validates and **stores the registration in DynamoDB** (durable + replicated cross-region).
3. The system translates registration fields (path match, endpoint, rewrite, limits) into gateway config objects (via **Gloo Edge CRDs**).
4. Gloo Edge pushes updated config to Envoy via **xDS**.
5. Envoy begins routing for the new service immediately (no restarts).

Concrete registration payload (source, reformatted for correctness):

```json
POST /services
{
  "name": "nerftoy-service",
  "displayName": "Nerftoy Service (dev)",
  "routeEndpoint": "nerftoy.api.commerce.dev-godaddy.com",
  "criteria": [
    { "pathRegex": "/v1/commerce/stores/.*/nerftoy" }
  ],
  "limitUnit": "second",
  "limitCount": "10",
  "swaggerDocPath": "/api-spec",
  "serviceSlackChannel": "#mcc-platypus",
  "pathRewritePrefix": "/v1/auxservice/nerftoys"
}
```

### 4.2 Handle a request (data-plane flow)

Assume a partner calls:

`GET /v1/commerce/stores/123/nerftoy`

Numbered request flow:

1. The client sends the request to the gateway’s public endpoint (fronted by Akamai).
2. Akamai routes the request to one of the active regions.
3. Envoy receives the request and calls the **auth plugin** (external authz over gRPC).
4. The auth plugin:
   - inspects the auth header token,
   - detects the scheme (OAuth 2.0 or a legacy scheme),
   - fetches verification material (OAuth case: **JWKS**), potentially from cache,
   - verifies the token and required scopes.
5. If allowed, the plugin returns “OK” to Envoy and injects headers like:
   - `GODADDY_CLIENT_ID` (who is calling),
   - `GODADDY_CLIENT_TIER` (what tier they’re in).
6. Envoy performs **rate limit checks** using the rate limit server:
   - service-level (protect `nerftoy-service` upstream capacity),
   - client-level (protect platform fairness and enable metering).
7. Envoy matches the request path against the registered `pathRegex`, optionally rewrites the path (using `pathRewritePrefix`), and forwards to the upstream `routeEndpoint`.
8. Envoy returns the upstream response back to the client.
9. Logs/metrics flow into Prometheus/Grafana and Elasticsearch/Kibana for operational visibility and service analytics.

```mermaid
sequenceDiagram
  participant Client as Partner client
  participant Edge as Akamai
  participant Envoy as Envoy gateway
  participant Auth as Auth plugin
  participant RL as Rate limit server
  participant Up as Upstream service
  participant Obs as Logging pipeline

  Client->>Edge: HTTPS GET /v1/commerce/stores/123/nerftoy
  Edge->>Envoy: Forward request to active region
  Envoy->>Auth: ext authz check, headers + path
  Auth-->>Envoy: allow + add GODADDY_CLIENT_ID, GODADDY_CLIENT_TIER
  Envoy->>RL: rate limit check (service + client)
  RL-->>Envoy: allow or deny
  Envoy->>Up: Forward to routeEndpoint (maybe rewrite path)
  Up-->>Envoy: 200 OK response
  Envoy-->>Client: 200 OK
  Envoy->>Obs: Emit access logs + metrics
```

## 5. Deep dive — internals

### 5.1 Environment and multi-region deployment

In simple terms: GoDaddy runs the gateway as Kubernetes workloads in two AWS regions, using Akamai to route/failover traffic, and relies on autoscaling and node rotation to keep the fleet healthy and compliant.

📄 From the source:
- Envoy runs inside **Amazon EKS**.
- Two regions are deployed active–active, with **Akamai** handling failover.
- They report availability approaching **five nines**.
- Each region’s cluster uses an AWS auto-scaling group + cluster autoscaler.
- Three nodes across three AZs are used for availability.
- Nodes rotate every 24 hours for security compliance.
- Environments: Experimental, Development, Test, Staging/OTE, Production.

Worked example (what “active–active + replicated config” implies):
- If Region 1 and Region 2 both serve traffic, both must have the same list of registered services and limits.
- That pushes config state into a replicated datastore (DynamoDB replication in their design).

### 5.2 Dynamic configuration: service registry → Gloo Edge → Envoy xDS

In simple terms: service teams declare “what should be exposed” in a registry; that declaration becomes Kubernetes config that a control plane converts into Envoy route/policy config and streams into running Envoy proxies.

📄 From the source: GoDaddy uses **Gloo Edge** to “map the complex Envoy configuration as Kubernetes custom extensions (CRDs)” and sync those to Envoy’s dynamic config interfaces (**xDS**).

Why this is valuable:
- **No restarts for onboarding:** critical for gateways serving large traffic volumes; restarts can create thundering herds or connection churn.
- **Self-service:** service owners can manage their own routes/limits without filing tickets for central teams to change proxy config.

Concrete mapping intuition (registry fields → proxy config):

| Registry field (source) | What it becomes (conceptually) | Why Envoy needs it |
| --- | --- | --- |
| `criteria.pathRegex` | Route match rule | Decide which upstream gets the request |
| `routeEndpoint` | Upstream cluster target | Where to send matching requests |
| `pathRewritePrefix` | Route rewrite rule | Keep stable external paths while upstream paths evolve |
| `limitCount`, `limitUnit` | Rate limit descriptors | Protect services and enforce quotas |
| `swaggerDocPath` | Documentation pointer | Helps owners publish or validate API specs |
| `serviceSlackChannel` | Ownership metadata | Speeds incident routing and change coordination |

GoDaddy-internal names explained:
- **Service registry**: an internal portal/API for service owners to register gateway exposure settings (routes, limits, metadata).
- **Service ‘zoo’**: a large collection of upstream services; the gateway makes them look like one coherent API product.

### 5.3 Auth plugin (external authz) and token verification cache

In simple terms: Envoy delegates authentication and authorization to a GoDaddy-owned gRPC service so they can support many auth schemes and evolve auth logic independently of proxy releases.

📄 From the source: the plugin:
- examines the request’s auth header token and determines the auth scheme,
- pulls verification material from a remote server,
- for OAuth 2.0 retrieves JWKS and verifies the token (including scope information),
- after successful authn adds headers like `GODADDY_CLIENT_ID` and `GODADDY_CLIENT_TIER`,
- uses a **local cache** with TTL refresh for verification material,
- plans to add a **distributed cache** later to reduce duplicated cached copies across gateway instances.

Why inject headers?
- It turns “expensive verification” into “cheap policy evaluation” for the rest of the pipeline.
- Rate limiting can be expressed in terms of stable keys like `client_id` and tier.

Small worked example (header injection):
- Incoming: `Authorization: Bearer eyJ...`
- After auth: Envoy request context includes:
  - `GODADDY_CLIENT_ID: abc123`
  - `GODADDY_CLIENT_TIER: gold`
- Rate limit server can decide: “gold tier gets 100 rps, silver gets 10 rps.”

GoDaddy-internal names explained:
- **Auth plugin**: GoDaddy’s external authorization service for the gateway (authn/authz logic + legacy scheme support).
- **`GODADDY_CLIENT_ID` / `GODADDY_CLIENT_TIER`**: GoDaddy-defined identity/tier headers used to simplify downstream policy and rate limiting.

### 5.4 Rate limit server: service-level and client-level fairness

In simple terms: Envoy asks a dedicated rate limit service whether a request should be allowed, using configured rules that can be keyed by route and/or client identity.

📄 From the source: implemented schemes:
- **Route-level** rate limiting: each upstream service limits request influx based on capacity (service protection).
- **OAuth client-ID** rate limiting: caps a client across all services, using the client tier header to choose per-tier limits.
Future goal: a combined “route + client ID” rate limit type.

Why two layers are complementary:
- Service-level limits prevent a single service from being overwhelmed even if total gateway traffic is reasonable.
- Client-level limits prevent one partner from consuming disproportionate shared gateway capacity.

Worked example (two-layer decision):
💭 Assumption / hypothetical:
- `nerftoy-service` allows 500 rps (service-level).
- `client_id=abc123` in tier “silver” allows 20 rps (client-level).
If `abc123` sends 50 rps to `nerftoy-service`, the gateway should throttle at 20 rps even though the service could handle 500 rps.

### 5.5 Service registry: self-service onboarding with replicated durability

In simple terms: the registry is the control-plane “source of truth” for which services exist and how they should be exposed; it is internal-only and stores configuration durably in DynamoDB across regions.

📄 From the source:
- Implemented as a “straightforward REST application” in the main Kubernetes cluster.
- Exposed through a separate proxy; only internal GoDaddy users can access it.
- Stores service registration data in DynamoDB, replicated to the other active region.

📄 From the source: GUI details:
- The GUI is the most common way service owners manage configuration.
- It is a React app built using **Gasket**.
- The blog includes a table of GUI fields (name, display name, endpoint, path rules, methods, headers, query params, limit count/unit).

Worked example (turning the source’s GUI field list into a concrete registration intent):

| GUI field (source) | Example value | Why the gateway needs it |
| --- | --- | --- |
| Name | `nerftoy-service` | Stable identifier for ownership, routing, and dashboards |
| Route Endpoint | `nerftoy.api.commerce.dev-godaddy.com` | Where Envoy forwards matching requests |
| Path type + Path | `regex` + `/v1/commerce/stores/.*/nerftoy` | The external contract for partner calls |
| Methods | `GET` | Reduces accidental exposure of unintended verbs |
| Limit Count + Unit | `10` + `second` | Service-level protection and client fairness enforcement |

ASCII sketch (what the registry form conceptually captures):

```
Service registration (internal UI)
---------------------------------
Name:              nerftoy-service
Display Name:      Nerftoy Service (dev)
Route Endpoint:    nerftoy.api.commerce.dev-godaddy.com
Path match:        regex  /v1/commerce/stores/.*/nerftoy
Methods:           GET
Rate limit:        10 per second
Docs:              /api-spec
Owner channel:     #mcc-platypus
Rewrite prefix:    /v1/auxservice/nerftoys
```

GoDaddy-internal names explained:
- **Gasket**: an open-source framework created at GoDaddy used to build React applications (here, the registry UI).
- **ServiceSlackChannel** field: an internal ownership hook to route operational questions/incidents to the right Slack channel.

### 5.6 Observability: two audiences, two storage paths

In simple terms: the gateway produces logs/metrics; GoDaddy routes them into an operational metrics view for SRE/dev teams and a longer-retention analytics view for service owners.

📄 From the source operational path:
- Fluent Bit scrapes logs and sends them into Prometheus “for various time snapshots”.
- Grafana dashboards show operational state over time, including request traffic and cluster resources (CPU/memory/storage).

📄 From the source analytics path:
- Envoy web logs + auth plugin logs also flow into Elasticsearch.
- Kibana dashboards are provided per service: requests over time, response times, error rates.
- Those dashboards are used as input into service SLA discussions.

ASCII sketch (log/metric pipeline):

```
Envoy + auth plugin + k8s components
   |
   v
Fluent Bit (collect/transform)
   |------------------> Prometheus --> Grafana (dev/SRE operational view)
   |
   +------------------> Elasticsearch --> Kibana (per-service analytics view)
```

### 5.7 Deployment automation: GitHub workflows + staged testing

In simple terms: CI runs unit tests automatically; lower environments deploy automatically post-approval; higher environments are gated by manual kickoff and heavier tests (including load tests).

📄 From the source:
- GitHub workflows deploy both “single artifacts” and the “entire solution.”
- Unit tests run on check-in and on PR creation (results published).
- After PR approval, tests run automatically and deploy to lower environments.
- Upper environments require manual kickoff, partly to incorporate extra testing like load tests in staging.
- A sample service is spun up and Locust is used as a load client to evaluate change impact.

```mermaid
flowchart TD
  Dev[Developer pushes commit] --> UT[GitHub workflow: unit tests]
  UT --> PR[Pull request created]
  PR --> PRUT[Workflow: PR unit tests + publish results]
  PRUT --> APPR[PR approved]
  APPR --> LWR[Auto deploy to lower envs<br/>Experimental/Dev/Test]
  LWR --> MAN[Manual kickoff to upper envs<br/>OTE/Staging and Production]
  MAN --> LT[Load test in OTE using sample service + Locust]
  LT --> PROD[Promote to production deployment]
```

## 6. Scaling & performance math

📄 From the source: the gateway proxies **millions of requests per day**.

To reason about bottlenecks, we convert “millions/day” into rough throughput. (These are illustrative calculations, not GoDaddy-reported measurements.)

💭 Assumption / hypothetical:
- “Millions” = 5,000,000 requests/day.
- Average requests per second:
  \[
  \frac{5{,}000{,}000}{86{,}400} \approx 57.9 \text{ rps}
  \]
- Peak-to-average factor = 20× (diurnal + batch + partner bursts), so peak ~1,160 rps.

Where the gateway spends time (conceptually):
- **Auth plugin call** (gRPC round trip) + token verification (often cached JWKS).
- **Rate limit check** (often another RPC or local decision).
- **Upstream routing** + response streaming.

The real bottleneck tends to be:
- **Policy RPC fanout** (auth + rate limit) if those services aren’t sized and cached well.
- **Hot keys** in rate limiting (e.g., one popular client ID or store ID) causing contention.
- **Config churn** if service owners frequently change routes/limits, stressing control plane + caches.

10× scale (💭 hypothetical peak ~11,600 rps):
- You must ensure auth plugin and rate limit server scale horizontally and remain low-latency.
- You likely need careful timeouts and fail-open/closed semantics (see failures section).
- Observability pipelines must handle log volume (Envoy access logs can be large at high rps).

100× scale (💭 hypothetical peak ~116,000 rps):
- You strongly prefer **per-request work in Envoy** to be minimal: cached auth materials, efficient rate limit descriptors, sampling logs/metrics.
- Distributed caching for verification material (which the source notes as a future plan) becomes much more valuable to avoid redundant remote fetches.

## 7. Design decisions & alternatives

📄 From the source: GoDaddy evaluated off-the-shelf gateways vs building their own and chose an Envoy-based solution, citing dynamic config interfaces, stability/memory behavior, and flexibility to externalize authn/authz.

Comparison table (🧠 engineering knowledge: generic tradeoffs; not GoDaddy-specific measurements):

| Option | Pros | Cons | When to choose |
| --- | --- | --- | --- |
| Managed API gateway (cloud vendor) | Low ops burden, built-in auth/quota analytics | Less control, potential vendor lock-in, limits on custom legacy auth | If you don’t need deep customization and can accept vendor patterns |
| Off-the-shelf gateway product (Kong/NGINX/Apigee, etc.) | Faster time-to-market, plugins/ecosystem | Plugin complexity, upgrades, may require restarts for some config | If you want product features and can adapt to the product’s model |
| Envoy + custom control plane (this style) | High performance, strong dynamic config, deeply customizable auth | You own control plane + ops complexity | If you need custom auth/policy at scale and want zero-restart config updates |

Key decision: externalize auth vs embedding logic in Envoy filters:
- **External auth service** (their approach) reduces rebuild/redeploy effort and allows any language/runtime.
- **In-proxy filters** can reduce RPC overhead but usually increase build/release coupling and limit language choices.

## 8. Failure scenarios & operations

The table below mixes source-stated components with engineering failure analysis. Where behavior isn’t stated in the blog, it’s labeled as 🧠 general guidance.

| Failure | Detection | Impact | Recovery | Prevention |
| --- | --- | --- | --- | --- |
| Region outage | Akamai health checks; increased 5xx | Traffic shifts to other region; possible capacity pressure | Fail over at edge (active–active) | Capacity planning; multi-region config replication (DynamoDB) |
| Bad gateway config pushed | Sudden 404/503 spikes; xDS errors | Requests misrouted or rejected | Roll back config; stop propagation | Config validation in registry/Gloo; staged env promotion (Dev→Test→OTE→Prod) |
| Auth plugin down/slow | Envoy external authz timeouts; elevated latency | Requests fail auth; overall p95 latency increases | Scale plugin; restart pods; circuit-break | Timeouts, retries with jitter, caching, load shedding |
| Remote JWKS endpoint unreachable | Auth plugin logs; increased auth failures | OAuth requests may fail | Use cached JWKS until TTL; retry background fetch | Longer TTL + refresh-before-expire; distributed cache (future plan noted in source) |
| Rate limit server down | Envoy rate limit errors | Risk of either over-throttling (deny) or under-throttling (allow) depending on policy | Restore service; scale horizontally | Explicit fail-open/closed policy; health checks; capacity tests |
| DynamoDB replication lag | Mismatched routing across regions | Different regions route differently after changes | Wait for replication; reconcile | Idempotent config updates; versioning; alert on drift |
| Fluent Bit / logging pipeline failures | Missing dashboards; error logs in agents | Reduced visibility; harder debugging | Restart collectors; reduce log volume | Backpressure handling; sampling; SLOs for observability pipeline |
| Node rotation every 24h causes disruption | Pod evictions; transient errors | Short-lived capacity dips | Ensure disruption budgets; autoscaler adds nodes | PodDisruptionBudgets; surge capacity; canaries during rotations |

## 9. Critical evaluation

Strengths (📄 + 🧠):
- **Clear separation of concerns**: Envoy handles fast routing; auth and rate limiting are explicit services; registry is the self-service interface.
- **Operational maturity signals**: multi-environment pipeline, load testing in staging, multi-region active–active, strong observability split by audience.
- **Self-service model** reduces central bottlenecks and aligns ownership to teams that know their APIs best.

Potential risks / hidden costs (🧠 engineering knowledge):
- **RPC per request**: external auth + rate limit checks add latency and failure surface area; these services become critical dependencies.
- **Config safety**: self-service can increase “blast radius” unless you have strong validation, least-privilege, and guardrails.
- **State drift** across regions**: replication is great, but you still need drift detection and deterministic config generation.
- **Two observability stacks** (Prometheus and Elasticsearch) can be powerful but also expensive and operationally complex.

Improvements to consider (💭 hypothetical, not stated in the blog):
- Add explicit **config versioning and canary rollout** for xDS updates (percentage-based exposure).
- Define and publish clear **fail-open vs fail-closed** semantics for auth/rate-limit dependencies per route.
- Adopt a distributed cache for verification material (which the source already plans) sooner if auth verification fetches become a hotspot.

## 10. Interview angle (Staff / Principal)

How to present this design in an interview:
- Start with the partner/reseller use case: many APIs → inconsistent experience and policy enforcement.
- Propose the gateway goals: single endpoint, consistent auth, rate limits, self-service, future protocols.
- Explain key architecture choices: Envoy for data plane + xDS; external auth plugin; rate limit server; service registry as control plane; DynamoDB replication for multi-region config.
- Close with operational maturity: environments, CI/CD, observability, failure modes, and scaling bottlenecks.

Follow-up questions with model answers:

1) **Why choose Envoy instead of an off-the-shelf gateway?**  
📄 From the source: dynamic config without restarts, good runtime stability/memory, and the ability to externalize authn/authz; plus GoDaddy already used Envoy (“Front Door”).

2) **What’s the most likely latency bottleneck in this gateway?**  
🧠 Engineering knowledge: per-request policy calls (external auth + rate limit), especially if they do remote I/O (JWKS fetches) or have hot keys.

3) **How do you prevent self-service configuration from causing outages?**  
🧠 Engineering knowledge: strong schema validation, preview/testing in lower envs, policy-as-code checks, canarying config, and fast rollback.

4) **How do you keep configs consistent across two active regions?**  
📄 From the source: store service registration in DynamoDB and replicate it cross-region; then push config to Envoy dynamically via Gloo Edge/xDS.

5) **Should rate limiting fail open or fail closed?**  
🧠 Engineering knowledge: depends on API and risk. For auth, usually fail closed. For rate limiting, you might fail open for critical internal operations but fail closed for partner-facing APIs to protect upstreams; define per-route.

6) **What’s the scaling plan if traffic grows 100×?**  
🧠 Engineering knowledge: reduce per-request external calls (cache aggressively), horizontally scale auth/rate-limit services, sample logs, and consider pushing more policy into Envoy when safe and maintainable.

Common mistakes candidates make:
- Treating “gateway” as only routing (ignoring auth, quotas, observability, and onboarding workflows).
- Ignoring control-plane safety (config validation, canaries, rollback) while focusing only on data-plane throughput.
- Forgetting that multi-region active–active requires a consistent replicated source of truth for configuration.

## 11. Key insights & reusable patterns

- **Self-service gateways need a control plane**: a registry/portal is often the real product, not the proxy.
- **Data plane should stay boring and fast**: keep Envoy focused on routing and delegation to policy services.
- **Externalize complex policy when you need agility**: legacy auth schemes and evolving auth logic are easier to manage outside the proxy binary.
- **Two-layer rate limiting** is a practical pattern: protect services *and* enforce fairness across clients.
- **Observability is multi-tenant**: ops teams want fleet health; service owners want per-service analytics and longer trends.

## 12. Common misconceptions

- “A gateway is just a load balancer.”  
Not here. The gateway is a policy enforcement and onboarding platform (authn/authz, quotas, config, analytics), not only routing.

- “If config is dynamic, it’s automatically safe.”  
Dynamic config removes restarts, but safety still depends on validation, staged rollout, and rollback.

- “Rate limiting is only for DDoS.”  
In the source, rate limiting is also for protecting upstream capacity, fairness between clients, and enabling future metering/monetization.

## 13. Revision cheat sheet

- **Primary goal**: one coherent API surface for partners + consistent policy enforcement.
- **Data plane**: Envoy in EKS, two regions active–active, Akamai edge routing/failover.
- **Control plane**: service registry (GUI/REST) → DynamoDB replication → Gloo Edge → Envoy xDS.
- **Security**: external authz plugin (gRPC) supports OAuth 2.0 + legacy; verifies tokens via JWKS; injects client ID/tier headers.
- **Quotas**: rate limit server; service-level + client-level limits; future route+client limits.
- **Observability**: Fluent Bit → Prometheus/Grafana (ops) and Elasticsearch/Kibana (service analytics).
- **Delivery**: GitHub workflows; auto lower envs; manual upper envs; load test in OTE using sample service + Locust.

## 14. Self-test questions

1) Why did GoDaddy want a gateway instead of direct service APIs?
<details><summary>Answer</summary>
📄 From the source: to provide a consistent API user experience, enforce company-wide authn/authz and rate limits, enable self-service onboarding, and future-proof protocol support.
</details>

2) What is the core advantage of Envoy’s dynamic configuration in this design?
<details><summary>Answer</summary>
📄 From the source: new services can be configured without deployments or component restarts, using dynamic configuration interfaces (xDS).
</details>

3) Why is auth implemented as an external plugin instead of an Envoy filter in the proxy?
<details><summary>Answer</summary>
📄 From the source: Envoy provides an external authz interface over gRPC; externalizing auth allows a different language and minimizes build efforts, while supporting many legacy auth methods.
</details>

4) What are the two rate limiting schemes implemented so far, and what problems do they solve?
<details><summary>Answer</summary>
📄 From the source: route-level limits protect upstream services from overload; client-ID limits prevent a single client from hogging capacity and enable future metering foundations.
</details>

5) What is the service registry, and why is DynamoDB replication important?
<details><summary>Answer</summary>
📄 From the source: the service registry is an internal portal/API for owners to register services and routing/security config. DynamoDB replication keeps configuration synchronized and durable across active regions.
</details>

6) How does the observability pipeline differ between dev/SRE and service owners?
<details><summary>Answer</summary>
📄 From the source: Prometheus/Grafana provide operational snapshots for dev/SRE; Elasticsearch/Kibana provide per-service, shareable dashboards and longer-term trends for service owners.
</details>

7) What is OTE, and what happens before deploying to upper environments?
<details><summary>Answer</summary>
📄 From the source: OTE is staging. Upper-environment deploys require manual kickoff and additional tests like load tests using a sample service plus a Locust client.
</details>

## ✅ Source coverage map

| Source section / point | What it says (1 line) | Where covered in this note |
| --- | --- | --- |
| Intro: GoDaddy services | GoDaddy serves entrepreneurs across domains and commerce | 📰 plain English (opening) |
| Resellers/partners | Large reseller/partner base relies on GoDaddy APIs | 📰 plain English (opening) + §2 |
| 2021 unified commerce platform | Consolidated commerce services into unified platform | 📰 plain English + Keywords + §2 |
| DDD + API-first | Standardized APIs and authn/authz patterns | 📰 plain English + Keywords |
| Need for common entry point | Centralized enforcement and management of APIs | 📰 plain English + §2 |
| Goals: consistent UX | One endpoint exposing service “zoo” coherently | 📰 plain English + TL;DR + §2 + §11 |
| Goals: policy enforcement | Enforce authn/authz, rate limits, security controls | 📰 plain English + §4 + §5 |
| Goals: self-service | Service teams manage registration with minimal admin overhead | 📰 plain English + §4.1 + §5.2/§5.5 |
| Goals: future-proof | Support evolving tech like HTTP/2 and gRPC | 📰 plain English + Keywords |
| API mgmt aspects list | Access control, usage policies, billing, SLO/SLA, routing/observability | 📰 plain English + Keywords |
| Build vs buy decision | Evaluated options, chose Envoy proxy-based solution | 📰 plain English + §7 |
| Envoy runtime behavior | Stability/memory use noted as good | 📰 plain English + §7 |
| Dynamic config advantage | Configure new service without deployments/restarts | 📰 plain English + §1.2 + §5.2 |
| Externalize authn/authz | Flexibility for OAuth2 + legacy auth schemes | 📰 plain English + §5.3 + §7 |
| “Front Door” | Envoy already used as edge proxy for godaddy.com at scale | 📰 plain English + Keywords |
| Auth methods support | Support proprietary protocols + OAuth2 + scope authz | 📰 plain English + §5.3 |
| Rate limiting mandate | Implement service-level and client-level rate limits | 📰 plain English + §5.4 |
| Service-level rate limits | Protect upstream services, adjustable by owners via UI | 📰 plain English + §5.4 + failures table |
| Client-level rate limits | Primarily for OAuth `client_id`, fairness + metering foundation | 📰 plain English + §5.4 |
| Service registry portal | Internal developer portal for self-service registration/config | 📰 plain English + §4.1 + §5.5 |
| API-first REST registry | REST API first to enable CI/CD automation | 📰 plain English + §4.1 + §5.5 |
| Sample `POST /services` | Example fields for service registration (nerftoy-service) | §4.1 (payload) + §5.2 mapping table |
| GUI common path | GUI is most common; built with React + Gasket | 📰 plain English + §5.5 + Keywords |
| GUI fields table | Name/display/endpoint/path/methods/headers/query/limit | 📰 plain English + §5.5 |
| Environment: EKS | Envoy runs inside Amazon EKS | 📰 plain English + §5.1 |
| Environment: Gloo Edge | Use Gloo Edge for dynamic API management | 📰 plain English + §5.2 |
| Environment: rate limit server | Use standard Envoy rate limiting server | 📰 plain English + §5.4 |
| Active–active + Akamai | Two regions active–active; Akamai provides failover | 📰 plain English + §5.1 + failures table |
| Availability “approaching five nines” | Multi-region helps hit high availability target | 📰 plain English + §5.1 |
| Cluster sizing | 3 nodes across 3 AZs | 📰 plain English + §5.1 |
| Node rotation | Nodes rotated every 24 hours | 📰 plain English + §5.1 + failures table |
| Environments list | Experimental, Dev, Test, Staging/OTE, Prod | 📰 plain English + Keywords + §5.1 |
| Auth plugin: ext authz gRPC | External authz protocol over gRPC; external plugin avoids filters | 📰 plain English + §1.4 + §5.3 |
| Auth plugin: scheme detection | Looks at auth header token and scheme used | 📰 plain English + §4.2 |
| OAuth verification detail | Fetch JWKS and verify token + scopes | 📰 plain English + §1.3 + §5.3 |
| Header injection detail | Add GODADDY_CLIENT_ID and GODADDY_CLIENT_TIER | 📰 plain English + §5.3 |
| Local cache + future distributed cache | Cache verification material with TTL; plan distributed cache | 📰 plain English + §5.3 + §6 |
| Rate limiting: route-level | Standard per-route/service limits | 📰 plain English + §5.4 |
| Rate limiting: client tier | Rate by OAuth client ID + tier header | 📰 plain English + §5.4 |
| Future rate type | Future goal: route + client ID rate limit | 📰 plain English + §5.4 |
| Service registry: internal-only | Exposed via different proxy; only internal users | 📰 plain English + §5.5 |
| Config storage | Registrations stored in DynamoDB, replicated cross-region | 📰 plain English + §5.5 + failures table |
| Gloo Edge CRDs to xDS | CRDs provide structured config + validation, synced via xDS | 📰 plain English + §5.2 |
| Observables: Prometheus/Grafana | Fluent Bit to Prometheus, dashboards in Grafana for dev/SRE | 📰 plain English + §5.6 |
| Observables: Elasticsearch/Kibana | Envoy/auth logs to Elasticsearch; per-service Kibana dashboards | 📰 plain English + §5.6 |
| Kibana dashboard contents | Requests over time, response times, error rates | 📰 plain English + §5.6 |
| Long-term trends | Elasticsearch retention supports longer-term dashboards | 📰 plain English + §5.6 |
| Deployment: CI/CD importance | “Only as good as its automation support” | 📰 plain English + §5.7 |
| GitHub workflows | Unit tests on check-in/PR; auto deploy lower envs | 📰 plain English + §5.7 |
| Manual upper env deploys | Manual kickoff due to extra tests like load tests | 📰 plain English + §5.7 |
| Sample service + Locust | Spin up sample service; use Locust for load client | 📰 plain English + Keywords + §5.7 |
| Conclusion: production since summer 2023 | Gateway live since early summer 2023 | 📰 plain English (end) |
| Conclusion: millions req/day | Proxies millions of requests/day | 📰 plain English + §6 |
| Conclusion: services behind gateway | Orders, Product Catalog, Customers, Payments, etc. | 📰 plain English (end) |
| Conclusion: broader adoption | Other domains migrating to unify entry point | 📰 plain English (end) + §11 |

## References

- GoDaddy Resources News: [API Gateway at GoDaddy](https://www.godaddy.com/resources/news/api-gateway-at-godaddy)
