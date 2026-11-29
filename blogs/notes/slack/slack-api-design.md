# How We Design Our APIs at Slack — Explained

> **Source:** [How We Design Our APIs at Slack](https://slack.engineering/how-we-design-our-apis-at-slack/) · Slack Engineering · Aug 11, 2021  
> **Related sources used:**  
> - Slack docs: [Legacy RTM API (rtm.connect vs rtm.start)](https://docs.slack.dev/legacy/legacy-rtm-api/), [rtm.start retirement note](http://docs.slack.dev/changelog/2021-10-rtm-start-to-stop.md)  
> - API description formats: [OpenAPI Specification v3.2.1](https://spec.openapis.org/oas/v3.2.1.html), [AsyncAPI Specification v3.1.0](https://www.asyncapi.com/docs/reference/specification/v3.1.0)  
> - JSON data contracts: [JSON Schema Core](https://github.com/json-schema-org/json-schema-spec/blob/main/specs/jsonschema-core.md), [JSON Schema Validation](https://github.com/json-schema-org/json-schema-spec/blob/main/specs/jsonschema-validation.md)  
> **Access notes:** Source was fully accessible via fetch.  
> **Reading time:** ~50–70 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

**Who and what.** Slack’s Developer Platform team explains the principles and review process they use to design public APIs that stay usable for years, even as Slack workspaces and the platform itself scale up.

**The motivating context (with their numbers).**
- Slack launched the Slack Platform “more than five years ago.”
- Their platform is used by **885,000+ active developers** building apps that show up in the App Directory and inside Slack workspaces.
- Slack emphasizes that while they can change internal implementations, changing the **behavioral contract** of an API is hard, so design decisions are “sticky.”

**Their thesis.** Bad API design becomes a long-term liability: it costs developers time, hurts adoption, and is painful to unwind because you can’t easily “make everyone migrate.” A style guide and a review process won’t prevent every mistake, but they make decisions explicit and consistent.

### Slack’s API design principles (what they actually mean)

**1) Do one thing and do it well.** Don’t build “kitchen-sink” endpoints that return everything because it’s convenient at the beginning.
- Slack’s example: `rtm.start` used to return a WebSocket URL **plus** a huge payload describing the whole workspace (channels, members, etc.). As workspaces grew, that payload became unwieldy and expensive.
- Slack introduced `rtm.connect`, which returns *only* what you need to connect (a WebSocket session URL) and nothing else.
- Their takeaway: enforce rational upper bounds (especially via pagination) early—waiting for organic growth to reveal boundaries makes it harder later.

**2) Make it fast and easy to get started.** Optimize “Time to First Hello World.”
- Slack’s stated goal: an entry-level developer should be able to learn the platform, create an app, and make their first API call in about **15 minutes** (your number can differ, but pick one).
- They mention tactics: getting-started guides, tutorials, sample code, interactive docs, API testers, and SDK snippets in multiple languages.
- But Slack also warns: “Hello world” isn’t enough—measure whether developers reach meaningful interactivity (e.g., getting an app in front of another user).

**3) Strive for intuitive consistency.** Developers should be able to guess how your API works.
Slack breaks consistency into:
- **Industry standards** (follow common patterns where possible),
- **Product consistency** (name things how users see them in the product; avoid unexplained abbreviations/jargon),
- **Internal consistency** (use the same naming patterns across your own API methods).
Their recommendation: write down your opinions and stick to them.

**4) Return meaningful errors.** Errors are part of the API.
- Errors should be clear, unambiguous, and actionable; avoid leaking internal implementation details.
- Provide richer errors (human-readable messages, links to docs) beyond just numeric codes.
- If you ship SDKs, don’t “swallow” errors—developers should still be able to see raw details (HTTP headers, raw request bodies) when debugging.

