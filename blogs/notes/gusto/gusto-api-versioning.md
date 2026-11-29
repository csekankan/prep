# API Versioning at Gusto — Explained

> **Source:** [API Versioning At Gusto](https://engineering.gusto.com/api-versioning-at-gusto-681a2fd96394) · Gusto · Jan 27, 2025
> **Concept:** 10-api-design-and-gateways
> **Related sources used:** [API Versioning (Gusto docs)](https://docs.gusto.com/app-integrations/docs/api-versioning), [Getting Setup (Gusto docs)](https://docs.gusto.com/app-integrations/docs/getting-setup)
> **Access notes:** none
> **Reading time:** ~55 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

📄 From the source: Gusto switched to **date-based API versioning** “just over two years” before the post. Since then, they released **10+ public API versions**, and in the **past half year** they worked with partners to **deprecate their 10 oldest versions**, migrating most integrations to the latest stable versions (described as more performant, secure, and developer-friendly).

📄 From the source: The reason is simple: in payroll and compliance, requirements change, and Gusto wants to “future-proof” their API by versioning it rather than making breaking changes under existing clients.

📄 From the source: The post frames an API as a **contract**: a client writes code that assumes certain request parameters and response fields exist. Breaking those assumptions breaks integrations. Examples of breaking change: removing a response field, or making an optional request parameter required.

📄 From the source: Sometimes breaking changes are necessary (security, performance, usability). When Gusto needs one, they put it in a **new API version**. Existing integrations are unaffected until the partner explicitly upgrades.

📄 From the source: Not all changes are breaking. Gusto can “backport” **non-breaking** changes to older versions, shipping them to production immediately (usually without requiring partners to upgrade), while still publishing all changes in an **API changelog**.

📄 From the source: Because upgrading is disruptive for partners (it takes engineering time), each new version creates **tech debt** for the consumer. Gusto cares about the developer experience, so they explicitly define an **API version lifecycle**:

- Beta
- Stable
- Deprecated
- Sunsetted
- Retired

📄 From the source: “Deprecated” and “sunsetted” are different:

- **Deprecated**: Gusto is actively recommending you stop using it (possible reasons: security vulnerabilities, incompatibility with newer versions, new compliance requirements).
- **Sunsetted**: there is a final end date; after it, requests start failing with **`406 Not Acceptable`**, and public docs/guidance for that version are removed.

📄 From the source: During deprecation, Gusto tags the version as Deprecated in public docs and sends extensive notifications through multiple channels:

- Changelog posts
- Direct email outreach
- Dashboard alerts in the Developer Portal
- API response headers

📄 From the source: Once there are no longer active consumers, the version can be **retired** and versioned code can be removed. This reduces maintenance overhead and cleans up tech debt.

📄 From the source: The “Lessons learned” section is written as a “debug log”, and contains five main lessons:

1) **Prefer non-breaking changes**. Sometimes you can meet the goal without breaking the existing contract. But this is not universal: additive changes can increase API complexity and hurt ergonomics. The post gives a concrete example of a breaking change they did make: in version **2022–11–01**, they removed support for IDs in favor of **UUIDs** in request parameters and response attributes.

2) **Make each version a meaningful unit of change**. Early on, they were “overzealous”: some versions bundled major updates; other versions contained small changes in a single API. This led to “10+ versions” quickly. For a partner on an old version, upgrading across many versions is daunting. Going forward, they want to group breaking changes so each new version is “well-scoped” and represents a significant upgrade.

3) **Opt into documentation-driven API design**. Gusto Embedded uses documentation-driven design (DDD) to make APIs intuitive. Their simplified mantra: “If a feature is not documented, then it doesn’t exist, and if a feature is documented incorrectly, then it’s broken.” Writing the doc/spec first surfaces unknown unknowns and helps validate assumptions with domain experts. Sometimes they share these docs with partners early for feedback.

4) **Make version management cost-effective**. Maintaining many versions increases internal cost: code bloat, cognitive load (context switching), and code duplication (especially in automated tests). To keep lifecycle transitions a consistent fixed overhead, they built a prescriptive, self-validating **Domain Service Language (DSL)** in Ruby, where each version’s logic is isolated in its own block. This makes it easy to contribute and later remove retired versions without affecting others. They also built an automated pipeline to propagate changes to their API reference and documentation across versions (and public Postman collections) from a single source: “write once, update many.”

5) **Communicate, communicate, communicate**. Once a version is deprecated, they use multi-channel communications and maintain a version upgrade guide. If possible, they may automatically upgrade partners’ demo applications to the next stable version; otherwise, partners receive guidance from Developer Relations.

