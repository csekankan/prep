# How LinkedIn Adopted A GraphQL Architecture for Product Development — Explained

> **Concept:** 10-api-design-and-gateways
> **Source:** [How LinkedIn Adopted A GraphQL Architecture for Product Development](https://www.linkedin.com/blog/engineering/architecture/how-linkedin-adopted-a-graphql-architecture-for-product-developm) · Arun Ponniah Sethuramalingam · LinkedIn Engineering · April 25, 2023
> **Related sources used:** none
> **Access notes:** fetched directly from local cache; images not captured, diagrams recreated from text
> **Reading time:** ~35 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

📄 From the source: LinkedIn has used `Rest.li` since 2013, and that led to “thousands of microservices” that exchange data with internal engineers and external partners.

📄 From the source: This microservice approach works well for API engineers, but clients (especially frontend clients) often need to fetch a “tree of nodes” worth of data, which forces them to:

- 📄 From the source: Figure out which microservice has which data, and make many round trips.
- 📄 From the source: Handle partial failures and resilience issues caused by many network calls.
- 📄 From the source: Pay inefficiencies from duplicated downstream calls while resolving that tree.

📄 From the source: To address these client-side issues, LinkedIn built an internal library called `Deco`. Client engineers write what data they want in a proprietary query language, and Deco figures out an efficient fetch plan.

📄 From the source: Because it was a library, mid-tier services started adopting Deco to offload fan-out and downstream fetch logic. But when Deco expanded to the frontend stack (a `backend-for-frontend`, or `BFF`) and hundreds of frontend engineers started writing Deco queries, shortcomings became painful:

- 📄 From the source: Deco is **schema-less**, so neither queries nor responses can be validated, causing unexpected production issues.
- 📄 From the source: Deco’s query language is **cryptic**, and without developer tooling, writing/testing/maintaining queries is hard.

📄 From the source: Around the same time, GraphQL emerged and gained widespread adoption. LinkedIn chose between investing further in Deco vs adopting GraphQL and building needed infrastructure.

📄 From the source: LinkedIn spent time assessing fit with their existing stack and how to adopt GraphQL without throwing away their existing infrastructure investments. They also wanted GraphQL to be a broad productivity boost (a “paradigm shift”), not a narrow solution for one team. After partner-team discussions, they decided to adopt GraphQL.

📄 From the source: Because this change impacts “thousands of engineers”, they limited early scope to:

- 📄 From the source: **Read operations only** via GraphQL.
- 📄 From the source: **Frontend stack only** (initially), to build foundational infrastructure without distractions.

📄 From the source: LinkedIn’s GraphQL architecture differs from a common “single gateway service” model in three key ways:

- 📄 From the source: The GraphQL type system is **completely auto-generated**.
- 📄 From the source: The GraphQL query execution endpoint is **distributed**: it exists on **each individual frontend microservice**.
- 📄 From the source: Production execution allows **only pre-registered queries**.

📄 From the source: The rest of the post explains why they chose these decisions and what components make them work.

### Auto-generated type system (federating Rest.li schemas)

📄 From the source: LinkedIn generates its GraphQL type system by federating “individual entity schemas from the Rest.li world.”

📄 From the source: The goal is to keep the existing microservice ownership model: API engineers should continue building and operating microservices, and should not have to introduce another schema-authoring layer just for GraphQL (with separate authoring/review processes).

📄 From the source: Rest.li entity schemas already go through a review process. So LinkedIn federates those artifacts into a GraphQL schema.

📄 From the source: A custom schema generator takes:

- individual Rest.li resource definitions
- entity schemas
- relationship definitions

…and produces a “federated GraphQL type system.”

📄 From the source: To keep the generated type system safe and consistent, LinkedIn added:

- a backward compatibility checker for the GraphQL type system (to stop unexpected breaking changes from reaching production)
- custom lint rules on Rest.li entity schemas (to prevent inconsistencies in generated GraphQL)

📄 From the source: The post also points to a talk (by Min Chen and Karthik Balasubramanian) about Rest.li’s entity relationship modeling framework and how it helps federation/type generation.

### Distributed query execution endpoint (no central GraphQL gateway)

📄 From the source: LinkedIn implements the GraphQL execution endpoint as a Rest.li resource, and every frontend microservice includes this resource by default. It is co-located with the microservice’s other Rest.li endpoints.

📄 From the source: They explicitly did **not** build a separate, centralized GraphQL gateway service in front of all frontend microservices, for two reasons:

- 📄 From the source: Avoid an additional network hop (and the cost) between the client and frontend servers.
- 📄 From the source: Avoid building/operating a central gateway that is a single point of failure.

📄 From the source: The query engine is built on `graphql-java`. Field data fetchers are written once and reused by all GraphQL instances. These fetchers use type-system metadata to self-configure/wire at startup. They also use data loaders for batching and de-duplicating downstream requests.

📄 From the source: This design makes it “extremely simple” for API engineers to expose existing Rest.li resources through GraphQL.

📄 From the source: Even though “members” and “companies” might be exposed by different microservices (and even different physical clusters operated by different teams), clients see them as one connected graph. Any frontend microservice’s `/graphql` endpoint exposes the same federated type system, so any query can be executed by any execution endpoint, and the engine will call the right downstream Rest.li services to fetch fields.

### In-process resolution

📄 From the source: Because the execution endpoint is co-located in a frontend microservice, LinkedIn’s Rest.li client in data fetchers checks whether the target Rest.li resource is on the same host. If yes, it makes an “in-process call” (like a method call), skipping expensive serialization/deserialization, IO validation, and network transport.

### Query routing (multi-cluster)

📄 From the source: LinkedIn has several isolated frontend clusters, one per microservice. With distributed GraphQL endpoints, an incoming query could be routed to any microservice’s endpoint.

📄 From the source: But LinkedIn tries to route a request to the cluster that owns the Rest.li resource for the query’s top-level field. This yields:

- 📄 From the source: **Performance**: avoid an extra network hop for the top-level field by leveraging in-process resolution, and preserve Rest.li-like performance characteristics.
- 📄 From the source: **Predictable capacity planning**: without targeted routing, each microservice cluster would need capacity for peak load “across service boundaries.”
- 📄 From the source: **Security**: minimizing inter-cluster communication reduces the need to grant cross-cluster access unless needed.

📄 From the source: They accomplish this by storing routing metadata with each registered query, and having a “traffic tier” route to the correct cluster based on this metadata. Client engineers can simply call `/graphql` without understanding the multi-cluster architecture.

📄 From the source: The blog’s example: a query that fetches member info by id can be routed to the Identity cluster, do an in-process fetch for member, then do an intra-datacenter call to fetch the company.

📄 From the source: A disadvantage: queries are restricted to **one top-level field**, because multiple top-level fields could conflict with routing. LinkedIn says they don’t currently need multi-top-level-field queries, but may revisit.

### Pre-registered (persisted) queries via a Query Registry

📄 From the source: Another early decision was to allow only pre-registered queries in production.

📄 From the source: Engineers author queries and check them into client code repos with application code. Client release pipelines register these queries to a central `Query Registry Service`.

📄 From the source: Each query gets a unique identifier at build time. Once registered, it’s immediately usable at runtime.

📄 From the source: Production requests include only the query identifier. The query execution endpoint resolves that identifier by fetching the query from the Query Registry before execution. Since queries are immutable, once resolved they are cached at the execution endpoint for reuse.

📄 From the source: Benefits of pre-registered queries + a central registry:

- 📄 From the source: **Performance/efficiency**: servers can cache processed query metadata; large query strings don’t need to be sent on every request at LinkedIn’s scale.
- 📄 From the source: **Security**: prevent accidental or malicious execution of expensive queries by restricting to registered queries.
- 📄 From the source: **Developer experience**: queries remain client-owned in client repos, while the registry mediates between client and server and makes them available at runtime.

📄 From the source: This restriction is production-only; engineers can still use raw queries during development before registration.

### Interoperability with Deco during migration

📄 From the source: Migrating every frontend use-case is a large, slow effort. LinkedIn needs clients to keep operating while gradually migrating to GraphQL.

📄 From the source: The main challenge is incompatible data formats between GraphQL and Deco.

📄 From the source: LinkedIn built a thin API-layer component that can return responses in GraphQL format “on-demand,” even when fetching via Deco. They refactored client codebases to handle GraphQL-format responses regardless of whether data was fetched via Deco or GraphQL. This lets teams onboard use-cases without worrying about inconsistencies while migrating.

### Performance and current state

📄 From the source: Deco was highly tuned for LinkedIn; getting GraphQL to perform was a major hurdle. Pre-registered queries helped because they can compute/cache lots of query metadata for a query reused at runtime. (They note more in a later post.)

📄 From the source: Current state:

- GraphQL is the default for new **read** use-cases on the frontend stack.
- Critical pillars like a re-architected “profile framework” use GraphQL.
- For two quarters, they’ve been migrating existing read use-cases.
- They’re building support for GraphQL writes, integrating more data sources (like gRPC services), and bringing GraphQL into backend service-to-service communication.

📄 From the source: The post ends with acknowledgements for the multi-quarter cross-team rollout.

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| Rest.li | 📄 From the source: LinkedIn’s REST-based resource framework used since 2013, with resource definitions and entity schemas that can be federated into GraphQL. 🧠 Engineering knowledge: Rest.li typically implies an IDL/schema-driven approach where resources and entities have machine-readable models. |
| Microservice | 📄 From the source: One of “thousands” of small services that own a slice of data and expose endpoints. In this post, clients often need to talk to multiple services to build one screen’s data. |
| Fan-out | 📄 From the source: The client or mid-tier has to call many downstream services to assemble a tree of data. |
| Partial failure | 📄 From the source: Some downstream calls fail while others succeed, complicating client behavior and resilience. |
| Deco | 📄 From the source: LinkedIn’s in-house library that lets clients specify desired data in a proprietary query language, then computes an efficient downstream fetch plan; schema-less and later replaced (gradually) by GraphQL. |
| Proprietary query language | 📄 From the source: The (cryptic) query language used by Deco, without strong tooling and validation. |
| Schema-less | 📄 From the source: A system where requests/responses can’t be validated against a declared schema, which led to unexpected production issues for Deco. |
| Backend-for-frontend (BFF) | 📄 From the source: LinkedIn’s frontend stack tier where many frontend engineers build/own backend endpoints specifically shaped for UI needs. |
| GraphQL | 📄 From the source: The query language + type system LinkedIn adopted for client-driven data fetching; LinkedIn built infrastructure to fit their microservice environment. |
| GraphQL type system | 📄 From the source: The GraphQL schema (types/fields) that describes what data can be queried; at LinkedIn it is auto-generated. |
| Schema federation (LinkedIn sense) | 📄 From the source: Generating one federated GraphQL schema from many Rest.li resources/entity schemas/relationships, while preserving microservice ownership. |
| Rest.li resource definition | 📄 From the source: An artifact describing a Rest.li endpoint/resource, used as input to generate GraphQL schema and wiring. |
| Entity schema | 📄 From the source: A schema for a Rest.li entity, reviewed and used as input to generate GraphQL types. |
| Relationship definition | 📄 From the source: A description of entity relationships, used to generate GraphQL connections between types. |
| Backward compatibility checker | 📄 From the source: A guardrail that blocks breaking changes in the generated GraphQL type system from being released to production. |
| Custom lint rules | 📄 From the source: Extra validation on Rest.li entity schemas to prevent inconsistencies in the generated GraphQL schema. |
| Query execution endpoint | 📄 From the source: The server endpoint that accepts GraphQL queries (or query IDs) and executes them; at LinkedIn it’s distributed across frontend microservices. |
| Distributed GraphQL endpoint | 📄 From the source: A design where every frontend microservice hosts a GraphQL execution endpoint, instead of one centralized gateway. |
| GraphQL gateway | 📄 From the source: A common industry pattern: a single service in front of microservices that executes GraphQL queries; LinkedIn avoided this for hop/cost and single-point-of-failure reasons. |
| graphql-java | 📄 From the source: The Java implementation of the GraphQL spec that LinkedIn built its execution engine on. |
| Field data fetcher | 📄 From the source: Reusable code used at runtime to fetch data for GraphQL fields; LinkedIn writes these once and uses type metadata to auto-wire them at startup. |
| DataLoader | 📄 From the source: A batching/dedup mechanism used by LinkedIn’s engine to reduce duplicated downstream requests. 🧠 Engineering knowledge: often used to fix the “N+1” request pattern by coalescing loads by key. |
| In-process resolution | 📄 From the source: Optimizing downstream calls to same-host Rest.li resources by using method-call style invocations instead of network calls, skipping ser/de and transport overhead. |
| Serialization/deserialization | 📄 From the source: Work avoided by in-process resolution (encoding/decoding payloads). |
| Validation (input/output) | 📄 From the source: Work avoided by in-process resolution (validating payloads for network calls). |
| Multi-cluster frontend architecture | 📄 From the source: Multiple isolated clusters, each serving one frontend microservice. |
| Query routing | 📄 From the source: Routing a GraphQL request to the microservice cluster that owns the Rest.li resource for the query’s top-level field, based on routing metadata. |
| Routing metadata | 📄 From the source: Metadata stored with a registered query, used by the traffic tier to route requests to the right cluster. |
| Traffic tier | 📄 From the source: The front door that routes incoming `/graphql` requests to a specific cluster based on routing logic/metadata. |
| Top-level field (GraphQL) | 📄 From the source: The root field in a query. LinkedIn restricts queries to one top-level field due to their routing approach. |
| Pre-registered queries | 📄 From the source: Production-only policy where only queries registered ahead of time can execute; production requests send a query identifier, not a raw query string. |
| Persisted query (industry term) | 🧠 Engineering knowledge: A common term for “pre-registered queries” where the client sends an ID and the server looks up the query text/plan. LinkedIn’s “Query Registry” makes this pattern explicit. |
| Query Registry Service | 📄 From the source: A central service that stores registered queries from client release pipelines and serves them to execution endpoints at runtime. |
| Query identifier | 📄 From the source: A unique ID generated at build time for a query; used in production requests instead of raw query text. |
| Immutable query | 📄 From the source: A registered query does not change after registration, enabling safe caching at execution endpoints. |
| Client release pipeline | 📄 From the source: The pipeline that registers checked-in queries to the Query Registry when client code is released. |
| Interoperability layer (Deco ↔ GraphQL) | 📄 From the source: A thin API-side layer that can return GraphQL-format responses even when the data is fetched using Deco, easing gradual migration. |
| gRPC services | 📄 From the source: One of the additional data sources LinkedIn plans to integrate into GraphQL beyond Rest.li. |

## TL;DR (5 bullets max)

- **LinkedIn replaced a schema-less internal query system (`Deco`) with GraphQL** to improve validation, tooling, and productivity for frontend engineers at large scale.
- **They auto-generate a federated GraphQL schema from existing `Rest.li` artifacts**, so microservice owners keep their current workflow and review processes.
- **Instead of a central GraphQL gateway, each frontend microservice hosts a `/graphql` execution endpoint**, avoiding an extra hop and a single point of failure.
- **Requests are routed to the “right” cluster using query routing metadata**, enabling in-process resolution for the top-level field and predictable capacity planning.
- **Production runs only pre-registered queries via a `Query Registry Service`**, improving performance (smaller requests, cached metadata), security (block arbitrary expensive queries), and developer experience.

## 1. Prerequisites — concepts you need first

### GraphQL’s execution model (schema + resolvers)

In simple terms: GraphQL is “client asks for exactly the fields it wants,” and the server resolves each field by running code (resolvers/data fetchers) that can call downstream services.

Why it matters here: LinkedIn’s architecture choices (auto-generated schema, reusable data fetchers, batching, and routing) are all about making resolver execution efficient across many microservices.

How it works (tiny example): Given a schema with `member(id)` returning a `Member`, and `Member.company` returning a `Company`, a query like:

```graphql
query MemberScreen($id: ID!) {
  member(id: $id) {        # one top-level field, important for LinkedIn routing
    id
    fullName
    company { id name }
  }
}
```

…causes the server to resolve `member(id)` first, then resolve nested fields (`company`) as needed.

### The “N+1” problem and why DataLoader exists

In simple terms: Naively, GraphQL resolvers can trigger one downstream call per item (N calls), which explodes latency and load.

Why it matters here: LinkedIn explicitly uses “data loaders” to batch and deduplicate downstream Rest.li calls.

How it works (tiny example): If a page loads 50 members and each resolver calls `GET /companies/{id}`, you do 50 calls. A DataLoader instead collects all company IDs encountered during execution and makes one batched call, then fans results back to fields.

### Backend-for-frontend (BFF) as “API shaped for UI”

In simple terms: A BFF is a backend tier owned by frontend teams that exposes endpoints tailored to a specific UI, rather than generic service APIs.

Why it matters here: LinkedIn’s first GraphQL scope is “frontend stack read operations,” i.e., BFF-style needs where assembling a view requires multiple services.

How it works (tiny example): A “Profile page BFF” might need member + company + activity summaries. Without GraphQL (or Deco), it may orchestrate many service calls manually.

### Schema generation vs manual schema authoring

In simple terms: You can either hand-write a GraphQL schema (and keep it in sync with service APIs), or generate it from existing service schemas/IDLs.

Why it matters here: LinkedIn’s key decision is to auto-generate GraphQL types from Rest.li artifacts to avoid a second schema lifecycle.

How it works (tiny example): If Rest.li defines an entity `Member` with fields `{id, fullName, companyId}`, a generator can produce a GraphQL `type Member { id: ID!, fullName: String!, company: Company }` plus resolver wiring.

### Persisted (pre-registered) queries

In simple terms: In production, clients send a query ID instead of query text; the server looks up the query text (and often a preprocessed plan/metadata) by that ID.

Why it matters here: LinkedIn uses this to improve performance at scale and to prevent arbitrary expensive queries from running.

How it works (tiny example): Client sends `{queryId: "abc123", variables: {id: "7"}}`. Server fetches the query text from a registry once, caches it, and executes.

### Request routing and “top-level field ownership”

In simple terms: If your query’s root field is owned by one service/cluster, routing the request to that cluster can save a hop and simplify capacity planning.

Why it matters here: LinkedIn’s distributed execution endpoints plus multi-cluster design requires a way to avoid “every cluster must handle every query.”

How it works (tiny example): If `member(id)` is owned by Identity, route the query to Identity so resolving `member` can happen in-process; nested fields can still call other services if needed.

## 2. The problem

### Context and requirements

📄 From the source: LinkedIn’s Rest.li-driven microservice ecosystem scaled well for API engineers, but created client-side complexity when clients needed to fetch a “tree” of data spanning many microservices.

From the architecture described, the implied requirements are:

- 🧠 Engineering knowledge: **Single logical graph for clients** (clients should not need to know which microservice owns which data).
- 📄 From the source: **Fewer round trips** (reduce multiple network calls and duplicated downstream calls).
- 📄 From the source: **Resilience** against partial failures across many calls.
- 📄 From the source: **Developer productivity** for hundreds/thousands of engineers, especially on the frontend stack.
- 📄 From the source: **Preserve microservice ownership and existing processes** (don’t introduce a parallel GraphQL schema lifecycle for API owners).
- 📄 From the source: **Avoid new central operational bottlenecks** (no new single point of failure).
- 📄 From the source: **Performance at LinkedIn scale**, including avoiding large query payloads and enabling caching.

### Previous approach (Deco) and why it broke down

📄 From the source: Deco helped with the functional problems (express desired data; compute efficient fetch), and got adopted broadly, including by mid-tier services for fan-out logic.

📄 From the source: But when Deco became widely used in the BFF/front-end stack, two issues hit productivity and reliability:

- 📄 From the source: Schema-less execution meant no validation of client queries or response shapes.
- 📄 From the source: Cryptic proprietary query language + lack of tooling made authoring and maintenance difficult.

### Why a new design was necessary

📄 From the source: LinkedIn saw GraphQL gaining adoption and evaluated adopting it broadly as a productivity paradigm shift. The key challenge was to integrate GraphQL into an existing Rest.li + microservices ecosystem without throwing away existing investment and without introducing new operational risks.

## 3. The solution at a glance

In simple terms: LinkedIn turned their existing Rest.li microservice contracts into a federated GraphQL schema, then ran GraphQL execution “everywhere” (on each frontend microservice) with tight routing and strict production query registration.

```mermaid
flowchart LR
  subgraph Client["Client apps (web/mobile)"]
    App["UI code + checked-in GraphQL queries"]
  end

  subgraph Pipeline["Client release pipeline"]
    Build["Build: generate query IDs"]
    Register["Register queries"]
  end

  QR["Query Registry Service"]
  Traffic["Traffic tier (routing)"]

  subgraph Clusters["Frontend microservice clusters (isolated)"]
    subgraph Identity["Identity cluster"]
      GQL1["/graphql (Rest.li resource) + graphql-java engine"]
      R1["Rest.li resources (local)"]
    end
    subgraph Company["Company cluster"]
      GQL2["/graphql (Rest.li resource) + graphql-java engine"]
      R2["Rest.li resources (local)"]
    end
  end

  App -->|"release"| Pipeline
  Pipeline --> Build --> Register --> QR

  App -->|"prod: queryId + vars"| Traffic
  Traffic -->|"route by query metadata"| GQL1
  GQL1 -->|"resolve queryId"| QR
  GQL1 -->|"in-process resolution"| R1
  GQL1 -->|"cross-cluster call when needed"| R2
```

## 4. How it works — step by step

### Running example: “member header card”

We’ll trace one concrete query end-to-end. The UI wants a member’s name plus the member’s company name.

GraphQL query (note the single top-level field `member`, which matters for LinkedIn’s routing constraint):

```graphql
query MemberHeader($id: ID!) {
  member(id: $id) {
    id
    fullName
    company { id name }
  }
}
```

💭 Assumption / hypothetical: At build time, the client assigns this query an ID `Q_8f31...` and stores routing metadata “topLevelField=member → routeTo=Identity cluster”.

### End-to-end numbered flow (dev vs prod)

1. 📄 From the source: **Engineer authors query** in the client repo alongside app code (during development, raw query text is allowed).
2. 📄 From the source: **Build generates a unique query identifier** for the query.
3. 📄 From the source: **Client release pipeline registers** the query (ID → query text + routing metadata) into the central Query Registry Service.
4. 📄 From the source: In **production**, the client sends a request to `/graphql` with:
   - the query identifier (not the query text)
   - variables, e.g. `{id: "7"}`
5. 📄 From the source: The **traffic tier routes** the request to the correct frontend microservice cluster using routing metadata (here: Identity).
6. 📄 From the source: The chosen microservice’s `/graphql` endpoint (implemented as a Rest.li resource) receives the request and **resolves the query ID** by fetching the query from the Query Registry Service.
7. 📄 From the source: Because queries are immutable, the execution endpoint **caches** the resolved query (and preprocessed metadata) for reuse.
8. 📄 From the source: The `graphql-java` engine executes the query.
9. 📄 From the source: For the top-level field `member`, the data fetcher uses a Rest.li client which detects the target Rest.li resource is local to the host and performs **in-process resolution** (method-call style).
10. 📄 From the source: For the nested field `company`, the engine performs an **intra-datacenter/cross-cluster** call to the Company microservice’s Rest.li resources (batched/deduped via data loaders when applicable).
11. 📄 From the source: The GraphQL response is returned to the client in the GraphQL response shape. During migration, the Deco interoperability layer can also return GraphQL-format responses even when fetching via Deco.

### Sequence diagram (production request)

```mermaid
sequenceDiagram
  participant C as Client app
  participant T as Traffic tier
  participant I as Identity cluster, /graphql endpoint
  participant QR as Query Registry Service
  participant IR as Identity Rest.li resource
  participant CR as Company Rest.li resource

  C->>T: POST /graphql {queryId, variables}
  T->>I: Route to Identity based on query metadata
  I->>QR: Resolve queryId to query text and metadata
  QR-->>I: Query text and routing metadata
  I->>IR: In-process call to fetch member by id
  IR-->>I: Member data
  I->>CR: Cross-cluster call to fetch company by id
  CR-->>I: Company data
  I-->>C: GraphQL response {member { ... company {...} } }
```

## 5. Deep dive — internals

### Type System Generator (Rest.li → federated GraphQL schema)

In simple terms: LinkedIn doesn’t hand-write GraphQL schema. They generate it from the Rest.li schemas/resources/relationships they already review and ship.

📄 From the source: Inputs: Rest.li resource definitions + entity schemas + relationship definitions. Output: a federated GraphQL type system used by every frontend microservice.

#### Figure 1 (recreated): schema federation from Rest.li artifacts

```mermaid
flowchart TD
  subgraph RestliWorld["Rest.li world (owned by microservice teams)"]
    RD["Resource definitions"]
    ES["Entity schemas"]
    REL["Relationship definitions"]
  end

  GEN["Type System Generator (custom)"]
  GQL["Federated GraphQL type system"]

  RD --> GEN
  ES --> GEN
  REL --> GEN
  GEN --> GQL
```

🧠 Engineering knowledge: This is essentially “schema generation + composition.” The key is that GraphQL becomes a different view over the same underlying contract artifacts, so ownership and review stay where they already were.

#### Figure 2 (recreated): tiny federation example (members + companies)

📄 From the source: The blog uses “members” and “companies” as the simplest example. Here is a minimal illustrative mapping.

💭 Assumption / hypothetical: Two Rest.li services define these entities and relationships:

```text
Service A (Identity):
  Resource: /members/{id}
  Entity schema: Member { id, fullName, companyId }
  Relationship: Member.company -> Company (via companyId)

Service B (Company):
  Resource: /companies/{id}
  Entity schema: Company { id, name }
```

Generated GraphQL could look like:

```graphql
type Query {
  member(id: ID!): Member
}

type Member {
  id: ID!
  fullName: String
  company: Company
}

type Company {
  id: ID!
  name: String
}
```

📄 From the source: LinkedIn adds guardrails around the generated schema:

- backward compatibility checking to prevent breaking changes
- lint rules on Rest.li schemas to avoid inconsistencies in the generated GraphQL

### Distributed query execution endpoint (why “no central gateway”)

In simple terms: Instead of one big GraphQL server, every frontend microservice hosts a GraphQL execution endpoint implemented as a Rest.li resource.

📄 From the source: The endpoint is co-located with the service’s existing Rest.li endpoints, and included by default in frontend microservices.

📄 From the source: LinkedIn avoided a central gateway because:

- it would add a network hop (client → gateway → frontend)
- it becomes a centralized service to operate (single point of failure risk)

🧠 Engineering knowledge: This choice trades “single place to enforce cross-cutting concerns” (auth, caching, policy, query cost controls) for “lower hop count + higher availability via distribution.” LinkedIn compensates with strong routing and a strict pre-registered query policy.

Concrete visual (central gateway vs distributed endpoints):

```mermaid
flowchart LR
  Client["Client"] -->|"GraphQL request"| Gateway["Central GraphQL gateway"]
  Gateway -->|"fan-out"| S1["Service A"]
  Gateway -->|"fan-out"| S2["Service B"]
  Gateway -->|"fan-out"| S3["Service C"]

  Client2["Client"] -->|"GraphQL request"| E1["Service A: /graphql endpoint"]
  Client2 -->|"GraphQL request"| E2["Service B: /graphql endpoint"]
  Client2 -->|"GraphQL request"| E3["Service C: /graphql endpoint"]
  E1 -->|"fan-out when needed"| S2
  E1 -->|"fan-out when needed"| S3
```

#### What is actually deployed where?

📄 From the source: Each frontend microservice cluster runs:

- Rest.li endpoints for that microservice’s owned resources
- a `/graphql` Rest.li resource endpoint
- the `graphql-java` execution engine
- shared field data fetchers + data loaders that self-wire using the generated type metadata at startup

### Field data fetchers and auto-wiring from metadata

In simple terms: LinkedIn writes generic GraphQL field fetchers once, and they “configure themselves” at startup by reading metadata from the generated schema.

📄 From the source: Data fetchers are written once and reused; they use type-system metadata to self-configure/wire.

🧠 Engineering knowledge: A practical way to do this is to encode, for each GraphQL field, which Rest.li resource/method it maps to and how to translate arguments and response fields. At startup, the service constructs a resolver map from that metadata rather than writing bespoke resolver code per field.

Worked mapping example (what “metadata-driven wiring” can look like):

💭 Assumption / hypothetical: The generated schema carries mapping metadata like this:

| GraphQL field | Rest.li target | Resolver behavior |
|---|---|---|
| `Query.member(id)` | `GET /members/{id}` | Call Identity Rest.li resource with `id` |
| `Member.company` | `GET /companies/{id}` | Read `companyId` from `Member`, then fetch Company |
| `Company.name` | (no call) | Read from `Company` object already fetched |

### Data loaders for batching and de-duplication

In simple terms: Data loaders group multiple “load by key” operations into fewer downstream calls and reuse identical loads within one request.

📄 From the source: LinkedIn uses data loaders to batch and de-duplicate downstream requests.

Worked example (small numbers):

💭 Assumption / hypothetical: One query loads 10 members and asks for `member.company.name` for each member, but only 3 distinct companies appear: `c1`, `c2`, `c3`.

- Without a loader: 10 downstream calls `GET /companies/{id}` (many duplicates).
- With a loader: 1 batched call for `{c1,c2,c3}` (and cache results for reuse inside the request).

### In-process resolution (avoiding a local network hop)

In simple terms: If the resolver needs data from a Rest.li resource on the same host, don’t do HTTP/RPC—call it in-process.

📄 From the source: Before calling downstream, the Rest.li client inspects whether the target resource is on the same host. If yes, it uses an in-process call, avoiding serialization/deserialization, IO validation, and network transport.

Concrete visual (network call vs in-process call):

```mermaid
flowchart LR
  GQL["/graphql engine"] -->|"network, ser/de, validation"| Net["Rest.li over network"]
  Net --> Res1["Same-host resource"]

  GQL2["/graphql engine"] -->|"in-process method call"| Res2["Same-host resource"]
```

#### Why this matters most for top-level fields

📄 From the source: Query routing tries to ensure the top-level field is owned by the cluster that receives the request. That makes in-process resolution likely for the first hop, which dominates latency.

💭 Assumption / hypothetical math: If a network call to the local resource costs 1–3 ms in overhead (transport + ser/de + validation), and the top-level field is hit on every query, removing that hop across millions of requests is significant.

### Query routing (multi-cluster) and the “one top-level field” constraint

In simple terms: LinkedIn routes each query to the cluster that owns the query’s root field, so the first fetch is local and capacity planning stays sane.

📄 From the source: LinkedIn has multiple isolated clusters, one per frontend microservice. They route GraphQL requests to the cluster that owns the Rest.li resource needed for the query’s top-level field.

#### Figure 3 (recreated): query routing example (Identity + Company)

```mermaid
flowchart LR
  C["Client sends POST /graphql"] --> T["Traffic tier"]
  T -->|"route: top-level field = member"| I["Identity cluster /graphql"]
  I -->|"in-process: Member"| IM["Identity Rest.li resource"]
  I -->|"intra-DC: Company"| CO["Company cluster Rest.li resource"]
  IM --> I
  CO --> I
  I --> R["GraphQL response"]
```

📄 From the source: Benefits:

- performance (in-process resolution for top-level field)
- predictable capacity planning (avoid provisioning every cluster for peak cross-service load)
- security (minimize inter-cluster comms; grant access only where needed)

📄 From the source: Downside: queries must have one top-level field; multiple top-level fields can conflict with routing.

🧠 Engineering knowledge: This is a classic distributed-systems trade. Routing based on the root field effectively picks a “home shard” for the query. Multi-root queries could require either:

- splitting and executing parts in different clusters and merging results, or
- picking one cluster and forcing cross-cluster calls for other roots, or
- introducing a coordinator (a gateway), which LinkedIn avoided.

### Pre-registered queries and Query Registry Service

In simple terms: In production, LinkedIn runs only known queries that were checked into code and registered ahead of time; clients send query IDs, and servers look up query text and cached metadata.

📄 From the source: Client engineers check queries into client repos; the client release pipeline registers them to a central Query Registry Service. Build time produces a unique identifier. Execution endpoints resolve IDs before running. Queries are immutable and cached on endpoints.

#### Figure 4 (recreated): end-to-end flow (development vs released apps)

```mermaid
flowchart TD
  subgraph Dev["Development (pre-release)"]
    DevClient["Engineer runs raw GraphQL query text"]
    DevEndpoint["/graphql endpoint (any frontend microservice)"]
    DevClient --> DevEndpoint
  end

  subgraph Release["Release pipeline"]
    Repo["Client repo (queries checked-in)"]
    Build["Build generates query IDs"]
    Publish["Pipeline registers queries"]
    Repo --> Build --> Publish
  end

  QR["Query Registry Service"]

  subgraph Prod["Production (released apps)"]
    ProdClient["Client sends queryId + variables"]
    Traffic["Traffic tier routes by query metadata"]
    Endpoint["/graphql endpoint (routed cluster)"]
    Cache["Endpoint cache (immutable query + metadata)"]
  end

  Publish --> QR
  ProdClient --> Traffic --> Endpoint
  Endpoint -->|"resolve queryId"| QR
  Endpoint --> Cache
```

#### What “processed query metadata” likely means

📄 From the source: LinkedIn says pre-registered queries let them cache “processed query metadata,” and that some queries are very large so sending full text on every request would hurt performance.

🧠 Engineering knowledge: Common metadata cached for persisted queries includes:

- parsed query document / AST
- validation results against a schema version
- precomputed field selection sets per type
- routing hints (top-level field ownership)
- query complexity/cost estimates (or allow-list decisions)

Caching this avoids repeating CPU-heavy work on every request, and sending a small ID reduces request size.

### Interoperability with Deco (migration without format breakage)

In simple terms: LinkedIn made clients speak “GraphQL-shaped responses” even before every backend path was truly GraphQL, so they could migrate gradually.

📄 From the source: They built a thin API-side layer to return GraphQL-format responses on-demand even while using Deco, and refactored client codebases to consume GraphQL-format responses irrespective of whether data was fetched via Deco or GraphQL.

🧠 Engineering knowledge: This is a powerful migration tactic: standardize the “surface contract” (response shape) first, then swap out the implementation behind it incrementally. It reduces client churn and avoids having to support multiple response shapes in UI code.

Concrete visual (Deco → GraphQL response shape adapter):

```mermaid
flowchart LR
  Client["Client expects GraphQL response shape"] --> API["API layer"]
  API -->|"path A: GraphQL"| GQL["GraphQL execution engine"]
  API -->|"path B: Deco"| Deco["Deco query + fetch"]
  Deco --> Adapter["Thin translation layer"]
  Adapter -->|"GraphQL-format response"| Client
  GQL -->|"GraphQL-format response"| Client
```

## 6. Scaling & performance math

### Persisted queries: bandwidth and CPU

📄 From the source: LinkedIn mentions “some of our queries are very large,” and that sending them on every request would hurt performance; they also cache metadata server-side.

💭 Assumption / hypothetical: Suppose a large query string is 8 KB (not unusual for deeply nested selection sets), while a query ID is 32 bytes plus JSON overhead (say ~100 bytes).

- Bandwidth saved per request ≈ \(8{,}000 - 100 \approx 7{,}900\) bytes.
- At 10k QPS (hypothetical), that’s \(7{,}900 \times 10{,}000 \approx 79\) MB/s avoided at the edge, plus reduced CPU for parsing/validation if metadata is cached.

The exact numbers aren’t provided by the source, but the direction is the same: persisted queries reduce request size and repeated work.

### Distributed endpoint: avoiding an extra hop

📄 From the source: LinkedIn avoided a central gateway to prevent an additional network hop and to avoid a single point of failure.

💭 Assumption / hypothetical: If an extra hop adds 3–10 ms p50 latency (network + queueing + serialization), removing it helps latency SLOs and reduces compute cost at scale.

### Routing: capacity planning vs “any cluster can execute any query”

📄 From the source: Without targeted routing, each microservice cluster would need to be provisioned for peak load across service boundaries.

💭 Assumption / hypothetical: If there are \(N\) clusters and peak load is uneven, “execute-anywhere” pushes everyone toward provisioning for global peak, wasting capacity. Routing based on top-level field keeps most load aligned with service ownership, making autoscaling and forecasting simpler.

### Real bottleneck to watch

🧠 Engineering knowledge: In GraphQL-over-microservices, the bottleneck is usually not “GraphQL” itself, but:

- downstream fan-out latency
- duplicated downstream calls
- cross-cluster/network contention
- server CPU for parsing/validation (mitigated by persisted queries)

LinkedIn’s choices (data loaders + in-process resolution + routing + pre-registration) directly target these bottlenecks.

## 7. Design decisions & alternatives

### Central gateway vs distributed execution endpoints

| Choice | Pros | Cons | When to choose |
|---|---|---|---|
| **Central GraphQL gateway** | One place for policy/auth/query-cost controls, one place to deploy execution | Adds hop, central SPOF and scaling hotspot, gateway team becomes bottleneck | Smaller orgs, simpler microservice topology, or when centralized control is primary |
| **Distributed endpoints (LinkedIn)** | 📄 From the source: removes extra hop, avoids central SPOF, leverages in-process resolution | Harder to enforce global policy uniformly, needs routing strategy, multi-root queries become tricky | Very large orgs with many isolated clusters and desire to keep service ownership and avoid new centralized infrastructure |

### Auto-generated schema vs manually authored schema

| Choice | Pros | Cons | When to choose |
|---|---|---|---|
| **Manual GraphQL schema** | Explicit control, API-first design | Duplicates schema lifecycle, drift risk, more review overhead | When GraphQL is the primary contract and you can invest in API design governance |
| **Generated from service schemas (LinkedIn)** | 📄 From the source: reuse existing review process, keep schema manageable, preserve microservice ownership | Generator must encode consistent mapping rules; harder to do bespoke GraphQL ergonomics | When you already have strong IDL/schema artifacts (like Rest.li) and want minimal disruption |

### Allow arbitrary production queries vs pre-registered only

| Choice | Pros | Cons | When to choose |
|---|---|---|---|
| **Arbitrary queries** | Fast iteration, easy debugging | Risk of expensive queries, unpredictable load, must invest in query cost analysis and rate limiting | Lower scale, trusted clients, or strong query-cost enforcement |
| **Pre-registered only (LinkedIn)** | 📄 From the source: smaller requests, cached metadata, security against expensive queries, predictable operations | Requires registration pipeline and registry uptime, slower “hot fix” iteration in prod | Large scale, many clients, strict security and performance requirements |

### GraphQL vs Deco

📄 From the source: Deco solved the functional need but lacked schema validation and developer tools; GraphQL offered an industry-standard type system and ecosystem.

🧠 Engineering knowledge: The key strategic win is usually tooling + shared knowledge. A proprietary query language becomes expensive at “hundreds of engineers” scale because every workflow feature (linters, IDE support, schema validation, query cost tooling) must be built in-house.

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| Query Registry Service unavailable | 5xx from registry, elevated lookup latency, cache miss spike | New query IDs can’t be resolved; endpoints may fail requests that need uncached queries | Serve from endpoint cache when present; fall back to retries with backoff | Run registry HA, cache aggressively, pre-warm popular queries |
| Wrong routing metadata for a query | Increased cross-cluster calls from “wrong” cluster; latency regression | Top-level field can’t use in-process resolution, capacity hotspots | Fix metadata and re-register query; invalidate routing cache | Validate routing metadata in pipeline; static checks on top-level field ownership |
| Breaking schema change slips through | Runtime query validation failures, client errors | Production queries fail or return missing fields | Roll back schema release; use compatibility checker | 📄 From the source: backward compatibility checker + lint rules on Rest.li schemas |
| Cross-cluster call failures | Timeout metrics between clusters; partial error rates | Some nested fields fail (partial data) | Return partial GraphQL response with errors; retry idempotent fetches | Minimize cross-cluster calls via routing, cache, and batching |
| DataLoader misuse or missing batching | Increased downstream QPS; p99 latency | Load amplification and tail latency | Add/repair loader keys; add tracing to identify N+1 patterns | Standardize loader patterns and instrumentation |
| Endpoint cache poisoning/staleness | Mismatch between query ID and expected query text | Wrong execution, incorrect responses | Invalidate cache entries; rely on immutability and versioning | Keep queries immutable (📄 from the source) and use content hashes for IDs |
| Deco ↔ GraphQL format translation bugs | Client parsing errors; inconsistent response shape | Migration stalls; production incidents | Roll back translation layer change; add golden tests | Contract tests on response shapes across both paths |

## 9. Critical evaluation

### Strengths

- 📄 From the source: **Preserves microservice ownership** by generating GraphQL schema from Rest.li artifacts and keeping existing review processes.
- 📄 From the source: **Avoids central gateway hop and SPOF** via distributed endpoints.
- 📄 From the source: **Strong performance/security posture** via pre-registered queries, caching, routing, in-process resolution, and batching.

### Weaknesses / hidden assumptions

- 🧠 Engineering knowledge: Distributed endpoints can make it harder to apply consistent policy (auth, rate limits, query complexity) unless there’s shared libraries and enforcement in the traffic tier.
- 📄 From the source: The “one top-level field” constraint is a real product limitation. Even if not needed today, future features (multi-pane screens, aggregated dashboards) may want multi-root queries.
- 🧠 Engineering knowledge: Query Registry becomes critical infrastructure; it needs strong availability and rollout discipline.

### Potential improvements (hypothetical)

- 💭 Assumption / hypothetical: Support multi-top-level-field queries by splitting execution and merging responses, or by allowing a coordinator only for those queries (hybrid model).
- 💭 Assumption / hypothetical: Add automated query-cost estimation during registration to further harden against expensive queries, beyond allow-listing by registration.

## 10. Interview angle (Staff / Principal)

### How to present this design in an interview

Explain it as a set of deliberate constraints to scale GraphQL across thousands of engineers:

- “We already had schema-reviewed service contracts (Rest.li), so we generated GraphQL to avoid a second contract lifecycle.”
- “We avoided a central gateway to reduce hop count and eliminate a single shared scaling bottleneck.”
- “Routing and persisted queries made distributed execution practical and safe at scale.”

### Follow-up questions (with model answers)

1) **Why not just build a single GraphQL gateway like everyone else?**