**5) Design for scale and performance.** Bad API shapes become scaling bottlenecks.
- Paginate large collections.
- Avoid nesting big collections inside other big collections (pagination becomes intractable).
- Add rate limits so one runaway loop can’t take your service down.
Slack’s example: `channels.list` (now retired) returned channels *and members per channel* in one call. Early assumptions (“a few hundred users”) broke down when workspaces grew to **tens of thousands of users**. Slack replaced this with two smaller APIs: `conversations.list` + `conversations.members`.

**6) Avoid breaking changes.** “What worked yesterday should work tomorrow.”
- Slack says breaking changes are rare and exceptional, but sometimes necessary.
- They also recommend having a communications plan for accidental breaking changes you can’t immediately roll back.

### Slack’s design process (how an API goes from idea → launch)

**Step 1: Write an API spec.** Before code, write down method names, purpose, example requests/responses, and errors. This “central draft” forces clarity and alignment.
- Slack notes you *can* use formats like **OpenAPI** or **AsyncAPI** and even JSON Schema to prototype/tool, but keeping specs correct over time is its own commitment.

**Step 2: Internal API review.** Slack reviews specs in a dedicated internal channel called **`#api-decisions`** with cross-functional stakeholders (DevRel, engineering, PM, support, partner engineering, security).
- If needed, deeper discussions happen in “API office hours.”
- Review focuses on consistency, naming, usability, security, and performance.

**Step 3: Early partner feedback.** Share a draft spec with ideal external partners before implementation so you learn where the design is confusing or missing key use cases.

**Step 4: Beta testing.** Give early access to selected partners, collect real integration feedback, iterate, and only then broaden availability.

**Closing message.** Slack’s blog ends with the same theme it starts with: API design is hard, and the best way to get better is to be intentional—write your guidelines down, review against them, and keep refining.

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| **Slack** | Collaboration product whose public platform APIs are used by internal clients and third-party apps. |
| **Slack Platform** | Slack’s developer platform for building apps and integrations that run inside Slack. |
| **App Directory** | Slack’s distribution/catalog surface where apps can be published for others to install. |
| **Developer experience (DX)** | How easy it is for developers to learn, integrate, debug, and maintain against an API over time. |
| **API** | A programmatic interface (typically HTTP) that exposes product capabilities as methods/endpoints with defined inputs/outputs. |
| **API contract / behavioral contract** | The stable “promise” of how an API behaves (schemas + semantics); changing it can break customers. |
| **Breaking change** | A change that makes previously valid requests fail or behave differently in unsafe/unexpected ways. |
| **Backward compatibility** | Property that old clients keep working as the API evolves (usually via additive changes + deprecations). |
| **Endpoint / method** | A callable API operation (e.g., `conversations.list`) with parameters and a response payload. |
| **Payload** | The structured request/response data (often JSON) sent over the API. |
| **Kitchen-sink endpoint** | Anti-pattern where one endpoint returns “everything,” which becomes slow/expensive as data grows. |
| **RTM (Real Time Messaging)** | Slack’s WebSocket-based API family for real-time events/messages (legacy RTM APIs are referenced in the note). |
| **WebSocket** | Persistent bi-directional connection used for streaming real-time events to a client. |
| **`rtm.start`** | Legacy RTM method that historically returned a WebSocket URL plus lots of workspace state, causing scaling pain. |
| **`rtm.connect`** | RTM method that returns only a WebSocket session URL (minimal “do one thing” replacement for `rtm.start`). |
| **`channels.list`** | Retired Slack API that returned channels and (historically) large nested data; cited as a scaling anti-pattern. |
| **`conversations.list`** | Slack API method that lists conversations/channels; used as part of a “split the kitchen sink” redesign. |
| **`conversations.members`** | Slack API method that lists members of a specific conversation; separates nested collections for scalability. |
| **Pagination** | Returning a large collection in multiple pages to bound response sizes and latency. |
| **Cursor pagination** | Pagination style that uses an opaque cursor token to safely continue listing, avoiding some offset pitfalls. |
| **Rate limiting** | Enforcing per-client limits to prevent abuse and protect infrastructure availability. |
| **Meaningful errors** | Errors that are actionable and clear, helping developers self-serve debugging without guesswork. |
| **Error code** | A machine-readable identifier for an error type (often numeric or symbolic) used by clients to branch logic. |
| **HTTP headers** | Metadata sent with HTTP requests/responses; useful for debugging (rate-limit info, request IDs, etc.). |
| **Request body** | The payload portion of an HTTP request (often JSON) containing parameters/data. |
| **SDK** | Client library that wraps an API and makes it easier to call; can help but must not hide critical errors. |
| **Time to First Hello World** | Metric Slack uses for onboarding speed: how long until a new developer can make a first successful call. |
| **API spec** | A written description of an API (names, behavior, examples, errors) used for design alignment before implementation. |
| **OpenAPI** | Standard machine-readable format for describing HTTP APIs; useful for tooling if kept up to date. |
| **AsyncAPI** | Standard format for describing event/message-driven interfaces (streams, WebSockets, brokers). |
| **JSON Schema** | A schema language used to define/validate JSON shapes; can act as an executable contract. |
| **Governance** | Org-level process to keep APIs/specs consistent (reviews, guidelines, ownership, versioning). |
| **Deprecation lifecycle** | Planned process for moving off old APIs: announce, provide alternatives, monitor usage, then retire. |
| **`#api-decisions`** | Slack’s internal review channel where API specs are discussed cross-functionally before implementation. |
| **API office hours** | Regularly scheduled forum to discuss complicated API design questions and resolve disagreements. |
| **Partner feedback** | Early input from “ideal” external developers to validate the spec solves real integration needs. |
| **Beta testing** | Limited release to a subset of partners to validate design in production-like integrations before GA. |
| **GA (general availability)** | Full public release stage after successful testing/iteration, where the API is broadly available. |

