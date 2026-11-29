# Leading with Clients: Our Journey to Microservices from a GraphQL Monolith (Agoda) — Explained
> **Source:** [Leading with Clients: Our Journey to Microservices from a GraphQL Monolith](https://medium.com/agoda-engineering/leading-with-clients-our-journey-to-microservices-from-a-graphql-monolith-252b8baa69af) · Agoda Engineering · 2024-10-09
> **Concept:** 10-api-design-and-gateways
> **Related sources used:** none
> **Access notes:** The original is a Medium post. This note was written from a locally cached plaintext export whose first line contains the Freedium mirror URL (`https://freedium-mirror.cfd/https://medium.com/...`). The cached text did not include the embedded images/figures, so diagrams referenced as “figures” are recreated from the text.
> **Reading time:** ~45 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

📄 From the source: Agoda describes migrating away from a **GraphQL monolith API service** that has been in use since **2016** and supports **~70 clients**. This service acts as the primary backend for Agoda’s Hotel Management application (they call it **YCS**) and over time accumulated many domain APIs into one codebase.

📄 From the source: The monolith was initially useful (one place to ship features). Over time it hurt developer experience and delivery:

- performance bottlenecks
- prolonged deployment cycles
- mixed ownership in a single repo
- “single codebase” dependency for many domains

📄 From the source: They wanted microservices benefits (independent deploy/scale/ownership), but GraphQL creates migration-specific challenges:

- stitched multi-domain queries/mutations (their “Figure 1”)
- schema management + service discovery when one schema becomes many
- data consistency (correctness while extracting domains)

📄 From the source: Their key idea is **client-first (or client-in-parallel) migration**: instead of waiting to split the backend and then coordinating many client teams, they prepare clients so that later routing changes can shift traffic to newly extracted microservices with **zero additional client code change**.

📄 From the source: They break down the work into staged execution:

- define microservice boundaries (domains)
- in parallel, update clients and reduce stitched queries
- extract microservices incrementally, verifying correctness with an “accuracy test system”

📄 From the source: At the time of writing they had transitioned **3 out of 7 microservices**.

### What “client readiness” means here

📄 From the source: Once the monolith is decomposed, they want to route client requests to the appropriate microservice **without changing client application code**.

📄 From the source: Two client-side readiness problems dominate:

1) schema management/service discovery during an incremental split
2) stitched cross-domain queries/mutations that must be “unstiched” as domains separate

### Their schema-management options

📄 From the source: They considered **Apollo Federation** vs a custom **Smart Orchestrator** client library.

📄 From the source: Apollo Federation merges multiple GraphQL APIs into one “federated graph” behind a router, so the client still sends one request. But they rejected it because it fits best when microservices already exist and doesn’t match their “break down monolith gradually while preparing clients first” strategy.

📄 From the source: They chose Smart Orchestrator because it:

- integrates with existing client apps by publishing the same interfaces as the current client
- contains no business logic, only request routing
- supports gradual migration by initially routing everything to the monolith
- automatically updates routing as domains are extracted
- keeps schemas current via GraphQL introspection
- bootstraps schema mappings from CEPH and compiles them into an in-memory mapping table
- supports deprecation precedence: migrated monolith fields are tagged `IsDeprecated=true` so domain schemas take precedence

### How they found and fixed stitched queries

📄 From the source: They needed to find stitched queries/mutations across about **100 repositories**. Manual scanning was too slow, so they built ETL jobs over production GraphQL requests to identify and classify them by domain ownership.

📄 From the source: They classified stitched operations into:

- simple: one domain only (no change)
- moderate: multiple loosely connected domain entities at the same level (split into separate queries)
- complex: tightly connected nested domains (split + execute sequentially when dependent)

### Benefits and lessons

📄 From the source: Benefits they observed:

- reduced coordination effort with external client teams
- zero client code change during traffic migration (routing happens behind the same client interface)
- risk mitigation via incremental extraction plus continuous accuracy testing
- fewer “long-tail clients” forcing the monolith to stay alive

📄 From the source: Lessons learned:

- once a client is ready, do not allow new stitched queries, they added a Smart Orchestrator feature to block them
- avoid lift-and-shift of legacy problems, they had to refactor after moving old issues into new services

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| GraphQL | A typed API model where the client requests a tree of fields; here it made cross-domain composition easy in the monolith and hard after splitting. |
| GraphQL schema | The type/field contract; here it also becomes the “routing surface” that must be split across domains. |
| Resolver | Code that computes a field. In a monolith, resolvers can call multiple domains in-process; after a split they become network fan-out. |
| Query | GraphQL read operation; here it’s also the unit whose fields must be routed to the right domain. |
| Mutation | GraphQL write operation; stitched mutations can create strong coupling across domains. |
| GraphQL monolith | One GraphQL service/repo containing multiple domains and shipping as one deployment unit. |
| Microservices | Separate domain services that can deploy/scale independently. |
| Domain boundary | How you slice business capability + data ownership to define services. |
| Stitched query/mutation | A single GraphQL operation that crosses domain boundaries (problematic after the split). |
| Client-first migration | Preparing clients so later backend splits don’t require coordinated client code changes for traffic routing. |
| Apollo Federation | A framework for composing multiple GraphQL services behind a router (federated graph). |
| Federated graph | A unified GraphQL API surface composed from multiple subgraphs. |
| Router (GraphQL) | The entry point that plans sub-requests to services and merges a unified response. |
| Smart Orchestrator | Agoda’s custom client library that routes operations to monolith vs domain microservices and merges responses. |
| Orchestration | Planning + executing multiple backend calls and merging results to match a single API shape. |
| Schema management | Keeping schemas discoverable/current so routing stays correct as services evolve. |
| Service discovery | Knowing which endpoint owns which fields/operations (domain “mesh URLs” in the post). |
| Mesh URL | Per-domain endpoint address used by the orchestrator (the post mentions it but doesn’t define the mesh system). |
| Introspection query | A GraphQL query that returns schema metadata; used to keep routing mappings updated. |
| CEPH | Distributed storage; here it stores initial schema mappings that the orchestrator loads at init. |
| Mapping table | In-memory structure mapping schema fields/operations to the owning domain service. |
| `IsDeprecated=true` | Tag used to mark monolith fields that have moved; domain schema takes precedence in routing. |
| Incremental extraction | Moving one domain at a time out of the monolith. |
| Accuracy test system | Correctness harness comparing monolith vs microservice responses before production cutover. |
| ETL jobs | Pipelines processing production GraphQL requests to find stitched operations efficiently. |
| Moderate stitched operation | Multiple domains at the same level; can be split into parallel sub-queries and merged. |
| Complex stitched operation | Nested and dependency-heavy; may require sequential sub-queries and careful orchestration. |
| Long-tail clients | Rarely-updated clients that can force legacy systems to remain online if migrations require client changes. |

## TL;DR (5 bullets max)

- **Agoda prepared clients first so domain extraction could happen with minimal client coordination**, even with ~70 clients and many repos.
- **Smart Orchestrator (client library) routes requests** using **CEPH-bootstrapped + introspection-refreshed schema mappings** compiled into an in-memory table.
- **Production-data ETL found stitched cross-domain queries** across ~100 repos; they classified them (simple/moderate/complex) and unstiched accordingly.
- **Accuracy tests compared monolith vs microservice responses** to make incremental extraction safe.
- **Guardrail:** once a client is “ready,” block new stitched queries or you create endless rework.

## 1. Prerequisites — concepts you need first

### GraphQL composition (field tree → multiple backend calls)

**What it is:** A GraphQL response is a tree of fields; each field can trigger code that calls other systems.

**Why it matters here:** When domains are split, a “single query” often becomes multiple network calls that must be planned and merged.

**How it works (worked mini-example):**

Client asks:

```graphql
query {
  hotel(id: "H1") { name pricing { nightlyRate } }
}
```

- In a monolith: `hotel.name` and `hotel.pricing` resolvers can call internal modules.
- After splitting: `hotel.name` might be “content domain” and `hotel.pricing` “pricing domain,” so someone must route and merge.

### Service boundaries (business capability + data concerns)

**What it is:** A rule-of-thumb for defining services so each is cohesive and loosely coupled.

**Why it matters here:** The post’s first stage is boundary definition. Bad boundaries produce more stitched operations and worse latency.

**How it works (worked mini-example):**

- Pricing changes can spike during promotions.
- Content changes are steadier.