<details><summary>Answer</summary>
📄 From the source: LinkedIn wanted to avoid an extra network hop and avoid operating a central gateway that could become a single point of failure. Their distributed endpoints plus routing lets them keep performance characteristics close to Rest.li and keep capacity planning predictable.
</details>

2) **How do you prevent GraphQL query “abuse” (expensive queries) at scale?**

<details><summary>Answer</summary>
📄 From the source: LinkedIn runs only pre-registered queries in production. This prevents arbitrary unintentional/malicious queries, and also enables caching preprocessed metadata. Development still allows raw queries before registration.
</details>

3) **What’s the purpose of auto-generating the type system from Rest.li?**

<details><summary>Answer</summary>
📄 From the source: It keeps API engineers in the microservice model and avoids introducing another schema authoring/review layer specifically for GraphQL. Rest.li entity schemas already have a review process, so they can be federated into GraphQL.
</details>

4) **What tradeoff does query routing introduce?**

<details><summary>Answer</summary>
📄 From the source: LinkedIn restricts queries to one top-level field because routing is based on that field. Multi-top-level-field queries could conflict with the routing setup.
</details>

5) **How do they reduce duplicate downstream calls when resolving a tree of fields?**

<details><summary>Answer</summary>
📄 From the source: They use data loaders for batching and de-duplicating downstream requests. They also optimize local resource calls via in-process resolution.
</details>