That’s the post: Gusto’s key message is that **versioning is a change-management system** as much as it is a technical routing mechanism. The hard parts are scope control, operational cost, and communications.

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| API | A network interface (usually HTTP) exposing resources (employees, payrolls) through endpoints. |
| API contract | The “promises” the API makes: field names, types, required params, behavior, errors. |
| Backward compatibility | A change is backward-compatible if old clients keep working without code changes. |
| Backward-incompatible change | A change that can break an existing integration (e.g., remove a field). |
| Date-based versioning | Version identifiers are dates like `2025-01-01` instead of `v2`. |
| API version | A named snapshot of breaking-contract semantics for all (or a subset of) endpoints. |
| Version negotiation | How a request “chooses” a version (header, URL path, media type). |
| `X-Gusto-API-Version` | Gusto header (docs) used by clients to request a date-based version. |
| Response header echo | Server returns `X-Gusto-API-Version` so clients can confirm what they got. |
| Minimum API version | The oldest API version an application is allowed to request (enforced by Gusto). |
| Default version | What the server uses if the client doesn’t specify a version header. |
| `/v1` in URL | Gusto keeps `v1` in the URL path regardless of date-based version (docs). |
| Beta | Lifecycle stage: early access; interface may still change before stability. |
| Stable | Lifecycle stage: supported for general consumption with defined guarantees. |
| Deprecated | Lifecycle stage: should stop using; deprecation process begins. |
| Sunset | A scheduled date when the version becomes unusable and requests start failing. |
| `406 Not Acceptable` | HTTP status used by Gusto when an unsupported/too-old version is requested. |
| Deprecation notice | Communications telling partners a version will be removed; includes dates. |
| Deprecation headers | HTTP headers (`Deprecation`, `Link`, `Sunset`) that signal an upcoming removal. |
| Changelog | Public record of API changes (breaking and non-breaking), version releases, deprecations. |
| Version upgrade guide | Documentation listing what breaking changes exist per version and how to upgrade. |
| Non-breaking change | Additive or safe changes that do not break existing clients, can be backported. |
| Backport | Shipping a compatible change into older maintained versions. |
| UUID | A globally unique identifier (e.g., `550e8400-e29b-41d4-a716-446655440000`). |
| ID (integer) | A numeric identifier (e.g., `1234`) that may be ambiguous across environments. |
| Documentation-driven design (DDD) | Designing APIs by writing the docs/spec first, before implementation. |
| Domain experts | Non-technical or domain-focused partners who validate semantics (tax, payroll rules). |
| Developer ergonomics | How easy the API is to understand and use correctly. |
| Tech debt (consumer) | The deferred work of upgrading as new versions accumulate. |
| Maintenance overhead | Internal engineering cost of supporting multiple versions (code, tests, docs). |
| Code bloat | Extra code paths maintained solely for older versions. |
| Test matrix | Combinatorial explosion of tests across versions × endpoints × scenarios. |
| Versioned documentation | Docs that vary by version, showing correct fields/behavior per version. |
| Postman collection | Machine-readable API collection used by developers to explore/test endpoints. |
| DSL (Domain Service Language) | Ruby “mini-language” Gusto uses to isolate per-version logic in blocks. |
| Ruby | Language used in the blog’s DSL example. |
| Version router | The server-side component that maps request → chosen version → handler logic. |
| Rolling deprecation | Operational process: newest release deprecates the oldest supported version. |
| Quarterly upgrade recommendation | Docs advice to keep clients reasonably current for security/performance. |
| Full support phase | Docs: first 6 months of a deprecation period with full maintenance. |
| Limited support phase | Docs: next 6 months, functional but no version-specific updates except critical. |
| “Write once, update many” pipeline | A process that updates docs/collections for all versions from one source. |

## TL;DR (5 bullets max)

- **Gusto treats its public API as a contract**, so breaking changes ship behind **new date-based versions** instead of surprising existing partners.
- **Versioning is a lifecycle + communication system**: Beta → Stable → Deprecated → Sunsetted (then `406`) → Retired (code deletion).
- **Operational cost is the real enemy**: many versions multiply code paths, docs, and tests, so you need strict scope and tooling.
- **Gusto’s key enablers** are a versioned Ruby DSL (isolated blocks per version) and an automated “write once, update many” docs pipeline.
- **Partners should monitor deprecation headers** (`Deprecation`, `Link`, `Sunset`) and upgrade routinely (docs recommend quarterly).

## 1. Prerequisites — concepts you need first

### Backward compatibility (what “breaking” really means)
**What it is:** A change is backward-compatible if old clients keep working without code changes. A change is breaking if it can cause old clients to error or misbehave.
**Why it matters here:** Versioning exists mainly to allow breaking changes without breaking existing integrations.
**How it works (tiny example):** Suppose `GET /employees/123` used to return `{ "name": "Ana", "foo": "x" }`. If you delete `"foo"`, a client doing `resp.foo.toUpperCase()` crashes. Adding a new field like `"department"` is usually safe because clients ignore unknown fields.

### Version negotiation (how servers decide “which API you mean”)
**What it is:** A rule that maps each request to a specific version’s semantics.
**Why it matters here:** Gusto uses a date-based version header, and also enforces “minimum API version”.
**How it works (tiny example):** Client sends `X-Gusto-API-Version: 2025-01-01`. Server picks that version’s handler. If missing, server chooses a default (here: the app’s minimum version, per docs).