Splitting “pricing” away lets you scale it independently.

### Introspection as a schema discovery mechanism

**What it is:** GraphQL can describe its own schema through an introspection query.

**Why it matters here:** Smart Orchestrator uses introspection to keep schema mappings current and route fields.

**How it works (worked mini-example):**

- Orchestrator calls introspection on domain A.
- It learns domain A defines `Hotel.pricing`.
- It updates routing so `Hotel.pricing` is sent to A.

### Orchestrator pattern vs business logic

**What it is:** Orchestrators coordinate calls; domain services own rules.

**Why it matters here:** The source says Smart Orchestrator has no business logic. That boundary keeps migrations safe and reduces duplicated rules.

**How it works (worked mini-example):**

- The orchestrator **plans** and **dispatches** calls, then **merges** responses.
- Domain services **compute** domain meaning (pricing rules, booking rules, etc.).

💭 Assumption / hypothetical: The client asks for hotel content + pricing in one operation.

```graphql
query { hotel(id: \"H1\") { name pricing { nightlyRate currency } } }
```

One reasonable orchestrator plan:

| Step | Who does it | Input → output |
|---|---|---|
| 1 | Orchestrator | Parse query → identify domains touched (`content`, `pricing`) |
| 2 | Orchestrator | Build two sub-queries (one per domain) |
| 3 | Pricing service | Sub-query → compute `nightlyRate` using pricing logic |
| 4 | Orchestrator | Merge partial JSON objects → return original response shape |

🧠 Engineering knowledge: A fast sanity check is: if you can delete the orchestrator and still compute pricing correctly inside the pricing service, you likely kept business logic in the right place.

### Contract-style correctness testing (accuracy tests)

**What it is:** Run the same request through old and new paths and diff responses.

**Why it matters here:** This is their correctness gate before production cutover.

**How it works (worked mini-example):**

- Run query Q against monolith → R_old.
- Route Q through microservice → R_new.
- Diff fields; block rollout if mismatched.

## 2. The problem

📄 From the source: The GraphQL monolith (2016, ~70 clients) grew into a multi-domain backend with performance and developer-experience pain.

### Requirements

- keep clients working while splitting into domains
- support incremental extraction and independent deployments
- avoid massive synchronized client migrations
- maintain data correctness (monolith vs microservice responses)

### Why the monolith became hard to work with

📄 From the source: Bottlenecks, slow deploy cycles, and mixed ownership became major issues.

🧠 Engineering knowledge: GraphQL can worsen this because it encourages “just add another field” and makes cross-domain data fetches look like “one request,” hiding the real coupling.

## 3. The solution at a glance

📄 From the source: Smart Orchestrator enables client readiness while the backend splits incrementally.

```mermaid
flowchart LR
  C["Clients (≈70)"] --> SO["Smart Orchestrator\n(client library)"]

  subgraph SchemaPlane
    Ce["CEPH\nbootstrap mappings"]
    In["Introspection\nrefresh schemas"]
  end

  subgraph Backends
    Mo["GraphQL monolith"]
    D1["Domain svc A"]
    D2["Domain svc B"]
    Dx["Domain svc ..."]
  end

  Ce --> SO
  In --> SO

  SO -->|"route"| Mo
  SO -->|"route"| D1
  SO -->|"route"| D2
  SO -->|"route"| Dx
  SO -->|"merge"| C
```

One-paragraph explanation:

📄 From the source: The orchestrator keeps a mapping of schema fields/operations to services. Early on, everything routes to the monolith. As a domain is extracted, the mapping updates (via introspection + deprecation precedence), so traffic shifts to the microservice without client code changes.

## 4. How it works — step by step

### Running example: one stitched query that will be split

💭 Assumption / hypothetical: A YCS screen needs content + pricing + booking rules.

```graphql
query YcsHotelPage($hotelId: ID!) {
  hotel(id: $hotelId) {
    name
    pricing { nightlyRate currency }
    bookingRules { minStay maxStay }
  }
}
```

### Execution flow