## TL;DR (5 bullets max)

- 📄 From the source: Slack treats APIs as a **product interface**: design starts with the “shape” (naming, resources, payloads) and includes long-term maintenance (compatibility, deprecations).
- 📄 From the source: One big theme is **avoiding “kitchen-sink” endpoints** that return everything at once (e.g., `rtm.start`) because they don’t scale; instead Slack pushes teams toward smaller APIs that compose.
- 🧠 Engineering knowledge: At Slack scale, API design is mostly about preventing future breaking changes: stable identifiers, cursor pagination, clear error semantics, and a migration story baked in.
- 🧠 Engineering knowledge: A design review process is effectively a “type system” for an org: it encodes conventions and prevents accidental one-off patterns from becoming permanent contracts.
- 🧠 Engineering knowledge: Specs (OpenAPI/AsyncAPI) and schemas (JSON Schema) can be used as executable contracts, but they only help if your org commits to versioning, testing, and governance.

## 1. Prerequisites — concepts you need first

- **API contract**: the promise you make to external callers: endpoints/method names, required params, response schema, error codes, rate limits, and semantics. Changing it can break customers.
- **Backward compatibility**: old clients should keep working after changes. “Breaking change” means an existing valid request stops working or behaves differently in an unsafe way.
- **Pagination**: splitting large collections into pages to limit response size/latency. Cursor-based pagination avoids some issues of offset-based pagination (skips/duplicates when data changes).
- **Deprecation lifecycle**: you announce, provide alternatives, instrument usage, and only then remove (or freeze) functionality.
- **Interface description formats**:
  - 📄 OpenAPI describes HTTP APIs in a standard machine-readable format.
  - 📄 AsyncAPI describes event/message-driven interfaces (Kafka, WebSockets, etc.).
- **JSON Schema**:
  - 📄 Core defines the fundamental keywords and evaluation model.
  - 📄 Validation defines validation vocabularies for JSON instance validation.

## 2. The problem

### Context and requirements

- 📄 From the source: Slack has a broad platform surface area: Web API methods, Events API, RTM, admin APIs, and more; these APIs power the Slack clients, internal systems, and third-party apps.
- 🧠 Engineering knowledge: The design problem is not “make an endpoint work.” It’s:
  - make it understandable and consistent for thousands of developers,
  - keep it stable for years,
  - allow teams to evolve internals without breaking callers,
  - handle large workspaces and enterprise-scale constraints.