### HTTP headers for lifecycle signaling (`Deprecation`, `Link`, `Sunset`)
**What it is:** Standard-ish headers used to tell clients a resource/version is deprecated and when it will go away.
**Why it matters here:** Gusto explicitly calls out using response headers as a deprecation channel and documents the exact headers.
**How it works (tiny example):** A response might include `Sunset: Wed, 15 Jun 2027 00:00:00 GMT`. Your client logs that and alerts “upgrade required before 2027-06-15”.

### Why `406 Not Acceptable` shows up in versioning
**What it is:** An HTTP status for “server cannot produce a response acceptable to the client”.
**Why it matters here:** Gusto uses `406` when you request a version that is too old (or otherwise invalid by policy).
**How it works (tiny example):** If your app’s minimum is `2022-11-01` and you send `2022-09-15`, server refuses because it can’t serve that “content variant”.

### DSLs for API plumbing (why a Ruby DSL helps)
**What it is:** A “mini-language” embedded inside a host language to enforce a pattern and reduce boilerplate.
**Why it matters here:** The blog claims a Ruby DSL makes per-version logic isolated, easier to reason about, and easier to remove on retirement.
**How it works (tiny example):** You write `version.v2025_01_01 { ... }` and `version.vbase { ... }`. The framework chooses one block based on the requested version.

### Documentation-driven design (docs as the first artifact)
**What it is:** Writing the API spec/docs first, before implementation.
**Why it matters here:** Gusto uses it to catch domain mismatches early and reduce costly fixes across multiple versions later.
**How it works (tiny example):** Before coding `POST /payrolls`, you write example requests/responses and edge cases (validation errors). Domain experts can review semantics without reading code.

## 2. The problem

📄 From the source: Gusto operates in payroll and compliance, where change is inevitable. They need to evolve their public API for security, performance, and usability without breaking partners’ production integrations.

### Requirements (functional + non-functional)
- **Functional:** Support multiple API “contracts” in parallel so old clients keep working while new clients get improved semantics.
- **Non-functional:** Clear timelines for upgrade and removal; minimal internal maintenance overhead; strong developer experience; reduced risk of surprise breakage.

### Previous implicit architecture (what breaks without versioning)
🧠 Engineering knowledge: Without explicit versioning, an API tends to evolve “in place”:
- Add a required field → old clients omit it → requests start failing.
- Rename a response field → old clients can’t find it → runtime errors.
- Change an enum value → old clients treat it as unknown → logic bugs.

This is especially dangerous when:
- many partners integrate independently,
- deployments are frequent,
- and behavior must remain stable for compliance reasons.

### Why the new design is needed
📄 From the source: The worst-case scenario is breaking a partner’s integration unexpectedly. Versioning lets Gusto ship breaking changes in a new version while allowing old integrations to opt in to upgrade on their own schedule.

## 3. The solution at a glance

```mermaid
flowchart LR
  C["Partner app"] -->|"HTTP request, X-Gusto-API-Version"| GW["Gusto API edge (gateway/router)"]
  GW -->|"select version (or default)"| VR["Version router"]
  VR --> V1["Handlers + serializers, version A"]
  VR --> V2["Handlers + serializers, version B"]
  V1 --> DB["Core services + data stores"]
  V2 --> DB

  GW -->|"response headers: Deprecation, Link, Sunset, X-Gusto-API-Version"| C
```

One-paragraph explanation:
Gusto’s public API uses **date-based versions** to represent breaking-change boundaries. Each request includes a version (via header), the server routes the request to the right version-specific behavior, and deprecation is managed as a lifecycle (Beta→Stable→Deprecated→Sunsetted→Retired) with multi-channel communications and explicit response headers.

## 4. How it works — step by step

We’ll trace one concrete running example end-to-end.

### Running example: AcmeHR integrates `GET /employees/:employee_id`

💭 Assumption / hypothetical: AcmeHR has a production app registered in the Gusto Developer Portal. Their app’s **minimum API version** is `2022-11-01`. They currently call `GET /v1/employees/123` and parse a legacy field `foo`.

#### Step-by-step request flow (with concrete data)
1) **Client picks a version.** AcmeHR sends:
   - URL: `GET https://api.gusto-demo.com/v1/employees/123`
   - Header: `X-Gusto-API-Version: 2022-11-01`
2) **Server validates the header.** Per docs, the version must be:
   - \(\ge\) the app’s minimum version, and
   - not in the future.
3) **Version router selects behavior.** The router dispatches to version-specific serialization logic.
4) **Response includes echo + lifecycle hints.**
   - Server echoes `X-Gusto-API-Version` in response headers (docs).
   - If that version is deprecated, the response may include `Deprecation`, `Link`, `Sunset` headers (docs).