1) 📄 From the source: Client calls the existing GraphQL client interface.
2) 📄 From the source: Smart Orchestrator receives the operation.
3) 📄 From the source: It uses in-memory mappings (bootstrapped from CEPH, refreshed by introspection).
4) 🧠 Engineering knowledge: It plans sub-queries per domain (parallel if independent).
5) 📄 From the source: If a field is moved and the monolith marks it `IsDeprecated=true`, the domain mapping takes precedence.
6) 🧠 Engineering knowledge: It executes sub-queries to monolith and/or domain microservices.
7) 🧠 Engineering knowledge: It merges results into the same response shape the client expects.

```mermaid
sequenceDiagram
  participant App as Client app
  participant SO as Smart Orchestrator
  participant Mo as Monolith
  participant P as Pricing svc
  participant B as Booking svc

  App->>SO: GraphQL operation
  SO->>SO: Plan by mapping table
  par Independent sub-queries
    SO->>Mo: Fetch hotel name
    SO->>P: Fetch pricing
    SO->>B: Fetch booking rules
  end
  Mo-->>SO: Partial
  P-->>SO: Partial
  B-->>SO: Partial
  SO->>SO: Merge
  SO-->>App: Unified response
```

## 5. Deep dive — internals

### 5.1 “Stitched” multi-domain queries: why they’re hard after the split

In simple terms: a stitched query becomes a distributed join and a distributed failure scenario.

📄 From the source: Stitched multi-domain queries/mutations are one of their top migration challenges.

Recreated “Figure 1” concept:

```mermaid
flowchart TD
  C["Client"] -->|"1 query"| G["GraphQL monolith"]
  G --> A["Domain A"]
  G --> B["Domain B"]
  G --> D["Domain C"]
  A -->|"data"| DBA[("DB A")]
  B -->|"data"| DBB[("DB B")]
  D -->|"data"| DBC[("DB C")]
  G -->|"stitched response"| C
```

🧠 Engineering knowledge: Once A/B/C are separate services, you must make latency, retries, and partial failures explicit, which changes SLO math.

### 5.2 Boundary definition: what to optimize for

In simple terms: the “best” boundary reduces cross-domain operations and aligns ownership.

📄 From the source: Their boundary factors are business capabilities, data concerns, scaling/performance, and ownership.

A worked checklist you can apply:

- business capability: can you name the service’s job in one sentence?
- data concerns: can this domain own its data writes?
- scaling: does it have a different load curve (pricing vs content)?
- ownership: is there one accountable team?

Worked example (turning the post’s “price change vs content change” into a concrete boundary decision):

| Candidate domain | Typical changes | Load shape | Boundary implication |
|---|---|---|---|
| Content | hotel descriptions, media, metadata | steadier | can be optimized for editorial workflows + caching |
| Pricing | rates, promotions, price changes | spiky | isolate for independent scaling + strict correctness testing |

Recreated boundary sketch:

```mermaid
flowchart LR
  UI["YCS UI"] -->|"needs hotel page"| API["GraphQL API surface"]
  API --> C["Content domain svc"]
  API --> P["Pricing domain svc"]
  C --> DB1[("Content store")]
  P --> DB2[("Pricing store")]
```

### 5.3 Smart Orchestrator: schema mapping lifecycle

In simple terms: load a routing map at startup, then keep it fresh.

📄 From the source: It retrieves schema mappings from CEPH, and continuously performs introspection for each domain.

```mermaid
flowchart LR
  SO["Smart Orchestrator"] -->|"startup"| Ce["CEPH mappings"]
  Ce --> SO
  SO -->|"periodic"| I["Introspect each domain"]
  I -->|"schema metadata"| SO
  SO --> MT["In-memory mapping table"]
  MT --> SO
```

Data structure sketch (concrete):

| Key | Owner |
|---|---|
| `Query.hotel` | monolith or content domain |
| `Hotel.pricing` | pricing domain |
| `Hotel.bookingRules` | booking domain |

### 5.4 Deprecation precedence (`IsDeprecated=true`)

In simple terms: the monolith marks “this moved,” and routing prefers the new domain.

📄 From the source: Monolith fields migrated to domains are tagged `IsDeprecated=true`. If the orchestrator sees the field in a domain’s introspected schema, that schema takes precedence.

🧠 Engineering knowledge: Treat this as a rollout protocol:

- deploy domain service
- verify accuracy tests
- update mapping (or ensure domain introspection contains the field)
- then mark monolith field deprecated

Worked example (routing for one field before and after extraction):