6) **How do they migrate from a legacy query system without breaking clients?**

<details><summary>Answer</summary>
📄 From the source: They built a thin API-side layer that can return GraphQL-format responses even when using Deco underneath, and refactored clients to always consume GraphQL-format responses. This avoids format inconsistencies during migration.
</details>

### Common mistakes candidates make

- Treating GraphQL as “just a gateway” and ignoring that resolver execution is distributed systems work (fan-out, retries, batching, caching).
- Proposing “allow arbitrary queries” without describing cost controls and security implications at very large scale.
- Ignoring ownership and review processes: adding a second schema layer can fail socially/organizationally even if it works technically.

## 11. Key insights & reusable patterns

- **Generate, don’t duplicate contracts**: if you already have reviewed schemas/IDLs, generate GraphQL to avoid a parallel lifecycle.
- **Persisted queries are a scaling primitive**: smaller requests, cached metadata, and an allow-list model for security.
- **Routing based on root ownership**: align request placement with “where the first data lives” to reduce hops and simplify capacity planning.
- **Standardize the response shape early in migrations**: make clients consume the new contract shape (GraphQL) even before every backend path is migrated.

## 12. Common misconceptions

- **“GraphQL means you must have a single gateway.”** Not necessarily. 📄 From the source: LinkedIn distributed the execution endpoint across microservices to avoid hop cost and central SPOF.
- **“Persisted queries are only about performance.”** 📄 From the source: at LinkedIn they are also a security boundary against expensive/malicious queries.
- **“Schema generation makes API design irrelevant.”** It reduces duplication, but you still need strong compatibility checks and lint rules (📄 from the source) to keep the generated schema consistent and safe.