5) **Client code checks headers.** AcmeHR logs any deprecation headers and creates an internal ticket when a sunset date appears.
6) **Upgrade occurs.** When AcmeHR decides to upgrade, they change the version header to a newer stable date, update parsing code (remove `foo`, switch to UUIDs, etc.), test, and then (optionally) update their minimum version.

```mermaid
sequenceDiagram
  participant Client as Partner app (AcmeHR)
  participant Edge as Gusto API edge
  participant Router as Version router
  participant Logic as Endpoint logic

  Client->>Edge: GET /v1/employees/123\nX-Gusto-API-Version: 2022-11-01
  Edge->>Router: validate header vs app minimum
  Router->>Logic: dispatch to v2022_11_01 behavior
  Logic-->>Router: employee payload (legacy shape)
  Router-->>Edge: payload + headers
  Edge-->>Client: 200 OK\nX-Gusto-API-Version echoed\n(optional Deprecation, Link, Sunset)
```

## 5. Deep dive — internals

### API version lifecycle and what it implies operationally
In simple terms: A version lifecycle is a **playbook** for what guarantees exist at each stage and what actions both the provider and consumers should take.

📄 From the source: Gusto uses stages: Beta → Stable → Deprecated → Sunsetted → Retired.

🧠 Engineering knowledge: A lifecycle is valuable because it couples:
- **Policy** (how long versions live, what changes are allowed),
- **Mechanics** (routing, headers, docs),
- **Operations** (notifications, support, removal).

Here’s a concrete operational view that maps the blog’s terminology to behaviors:

| Stage | Provider behavior | Consumer expectation |
|---|---|---|
| Beta | Interface may still change; extra feedback loops; sometimes limited access. | Treat as “preview”; expect potential adjustments. |
| Stable | Contract is supported; version is a safe target for production. | Use in production; upgrade periodically. |
| Deprecated | Provider warns to stop using; comms begin; docs show Deprecated. | Plan upgrade; instrument header monitoring. |
| Sunsetted | Requests start failing with `406`; docs guidance removed. | Must have upgraded before sunset date. |
| Retired | Old code paths removed. | No remaining clients should exist. |

### Date-based version negotiation via header (and why `/v1` can remain)
In simple terms: The URL stays stable, and the **header chooses the contract**, which helps avoid URL churn while still allowing breaking changes.

📄 From related source (Getting Setup): Clients set the version using `X-Gusto-API-Version`. URLs include `v1` and should remain the same regardless of date-based version.

📄 From related source (Getting Setup): If no `X-Gusto-API-Version` is provided, Gusto uses the application’s **minimum API version**.

🧠 Engineering knowledge: Keeping the URL constant has benefits:
- caches, routing, and client libraries can keep a stable base URL,
- version selection becomes explicit metadata,
- you can add new versions without changing endpoint paths.

But it requires strong tooling because “which version did I just get?” is not obvious from the URL. Gusto mitigates this by echoing the chosen version in the response headers (docs).

Concrete request example (docs):

```bash
curl --request GET \
  --url https://api.gusto-demo.com/v1/token_info \
  --header 'Accept: application/json' \
  --header 'Authorization: Bearer {access_token}' \
  --header 'X-Gusto-API-Version: 2022-09-15'
```

### Minimum API version as a guardrail (preventing “very old” and “future” usage)
In simple terms: “Minimum version” is a **floor** that prevents clients from pinning to extremely old behavior forever.

📄 From related source (Getting Setup): Gusto validates the supplied version against the app’s minimum API version. If the header version is older, the API request returns `406 Not Acceptable` with an error message indicating the minimum required version.

This guardrail is important because it turns versioning from “infinite compatibility promise” into a bounded support contract:

- Providers can reclaim maintenance cost by forcing upgrades past a point.
- Consumers can’t silently remain on a risky version indefinitely.

Example error payload (docs):

```json
{
  "name": "Invalid X-Gusto-API-Version Header",
  "message": "Invalid API Version `2022-09-15`. Version must be >= your application's minimum API version `2022-11-01` and not in the future."
}
```

### Deprecation headers (machine-readable “upgrade now” signals)
In simple terms: Deprecation headers are a **programmable notification channel** you can log and alert on.

📄 From the source: Gusto uses API response headers as one of the ways to dispatch deprecation notices.

📄 From related source (API Versioning docs): Once a version is marked for deprecation, responses include:
- `Deprecation`: datetime when it was deprecated
- `Link`: URL to more info and upgrade instructions
- `Sunset`: date when it will be removed, and after which calls return `406`

🧠 Engineering knowledge: This is a best practice because email and dashboards can be missed, but:
- logs are durable,
- alerts can page the right team,
- and clients can surface warnings in developer tooling.

Tiny implementation sketch (client side):

```text
on every response:
  if "Sunset" in headers:
    emit metric api.sunset_present{version=...} = 1
    log warning with sunset date and Link
    open upgrade ticket if within 90 days
```

