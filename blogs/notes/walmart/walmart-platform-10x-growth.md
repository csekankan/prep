# Building Walmart’s next-generation e-commerce platform for 10× growth — Explained

> **Source:** [Building The Next-Generation E-Commerce Platform For 10X Growth](https://medium.com/walmartglobaltech/building-a-next-generation-e-commerce-platform-for-10x-growth-b677ea35de89) · Walmart Global Tech (Medium) · Aug 4, 2021  
> **Related sources used:**  
> - Kubernetes autoscaling concepts (context): [Kubernetes Horizontal Pod Autoscaling](https://kubernetes.io/docs/tasks/run-application/horizontal-pod-autoscale/)  
> - Istio service mesh routing/traffic policy (context): [Istio traffic management overview](https://istio.io/latest/docs/concepts/traffic-management/)  
> - Cosmos DB session consistency (context): [Consistency levels in Azure Cosmos DB](https://learn.microsoft.com/en-us/azure/cosmos-db/consistency-levels)  
> **Access notes:** Fully accessible via the source URL.  
> **Reading time:** ~50 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

**Why Walmart wrote this.** Walmart’s e-commerce business was growing fast (the post mentions ~30–40% YoY) and the existing platform was a **COTS monolith** that was hard to scale and expensive to develop/support. They wanted to build a new platform capable of **10× throughput**, measured in:

- **PVM:** page views per minute
- **OPM:** orders per minute

**What they built.** They broke the monolith into **domain-oriented microservices** (Catalog, Search, Cart, Checkout, Promotion, Payment, Inventory, Order, Return, …), containerized them (Docker), and ran them on **Azure Kubernetes Service (AKS)** with **Istio** as a service mesh for traffic management, security, and observability.

**Key platform “guidelines” they standardized across teams.** The blog presents a set of architectural principles they followed “religiously,” then dives into implementation ideas using Cart/Checkout as examples:

- **Best-of-breed / multi-cloud:** mostly Azure, some GCP, and critical services (Payments/Tax) on private cloud.
- **Domain microservices + clear ownership:** each service has one owning team (they call this **STOSA**: Single Team Owned Service Architecture).
- **Containerized deployments on Kubernetes:** service discovery, load balancing, scheduling, rollout strategies, autoscaling.
- **Stateless + caching + eventual consistency where possible:** no shared mutable state; designed to scale horizontally.
- **Multi-region active-active:** deployed in **Azure East + West** regions for throughput + HA/DR.
- **Async / reactive implementations for high throughput:** Cart/Checkout use non-blocking async frameworks like **WebFlux**, **CompletableFuture**, async HTTP clients to reduce thread blocking.
- **NoSQL for scale:** chose **Azure Cosmos DB** with careful partition key design; access patterns are mostly `getDocumentByID`.
  - They claim < 10 ms latency at p99 for these key-based Cosmos reads.
  - They use **session consistency** and store the **session token** for a document in **Redis** after writes, reusing it on subsequent reads to guarantee read-your-writes.
- **Resiliency patterns:** per-remote-service circuit breakers, fallbacks, bulkheads. They do failure injection with tools like **Istio** and **Gremlin**.
- **Observability:** central logs in **Splunk**; metrics in **Prometheus** with dashboards in **Grafana**. They started with Azure Application Insights but moved away “for performance reasons.”
- **CI/CD + trunk-based dev + automated tests:** to keep release velocity high.
- **Cost management:** use autoscaling, Cosmos “Autopilot” (autoscale), budgets and alerts per service/team.

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| **COTS monolith** | Commercial off-the-shelf monolithic platform Walmart started from; hard to scale and evolve. |
| **Microservice** | Independently deployable service owning a domain boundary (e.g., Cart, Checkout). |
| **Domain-oriented architecture** | Service boundaries aligned to business domains, not technical layers. |
| **PVM / OPM** | Page Views per Minute / Orders per Minute, used as throughput KPIs. |
| **10× growth** | Design goal: handle 10× current throughput (PVM/OPM). |
| **Best-of-breed / multi-cloud** | Choosing cloud services based on fitness, across Azure/GCP/private cloud. |
| **PaaS vs IaaS** | Prefer managed services (PaaS) over self-managed VMs (IaaS). |
| **Docker** | Container packaging for services. |
| **Kubernetes / AKS** | Orchestrator and its Azure-managed offering used to run containers and autoscale. |
| **Service mesh** | Infrastructure layer (Istio/Envoy) providing traffic policy, security, and observability. |
| **Istio sidecar** | Envoy proxy container injected per pod for mesh features. |
| **Active-active** | Two (or more) regions actively serve traffic at the same time for HA and throughput. |
| **Stateless service** | Service does not keep durable shared state in-process; can scale horizontally. |
| **Eventual consistency** | System allows temporary inconsistency to gain scalability/availability. |
| **WebFlux** | Reactive, non-blocking framework for high concurrency (Java/Spring). |
| **CompletableFuture** | Java async primitive for composing non-blocking operations. |
| **Async HTTP client** | Non-blocking HTTP calls to parallelize remote dependencies. |
| **Cosmos DB** | Globally distributed NoSQL store used as primary persistence for many services. |
| **Partition key** | Key that determines data distribution/scaling in Cosmos DB. |
| **Session consistency** | Cosmos consistency level where reads are consistent when a session token is provided. |
| **Session token** | Token returned by Cosmos writes used to guarantee read-your-writes for that session. |
| **Redis (token store)** | Key/value store used to persist session tokens for subsequent reads. |
| **Circuit breaker** | Stops calling a failing dependency to prevent cascading failures. |
| **Fallback** | Degraded behavior when a dependency is down (return cached value, partial response). |
| **Bulkhead** | Isolating resources so one failing dependency doesn’t take down the whole service. |
| **Chaos testing / fault injection** | Inject failures to validate resiliency; they mention Gremlin and Istio. |
| **Splunk** | Centralized log aggregation/search. |
| **Prometheus / Grafana** | Metrics store and dashboard system for monitoring and alerting. |
| **STOSA** | “Single Team Owned Service Architecture,” meaning one team owns build + run for a service. |
| **Trunk-based development** | Short-lived branches, frequent merges, continuous integration. |
| **Autoscaling (HPA)** | Kubernetes horizontal pod autoscaler: scale pods as traffic increases. |
| **Cost governance** | Budgets/alerts and autoscaling to control cloud spend. |

## TL;DR (5 bullets max)

- **📄 Goal:** replace a COTS monolith with a platform that can handle **10× PVM/OPM**.  
- **📄 Architecture:** **domain microservices** on **AKS** with **Istio**, deployed **active-active** across Azure East/West.  
- **📄 Throughput strategy:** make Cart/Checkout **async + non-blocking** (WebFlux/CompletableFuture) to increase concurrency per node.  
- **📄 Data strategy:** move from RDBMS to **Cosmos DB** with key-based access and **session consistency**; store session tokens in **Redis**.  
- **📄 Ops:** resilience (circuit breakers/bulkheads/fault injection), observability (Splunk + Prometheus/Grafana), and strong team ownership (STOSA) + CI/CD.

## 1. Prerequisites — concepts you need first

- **Monolith vs microservices**
  - **🧠 Engineering knowledge:** Monoliths simplify consistency and local calls but can be hard to scale organizationally and operationally. Microservices improve independent deployability and ownership but add distributed-system complexity.

- **Active-active deployment**
  - **🧠:** Multiple regions serve traffic simultaneously. Requires careful data/consistency strategies and robust failover.

- **Non-blocking I/O and “reactive”**
  - **🧠:** When threads don’t block on network I/O, one node can handle more concurrent in-flight requests with fewer threads, improving throughput under IO-heavy workloads.

- **Consistency levels**
  - **🧠:** “Session consistency” is a middle ground: it guarantees read-your-writes for a session but doesn’t require globally linearizable reads.

## 2. The problem

- **Context and requirements**
  - **📄 From the source:** The monolith “does not scale & [is] expensive” and slowed innovation due to coordination, QA cycles, and release delays.
  - **📄:** Business expects to scale to **10× throughput** (PVM/OPM).

- **Previous architecture and why it broke**
  - **📄 From the source:** COTS monolith causes typical problems: hard to scale, slow releases, heavy coordination, expensive hardware/support.

- **Why the new solution is necessary**
  - **📄 From the source:** They needed a platform enabling rapid experimentation and the ability to leverage newer cloud-native technologies while meeting higher throughput and HA requirements.

## 3. The solution at a glance

```mermaid
flowchart LR
  subgraph Regions["Active-active regions"]
    subgraph East["Azure East"]
      GWE["Ingress/API gateway"]
      AKSE["AKS microservices (Cart, Checkout, Promo, Inventory, ...)"]
    end
    subgraph West["Azure West"]
      GWW["Ingress/API gateway"]
      AKSW["AKS microservices (Cart, Checkout, Promo, Inventory, ...)"]
    end
  end

  Mesh["Istio service mesh (sidecars)"]:::mesh
  Cosmos["Cosmos DB (global)"]:::db
  Redis["Redis (session token store)"]:::cache
  Obs["Observability (Splunk logs, Prometheus/Grafana metrics)"]:::obs

  GWE --> AKSE --> Cosmos
  GWW --> AKSW --> Cosmos
  AKSE --> Redis
  AKSW --> Redis
  AKSE --> Obs
  AKSW --> Obs
  Mesh --- AKSE
  Mesh --- AKSW

  classDef db fill:#f3f7ff,stroke:#6b88ff
  classDef cache fill:#f4fff3,stroke:#5dbb63
  classDef obs fill:#fff7f1,stroke:#ff9a3d
  classDef mesh fill:#f7f7f7,stroke:#999
```

**One-paragraph intuition:** Walmart’s platform plan is “cloud-native microservices with strict operational standards.” Scale comes from horizontal pod autoscaling, non-blocking service implementations, and globally distributed NoSQL (Cosmos). Reliability comes from multi-region active-active, standardized resiliency patterns, and strong observability.

## 4. How it works — step by step

### Running example (Cart → Checkout)

Guest adds items to cart and proceeds to checkout. Checkout needs data from several domain services (promotions, inventory, taxes, payment).

### Step-by-step request flow (Cart/Checkout perspective)

1. **Ingress routes request to a region**
   - **📄 From the source:** Services are deployed active-active in Azure East and West.
2. **Checkout service orchestrates remote calls**
   - **📄:** They use asynchronous frameworks (WebFlux, CompletableFuture, async HTTP clients).
   - **🧠:** This suggests parallelizing remote calls to keep latency bounded by the slowest dependency, not the sum.
3. **Data access via Cosmos DB**
   - **📄:** Access patterns are mostly key-based (`getDocumentByID`), which they report as < 10 ms at p99.
4. **Session consistency via session token**
   - **📄:** After a write, Cosmos returns a session token; they store it in Redis and include it in later reads to ensure consistent reads for that session.
5. **Return checkout response**
   - **📄:** Resiliency patterns ensure degraded behavior under dependency failures (circuit breakers/fallbacks/bulkheads).

```mermaid
sequenceDiagram
  autonumber
  participant U as User
  participant GW as API gateway / Ingress
  participant CO as Checkout service (async)
  participant PR as Promotions service
  participant IV as Inventory service
  participant TX as Tax service
  participant DB as Cosmos DB
  participant R as Redis (session tokens)

  U->>GW: POST /checkout
  GW->>CO: forward request (region-local)
  par parallel remote calls
    CO->>PR: getPromos(cart)
    CO->>IV: checkAvailability(cart)
    CO->>TX: estimateTax(cart)
  end
  CO->>DB: write order doc (getDocumentByID pattern)
  DB-->>CO: write ack + session token
  CO->>R: store token(orderId -> sessionToken)
  CO-->>GW: checkout response
  GW-->>U: 200 OK
```

## 5. Deep dive — internals

### 5.1 Domain microservices + ownership (STOSA)

**📄 From the source:** They decomposed into domain services and used **STOSA** so one team owns a service end-to-end: architecture → build → deploy → production support.

**🧠 Why this matters technically:** Without strict ownership, microservices create “distributed monolith” failure modes where nobody owns cross-service reliability. STOSA is an organizational control that enables technical standards to stick.

### 5.2 Kubernetes as the “platform layer”

**📄 From the source:** AKS provides service discovery/load balancing, scheduling based on CPU/memory, deployment strategies, autoscaling (HPA + node autoscaler), and lifecycle management.

**🧠 Engineering knowledge:** The scaling path they imply is:
- HPA scales pods based on CPU/memory or custom metrics.
- Cluster autoscaler adds nodes when pods can’t be scheduled.
- Active-active means each region scales independently; global traffic shifting is a separate layer (DNS/GSLB, not detailed in the post).

### 5.3 Why async / non-blocking increases throughput (Cart/Checkout)

**📄 From the source:** Cart/Checkout use WebFlux/CompletableFuture/async HTTP clients to be non-blocking.

**🧠 Little’s Law view:** If average time a request spends waiting on I/O is \(W\), and arrival rate is \(\lambda\), then average in-flight concurrency is \(L = \lambda W\).

With blocking I/O, concurrency requires many threads; with non-blocking I/O, you can keep \(L\) large with fewer threads, which reduces:
- context switching
- memory overhead per thread
- thread pool saturation failures

**💭 Assumption / hypothetical:** If Checkout fans out to 3 services and each call takes 50 ms, total “waiting time” might still be ~50 ms if parallelized (plus overhead). With 2,000 rps, \(L \approx 2{,}000 \times 0.05 = 100\) concurrent in-flight calls. Non-blocking makes 100 concurrent calls feasible without hundreds of threads.

### 5.4 Cosmos DB design choices: partition keys + session consistency tokens

**📄 From the source:** They designed Cosmos data models around partition keys and key-based access patterns (`getDocumentByID`) and use **session consistency**.

**📄 From the source:** After writes, they store the session token in Redis for subsequent reads so “Cosmos ensures consistent reads when the right session token is passed.”

**🧠 Engineering knowledge:** This pattern is:
- write document → get session token
- persist session token keyed by document id (or customer/session id)
- on later reads, supply token to guarantee read-your-writes within that session

Tradeoffs:
- you must manage token lifecycle (expiry, memory)
- cross-region behavior can be subtle (tokens are session-scoped; semantics depend on client routing and multi-write settings)

### 5.5 Resiliency standards as platform policy

**📄 From the source:** circuit breakers per remote service, fallbacks, bulkheads; fault injection with Istio and Gremlin.

**🧠 Practical details (what this usually means):**
- per-dependency timeout budgets and retry policies
- circuit breaker state exported as metrics
- bulkheads as separate thread pools or concurrency limits per dependency
- chaos experiments scoped and monitored with abort conditions

### 5.6 Observability stack

**📄 From the source:** logs → Splunk; metrics → Prometheus; dashboards → Grafana; moved away from Azure Application Insights for performance reasons.

**🧠 Engineering knowledge:** Key is standardization:
- common metric names (latency, error rate, saturation)
- golden signals per service
- distributed tracing (not described in the post, but usually paired with service mesh)

## 6. Scaling & performance math

### 6.1 What “10× PVM/OPM” implies

**📄 From the source:** Goal is 10× throughput. The post doesn’t provide baseline numbers, so we can only do hypothetical sizing.

**💭 Assumption / hypothetical:** Suppose today is 100k PVM and 1k OPM; 10× means 1M PVM and 10k OPM. If checkout is 10k orders/min \(\approx 167\) orders/sec, you size:
- Checkout service pods for CPU + IO concurrency
- downstream services (inventory, payments) for their peak fanout

### 6.2 Active-active scaling

**🧠 Engineering knowledge:** With active-active across two regions:
- best case: split traffic ~50/50 → each region handles 5× growth
- worst case (regional outage): one region must handle 10× alone

So you plan capacity for “steady state” and “failover state,” with autoscaling and limits to prevent cascading failures.

## 7. Design decisions & alternatives

| Decision (Walmart) | Why it’s attractive | Main tradeoff |
|---|---|---|
| Microservices over monolith | Independent deployability + team ownership | Distributed failure modes, data consistency complexity |
| AKS + Istio | Standardized traffic mgmt, security, observability | Sidecar overhead; mesh operations complexity |
| Cosmos DB over RDBMS | Horizontal scale, global distribution | Careful partitioning required; limited cross-partition transactions |
| Session consistency + Redis token store | Read-your-writes without strong global consistency | Token management complexity; extra dependency (Redis) |
| Reactive/non-blocking Checkout | Higher concurrency with fewer threads | Debugging complexity; backpressure concerns |

**🧠 Alternatives you might compare in interview:**
- event-driven choreography (Kafka) vs synchronous orchestration for checkout flows
- other NoSQL stores (DynamoDB/Spanner/Cassandra) and their consistency models
- “modular monolith” as a stepping stone vs immediate microservices

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| Region outage (East or West) | health checks, error spikes | traffic shifts to surviving region | failover routing | capacity headroom; DR game days |
| Downstream service outage (Promo/Inventory/Tax) | circuit breaker opens | checkout degraded or blocked | fallbacks; partial checkout | bulkheads; graceful degradation plans |
| Cosmos throttling / hot partition | RU metrics, 429s | increased latency/errors | retry with backoff | good partition keys; autoscale; caching |
| Token store (Redis) unavailable | token read failures | inconsistent reads possible under session consistency pattern | fall back to weaker consistency | HA Redis; caching tokens in-process |
| Service mesh misconfig | increased error rate | routing failures | roll back config | staged canary for config changes |
| Autoscaling lag | SLO burn | elevated p95/p99 | manual scale up | predictive scaling; good HPA metrics |

## 9. Critical evaluation

- **Strengths**
  - **📄** Clear standardization: service ownership (STOSA), resiliency, observability, CI/CD.
  - **📄** Practical throughput strategy: active-active + autoscaling + non-blocking IO.

- **Gaps / what the post doesn’t cover**
  - **🧠** Data ownership boundaries (who owns the “order state machine” across services) and how they handle cross-service transactions (sagas) aren’t detailed.
  - **🧠** Multi-region data write strategy (single-write vs multi-write Cosmos, conflict resolution) is referenced only via cost notes.

- **Risks**
  - **🧠** Microservices + active-active increases operational complexity; the platform must invest in strong tooling and guardrails to avoid regressions.

## 10. Interview angle (Staff / Principal)

### How to present this design in an interview

Pitch it as “a standardized microservices platform”:

- target SLOs and 10× throughput requirement
- decomposition by domain boundaries
- platform choices (AKS, Istio, Cosmos)
- resiliency and observability baked into service templates
- active-active + autoscaling + async processing for throughput

### Follow-up questions with model answers

- **Q: What’s the most important choice to make Cosmos DB perform well?**  
  **A:** Partition key + access pattern. If most reads are `getById` within a partition, you can achieve low latency and avoid cross-partition queries.

- **Q: Why store session tokens in Redis?**  
  **A:** To preserve read-your-writes guarantees with session consistency across stateless service instances; Redis gives a shared place to store the latest session token per document/session.

- **Q: How do you avoid a “distributed monolith”?**  
  **A:** Strong ownership (STOSA), clear API contracts, independent deploy pipelines, and standardized operational requirements (SLOs, metrics, circuit breakers).

### Common mistakes

- Building microservices without shared operational standards and then drowning in incidents.
- Forgetting failover capacity in active-active (one region must survive).
- Mixing blocking calls into “reactive” paths, negating throughput benefits.

## 11. Key insights & reusable patterns

- Scale is as much **process + standards** (STOSA, CI/CD, observability) as it is technology.
- For IO-heavy orchestrators (Checkout), **non-blocking concurrency** can buy large throughput gains.
- Session consistency + token store is a practical compromise between strong consistency and global performance.

## 12. Common misconceptions

- “Microservices automatically scale.”  
  **🧠** Only if you remove shared state, design for partitioning, and adopt robust operational standards.

- “Active-active solves HA by itself.”  
  **🧠** You still need careful data and dependency design; otherwise you can create cross-region coupling and fail in new ways.

## 13. Revision cheat sheet

- **Goal:** 10× PVM/OPM.
- **Core moves:** monolith → domain microservices; containers → AKS; mesh → Istio; RDBMS → Cosmos.
- **Throughput:** async/non-blocking checkout; autoscaling; active-active regions.
- **Correctness:** session consistency + session tokens stored in Redis.
- **Ops:** circuit breakers, bulkheads, chaos testing; Splunk + Prometheus/Grafana.

## 14. Self-test questions

Q1: Why does “non-blocking IO” help throughput for Checkout-style services?
<details><summary>Answer</summary>
Because Checkout typically spends most of its time waiting on remote calls. Non-blocking IO lets a small thread pool handle many concurrent in-flight requests, reducing thread contention and improving throughput per node.
</details>

Q2: What failure mode must you plan for in active-active across two regions?
<details><summary>Answer</summary>
The “single-region survival” case: one region might need to serve nearly 100% of traffic during an outage, so capacity and autoscaling must handle that scenario.
</details>

Q3: What’s the purpose of Cosmos session tokens in a stateless microservice?
<details><summary>Answer</summary>
They let the service guarantee read-your-writes under session consistency by carrying forward a token from writes to subsequent reads. Storing tokens in Redis makes this work across stateless instances.
</details>

## References

- Walmart Global Tech (Medium): [Building The Next-Generation E-Commerce Platform For 10X Growth](https://medium.com/walmartglobaltech/building-a-next-generation-e-commerce-platform-for-10x-growth-b677ea35de89)  
- Kubernetes docs: [Horizontal Pod Autoscaling](https://kubernetes.io/docs/tasks/run-application/horizontal-pod-autoscale/)  
- Istio docs: [Traffic management](https://istio.io/latest/docs/concepts/traffic-management/)  
- Microsoft Learn: [Consistency levels in Azure Cosmos DB](https://learn.microsoft.com/en-us/azure/cosmos-db/consistency-levels)  