## 13. Revision cheat sheet

- **Problem**: clients must call many microservices to build a tree of data → round trips, partial failures, duplicated calls.
- **Legacy**: `Deco` library computed fetch plans but was schema-less + hard to use at scale.
- **Key architectural choices**:
  - schema auto-generated from `Rest.li` artifacts (federated type system)
  - distributed `/graphql` endpoint on each frontend microservice (no central gateway)
  - production uses only pre-registered queries (Query Registry)
- **Key enabling mechanisms**:
  - reusable data fetchers + data loaders (batch/dedup)
  - in-process resolution for local Rest.li resources
  - routing by top-level field ownership (one top-level field constraint)

## 14. Self-test questions

1) Why did LinkedIn move away from Deco?

<details><summary>Answer</summary>
📄 From the source: Deco was schema-less so queries/responses couldn’t be validated, and its proprietary query language was cryptic and lacked tooling, hurting productivity and causing production issues.
</details>

2) What are the three primary differences in LinkedIn’s GraphQL architecture vs a common industry approach?

<details><summary>Answer</summary>
📄 From the source: Auto-generated type system, distributed query execution endpoint on each frontend microservice, and only pre-registered queries allowed in production.
</details>

3) How does auto-generating the schema preserve existing workflows?

<details><summary>Answer</summary>
📄 From the source: Rest.li entity schemas already have a review process; generating GraphQL from those avoids introducing a separate GraphQL schema authoring/review layer.
</details>