### “Meaningful unit of change” (scope control to reduce upgrade pain)
In simple terms: Each version should be “worth it” so partners upgrade fewer times and the provider maintains fewer branches.

📄 From the source: Early on, Gusto produced 10+ versions quickly; some versions contained only small changes affecting a single API, making upgrades across many versions daunting. They plan to group breaking changes into better-scoped versions.

🧠 Engineering knowledge: Scope control is a lever for both sides:
- **Consumers:** fewer upgrades, fewer compatibility pitfalls.
- **Provider:** fewer simultaneously supported versions, smaller test matrix, simpler docs.

Worked example (what “meaningful unit” looks like in practice):

| Candidate change | Could it be non-breaking? | If not, how to scope a version |
|---|---|---|
| Rename response field `foo` → `bar` | Usually **no** (breaks parsers) | Batch with other breaking serializer changes so partners update parsing once |
| Replace integer `employee_id` with UUID | Usually **no** (changes identifiers everywhere) | Make it a major “identifier modernization” version (blog mentions doing this in `2022-11-01`) |
| Add optional query param `include=taxes` | Yes (optional) | Backport to supported versions, document clearly |
| Add a new endpoint `/v1/employees/:id/taxes` | Yes (additive) | Backport; no new version needed |

Practical rule of thumb (not from the source):
- If a breaking change impacts one endpoint, ask whether you can make it non-breaking (add a new field, new endpoint, or optional parameter).
- If it must be breaking, batch it with other breaking changes on a cadence so upgrades are predictable.

### Documentation-driven design (DDD) as “shift-left” for API mistakes
In simple terms: If you design the API by writing the docs first, you find confusing semantics before they become a versioned legacy.

📄 From the source: Gusto Embedded practices documentation-driven design with the mantra “If it’s not documented, it doesn’t exist; if it’s documented incorrectly, it’s broken.” They use it to simplify a complex payroll domain and validate assumptions with domain experts, sometimes sharing docs with partners for early feedback.

🧠 Engineering knowledge: DDD reduces versioning churn because doc-level flaws are expensive:
- A mistaken field name becomes a permanent burden across versions.
- Fixing it later becomes a breaking change (new version) or a messy alias.

Worked micro-example:
💭 Assumption / hypothetical: You want a `tax_exempt` flag.
- In a doc-first spec review, a payroll domain expert might say “tax-exempt is jurisdiction-specific and time-bounded.”
- You revise to: `tax_exemptions: [{jurisdiction, start_date, end_date}]`.
That doc fix prevents a breaking redesign later.

### Versioned DSL blocks (isolating per-version behavior in code)
In simple terms: A DSL can enforce a consistent structure for “if version >= X do this, else do that” without scattering conditionals everywhere.

📄 From the source: Gusto built a prescriptive, self-validating Ruby DSL that encapsulates each version’s logic inside its block, making it easier to contribute, contextualize, and remove code on retirement.

The blog’s illustrative snippet:

```ruby
# GET /employees/:employee_id
def show
  api_versions do |version|
    version.v2025_01_01 do
      render json: { name: name } # no longer includes the `foo` field
    end

    version.vbase do
      render json: { name: name, foo: :bar }
    end
  end
end
```

🧠 Engineering knowledge: The core win here is avoiding “version checks” sprinkled through business logic:

- Bad pattern: `if version < ...` inside every serializer, validator, and handler.
- Better pattern: define per-version blocks, then choose exactly one block during dispatch.

Potential internal mechanism (hypothetical):

```text
api_versions:
  parse requested version
  pick the "best match" block (exact or fallback)
  execute that block in a controlled context
  validate it against rules (self-validating DSL)
```

### “Write once, update many” documentation pipeline (and why it matters)
In simple terms: A docs pipeline turns “multi-version docs” from manual drudgery into an automated artifact.

📄 From the source: Gusto maintains an automated pipeline to propagate changes to API reference and update all versioned documentation (and public Postman collections) from a single source.

🧠 Engineering knowledge: Without this, versioned documentation becomes the hidden failure mode:
- Docs drift from behavior, causing client bugs.
- Partners distrust versioning because “I upgraded and docs were wrong.”

One way to visualize the pipeline (conceptual):

```mermaid
flowchart LR
  Spec["Single source of truth (spec)"] --> Gen["Generator / build pipeline"]
  Gen --> DocsA["Rendered docs (version A)"]
  Gen --> DocsB["Rendered docs (version B)"]
  Gen --> PostA["Postman collection (version A)"]
  Gen --> PostB["Postman collection (version B)"]
```

Concrete artifacts you typically generate (hypothetical but common):
- OpenAPI specs per version: `openapi-2025-01-01.yaml`
- Postman collections per version
- Rendered docs with per-version selectors

## 6. Scaling & performance math

💭 Assumption / hypothetical: Suppose you have:
- \(E = 120\) endpoints
- \(V = 6\) simultaneously supported versions (stable + deprecated)
- \(T = 40\) core test scenarios per endpoint (auth, validation, pagination, etc.)