### Previous architecture and why it broke (a canonical example)

- 📄 From the source: Slack highlights the “kitchen sink” anti-pattern: earlier APIs returned enormous payloads convenient for a first-party client initialization, but problematic at enterprise scale.
- 📄 From Slack docs: `rtm.start` historically returned “an entire kitchen… of information” (channels, users, etc.) while `rtm.connect` returns only minimal metadata + a WebSocket URL; Slack recommends `rtm.connect` + Web API calls for state.  
  - This split is a concrete example of redesigning an interface for scale.

### Why a design process is necessary

- 📄 From the source: Slack emphasizes design principles and review because any API change becomes a durable external contract.
- 🧠 Engineering knowledge: Without a strong process:
  - naming inconsistencies compound,
  - payload shapes diverge,
  - breaking changes slip in,
  - teams reinvent patterns (auth, pagination, errors),
and customers pay the integration cost forever.

## 3. The solution at a glance

Slack’s “solution” is a combination of principles + process:

```mermaid
flowchart TD
  I["Idea (feature need)"] --> D["API design draft (shape + semantics)"]
  D --> R["Design review (consistency + scale + security)"]
  R --> S["Spec/schema (docs + tooling)"]
  S --> B["Build + tests + staging"]
  B --> L["Launch (beta → GA)"]
  L --> M["Monitor usage + errors + latency"]
  M --> C["Change management (additive changes, deprecations)"]
  C --> D
```

- 📄 From the source: Slack’s experience suggests your long-term success is determined less by any single endpoint and more by whether you can repeatedly ship APIs without breaking customers.

## 4. How it works — step by step

### Running example (we’ll trace this end-to-end)

💭 Assumption / hypothetical: You’re adding a new Slack API method to schedule a message:

- Method name: `messages.schedule`
- Goal: schedule a message to be posted in a channel at a future time.

We use a hypothetical method to illustrate process mechanics without claiming Slack shipped this exact API (Slack does have scheduling features, but the *method name and contract* here are illustrative).

### Step-by-step design flow

1. **Define the “job to be done” and constraints**
   - 📄 From the source: Slack frames API design around user/developer needs and long-term maintainability.
   - 🧠 Engineering knowledge: Write requirements:
     - idempotency (avoid double-scheduling),
     - rate limits,
     - permissions model,
     - error semantics,
     - pagination for list endpoints (if needed).

2. **Choose the interface style (RPC-ish methods vs REST resources)**
   - 📄 From the source: Slack’s Web API historically uses method-style endpoints (e.g., `conversations.list`).
   - 🧠 Engineering knowledge: What matters is consistency within an ecosystem more than ideological purity.

3. **Define stable identifiers and schemas**
   - 🧠 Engineering knowledge: Use stable IDs (channel IDs, message IDs) rather than names.
   - 🧠 Engineering knowledge: Define a JSON schema for request/response, and annotate which fields are stable vs best-effort.
   - 📄 JSON Schema Core/Validation define how to express and validate JSON contracts.

4. **Design for scale (pagination, partial responses, “no kitchen sinks”)**
   - 📄 From the source + docs: `rtm.start` returned too much state; Slack moved toward smaller composable calls (`rtm.connect` + Web API).
   - 🧠 Engineering knowledge: For `messages.schedule`, you avoid embedding full user/channel objects; return IDs and minimal metadata; allow clients to fetch details via existing APIs.

5. **Define error and retry semantics**
   - 🧠 Engineering knowledge: Make errors actionable:
     - auth errors (`not_authed`, `invalid_auth`),
     - permission errors,
     - validation errors (field missing, out of range),
     - rate limit errors with clear retry guidance.
   - 🧠 Engineering knowledge: Decide what is safe to retry (idempotent requests) and how callers should do backoff.