4) What problem does in-process resolution solve?

<details><summary>Answer</summary>
📄 From the source: It avoids expensive network-call overhead (serialization/deserialization, validation, transport) when the target Rest.li resource is on the same host.
</details>

5) Why does query routing help capacity planning?

<details><summary>Answer</summary>
📄 From the source: Without targeted routing, each cluster would need to be provisioned for peak load across service boundaries; routing aligns load with the owning cluster.
</details>

6) What are the benefits of pre-registered queries + a Query Registry Service?

<details><summary>Answer</summary>
📄 From the source: Better performance via caching processed metadata and smaller requests, better security by restricting expensive queries, and better developer experience by keeping client-owned queries in client repos with a registry intermediary.
</details>

7) What limitation does LinkedIn’s routing approach impose on queries?

<details><summary>Answer</summary>
📄 From the source: Queries are restricted to one top-level field; multiple top-level fields can conflict with routing.
</details>

## ✅ Source coverage map

| Source section / point | What it says (1 line) | Where covered in this note |
|---|---|---|
| Intro (Rest.li since 2013) | Rest.li adoption since 2013 led to thousands of microservices | 📰 intro; Keywords (`Rest.li`) |
| Client pain 1 | Clients must find the right microservices and do multiple round trips | 📰 intro; §2 problem |
| Client pain 2 | Partial failures/resilience issues from multiple network calls | 📰 intro; §2 problem; §8 failure table |
| Client pain 3 | Inefficiencies from duplicated downstream calls resolving a tree | 📰 intro; §1 DataLoader prerequisite; §5 Data loaders |
| Deco description | Deco library uses proprietary query language to express desired data and compute fetches | 📰 Deco section; Keywords (`Deco`) |
| Deco adoption in mid-tier and BFF | Deco adopted widely including BFF; hundreds of frontend engineers used it | 📰 Deco section; Keywords (`BFF`) |
| Deco shortcoming 1 | Schema-less, no validation → unexpected prod issues | 📰 Deco shortcomings; §2 previous approach |
| Deco shortcoming 2 | Cryptic query language, no dev tools | 📰 Deco shortcomings; §2 previous approach |
| GraphQL decision framing | Invest in Deco vs adopt GraphQL and build infra | 📰 Choosing GraphQL; §2 |
| Choosing GraphQL criteria | Fit with stack, avoid discarding infra, broad productivity shift | 📰 Choosing GraphQL; §2 |
| Scope decision | Start with read-only and frontend stack | 📰 Choosing GraphQL; §2 requirements |
| Architecture differences list | Auto-generated type system, distributed endpoint, pre-registered queries | 📰 architecture list; TL;DR; §3 diagram |
| Type System Generator section | Federate Rest.li schemas; avoid new GraphQL schema layer; reuse review process | 📰 auto-generated schema; §5 Type System Generator |
| Figure 1 | GraphQL schema federation from Rest.li artifacts | §5 Figure 1 recreated diagram |
| Example federation mention | Simple example with two resources (members, companies) | §5 Figure 2 recreated mapping example |
| Additional components list | Backward compatibility checker + custom lint rules | 📰 auto-generated schema; §5 guardrails; §8 |
| Query Execution Endpoint section | Endpoint is a Rest.li resource, included in each frontend microservice, co-located with Rest.li endpoints | 📰 distributed endpoint; §5 Distributed endpoint |
| No gateway reason 1 | Avoid extra hop and associated costs | 📰 distributed endpoint; §6 hop math; §7 comparison |
| No gateway reason 2 | Avoid central gateway SPOF | 📰 distributed endpoint; §7 comparison |
| graphql-java | Engine built on graphql-java | 📰 distributed endpoint; Keywords (`graphql-java`); §5 |
| Reused data fetchers | Field data fetchers written once, reused, self-wire via metadata | 📰 distributed endpoint; §5 fetchers/metadata |
| Data loaders | Data loaders batch/dedup downstream requests | 📰 distributed endpoint; §1 DataLoader; §5 |
| Connected graph illusion | Different microservices/clusters expose resources but clients see one connected graph | 📰 distributed endpoint; §5 deployed where |
| Same federated schema everywhere | Every frontend microservice exposes same federated type system | 📰 distributed endpoint; §3; §5 |
| In-process Resolution section | Rest.li client detects same-host target and does in-process call avoiding ser/de, validation, transport | 📰 in-process section; §5 in-process resolution |
| Query Routing section (benefits) | Route to cluster owning top-level field for performance, capacity, security | 📰 routing section; §5 routing; §6; §8 |
| Routing implementation | Routing metadata stored with registered query and used by traffic tier | 📰 routing; §4 flow; Keywords (`routing metadata`, `traffic tier`) |
| Figure 3 | Example routing to Identity cluster, in-process member, intra-DC company | §5 Figure 3 recreated diagram; §4 sequence |
| Routing disadvantage | Only one top-level field allowed | 📰 routing downside; §5 tradeoff; §10 Q4; §14 Q7 |
| Pre-registered Queries section | Only persisted queries in production; authored in client repos; registered by pipeline; ID generated at build | 📰 prereg section; §4 flow; §5 prereg deep dive |
| Query ID runtime flow | Request includes query ID; endpoint resolves via registry and caches immutable query | 📰 prereg section; §4 steps; §5 Figure 4 |
| Benefits list (perf) | Cache processed metadata; large queries expensive to send | 📰 prereg benefits; §6 bandwidth math; §5 metadata discussion |
| Benefits list (security) | Prevent malicious/expensive queries by restricting to registered | 📰 prereg benefits; §7; §8; §10 Q2 |
| Benefits list (DX) | Central registry mediates and makes client-owned queries available at runtime | 📰 prereg benefits; §4; §5 Figure 4 |
| Dev exception | Raw queries allowed during development before registration | 📰 prereg; §4 dev vs prod; §5 Figure 4 |
| Interoperability with Deco | Thin API layer returns GraphQL format on-demand while using Deco; refactor clients to consume GraphQL format | 📰 interoperability; §5 interoperability; §10 Q6 |
| Performance section | Deco tuned; GraphQL perf hurdle; prereg helped by caching metadata | 📰 performance; §6; §5 metadata |
| Current State section | GraphQL default for new reads; profile framework uses it; migrating reads for two quarters; building writes and more datasources like gRPC and s2s | 📰 current state; Keywords (`gRPC`); §6; §9 |
| Acknowledgements | Multi-quarter rollout across infra and product teams | 📰 ending; §9 strengths/context |

## References

- [How LinkedIn Adopted A GraphQL Architecture for Product Development](https://www.linkedin.com/blog/engineering/architecture/how-linkedin-adopted-a-graphql-architecture-for-product-developm)