### Test matrix growth (why many versions hurt)
If you test every endpoint against every version:
- Total test cases \(\approx E \times V \times T = 120 \times 6 \times 40 = 28{,}800\)

If you double versions (from 6 → 12) without changing endpoints:
- Test cases double too: \(57{,}600\)

This is why the blog emphasizes maintenance overhead: versions multiply everything downstream.

### Cognitive load and code size (why “fixed overhead” is a goal)
💭 Assumption / hypothetical:
- Each version adds ~2% code for compatibility shims and serializers.
- With 10 versions, you carry ~20% extra logic that exists only for old behavior.

Even if those numbers are wrong, the direction is reliable:
- More versions → more “special cases”
- More special cases → more bugs and slower delivery

### The real bottleneck
🧠 Engineering knowledge: The bottleneck is rarely routing the version header. It’s:
- multiplying the long tail of version-specific quirks,
- keeping docs and tests aligned,
- and executing deprecations safely with low partner pain.

### What changes at 10× / 100× scale
- **10× partners:** deprecation comms and support load becomes the limiter; header-based signals + upgrade guides matter more.
- **100× endpoints:** test and documentation automation becomes non-negotiable; manual per-version docs won’t scale.

## 7. Design decisions & alternatives

### Why date-based versioning can be a good fit
📄 From the source: Gusto uses date-based versioning and has released many versions over time.

🧠 Engineering knowledge: Date-based versions communicate recency and cadence:
- A version like `2025-01-01` tells you it’s old/new at a glance.
- It nudges consumers toward periodic upgrades (“every quarter” recommendation in docs).

### Alternatives compared

| Approach | Example | Pros | Cons | When to choose |
|---|---|---|---|---|
| URL path versioning | `/v2/employees` | Visible in logs and URLs, easy caching separation | URL churn, duplicates endpoint trees, migration can be noisy | Public APIs with clear major-version boundaries and distinct base URLs |
| Header versioning (Gusto style) | `X-Gusto-API-Version: 2025-01-01` | Stable URLs, flexible negotiation, “date” communicates age | Harder to see version from URL alone, needs tooling, proxies must forward headers | When you want stable paths and a predictable cadence |
| Media-type versioning | `Accept: application/vnd...;version=...` | Standard content negotiation pattern | Often unfamiliar to client developers, tooling weaker | When you need content-type-based negotiation and strong HTTP semantics |
| Query param versioning | `?version=2025-01-01` | Easy to test manually | Can pollute caches, sometimes stripped, less standard for contracts | Small/private APIs where simplicity beats purity |

### Key policy choices (and tradeoffs)
- **Support window:** Docs guarantee 12 months of support, then retire. Tradeoff: shorter windows reduce provider cost but increase partner churn.
- **Deprecation phases:** Docs mention full support then limited support. Tradeoff: encourages upgrade while still giving runway.
- **Batching breaking changes:** Source says they will better scope versions. Tradeoff: waiting to batch can delay some improvements.

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| Client forgets to send `X-Gusto-API-Version` | Missing header in logs | Client may get default/minimum behavior unexpectedly | Add header, redeploy | Client library that always sets header; integration tests assert echo header |
| Client requests version older than minimum | `406` + error body (docs) | Requests fail, integration downtime | Upgrade header to \(\ge\) minimum | Monitor minimum version in portal; upgrade quarterly as recommended |
| Client requests a future version | `406` + “not in the future” message (docs) | Requests fail | Fix configuration / release process | Validate version strings in CI |
| Version is deprecated and sunset approaching | Presence of `Sunset` header (docs) | Future outage if ignored | Plan + execute upgrade before sunset | Log/alert on deprecation headers; link to upgrade guide |
| Proxy/load balancer strips custom headers | Missing header at origin, mismatched echo | Wrong version selected | Configure proxy to forward allowlisted headers | E2E tests through the proxy |
| Caches mix responses across versions | Cache hit rate anomalies, wrong payload shape | Subtle correctness bugs | Include version in cache key | Set `Vary`-like behavior in edge caches, or no-cache versioned resources |
| Versioned docs drift from behavior | Support tickets, partner bug reports | Partners lose trust, upgrade pain increases | Fix pipeline and regenerate docs | Automated “write once, update many” pipeline (source) with CI gates |
| Regression in one version branch | Error spikes only for certain versions | Partial partner outage | Roll back that version, hotfix | Per-version canaries and tests; isolate behavior with DSL blocks |

## 9. Critical evaluation

### Strengths
- **Contracts are explicit**: version header makes the contract choice intentional.
- **Lifecycle discipline**: defined stages reduce ambiguity and set expectations.
- **Operational tooling**: DSL isolation + doc pipeline addresses the true scaling costs.
- **Multi-channel comms**: reduces the chance partners miss deprecations.