| Time | `Hotel.pricing` exists in | Monolith tag | Orchestrator routes `Hotel.pricing` to |
|---|---|---|---|
| T0 (before) | monolith only | not deprecated | monolith |
| T1 (during) | monolith + pricing svc | monolith field still active | pricing svc (prefer domain if present) |
| T2 (after) | pricing svc (source of truth) | `IsDeprecated=true` | pricing svc |

Recreated precedence flow:

```mermaid
flowchart TD
  F["Need to resolve field F"] --> D{Domain schema has F?}
  D -->|"yes"| RouteD["Route to domain"]
  D -->|"no"| M{Monolith has F and not deprecated?}
  M -->|"yes"| RouteM["Route to monolith"]
  M -->|"no"| Err["Fail or fallback"]
```

### 5.5 Finding stitched queries using ETL on production traffic

In simple terms: use real traffic to find where coupling exists.

📄 From the source: They used ETL jobs to analyze production GraphQL requests and determine which operations would become cross-domain after splitting.

```mermaid
flowchart LR
  L["Prod GraphQL request logs"] --> E["ETL jobs"]
  E --> S["Stitched ops list\n(simple/moderate/complex)"]
  E --> P["Prioritized migration backlog"]
```

### 5.6 Unstitching: moderate vs complex operations

In simple terms: moderate = parallel fan-out, complex = dependency-aware sequential calls.

📄 From the source: Moderate stitched operations are loosely connected at the same level; complex ones are tightly nested.

Worked example (moderate):

- split one query into 3 domain queries
- execute in parallel
- merge results

Worked example (complex):

- execute query A
- use results (IDs) to build query B
- execute B

### 5.7 Accuracy tests: the correctness safety net

In simple terms: correctness gating makes incremental migration safe.

📄 From the source: They run an accuracy test system to ensure both monolith and microservices generate the same responses before going to production.

```mermaid
flowchart TD
  Q["Query samples"] --> Old["Monolith"]
  Q --> New["Domain microservice path"]
  Old --> R1["R_old"]
  New --> R2["R_new"]
  R1 --> Cmp["Diff + normalize"]
  R2 --> Cmp
  Cmp -->|"match"| OK["Allow migration"]
  Cmp -->|"diff"| Fix["Investigate"]
```

### 5.8 Guardrail: blocking new stitched operations

In simple terms: stop creating new coupling while you’re paying down old coupling.

📄 From the source: They learned that allowing new stitched queries after readiness created rework, so they added a Smart Orchestrator feature to block stitched queries/mutations.

🧠 Engineering knowledge: A simple enforcement mechanism is “count distinct domains touched by the plan,” and block if > 1 after readiness is enabled.

Worked example:

💭 Assumption / hypothetical: after a client is marked ready, a new query touches `content` and `pricing`.

| Planned domains touched | Client ready? | Result |
|---:|---:|---|
| 1 | true | allow |
| 2 | true | block (force redesign or explicit exception) |
| 2 | false | allow (early migration phase) |

Recreated decision flow:

```mermaid
flowchart LR
  Op["Incoming operation"] --> Plan["Build plan from mapping table"]
  Plan --> Count["Count distinct domains"]
  Count --> Ready{Client ready flag?}
  Ready -->|"no"| Allow1["Allow"]
  Ready -->|"yes"| Multi{Domains > 1?}
  Multi -->|"no"| Allow2["Allow"]
  Multi -->|"yes"| Block["Block stitched op"]
```

## 6. Scaling & performance math

The post doesn’t provide QPS/latency metrics; the math here is illustrative.

### 6.1 Fan-out cost

💭 Assumption / hypothetical:

- 1,000 ops/sec peak.
- avg 2 backend calls per op after partial split.

Then backend call rate ≈ 2,000 calls/sec. If a “complex” op becomes sequential, latency can roughly add (not just max).

Takeaway:

- 🧠 Engineering knowledge: classification (moderate vs complex) directly impacts tail latency.

### 6.2 Introspection refresh cost

💭 Assumption / hypothetical:

- 6 domains (the post says “divide into six microservices”).
- refresh every 5 minutes.
- 300 KB per schema.

Traffic per refresh ≈ 6 × 300 KB = 1.8 MB / 5 min (small). At 50 domains it becomes meaningful.

