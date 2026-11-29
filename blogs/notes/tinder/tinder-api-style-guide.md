# Tinder API Style Guide (Parts 1–2) — Explained

> **Concept:** 10-api-design-and-gateways
> **Source:** [Tinder API Style Guide — Part 1](https://lifeattinder.com/blog/tinder-api-style-guide-part-1), [Tinder API Style Guide — Part 2](https://lifeattinder.com/blog/tinder-api-style-guide-part-2) · Tinder · (dates not shown in fetched pages)
> **Related sources used:** none
> **Access notes:** Both parts were accessible via `lifeattinder.com` (Medium fallback not needed).
> **Reading time:** ~45 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

📄 From the source: Over a decade, Tinder grew to processing **over 1 billion Likes and Nopes per day**. As the org scaled, Tinder moved from “a few teams managing core services” to many specialized, domain-centric teams (Trust and Safety, Identity, Engagement, Revenue, Recommendations, Chat, Profile, MatchList, Machine Learning, Infrastructure). That autonomy improved local speed, but it created global inconsistency: each domain organically adopted its own API design and development practices.

### 📰 Part 1 — HTTP/REST layer: make APIs consistent

📄 From the source: Tinder saw “material inconsistencies across services,” and the blog highlights two concrete categories.

First, **inconsistent error states**. Some services used standard HTTP status codes (2xx/4xx/5xx). Others returned a **200 OK** response even on errors, and encoded custom error codes in the payload (examples: 40001, 40301, 50001). This pattern confused client apps (they can’t trust the HTTP layer), made error handling inconsistent, and weakened monitoring/logging systems that depend on standard HTTP classification.

Second, **lacking schema management**. Backend and client teams (iOS, Android, web) struggled to collaborate because backend teams tailored schemas per-service; client teams couldn’t easily reuse models or give fast feedback, so they built their own model classes. Over time, this created multiple “slightly different” sets of models across the system (no single source of truth), documentation drift from reality, and a higher bug/miscommunication rate.

📄 From the source: They also mention related issues: inconsistent versioning strategies, vague/unpredictable URIs, and poorly designed API contracts. The remedy was to document standards and enforce them (manual + systematic audits).

📄 From the source: Part 1 focuses on standards for URI design, versioning, method usage, request headers, and tracing.

#### URI pattern (guideline) and naming rules

📄 From the source: Recommended URI pattern “whenever possible”:
`https://service-mesh-host-name/[version]/[service-name]/[resource]/[sub-resource]`.
They note it’s guidance, not a strict rule; and if the service name equals the resource name, include only one segment (example: `v2/themes`, not `v2/themes/themes`).

📄 From the source: URI path guidelines:
- Keep segments short.
- Use **plural** nouns for collections (e.g. `/resources`).
- Use **kebab-case** for readability.
- Avoid implementation extensions like `.php`, `.html`, `.py`.
- Use **nouns**, not verbs, in URIs (HTTP methods already express CRUD actions).

The blog’s concrete example:
📄 From the source: `GET /v1/consent-management/consents/{consent-id}`.

#### Versioning strategy (path prefix + long-lived old versions)

📄 From the source: Tinder uses path prefix versioning like `v1`, `v2`. Their strategy is to keep the last version active until all clients migrate, and to create a sunset plan for the old version with clear timelines and communication (adjusting as needed).

📄 From the source: When to publish a new API version: **only** when you make a breaking change that requires client code updates. Non-breaking changes belong in the same version.

The blog’s scenarios:
- 📄 From the source: Migration from one service implementation to another (serviceV1 → serviceV2) doesn’t require a new API version if the contract is compatible.
- 📄 From the source: Non-breaking changes include adding fields, methods, or new endpoints (new endpoints start at `/v1`).
- 📄 From the source: Breaking changes include removing required fields, changing field types, or renaming fields (requires new version).

📄 From the source: Each endpoint is independently versioned; endpoint version is not linked to service version or other endpoints. Example:
- `GET /v2/recs/profiles`
- `GET /v3/recs/core`

#### Path parameters vs query parameters

📄 From the source: Path parameters locate a resource. Examples:
- `GET /v1/passport/locations/{location-id}`
- `GET /v1/passport/locations/{location-id}/profiles/{profile-id}`

📄 From the source: Query parameters are for additional query attributes (filtering, etc.). Examples:
- `GET /v1/users?status=active`
- `GET /v1/users?status=active&days=20`

📄 From the source: Guidelines include (a) don’t use query params to alter resource state (bad example: `GET /v1/users?mode=create`), (b) keep params short, and (c) do not include sensitive information in path/query params because URLs are logged.

#### Pragmatic exceptions: POST for query and deletion

📄 From the source: If a read requires complex/large query input (URI length) or sensitive filters that should not appear in the URL, teams may use **POST for retrieval** and append `/query` to the URI to make intent explicit.

📄 From the source: For deletion, they cite RFC 7231 Section 4.3.5 that DELETE is not recommended to carry a request body. If a deletion requires complex criteria that won’t fit in URI params, use **POST** and append `/deletion`. They caution that POST is not inherently idempotent, so design deletion logic to be safe under retries.

#### Request headers and tracing

📄 From the source: Tinder distinguishes standard request headers vs custom headers. Tinder’s custom header convention is to prefix with `X-Tinder-` (avoid conflicts, self-document origin, enable custom metadata like tracking/auth/feature flags/version control).

📄 From the source: Tinder standardized request tracing by generating a unique request identifier, injecting it via a custom header, and using a shared Tracer module that uses **Mapped Diagnostic Context (MDC)** to populate trace variables. Their logging library captures logs and trace IDs using MDC variables.

Part 1 ends by teeing up Part 2: request/response bodies, status codes, and enforcement of standards.

### 📰 Part 2 — Schema layer: Protobuf governance + tooling

📄 From the source: Tinder argues API design is not just endpoints; it depends on schemas that define the data moving through them. At Tinder’s scale, shared models power REST, gRPC, and event pipelines. Historically, those models were fragmented: JSON contracts in some APIs, Protobuf scattered across repositories, and ad-hoc solutions for events/internal services. That fragmentation made it hard to answer basic questions (where the schema lives, what version is correct, what breaks when it changes).

📄 From the source: Before standardization, Protobuf lived in three “worlds”: `TinderApp/proto` (client-server), dozens of backend repos, and improvised definitions for Event Bus/internal services (especially hard for Node.js services and “homeless” schemas). The JavaScript toolchain in `TinderApp/proto` was effectively frozen on `google-protobuf` and `ts-protoc-gen`, preventing use of `optional` in many places. Teams copied patterns inconsistently: package naming, casing, and field presence rules diverged, producing brittle clients and production bugs (type changes, enums gaining values, etc.).

📄 From the source: They tried OpenAPI/Swagger for REST contracts, but their implementation was incomplete and sometimes inverted defaults, so repos claiming “OpenAPI” behaved differently than the spec and confused users. They also tried “Wrapper Response” JSON envelopes to normalize responses, but it became a dumping ground and didn’t solve the deeper schema issue. Allowing each backend repo to publish protos independently harmed discoverability and governance across many CI pipelines.

📄 From the source: Their approach started with an RFC proposing a single home (`tinder-proto`) with clear boundaries (external vs internal/Event Bus) and explicit artifact naming/package conventions. In parallel, an API Standardization Working Group scoped broader API standardization (REST vs gRPC, REST↔Protobuf mapping, schema-driven generation for docs and SDKs). The key shift: treat standards like a product—enforced and automated—not a wiki page.

📄 From the source: The solution had three major parts:
1. Centralize schemas into mono-repos (`tinder-api-proto` for client–server, `tinder-proto` for internal).
2. Codify rules in a Tinder Protocol Buffer Style Guide layered on top of Google and Buf guidance.
3. Automate enforcement with **Buf lint**, **breaking-change checks**, and multi-language codegen in CI so regressions fail builds.

📄 From the source: Technical challenges included legacy clients and live traffic (wire-compatibility constraints), different patterns across contexts (Event Bus vs internal vs public APIs), multi-platform tooling (iOS artifacts built with Bazel, web TypeScript defs, backend Java/Kotlin models via Gradle), and culture change (“style guide is the law, enforced by CI”).

📄 From the source: What they built includes centralized proto repos, consistent artifact naming (`-proto-models`, `-api-proto`), Buf-based enforcement in CI jobs like `runAffectedBufLint` and `runAffectedBreakingChange`, and a publishing pipeline that generates Java/Kotlin, JS/TS, and iOS artifacts from the same schemas.

📄 From the source: Their Protobuf standards rest on three pillars: iterative evolution (messages grow over time), compatibility guarantees (backward + forward), and JSON integration (messages serialize cleanly to JSON with explicit `json_names`). They prefer proto3, incremental evolution (add fields; avoid “V2 message forks”), enum 0 defaults (`UNSPECIFIED = 0`), `optional` for scalar presence, dedicated error messages, and careful use of well-known types (use `Duration` where useful; prefer ISO-8601 strings over `google.protobuf.Timestamp` for interoperability).

📄 From the source: The impact is framed as productivity, reliability (breaking changes caught at PR time), and cross-platform consistency. Remaining imperfections include legacy packages that don’t fully match the new guide, carve-outs (Event Bus, Dynamo stream adapters), and unresolved duplication between internal vs external models. Next steps include migrating “homeless” protos into `tinder-proto`, improving descriptor publishing and tooling to debug Protobuf-over-HTTP as easily as JSON, iterating the style guide, and tightening CI rules as more packages reach 1.0+.

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| REST | A resource-oriented HTTP style, where URIs name nouns and methods express actions. |
| HTTP status codes | Standard 2xx/4xx/5xx signals used for client logic and monitoring. |
| Error-in-200 | Returning 200 OK but putting an error code in the payload, breaking HTTP semantics. |
| Schema / contract | The defined shape of request/response/event data that multiple components must agree on. |
| Single source of truth | One authoritative schema location so clients/services don’t maintain divergent models. |
| URI | The path clients call, e.g. `/v1/passport/locations/{location-id}`. |
| Service mesh host name | The host fronting internal services, used as the base for standardized URI paths. |
| Resource | A “thing” in the system (e.g., users, consents) rather than an action (getUser). |
| Sub-resource | A nested resource under a parent resource, e.g. `/locations/{id}/profiles/{profile-id}`. |
| Kebab-case | Hyphen-separated words in URIs (e.g., `consent-management`). |
| Plural resources | Using plural nouns for collections (`/users`, `/consents`). |
| Path prefix versioning | Using `/v1`, `/v2` in the URI path to denote versions. |
| Breaking change | A contract change requiring client code changes (new version). |
| Non-breaking change | A compatible change (e.g., adding a field) that doesn’t require a new version. |
| Sunset plan | A communicated plan/timeline to retire an older API version after client migration. |
| Endpoint-independent versioning | Different endpoints in the same service may have different versions. |
| Path parameter | A `{param}` segment in the path that identifies a specific resource. |
| Query parameter | A `?k=v` argument used for filtering/sorting/search/pagination, not state changes. |
| `/query` endpoint suffix | Tinder’s convention for POST-based retrieval when GET is unsuitable. |
| `/deletion` endpoint suffix | Tinder’s convention for POST-based deletion with complex criteria. |
| Idempotence | A property where retrying a request doesn’t change the result beyond the first execution. |
| Custom header | A non-standard HTTP header used for app-specific metadata. |
| `X-Tinder-` | Tinder’s prefix for custom headers to avoid collisions and self-document ownership. |
| Request tracing | Attaching a unique request ID to logs/metrics across services to debug end-to-end flows. |
| MDC | Mapped Diagnostic Context, used to carry a trace ID through logs automatically. |
| Protobuf | A schema language + encoding used here as the canonical contract across transports. |
| proto3 | Protobuf syntax version standardized on in the blog. |
| Field presence | Whether a scalar field was explicitly set vs defaulted, addressed with `optional`. |
| `optional` | proto3 feature to represent presence for scalars; preferred over wrapper types. |
| Wrapper types | `google.protobuf.*Value` types, used only in legacy carve-outs per the blog. |
| Enum UNSPECIFIED=0 | Required enum default at index 0 to avoid accidental meaning of “0.” |
| Wire compatibility | The property that old/new clients can read each other’s messages safely. |
| `deprecated = true` | A field lifecycle marker used to phase out fields before removal. |
| `reserved` field numbers | Prevents reusing removed field numbers, protecting wire compatibility. |
| gRPC | RPC transport that often uses Protobuf; Tinder aligns schema across REST and gRPC. |
| Event Bus | Tinder’s event pipeline that also depends on shared Protobuf models. |
| Buf | Protobuf tooling used for linting, breaking checks, and codegen enforcement in CI. |
| Buf lint | Style and naming enforcement for `.proto` files. |
| Breaking-change detection | CI checks that block wire-incompatible schema changes. |
| Code generation | Generating language-specific models (Java/Kotlin/TS/iOS) from Protobuf schemas. |
| Artifact publishing | Shipping generated models to artifact repositories so all clients consume the same contract. |
| ISO-8601 timestamps | A textual timestamp format; the blog prefers strings over `google.protobuf.Timestamp`. |
| Descriptor publishing | Shipping Protobuf descriptors to make debugging Protobuf-over-HTTP easier. |

## TL;DR (5 bullets max)

- **Tinder’s scaling pain was inconsistency**: teams shipped APIs with different error semantics, URI patterns, versions, and schemas, making clients and ops brittle.
- **Part 1 standardizes the HTTP surface**: predictable URIs, path-prefix versioning, strict “version only on breaking changes,” safe parameter rules, explicit `/query` and `/deletion` exceptions, and standardized tracing headers.
- **Part 2 standardizes schemas**: Protobuf becomes the single source of truth across REST, gRPC, and Event Bus via central mono-repos, a style guide, and CI enforcement (Buf lint + breaking checks + multi-platform codegen).
- **The key trick is governance**: standards become build-breaking, not aspirational.
- **Compatibility is the product**: schema evolution rules (enum 0, optional presence, reserving numbers) prevent old app versions from breaking at scale.

## 1. Prerequisites — concepts you need first

### HTTP semantics (status codes are part of the API)

**What it is:** HTTP has meaning beyond “transport bytes” (status codes, cacheability, method semantics).  
**Why it matters here:** Tinder calls out services that hide errors behind 200; that breaks clients and monitoring.  
**How it works (tiny example):** If `GET /v1/users/123` returns 404, a client can reliably treat it as “not found.” If it returns 200 with `{ "errorCode": 40401 }`, every client must parse bespoke rules, and dashboards miss failures.

### Idempotence and retries

**What it is:** Idempotent requests can be safely retried because repeating them doesn’t cause additional side effects.  
**Why it matters here:** Tinder’s `/deletion` uses POST, which is not inherently idempotent; at scale, retries happen.  
**How it works:** A server can make deletion-by-criteria idempotent by defining it as “ensure these records are deleted,” so a second execution finds nothing to delete (💭 hypothetical pattern). **Example:** a client times out and retries the same deletion criteria—both attempts should converge to the same end state.

1. First call deletes 3 matching rows.  
2. Retry deletes 0 rows, returns success, and does not delete anything extra.

```json
// POST /v1/consent-management/consents/deletion
{ "user_id": "u_42", "types": ["EMAIL_MARKETING"] }
```

### Versioning: breaking vs non-breaking

**What it is:** Versioning is a contract to let old clients keep working while new behavior rolls out.  
**Why it matters here:** Tinder versions only for breaking changes and keeps old versions alive until migration finishes.  
**How it works:** Adding a new optional field is non-breaking (old clients ignore it). Renaming a field is breaking (old clients don’t find it) → new version. **Example table:**

| Change | Breaking? | Why |
|---|---|---|
| Add `string source` to response | No | Old clients ignore unknown fields. |
| Rename `consent_id` → `id` | Yes | Old clients look for `consent_id` and fail. |
| Change `days` from string to int | Yes | Type mismatch can crash or mis-parse. |

### Resource modeling: nouns in URIs

**What it is:** In resource modeling, the URI names the “thing,” and HTTP method names the action.  
**Why it matters here:** Tinder explicitly says use nouns, not verbs, in URIs.  
**How it works:** Prefer `GET /v1/consents/{id}` over `GET /v1/getConsent?id=...`. **Example:**

| Good (resource) | Avoid (RPC-ish) | What’s wrong with “avoid” |
|---|---|---|
| `GET /v1/users/123` | `GET /v1/getUser?id=123` | Verb in URI, mixes identity into query. |
| `DELETE /v1/consents/abc` | `POST /v1/deleteConsent` | Loses uniform method semantics. |

### Schema-driven development

**What it is:** Defining a canonical schema so multiple languages generate identical models.  
**Why it matters here:** Tinder’s “schema fragmentation” problem is exactly what schema-driven development prevents.  
**How it works:** A single `.proto` definition generates Kotlin/Swift/TS models so client teams don’t re-implement “almost the same” classes. **Example:** one `Consent` message definition generates code for every platform, keeping field names/types aligned.

```protobuf
message Consent { string consent_id = 1; string user_id = 2; }
```

### Protobuf wire compatibility (field numbers are the real API)

**What it is:** Protobuf encodes fields by numeric tags; names are metadata.  
**Why it matters here:** Tinder stresses reserving removed field numbers to avoid accidental reuse.  
**How it works:** If you remove `email = 3` and later reuse tag 3 for `age`, old decoders might interpret `age` bytes as `email`, causing bugs/corruption. **Example:** keep the tag number permanently blocked.

```protobuf
message User {
  // reserved 3; // never reuse, even if the field name is gone
}
```

## 2. The problem

📄 From the source: Tinder’s scale and org evolution created inconsistency across APIs. The biggest impact is not aesthetic; it’s operational:

- 🧠 Engineering knowledge: **Client complexity multiplies** across iOS/Android/web and across many app versions. “One more special case” becomes dozens of code paths.
- 🧠 Engineering knowledge: **Observability assumptions break** when HTTP semantics are violated (error-in-200), making alerts and incident response slower.
- 🧠 Engineering knowledge: **Schema drift becomes a reliability risk**: docs differ by platform, parsing becomes defensive, and breaking changes appear as “random old-app crashes.”

So the real problem is coordination cost: how do you let hundreds of services evolve without breaking each other, while keeping client teams productive?

## 3. The solution at a glance

```mermaid
flowchart LR
  C["Mobile/Web clients"] -->|HTTP REST-ish| Edge["Edge gateway"]
  Edge --> Mesh["Service mesh routing"]
  Mesh --> S1["Domain service"]
  Mesh --> S2["Domain service"]

  subgraph Contracts["Contracts & governance"]
    REST["REST style guide"]
    PROTO["Protobuf monorepos<br/>tinder-api-proto, tinder-proto"]
    PS["Protobuf style guide"]
  end

  subgraph CI["Enforcement & publishing"]
    L["Buf lint"]
    B["Breaking-change checks"]
    G["Multi-language codegen"]
    P["Publish artifacts"]
  end

  REST --> Edge
  PS --> PROTO --> L --> B --> G --> P --> C
```

Part 1 defines the API surface rules (URIs, versioning, methods, headers/tracing). Part 2 defines the schema system (where protos live, how they evolve, and how CI enforces compatibility), so every platform compiles against the same contracts.

## 4. How it works — step by step

Running example (anchored in Part 1’s consent example): a consent API with a standard “read,” plus Tinder’s explicit exceptions.

- Read a consent: `GET /v1/consent-management/consents/{consent-id}`
- Query consents (large/sensitive filters): `POST /v1/consent-management/consents/query`
- Delete by complex criteria: `POST /v1/consent-management/consents/deletion`

Concrete payload (💭 hypothetical; shape illustrates the rule, not Tinder internals):

```json
{
  "user_id": "u_42",
  "types": ["EMAIL_MARKETING", "SMS_MARKETING"],
  "updated_since": "2026-10-01T00:00:00Z"
}
```

Numbered flow:
1. Client chooses method + URI, sets standard headers, and adds a trace header using the `X-Tinder-` prefix (📄 prefix rule from the source).
2. Gateway routes by the predictable path segments (version/service/resource) and logs the trace ID.
3. Service attaches the trace ID to MDC so all logs include it (📄).
4. Service reads/writes storage and constructs responses matching the shared schema contract (Protobuf → JSON mapping).
5. CI blocks contract drift: schema changes must pass lint + breaking checks and then generate/publish new artifacts (📄).

Sequence diagram:

```mermaid
sequenceDiagram
  participant Client as Client app
  participant Edge as Edge gateway
  participant ConsentSvc as Consent service
  participant Logs as Logging/Tracing

  Client->>Edge: GET /v1/consent-management/consents/abc123<br/>X-Tinder-Trace-Id: t-789
  Edge->>ConsentSvc: Forward request (trace propagated)
  ConsentSvc->>Logs: Set MDC(trace_id=t-789)
  ConsentSvc-->>Edge: 200 OK (or 4xx/5xx) + JSON body
  Edge-->>Client: Response
```

## 5. Deep dive — internals

### URI structure & naming conventions

In simple terms: A consistent URI layout makes routing, logging, and human understanding predictable.

📄 From the source: Pattern guidance: `host/[version]/[service]/[resource]/[sub-resource]`, with short segments, plural resources, kebab-case, and nouns-not-verbs.

Visual (worked mapping):

| Example | Version | Service | Resource | Identifier |
|---|---:|---|---|---|
| `/v1/consent-management/consents/abc123` | v1 | consent-management | consents | abc123 |

### Versioning and migration (why old versions live long)

In simple terms: Mobile clients don’t upgrade instantly, so breaking changes must coexist with old contracts until migration completes.

📄 From the source: Tinder keeps old versions active until all clients migrate and uses sunset plans; versions are published only for breaking changes; endpoints can be independently versioned (`/v2/...` and `/v3/...`).

Visual (coexistence):

```mermaid
flowchart TD
  Pop["Client population"] --> Old["Old apps"]
  Pop --> New["New apps"]
  Old --> V1["/v1 endpoint kept alive"]
  New --> V2["/v2 endpoint"]
  V1 --> Plan["Sunset plan: metrics + communication + deprecation"]
```

### Parameters and the `/query` + `/deletion` exceptions

In simple terms: Use path params to identify a resource, query params to filter collections, and use explicit POST endpoints when GET/DELETE cannot carry the required (safe) input.

📄 From the source: Query params should not change state and should not contain sensitive data. For complex/sensitive queries use `POST .../query`. For complex deletions use `POST .../deletion` (DELETE body not recommended), and think carefully about idempotence.

Decision flow (visual):

```mermaid
flowchart TD
  A["Need to read data?"] --> B{"Can filters fit safely in URL?"}
  B -->|Yes| C["GET /resource?filters=..."]
  B -->|"No: large/complex"| D["POST /resource/query (body)"]
  B -->|"No: sensitive"| D

  E["Need to delete?"] --> F{"Can identity be expressed in path?"}
  F -->|Yes| G["DELETE /resource/{id}"]
  F -->|"No: complex criteria"| H["POST /resource/deletion (body)"]
```

Mini “don’t do this” example (📄 From the source): `GET /v1/users?mode=create` mixes state change into query and breaks expectations.

### Custom headers, tracing, and MDC

In simple terms: A trace ID is the glue that lets you correlate logs across many services for one user request.

📄 From the source: Tinder prefixes custom headers with `X-Tinder-` and injects a unique request ID header; a shared Tracer uses MDC, and logs capture trace IDs via MDC variables.

ASCII sketch (typical MDC behavior; 🧠 Engineering knowledge):

```
incoming request
  -> middleware sets MDC(trace_id=t-789)
  -> handler logs "fetch consent"      (log includes t-789)
  -> downstream call logs "db query"   (log includes t-789)
```

### Protobuf governance: central repos + style guide

In simple terms: Putting schemas in one governed place prevents every team from reinventing contracts and breaking each other accidentally.

📄 From the source: Tinder centralized schemas into `tinder-api-proto` (client–server) and `tinder-proto` (internal), and wrote a Protobuf style guide layered on Google and Buf guidance. The style guide aligns with REST guidance so JSON and Protobuf “tell the same story.”

Visual (repository split):

| Repo | Primary consumers | What it optimizes for |
|---|---|---|
| `tinder-api-proto` | Mobile/web clients + public API surface | Stable client contracts, multi-language generation |
| `tinder-proto` | Backend services + Event Bus schemas | Discoverability + governance for internal models |

### Protobuf evolution rules + CI enforcement (Buf)

In simple terms: Schema evolution is safe only if you follow a small set of rules and enforce them automatically in CI.

📄 From the source: Key rules and practices include proto3, incremental evolution (avoid `V2` message forks), deprecate then reserve removed field numbers, enum `UNSPECIFIED = 0`, prefer `optional` for scalar presence, and enforce via Buf lint + breaking checks in CI. They reference CI jobs like `runAffectedBufLint` and `runAffectedBreakingChange`, and show Gradle invocations.

Worked example (illustrative, consistent with the blog’s rules; 💭 hypothetical package name):

```protobuf
syntax = "proto3";
package tinder.api.consent_management.v1;

message Consent {
  string consent_id = 1;
  string user_id = 2;
  ConsentType type = 3;
  optional string source = 4; // presence matters
  string legacy_channel = 5 [deprecated = true];
  // reserved 5;  // once removed, reserve tag number
}

enum ConsentType {
  CONSENT_TYPE_UNSPECIFIED = 0;
  CONSENT_TYPE_EMAIL_MARKETING = 1;
  CONSENT_TYPE_SMS_MARKETING = 2;
}
```

CI loop (visual):

```mermaid
flowchart LR
  PR["Change .proto"] --> L["Buf lint"]
  L --> B["Breaking-change check"]
  B -->|pass| G["Generate artifacts (Java/Kotlin, TS, iOS)"]
  B -->|fail| Stop["Block merge, fix schema change"]
  G --> Pub["Publish versioned artifacts"]
```

Commands shown in the blog (📄 From the source):

```shell
./gradlew clean runAffectedBufLint
./gradlew clean runAffectedBreakingChange
./gradlew clean runAffectedUnitTests
```

## 6. Scaling & performance math

📄 From the source: Tinder processes **> 1B Likes and Nopes/day**. Average rate is roughly \(1e9 / 86400 \approx 11{,}574\) events/sec (not necessarily API requests; just the scale signal).

💭 Assumption / hypothetical: If peak load is 5–10× average, traffic can hit ~58k–116k actions/sec. At that scale, “small inconsistencies” become huge operational costs:

- If error-in-200 causes even 0.5% of failures to be misclassified by dashboards, that’s hundreds of “invisible” failures per second at peak.
- If 300 services each have 2 incompatible schema patterns, client teams face 600 patterns across platforms, and integration becomes the bottleneck rather than CPU.

The performance bottleneck Part 2 is really addressing is coordination and change safety: catching breaking changes in CI is cheaper than debugging old-app crashes in production.

## 7. Design decisions & alternatives

| Option | What you gain | What you risk | Fits best when |
|---|---|---|---|
| REST + Protobuf-first contracts (Tinder) | One schema across REST/gRPC/events; strong compatibility controls via CI | Migration cost; tooling ownership | Many clients (mobile), many services, long-lived versions |
| OpenAPI-first JSON | Great docs, broad ecosystem | Easy drift unless strict enforcement; weaker wire-compat guarantees | Smaller orgs or APIs with strict spec-driven culture |
| GraphQL | Flexible client queries | Complex governance, caching complexity, can hide coupling | Product teams need query agility and can invest in tooling |
| gRPC-only | Strong typing, performance | Harder web compatibility; less human-debuggable | Internal service-to-service APIs with homogeneous clients |
| Per-repo schemas | Local autonomy | Discoverability + compatibility chaos at scale (the pain Tinder describes) | Early-stage systems with few consumers |

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| Error returned as 200 + custom code | User reports, mismatch between app failures and 4xx/5xx dashboards | Slow incident detection | Fix service + client parsing | Enforce HTTP status code usage |
| Sensitive data in URLs | Log review, security alerts | Data exposure in logs/history | Rotate creds, scrub logs | Keep sensitive data out of path/query |
| Breaking proto change merged | CI breaking check should fail; if not, client crashes | Old apps break | Revert + republish artifacts | Required breaking checks in CI |
| Enum value removed | “Unknown enum” metrics or logic fallbacks | Incorrect behavior | Re-add value, deprecate instead | Additive-only enum evolution, UNSPECIFIED=0 |
| Field number reused | Hard to detect immediately | Mis-parsing / corruption | Revert and reserve | Reserve removed field numbers |
| Trace not propagated | Missing trace IDs in logs | Slow debugging | Patch middleware | Shared tracer libs + propagation tests |
| Wrapper envelope grows uncontrolled | Code review smells, inconsistent docs | Contract ambiguity | Refactor schemas | Schema-first modeling + lint rules |
| CI/codegen pipeline down | Build failures | Release delays | Restore CI | Redundant runners, cached artifacts |

## 9. Critical evaluation

- 📄 From the source: Treating standards “as a product” (with CI enforcement) is the most important move; it converts social conventions into technical invariants.
- 🧠 Engineering knowledge: `POST /query` and `POST /deletion` are pragmatic, but they should remain exceptions; otherwise teams may drift toward RPC-over-HTTP and lose caching/safety benefits of GET/DELETE.
- 🧠 Engineering knowledge: Path-prefix versioning is simple and visible, but it can multiply endpoints and complicate gateways over time; the blog’s “version only on breaking changes” is what keeps this manageable.
- 🧠 Engineering knowledge: Central proto repos can become a throughput bottleneck if ownership/review processes aren’t scaled; the blog hints at this via working groups and automation, but the operational model matters.

## 10. Interview angle (Staff / Principal)

How to present this:
- Start with the failure mode: “APIs drifted across domain teams; clients and monitoring became fragile.”
- State the objective: “Make contracts predictable and changes safe without slowing teams.”
- Describe the solution in two layers: HTTP style guide (surface) + Protobuf governance/tooling (schema).
- Emphasize enforcement: “CI makes standards build-breaking.”

Follow-up questions (with model answers):

- **Q: Why not just write better docs?**  
  **A:** Docs don’t prevent regressions. The key is converting standards into automated checks (lint, breaking-change detection, codegen) so drift is caught before merge.

- **Q: What exactly is a breaking change?**  
  **A:** Anything requiring client code updates: removing required fields, renaming fields, changing types, wire-incompatible proto edits. Those trigger versioning (HTTP) and breaking checks (schema).

- **Q: How do you handle old app versions in mobile?**  
  **A:** Keep the last version active until migration is complete; publish a sunset plan; measure migration; only deprecate when the population is near zero.

- **Q: Isn’t POST-for-read “wrong”?**  
  **A:** It’s an explicit exception for large/complex or sensitive queries. Making it self-documenting (`/query`) and rare preserves clarity while meeting practical constraints.

- **Q: How do you prevent schema drift across iOS/Android/web?**  
  **A:** Generate models from a single `.proto` source and publish versioned artifacts; use CI to enforce style and compatibility so the generated code aligns everywhere.

Common mistakes:
- Renaming fields instead of adding new fields and deprecating old ones.
- Reusing Protobuf field numbers after deletion.
- Allowing per-team schema repos without a global breaking-change gate.
- Treating tracing as optional (debugging becomes probabilistic).

## 11. Key insights & reusable patterns

- **Enforce standards with CI, not policy.**
- **Design for “many old clients”**: backward/forward compatibility is the default, not a special case.
- **Make exceptions explicit and rare** (`/query`, `/deletion`).
- **Centralize schemas + generate artifacts** so platforms can’t drift.

## 12. Common misconceptions

- “Versioning is for every change.” → No, version only for breaking changes or you create needless long-term maintenance.
- “Protobuf is only for gRPC.” → No, it can be the canonical schema while REST returns JSON mapped from Protobuf.
- “A wrapper response standardizes everything.” → Without schema governance, it becomes a dumping ground.

## 13. Revision cheat sheet

- **URI guideline:** `/{version}/{service}/{resource}/{sub-resource}` with plural nouns + kebab-case  
- **Versioning:** path prefix; only on breaking changes; keep old versions alive with a sunset plan  
- **Params:** path identifies, query filters; no sensitive data in URLs  
- **Exceptions:** `POST .../query` for complex/sensitive reads; `POST .../deletion` for complex deletes  
- **Headers:** custom headers use `X-Tinder-`; propagate trace ID; use MDC for logging correlation  
- **Protobuf:** proto3, additive evolution, `deprecated` + `reserved` tags, `UNSPECIFIED=0`, prefer `optional`  
- **CI:** Buf lint + breaking checks + multi-language codegen + artifact publishing

## 14. Self-test questions

1. Why is “error-in-200” harmful to monitoring?
<details><summary>Answer</summary>Dashboards and alerts often classify incidents by status code class (4xx vs 5xx). If errors are hidden behind 200, failures become invisible unless every tool parses bespoke payload codes, and client behavior becomes inconsistent.</details>

2. What kinds of changes should trigger a new API version?
<details><summary>Answer</summary>Breaking changes that require client code updates: removing required fields, renaming fields, or changing types/semantics in a way old clients cannot handle safely.</details>

3. Why does Protobuf require reserving removed field numbers?
<details><summary>Answer</summary>Field numbers are the wire contract. Reusing a number can cause old/new decoders to misinterpret bytes as a different field, producing subtle corruption or crashes.</details>

4. Why require an enum `UNSPECIFIED = 0`?
<details><summary>Answer</summary>0 is the default in many languages. Making it a deliberate “unspecified” forces callers to handle the default case and avoids accidental meaning when the enum isn’t set.</details>

5. What’s the real value of breaking-change checks in CI?
<details><summary>Answer</summary>They catch wire-incompatible edits at PR time, when fixing is cheap, instead of after deployment when old apps and downstream systems start failing unpredictably.</details>

6. When is `POST .../query` justified, and what’s the tradeoff?
<details><summary>Answer</summary>Justified when the query is too large/complex for a URL or includes sensitive fields that should not appear in logs. Tradeoff: you lose some GET semantics (caching/safety expectations) and must be extra careful about idempotence and observability.</details>

## ✅ Source coverage map

| Source section / point | What it says (1 line) | Where covered in this note |
|---|---|---|
| **Part 1:** Scale | >1B Likes/Nopes per day | 📰 Part 1 intro; §6 |
| **Part 1:** Org shift | Many domain teams vs few core teams | 📰 Part 1 intro |
| **Part 1:** Inconsistent errors | Some return custom codes inside 200 | 📰 Part 1; §1; §8 |
| **Part 1:** Schema management issues | Client/backend collaboration + no source of truth | 📰 Part 1; §2; §5 |
| **Part 1:** URI pattern | `host/[version]/[service]/[resource]/[sub-resource]` | 📰 Part 1; §5 |
| **Part 1:** Versioning semantics | Path prefix versions; keep old until migrated | 📰 Part 1; §5 |
| **Part 1:** When to version | Breaking changes only; non-breaking stay | 📰 Part 1; §1; §13 |
| **Part 1:** Endpoint versioning | Endpoints version independently (`/v2...`, `/v3...`) | 📰 Part 1; §5 |
| **Part 1:** Naming rules | Plural resources, kebab-case, nouns not verbs | 📰 Part 1; §5 |
| **Part 1:** Consent example | `GET /v1/consent-management/consents/{consent-id}` | 📰 Part 1; §4 |
| **Part 1:** Path params | Passport examples with `{location-id}` and `{profile-id}` | 📰 Part 1 path params |
| **Part 1:** Query params | `users?status=active&days=20` examples + guidelines | 📰 Part 1 query params; §5 |
| **Part 1:** Sensitive info | Don’t put sensitive info in URLs | 📰 Part 1; §5; §8 |
| **Part 1:** POST for read | Use POST for complex/sensitive query; suffix `/query` | 📰 Part 1; §5 |
| **Part 1:** POST for delete | Use POST for complex delete; suffix `/deletion`; idempotence note | 📰 Part 1; §5; §1 |
| **Part 1:** Custom headers | Prefix with `X-Tinder-` + rationale | 📰 Part 1; §5; keywords |
| **Part 1:** Tracing + MDC | Unique ID header; Tracer uses MDC; logs capture trace IDs | 📰 Part 1; §5 |
| **Part 2:** Schema fragmentation | JSON + scattered protos + ad-hoc event schemas | 📰 Part 2 intro |
| **Part 2:** Three protobuf worlds | `TinderApp/proto`, backend repos, Event Bus/internal | 📰 Part 2; §5 |
| **Part 2:** Frozen JS toolchain | `google-protobuf` + `ts-protoc-gen` blocked `optional` | 📰 Part 2; keywords |
| **Part 2:** Failed OpenAPI | Incomplete + inverted defaults, spec mismatch | 📰 Part 2; §7 |
| **Part 2:** Wrapper response | Became dumping ground, didn’t solve schema layer | 📰 Part 2; §12 |
| **Part 2:** RFC + WG | RFC proposes `tinder-proto`; WG scopes REST vs gRPC, schema-driven docs/SDKs | 📰 Part 2; §9 |
| **Part 2:** Central repos | `tinder-api-proto` external; `tinder-proto` internal | 📰 Part 2; §5 |
| **Part 2:** Style guide layering | Protobuf style guide on Google + Buf, aligned with REST | 📰 Part 2; §5 |
| **Part 2:** Enforcement | Buf lint + breaking checks + CI automation | 📰 Part 2; §5; §8 |
| **Part 2:** Evolution example | Add fields; avoid V2 forks; deprecate + reserve numbers | 📰 Part 2; §5; keywords |
| **Part 2:** Enum rule | UNSPECIFIED=0 required | 📰 Part 2; §5; §14 |
| **Part 2:** Presence | Prefer `optional`; wrappers only for legacy | 📰 Part 2; §5; keywords |
| **Part 2:** Tooling | Multi-language codegen + artifact publishing | 📰 Part 2; §5 |
| **Part 2:** CI commands | Gradle jobs shown for lint/breaking/tests | 📰 Part 2; §5 |
| **Part 2:** Impact + next | Productivity/reliability/cross-platform; remaining gaps; roadmap | 📰 Part 2; §11 |

## References

- [Tinder API Style Guide — Part 1](https://lifeattinder.com/blog/tinder-api-style-guide-part-1)
- [Tinder API Style Guide — Part 2](https://lifeattinder.com/blog/tinder-api-style-guide-part-2)