### Weaknesses / risks (not claims about Gusto internals)
🧠 Engineering knowledge:
- **“Too many versions” risk**: even with tooling, frequent versions can overwhelm partners.
- **Header invisibility**: debugging is harder when the version isn’t in the URL; you need consistent logging and header echo (which Gusto provides per docs).
- **Additive changes aren’t always “free”**: the blog notes additive changes can degrade ergonomics; lots of optional fields can make APIs confusing.

### Improvements you might consider
💭 Assumption / hypothetical:
- Provide an official client SDK that automatically logs deprecation headers and exposes warnings at build time.
- Offer a “compatibility report” endpoint: given a version, list breaking deltas to the latest stable.
- Publish a firm monthly release calendar so partners can schedule upgrades predictably.

## 10. Interview angle (Staff / Principal)

### How to present this design in an interview
Frame it as a system that solves three problems simultaneously:
- **Technical safety:** route requests to versioned behavior so breaking changes don’t break old clients.
- **Organizational scale:** reduce maintenance burden via isolation (DSL blocks) and automation (docs pipeline).
- **Partner success:** run a deprecation program with headers + comms + upgrade guides.

### Follow-up questions (with answers)

**Q1: What counts as a breaking change, concretely?**
📄 From related source (API Versioning docs): Deleting endpoints or response fields, modifying URIs, renaming fields, changing required query parameters, modifying authorization are backward-incompatible.

**Q2: Why choose header-based date versions over `/v2`?**
🧠 Engineering knowledge: It keeps URLs stable while still allowing contract evolution. Date versions also communicate recency and encourage periodic upgrades.

**Q3: How do you prevent clients from pinning to ancient versions forever?**
📄 From related source (Getting Setup): Enforce an application “minimum API version” and reject older versions with `406`.

**Q4: How do you make deprecation “actionable” rather than just an email?**
📄 From related source (API Versioning docs): Add response headers (`Deprecation`, `Link`, `Sunset`). Then clients can alert on them.

**Q5: What is the biggest scaling cost in versioning?**
🧠 Engineering knowledge: Not routing, but multiplied maintenance: tests, docs, code paths, and support. This matches the blog’s emphasis on cost-effective version management.

**Q6: How do you keep versioned docs correct?**
📄 From the source: Build an automated pipeline to update versioned documentation and Postman collections from a single source of truth (“write once, update many”).

### Common mistakes
- Treating versioning as only a technical switch, not an operational program.
- Creating new versions for tiny changes (the blog’s “overzealous” early stage).
- Not shipping machine-readable deprecation signals (headers) and relying only on emails.
- Letting docs drift from behavior.

## 11. Key insights & reusable patterns

- **Versioning is a promise with an expiry date.** The “minimum version” concept turns it into a bounded contract.
- **Lifecycle stages make policy executable.** They drive docs, headers, comms, and removal.
- **Tooling beats heroics.** DSL isolation and doc automation are the difference between “works” and “scales”.
- **Communications need redundancy.** People ignore emails; logs don’t.

## 12. Common misconceptions

- **“Versioning means never breaking anyone.”** No: you still deprecate and retire versions, and clients must upgrade eventually.
- **“Non-breaking changes are always better.”** The blog cautions additive changes can worsen ergonomics and complexity.
- **“Putting `v1` in the URL means path versioning.”** In Gusto’s docs, `v1` stays constant; the date header chooses behavior.
- **“Deprecation is a documentation problem.”** It’s also a runtime observability problem (headers) and a relationship problem (partner comms).

## 13. Revision cheat sheet

- **Breaking change**: can break existing clients → new version.
- **Non-breaking change**: additive/safe → can be backported.
- **Version selection**: `X-Gusto-API-Version` header (docs).
- **Default behavior**: if missing header, use app’s minimum version (docs).
- **Deprecated version**: should migrate; watch headers.
- **Sunsetted version**: returns `406`.
- **Cost drivers**: code bloat, cognitive load, test/doc explosion.
- **Enablers**: versioned DSL blocks, automated docs pipeline, multi-channel comms.

## 14. Self-test questions

1) What’s the difference between “deprecated” and “sunsetted” in the blog’s framing?
<details><summary>Answer</summary>
Deprecated means Gusto is actively recommending you stop using the version and they start sending notices. Sunsetted means the end date has passed and requests begin failing with `406`, plus docs guidance is removed.
</details>

2) Give two examples of breaking changes from the docs.
<details><summary>Answer</summary>
Deleting an endpoint, deleting a response field, renaming a field, changing required query parameters, or changing authorization requirements are all backward-incompatible in the docs.
</details>

3) Why is a “minimum API version” important?
<details><summary>Answer</summary>
It limits how long clients can stay on old behavior, making support windows bounded and enabling providers to retire old code. In Gusto’s docs, requesting older than minimum returns `406`.
</details>

4) What are the three deprecation headers and what do they convey?
<details><summary>Answer</summary>
`Deprecation` (when it was deprecated), `Link` (where to read upgrade instructions), `Sunset` (when it will be removed and start returning `406`).
</details>