Mitigations:

- refresh on schema publish events
- cache by version
- backoff under failure

### 6.3 What changes at 10× / 100×

- 10×: orchestrator CPU and connection pools become bottlenecks.
- 100×: client-side orchestration may be operationally painful; consider moving orchestration server-side (gateway/router) for consistent rollout + observability.

## 7. Design decisions & alternatives

### Client-first vs server-first

| Choice | When it’s best | Tradeoffs |
|---|---|---|
| Client-first (this post) | Many clients, hard coordination, want routing without client releases | Orchestrator complexity; strong correctness tooling needed |
| Server-first | Few clients or centralized client ownership | Client migration becomes the gating item; stitched ops may force UI changes |

### Apollo Federation vs Smart Orchestrator

| Choice | Good at | Not great at (for this case) |
|---|---|---|
| Apollo Federation | composing existing services behind a router | gradual monolith decomposition with minimal monolith changes (per source) |
| Smart Orchestrator | incremental cutover with minimal client changes | you own planning/merge, testing, and schema governance |

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| Wrong mapping routes field to wrong service | accuracy diff spikes; increased errors | incorrect data or failures | rollback mapping snapshot | versioned mapping pipeline; canaries |
| Introspection unavailable | refresh failures | stale mappings, delayed migrations | continue with cached mapping | backoff; cache per version |
| CEPH unavailable | orchestrator init errors | startup failures | fallback to local snapshot | multi-region storage; boot retries |
| Domain service down | timeouts/5xx | partial/full request failure | route back to monolith if possible | circuit breakers; per-domain timeouts |
| Complex operation becomes sequential | tail latency up | slow UI | redesign schema or denormalize | block stitched patterns; tracing |
| Deprecation protocol out of order | split-brain semantics | subtle correctness bugs | revert deprecation tag | enforce rollout order with checks |

Operational must-haves:

- per-domain fan-out metrics
- accuracy diff dashboards
- fast rollback for mapping changes

## 9. Critical evaluation

What’s strong:

- 📄 From the source: reduces coordination cost and prevents long-tail clients from keeping the monolith alive.
- 📄 From the source: incremental extraction + accuracy tests reduce risk.

What’s risky:

- 🧠 Engineering knowledge: client-library orchestration is harder to roll out uniformly (many versions in the wild).
- 🧠 Engineering knowledge: schema introspection helps discovery, but governance still needs versioning and compatibility policies.

Ambiguities worth calling out:

- 📄 From the source: The post says the monolith “had to be divided into six microservices,” but also says “three out of seven microservices” were transitioned. The cached text doesn’t explain the counting.

## 10. Interview angle (Staff / Principal)

How to pitch it:

- problem: GraphQL monolith + many clients makes coordination the bottleneck
- approach: client-first readiness via routing library, incremental extraction
- safety: accuracy tests + rollback via mapping
- guardrails: block new stitched ops

Follow-up questions (with answers):

**Q1: How do you keep clients stable while splitting a GraphQL monolith?**

<details><summary>Answer</summary>
Introduce a routing/composition layer (client or gateway) that preserves the API shape while you move ownership field-by-field via mappings and staged cutovers.
</details>

**Q2: How do you detect and prioritize stitched queries?**

<details><summary>Answer</summary>
Use production traffic analysis (ETL) to identify operations that will cross new boundaries, then prioritize by frequency and complexity (moderate vs complex).
</details>

**Q3: What’s the key tail-latency risk in GraphQL microservices?**

<details><summary>Answer</summary>
Fan-out. Parallel calls add load; sequential dependencies add latency. Classify stitched operations and redesign the truly complex ones.
</details>

**Q4: How do you do safe cutover?**

<details><summary>Answer</summary>
Run accuracy tests (old vs new responses), canary route via mappings, and keep rollback cheap (mapping rollback, deprecation rollback).
</details>

Common mistakes:

- ignoring schema governance (versions, compatibility)
- hand-waving the merge logic and partial failure handling

## 11. Key insights & reusable patterns

- prepare clients (or a gateway) so migrations are routing/config changes
- use production data to find real coupling
- classify cross-domain operations by dependency shape
- build correctness gates and rollback first
- enforce “no new coupling” policies during decomposition

## 12. Common misconceptions