6. **Document and generate contracts**
   - 📄 OpenAPI: describes HTTP APIs in a standard interface description.
   - 📄 AsyncAPI: does the same for message-driven/event-driven APIs (including WebSockets and Kafka).
   - 🧠 Engineering knowledge: Specs become powerful when used for:
     - documentation generation,
     - client/server stub generation,
     - contract tests,
     - linting for style rules.

7. **Launch with change management baked in**
   - 📄 From the source: Slack emphasizes maintenance: changes are inevitable; you need a long-term path.
   - 🧠 Engineering knowledge: Prefer additive, backward-compatible changes:
     - add optional fields,
     - add new endpoints rather than changing semantics,
     - deprecate gradually with telemetry.

### Sequence diagram (a compatible evolution)

```mermaid
sequenceDiagram
  participant Dev as Third-party app
  participant API as Slack API
  participant Rev as API review process

  Dev->>API: Request new capability
  API->>Rev: Draft contract + review
  Rev-->>API: Approve with constraints (pagination, errors, naming)
  API-->>Dev: Beta endpoint + docs
  Dev->>API: Adopts beta
  API-->>Dev: GA + compatibility guarantees
  Note over API,Dev: Later: additive fields + deprecation notices
```

## 5. Deep dive — internals

### 5.1 “Kitchen sink” endpoints fail for structural reasons

- 📄 From Slack docs: `rtm.start` included a huge payload; Slack recommends `rtm.connect` + Web API for state.

What breaks at scale:

- 🧠 Engineering knowledge: **Payload size explodes** with workspace size  
  Returning full lists of channels/users doesn’t scale as enterprises grow.
- 🧠 Engineering knowledge: **Latency variance becomes user-visible**  
  Some workspaces respond quickly; others time out due to large payloads.
- 🧠 Engineering knowledge: **Clients get “stale snapshots”**  
  A big snapshot encourages clients to treat it as authoritative, but the system is changing constantly.
- 🧠 Engineering knowledge: **Hard to evolve**  
  Any change to the payload shape becomes a breaking change risk.

Design principle:

- 📄 From the source: prefer composable smaller APIs with clear responsibilities and evolution paths.

### 5.2 Compatibility rules: what “safe changes” look like

Safe, backward-compatible changes (generally):

- 🧠 Engineering knowledge:
  - add optional fields,
  - add new enum values only if clients are required to handle unknowns safely,
  - add new methods/endpoints rather than changing meaning,
  - preserve existing fields and semantics.

Breaking changes (examples):

- 🧠 Engineering knowledge:
  - changing meaning of a field,
  - removing a field or endpoint,
  - changing requiredness,
  - changing ordering/uniqueness assumptions without notice,
  - reusing an identifier for a different object.

### 5.3 Pagination: the pragmatic choice that prevents outages

- 🧠 Engineering knowledge: Cursor-based pagination helps when the dataset changes during iteration. Offset-based pagination can skip/duplicate results when inserts/deletes occur between pages.

Typical cursor response pattern (illustrative):

```json
{
  "ok": true,
  "items": [/* ... */],
  "response_metadata": {
    "next_cursor": "dGVhbTpDMDYxR..."
  }
}
```

Key design choices:

- 🧠 Engineering knowledge: cursors should be opaque; clients should not parse them.
- 🧠 Engineering knowledge: the cursor must encode a stable iteration position (or a consistent snapshot token) depending on semantics.

### 5.4 Error design: make the “bad path” first-class

- 📄 From the source: Slack calls out that API design includes the details (including errors).
- 🧠 Engineering knowledge: You want:
  - stable error identifiers for programmatic handling,
  - human-readable messages for debugging,
  - structured fields for validation errors (which field failed, why),
  - consistent HTTP status usage (if you use HTTP semantics directly).

### 5.5 API specs and schemas: where they help (and where they don’t)

What specs can do well:

- 📄 OpenAPI: a language-agnostic description of HTTP APIs that can drive documentation and tooling.
- 📄 AsyncAPI: the analog for event-driven systems (Kafka, WebSockets, MQTT, etc.).
- 📄 JSON Schema: validate and annotate JSON data contracts.

What they don’t do automatically:

- 🧠 Engineering knowledge:
  - they don’t enforce semantic compatibility (“meaning of a field”) without additional rules,
  - they don’t prevent under-specified behavior (timeouts, ordering, idempotency),
  - they don’t replace a review culture.

Practical pattern:

- 🧠 Engineering knowledge: Use specs + linters as “mechanical sympathy” tools, then rely on human review for semantics and product experience.

## 6. Scaling & performance math

We’ll quantify why “kitchen sink” responses break at enterprise scale. All numbers below are illustrative.

### 6.1 Payload size explosion

💭 Assumption / hypothetical:

- Workspace has \(U = 250{,}000\) users.
- A “user summary” object averages 300 bytes after JSON encoding (ID, name, a few flags).
- A “channels summary” list has \(C = 100{,}000\) channels averaging 200 bytes each.

Payload just for users:

\[
250{,}000 \times 300\text{ B} \approx 75\text{ MB}
\]

Payload just for channels:

\[
100{,}000 \times 200\text{ B} \approx 20\text{ MB}
\]

Total:

- 🧠 Engineering knowledge: You’re already at ~95 MB before compression, before other fields, and before server-side CPU to assemble it—far beyond what’s safe for low-latency APIs.

### 6.2 Tail latency and failure amplification

- 🧠 Engineering knowledge: Large responses amplify:
  - GC/memory pressure on server,
  - network retransmits,
  - client parsing time,
  - retries (which further increase load).

So splitting a big API into smaller composable pieces isn’t “style”—it’s operational safety.

## 7. Design decisions & alternatives

### Web API methods vs GraphQL

| Approach | Pros | Cons | When it wins |
| --- | --- | --- | --- |
| RPC-ish methods (Slack-style) | Simple mental model; stable over time | Risk of inconsistency without governance | Large ecosystem with strong conventions |
| REST resources | Great for CRUD semantics; HTTP caching fits | Hard for complex actions; “REST purity” debates | Resource-centric domains |
| GraphQL | Client-driven selection avoids kitchen-sink | Needs governance; caching and auth complexity | Many heterogeneous clients; rich graph domains |

### OpenAPI vs “docs-only”

- 📄 OpenAPI gives a standard that can power tooling; “docs-only” relies on discipline and can drift.
- 🧠 Engineering knowledge: Specs are most valuable when they become **executable** (contract tests, SDK generation, linting).

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
| --- | --- | --- | --- | --- |
| Breaking change shipped | Support tickets; SDK crashes | Customer apps break | Rollback; hotfix | Compatibility tests; review gates; deprecation process |
| Kitchen-sink response grows | Payload size metrics; latency | Timeouts; retries | Split endpoint; add pagination | Hard payload limits; design reviews |
| Inconsistent errors | Developer confusion | Slow adoption | Standardize error catalog | Shared libraries + lint rules |
| Pagination bugs | Duplicate/missing items reports | Data inconsistency | Fix cursor semantics; add tests | Cursor is opaque; contract tests |
| Undocumented behavior becomes relied on | Regression after cleanup | “Invisible” breaking change | Restore behavior; coordinate | Explicitly document “guarantees” vs “best-effort” |
| Authz mistakes | Security incidents | Data leakage | Revoke tokens; patch | Centralized authz; threat modeling in review |

Operational advice:

- 🧠 Engineering knowledge: instrument:
  - p50/p95 latency per method,
  - payload sizes,
  - error rates by error code,
  - top callers and versions,
  - usage of deprecated fields/endpoints.

## 9. Critical evaluation

Strengths in Slack’s approach (as described):

- 📄 From the source: emphasis on long-term maintenance and compatibility, not just initial design.
- 📄 From the source: use of concrete lessons (like `rtm.start` scale issues) to shape principles.
- 🧠 Engineering knowledge: a strong design process reduces future platform entropy.

Limitations / open questions (not fully answered in the blog):

- 💭 Assumption / hypothetical: How are compatibility guarantees codified (lint rules? schema diff checks? canary SDK tests)?
- 💭 Assumption / hypothetical: How do they handle versioning across many endpoints (global version vs per-method evolution)?