5) Why can “non-breaking” additive changes still be harmful?
<details><summary>Answer</summary>
The blog notes they can increase API complexity and hurt developer ergonomics, even if they don’t break existing clients.
</details>

6) What is the main maintenance bottleneck in multi-version APIs?
<details><summary>Answer</summary>
Not request routing, but the multiplied burden across code paths, tests, docs, and support. Versions multiply the test/doc matrix.
</details>

7) What is the point of echoing the chosen API version back in the response?
<details><summary>Answer</summary>
It lets callers verify the server respected the requested version and makes debugging/version auditing possible even when the URL is constant.
</details>

## ✅ Source coverage map

| Source section / point | What it says (1 line) | Where covered in this note |
|---|---|---|
| (Blog) Introduction | Date-based versioning introduced ~2 years ago, 10+ versions released, deprecated 10 oldest, migrated most partners | 📰, TL;DR |
| (Blog) Motivation quote | Future-proof API in payroll/compliance via versioning | 📰, §2 |
| (Blog) What is API versioning? | API is a contract; breaking changes break integrations | 📰, §1 Backward compatibility |
| (Blog) Breaking change examples | Removing response field, making request parameter required | 📰, §1 Backward compatibility |
| (Blog) Why new versions | Breaking changes encapsulated as new version; no impact until partner upgrades | 📰, §2 |
| (Blog) Non-breaking changes | Non-breaking changes can be backported; shipped immediately; published to changelog | 📰, §13 cheat sheet |
| (Blog) Life of (an A)PI | Upgrading is disruptive; versions accrue tech debt | 📰, §2 |
| (Blog) Lifecycle phases | Beta, Stable, Deprecated, Sunsetted, Retired | 📰, §5 lifecycle table |
| (Blog) Deprecated meaning | Reasons: security vulns, incompatibility, compliance | 📰, §5 lifecycle table |
| (Blog) Deprecation comms channels | Changelog, email, dashboard alerts, response headers | 📰, §5 Deprecation headers |
| (Blog) Sunset behavior | After sunset date, requests fail with `406`; docs removed | 📰, §1 406 prerequisite, §8 failures |
| (Blog) Retire behavior | No active consumers → retire and remove versioned code | 📰, §5 lifecycle table |
| (Blog) Lesson 1 | Prefer non-breaking changes; additive changes can hurt ergonomics | 📰, §12 misconceptions |
| (Blog) Lesson 1 example | In v2022-11-01, removed IDs in favor of UUIDs | 📰, Keywords, §2 |
| (Blog) Lesson 2 | Each version should be meaningful unit of change; early overzealous versioning | 📰, §5 meaningful unit |
| (Blog) Lesson 3 | Documentation-driven design; “if not documented, doesn’t exist” mantra; validate with domain experts | 📰, §5 DDD |
| (Blog) Lesson 4 | Many versions increase bloat, cognitive load, duplication; goal: fixed overhead | 📰, §6 math, §5 DSL |
| (Blog) DSL code sample | Ruby DSL with per-version blocks isolates logic | §5 Versioned DSL blocks |
| (Blog) Docs pipeline | Pipeline updates versioned docs and Postman collections from one source | §5 docs pipeline |
| (Blog) Lesson 5 | Communicate heavily; upgrade guide; maybe auto-upgrade demo apps | 📰, §8 operations |
| (Docs: Getting Setup) Version header | Set version with `X-Gusto-API-Version` header | §5 header negotiation |
| (Docs: Getting Setup) `/v1` constant | URL includes `v1` and remains same regardless of date-version | §5 header negotiation |
| (Docs: Getting Setup) Echo version | Server returns `X-Gusto-API-Version` in response headers | §4 flow, §14 self-test |
| (Docs: Getting Setup) Minimum version enforcement | Too-old version returns `406` with message; not in the future | §5 minimum version, §8 failures |
| (Docs: API Versioning) Monthly cadence | New version released when backward-incompatible changes happen; monthly cadence, sometimes skipped | §7 policy choices |
| (Docs: API Versioning) Support window | Versions supported for minimum 12 months; recommend quarterly upgrades | TL;DR, §7 |
| (Docs: API Versioning) Deprecation phases | 12 months total: 6 months full support, 6 months limited support | Keywords, §7 policy choices |
| (Docs: API Versioning) Deprecation headers | `Deprecation`, `Link`, `Sunset` headers and meaning | §5 Deprecation headers |
| (Docs: API Versioning) Breaking list | Defines backward-incompatible changes list | §10 Q1, §14 self-test |
| (Docs: API Versioning) Non-breaking list | Defines backward-compatible changes list | §13 cheat sheet |

## References

- [API Versioning At Gusto](https://engineering.gusto.com/api-versioning-at-gusto-681a2fd96394)
- [API Versioning (Gusto docs)](https://docs.gusto.com/app-integrations/docs/api-versioning)
- [Getting Setup (Gusto docs)](https://docs.gusto.com/app-integrations/docs/getting-setup)