- “Federation is always the answer.” It depends on starting state and migration constraints.
- “Introspection solves schema governance.” It doesn’t; you still need versioning and compatibility rules.
- “Client-first means zero query changes always.” The source says “in most cases” with some exceptions.

## 13. Revision cheat sheet

- GraphQL monolith (2016) grew to ~70 clients, mixed domains, slow deploys.
- Client-first: add Smart Orchestrator client library.
- Mappings: CEPH bootstrap + introspection refresh → in-memory routing table.
- Migrate domain-by-domain with accuracy tests.
- Find stitched queries via ETL; split moderate in parallel, complex sequential if needed.
- Block new stitched ops post-readiness.

## 14. Self-test questions

1) What does “client readiness” mean in this blog?

<details><summary>Answer</summary>
Clients can keep the same code while routing shifts requests to microservices as domains are extracted.
</details>

2) Why didn’t Apollo Federation fit their migration?

<details><summary>Answer</summary>
They were decomposing a monolith incrementally with client-first preparation; Federation is best when services already exist and doesn’t align with their methodology (per the source).
</details>

3) What’s the purpose of the mapping table?

<details><summary>Answer</summary>
Fast routing decisions on the hot path, without network lookups per request.
</details>

4) Why do complex stitched operations threaten latency?

<details><summary>Answer</summary>
They often introduce sequential dependencies across domains, so latency adds rather than taking the max.
</details>

5) What was their most important “process” lesson?

<details><summary>Answer</summary>
Once clients are ready, block new stitched cross-domain operations to avoid rework.
</details>

## ✅ Source coverage map

| Source section / point | What it says (1 line) | Where covered in this note |
|---|---|---|
| Background | GraphQL monolith since 2016 supports 70 clients and YCS | 📰; §§2, Keywords |
| Monolith pain | performance, deploy cycles, mixed ownership, one codebase | 📰; §2 |
| GraphQL challenges | stitched ops, schema mgmt/discovery, consistency | 📰; §§2, 5 |
| Boundaries | business capabilities, data concerns, scaling, ownership | 📰; §5.2 |
| Client-first tasks | analyze clients, simplify queries, integrate Smart Orchestrator | 📰; §§4–5 |
| Incremental impl | develop/test/deploy microservices one at a time | 📰; §§2, 5.7 |
| Monitoring | gradual disintegration minimized disruption | 📰; §8 |
| Progress | transitioned 3 of 7 microservices | 📰; §9 |
| Server-first drawbacks | slow split + client coordination | 📰; §5.3; §7 |
| Client readiness | route without changing client code | 📰; §4 |
| Options | Apollo Federation vs Smart Orchestrator | 📰; §7 |
| Federation intro | router composes services into one graph | 📰; Keywords |
| Federation limits | not right fit for monolith breakdown/client-first | 📰; §7 |
| Smart Orchestrator reasons | seamless integration, no biz logic, gradual transition | 📰; TL;DR; §5 |
| Dynamic config | domains + mesh URLs; client per domain | 📰; Keywords |
| Schema mgmt | CEPH bootstrap + introspection updates | 📰; §5.3 |
| Mapping table | in-memory microservice mapping table | 📰; §5.3 |
| Deprecation | `IsDeprecated=true` makes domain schema win | 📰; §5.4 |
| ETL approach | analyze production GraphQL requests | 📰; §5.5 |
| 100 repos | stitched queries across ~100 repositories | 📰; §5.5 |
| Categories | simple/moderate/complex stitched ops | 📰; §5.6 |
| Unstitch moderate | split into separate domain queries | 📰; §4; §5.6 |
| Unstitch complex | sequential if dependent | 📰; §5.6 |
| Benefits | reduced coordination, zero code change, risk mitigation, long-tail clarity | 📰; TL;DR |
| Lesson 1 | block new stitched ops after readiness | 📰; §5.8 |
| Lesson 2 | don’t move legacy problems unchanged | 📰; §9 |
| Figures/config missing | cached text lacked embedded figures/snippet | Access notes; recreated diagrams in §§3–5 |

## References

- Locally cached plaintext source (first line contains Freedium mirror of the Medium URL): `/Users/kjana/Downloads/blogs/sources/cache/agoda-graphql-monolith-to-microservices.md`