## 10. Interview angle (Staff / Principal)

### How to present this design in an interview

Position API design as a cross-team platform problem:

- APIs are contracts; the cost of a breaking change is externalized to customers.
- “Design review” is a scaling mechanism for org consistency.
- Avoid kitchen-sink endpoints; design for enterprise scale from day 1.

### Follow-up questions with model answers

- **Q: How do you decide when to split an endpoint?**  
  **A:** When the response size scales with unbounded workspace properties (users/channels/messages), or when different clients need different subsets. Pagination and composability beat monolithic snapshots.

- **Q: What’s your compatibility strategy?**  
  **A:** Additive changes by default, explicit deprecation windows, and telemetry-driven migrations. Keep a contract test suite and version your schemas/specs.

- **Q: Where do specs help most?**  
  **A:** They make contracts executable: generating SDKs, validating responses, and detecting incompatible diffs. They don’t replace design review for semantics.

### Common mistakes

- Shipping “convenient” endpoints that return huge nested objects.
- Not deciding early on pagination, idempotency, and error catalog standards.
- Treating docs as optional rather than part of the product.

## 11. Key insights & reusable patterns

- **APIs are products.** Design includes lifecycle, not just syntax.
- **Avoid kitchen sinks.** Compose smaller endpoints; paginate aggressively.
- **Governance scales.** A consistent review process prevents long-term entropy.
- **Specs + tests beat tribal knowledge.** Make contracts executable.

## 12. Common misconceptions

- “We can clean up later.” (External APIs become very hard to change once adopted.)
- “A spec file guarantees consistency.” (Only if paired with governance and tests.)
- “Bigger payloads are fine with compression.” (Tail latency, retries, and parsing still kill you.)

## 13. Revision cheat sheet

- **Kitchen sink anti-pattern:** huge snapshot endpoints don’t scale (`rtm.start` → `rtm.connect` + Web API).
- **Compatibility:** additive changes; explicit deprecations; telemetry.
- **Pagination:** cursor-based, opaque cursors; contract tests.
- **Tooling:** OpenAPI (HTTP), AsyncAPI (events), JSON Schema (data contracts).

## 14. Self-test questions

<details><summary>Why do “kitchen sink” endpoints tend to fail at enterprise scale?</summary>
Because payload size grows with workspace size (users/channels/etc.), causing latency spikes and timeouts; they’re hard to evolve safely and encourage clients to rely on stale snapshots.</details>

<details><summary>Give three examples of backward-compatible API changes.</summary>
Add an optional field; add a new endpoint; add a new error code while preserving existing ones (and ensuring clients handle unknown errors safely).</details>

<details><summary>What’s the difference between OpenAPI and AsyncAPI?</summary>
OpenAPI describes HTTP APIs (request/response). AsyncAPI describes message-driven/event-driven interfaces (publish/subscribe over protocols like Kafka, WebSockets, MQTT, etc.).</details>

## References

- Slack Engineering — [How We Design Our APIs at Slack](https://slack.engineering/how-we-design-our-apis-at-slack/)  
- Slack docs — [Legacy RTM API (rtm.connect vs rtm.start)](https://docs.slack.dev/legacy/legacy-rtm-api/)  
- Slack docs — [rtm.start to stop (retirement note)](http://docs.slack.dev/changelog/2021-10-rtm-start-to-stop.md)  
- OpenAPI Initiative — [OpenAPI Specification v3.2.1](https://spec.openapis.org/oas/v3.2.1.html)  
- AsyncAPI Initiative — [AsyncAPI Specification v3.1.0](https://www.asyncapi.com/docs/reference/specification/v3.1.0)  
- JSON Schema — [Core specification (GitHub)](https://github.com/json-schema-org/json-schema-spec/blob/main/specs/jsonschema-core.md)  
- JSON Schema — [Validation specification (GitHub)](https://github.com/json-schema-org/json-schema-spec/blob/main/specs/jsonschema-validation.md)
