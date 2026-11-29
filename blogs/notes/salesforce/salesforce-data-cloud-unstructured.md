# The Unstructured Data Dilemma at Salesforce Data Cloud — Explained

> **Source:** [The Unstructured Data Dilemma: How Data Cloud Handles 250 Trillion Transactions Weekly](https://engineering.salesforce.com/the-unstructured-data-dilemma-how-data-cloud-handles-250-trillion-transactions-weekly/) · Salesforce Engineering Blog · Jul 16, 2024  
> **Related sources used:**  
> - AWS: [Amazon EMR on EKS documentation](https://docs.aws.amazon.com/emr/latest/EMR-on-EKS-DevelopmentGuide/emr-eks.html)  
> - Salesforce Architects: [Data 360 architecture (incl. unstructured pipelines, DPC, Milvus)](https://architect.salesforce.com/fundamentals/data-360-architecture)  
> - Salesforce Developer Docs: [Create Agentforce search index and retriever](https://developer.salesforce.com/docs/ai/ground-agentforce-on-website/guide/aes-create-search-index-and-retriever.html)  
> - ANN indexing: [HNSW paper (Malkov & Yashunin, 2016)](https://arxiv.org/abs/1603.09320)  
> **Access notes:** Fully accessible via the source URL. The post is a high-level Q&A; detailed pipeline and indexing internals are explained using the references above and labeled 🧠/💭 as appropriate.  
> **Reading time:** ~60 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

**What this post is.** The source is a short **Q&A interview** with Adithya Vishwanath (VP of Software Engineering at Salesforce) about Salesforce **Data Cloud**, focused on handling **unstructured data** at Salesforce scale. It is intentionally high-level and does not include deep implementation details.

**Who and what.** Adithya leads the Data Cloud engineering team. Data Cloud is described as a platform that integrates diverse data sources, provides real-time insights, and fits into Salesforce’s **Customer 360** story [a unified view of customer data across Salesforce products].

**Their mission.**

- Build the infrastructure for Data Cloud.
- Ensure Data Cloud integrates “flawlessly” within the Salesforce ecosystem.
- Tackle unstructured data so it becomes useful inside Salesforce applications.

They explicitly name unstructured formats like **audio**, **video**, and **PDF**.

**What unstructured data made hard (and the approach they describe).**

- For audio/video/PDF, they needed a way to **chunk** content into manageable segments and **vectorize** it [convert segments into floating-point number vectors, i.e., embeddings].
- A major hurdle was doing **accurate and efficient vector similarity search** across extensive datasets.
- They say they used “advanced AI algorithms” and infrastructure optimizations so users can quickly extract relevant information from unstructured content.

**The biggest platform-development challenge (monolith + microservices).** They describe bridging two very different engineering ecosystems:

- The Salesforce core is described as a **monolithic** large-scale **Java** service with a rigorous quality cycle and comprehensive testing.
- Data Cloud is a **microservice-based** ecosystem with a more agile development cadence.

They had to keep microservices moving fast without undermining the stability/performance expectations of the monolithic core, using “sophisticated gates” (quality controls) that don’t completely block agile delivery.

**How they scaled (and the numbers they state).**

- Salesforce serves **150,000+ customers**, each with potentially **thousands of users** interacting simultaneously.
- They scaled by deploying models directly on **Amazon EMR on EKS** inside **Kubernetes** clusters.
- They say this let them run “mini-models on every node” and manage transactions independently, enabling processing of approximately **250 trillion transactions per week** across Data Cloud tenants while maintaining performance and reliability.

**How they balance quality and speed.**

- They introduced “quality gates” so components could be released safely, but found too many controls slowed agile work.
- They started prioritizing “**holy grails**” per release (critical, non-negotiable features) to focus effort.
- They also mention operational process improvements like scheduling QA teams in advance.

**Example trade-off.** For **sandbox support** (developer environments), they reallocated resources away from other work. They note one affected ecosystem still handled **millions of transactions**, but they provided only minimal support there to prioritize sandbox delivery.

**Future goals they list.** Four focus areas: (1) better unstructured pipelines, (2) stronger governance, (3) expanded remote Data Cloud features, (4) better developer experience. They also call out building a more comprehensive **knowledge graph** and governance features like role-based access, attribute access, and field-level masking.

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| **Salesforce** | The company building Data Cloud and the monolithic CRM core that Data Cloud must integrate with safely. |
| **Salesforce Engineering Blog** | The site hosting the source Q&A post. |
| **Data Cloud** | Salesforce’s platform for ingesting/integrating data sources and enabling analytics/AI use cases, including unstructured data. |
| **Customer 360** | Salesforce concept for a unified customer view; Data Cloud is positioned as a key enabler of it. |
| **Unstructured data** | Data not naturally in rows/columns (documents, audio, video) that needs transformation before search/analysis. |
| **Structured data** | Table-like data with explicit schemas that can be queried directly. |
| **Audio / video / PDF** | The unstructured formats explicitly mentioned as inputs Data Cloud must process. |
| **Decomposition** | Breaking complex files into smaller pieces so they can be processed and made searchable. |
| **Chunking** | Splitting content into small segments so each segment can be embedded/indexed/retrieved effectively. |
| **Vectorizing / vectorization** | Turning chunks into numeric vectors (embeddings) for similarity search. |
| **Floating-point numbers** | The numeric type used to represent embeddings (vectors of floats). |
| **Embedding** | A vector \(v \in \mathbb{R}^d\) representing content semantics so similarity can be computed numerically. |
| **Vector similarity search** | Query-time “nearest neighbor” lookup to retrieve the most semantically similar chunks. |
| **ANN (approximate nearest neighbor)** | Methods that make similarity search fast at scale by allowing approximate results. |
| **HNSW** | A graph-based ANN index structure referenced in this note as a common approach for vector search. |
| **Hybrid search** | Combining keyword search (BM25-style) with vector similarity search for better retrieval quality. |
| **BM25** | A classic keyword ranking function used in text search engines (the “keyword half” of hybrid search). |
| **Top-k** | Returning the best \(k\) matches (chunks/documents) from a retrieval step. |
| **Multi-tenancy** | One shared system serving many customer tenants with strict isolation, quotas, and noisy-neighbor protection. |
| **Tenant** | A customer’s logical partition (data + permissions + quotas) inside a multi-tenant platform. |
| **Hot tenant / noisy neighbor** | A tenant whose load causes contention that can degrade others without isolation controls. |
| **Governance** | Controls/policies ensuring correct access, compliance, and safe usage across storage, indexes, and retrieval. |
| **RBAC** | Role-Based Access Control, permissions granted by user role. |
| **ABAC** | Attribute-Based Access Control, policies based on attributes (user, data sensitivity, context). |
| **Field-level masking** | Redacting/hiding sensitive fields for certain users even if they can access the broader record. |
| **Monolithic core (monolith)** | Salesforce’s large Java core platform described as requiring rigorous quality cycles. |
| **Microservices** | Data Cloud’s architecture style of smaller services that can ship faster but must integrate safely. |
| **Java service** | The language/runtime called out for the monolithic Salesforce core. |
| **Quality cycle** | The monolith’s heavier release/test cadence needed for stability at large scale. |
| **Quality gates** | Checks that must pass before release, used to keep microservices safe despite faster iteration. |
| **“Holy grails”** | Their term for a small set of non-negotiable must-ship items per release, used to focus effort. |
| **QA (quality assurance)** | Testing/validation work mentioned as being planned/scheduled to support dependable delivery. |
| **Sandbox support** | Developer-friendly environment feature to test/customize Data Cloud changes before production rollout. |
| **Amazon EMR on EKS** | AWS service to run EMR workloads on Kubernetes; referenced as the deployment substrate for models. |
| **EKS** | Amazon Elastic Kubernetes Service, the managed Kubernetes platform under EMR on EKS. |
| **Kubernetes** | The cluster orchestrator used to scale out model deployment and unstructured processing. |
| **Model / mini-model** | The ML/AI component they say they run “on every node” to process transactions independently. |
| **Node** | A machine/VM in the Kubernetes cluster; used as the unit where “mini-models” can run. |
| **Transaction** | A unit of Data Cloud work; the post claims ~250 trillion transactions/week across tenants. |
| **Pipeline** | The end-to-end unstructured workflow (ingest → extract/transcribe → chunk → embed → index → retrieve). |
| **Ingestion** | Bringing raw data into Data Cloud via connectors/uploads/sources. |
| **Extraction / transcription** | Converting PDFs/audio/video into usable text/segments for chunking and embedding. |
| **Index (keyword/vector)** | The data structures built to make retrieval fast (e.g., inverted index, ANN vector index). |
| **Retriever** | Component that returns relevant chunks/documents for a query (often used to ground AI/agent answers). |
| **Knowledge graph** | A structured representation of entities/relationships they mention as a future direction. |
| **Remote Data Cloud** | Features aimed at customers managing multiple Salesforce instances, mentioned as a future focus area. |
| **Developer experience (DX)** | Making it easier to build on Data Cloud via libraries, toolkits, and utilities. |
| **Observability** | Metrics/logs/tracing needed to operate multi-tenant pipelines reliably. |
| **Backpressure** | Flow control to prevent pipeline overload by slowing producers when downstream is saturated. |
| **Data 360 architecture** | Salesforce Architects reference used in this note to fill in missing pipeline/indexing details beyond the Q&A. |
| **DPC** | “Data Processing Cluster” (from the Salesforce architecture reference), used here as a conceptual processing layer. |
| **Milvus** | Open-source vector database mentioned in the Salesforce architecture reference as an example vector index/search component. |
| **Agentforce** | Salesforce AI agent framework referenced in related docs for grounding agents with a search index + retriever. |
| **Search index + retriever (Agentforce docs)** | Salesforce doc concept for creating an index and a retriever to ground AI/agent responses on content. |

## TL;DR (5 bullets max)

- **📄 Salesforce’s stated challenge:** make unstructured data (audio/video/PDF) usable inside Salesforce’s ecosystem while maintaining performance and reliability across a very large multi-tenant base.
- **📄 Core techniques:** **chunking + vectorizing** (turning content into embeddings) plus **vector similarity search** to retrieve relevant segments at query time.
- **📄 Scale claim:** Data Cloud processes “~250 trillion transactions across Data Cloud tenants per week,” and they run models “directly on Amazon EMR on EKS within Kubernetes clusters.”
- **🧠 System-design interpretation:** Unstructured data at scale is a pipeline problem: ingestion → extraction/transcription → chunking → embedding → indexing → retrieval (hybrid keyword+vector) → governance (RBAC/ABAC/masking) → observability.
- **💭 The biggest risks:** multi-tenant isolation, hot tenants, index rebuilds, embedding/model version drift, and correctness of access control at retrieval time (not just at storage time).

## 1. Prerequisites — concepts you need first

- **Unstructured vs structured data**
  - **🧠 Engineering knowledge:** Structured data fits rows/columns. Unstructured data is free-form (text, audio, video, PDFs) and needs transformation before it can be searched/queried effectively.

- **Chunking**
  - **📄 From the source:** They “chunk” audio/video/PDF into smaller segments.
  - **🧠 Engineering knowledge:** Chunk size is a retrieval knob: too small → misses context; too big → irrelevant matches and higher embedding cost.

- **Embeddings / vectorization**
  - **📄 From the source:** They “vectoriz[e]… converting [segments] into floating-point numbers.”
  - **🧠 Engineering knowledge:** An embedding is a vector \(v \in \mathbb{R}^{d}\) where semantic similarity maps to distance (cosine / dot product / L2).

- **Vector similarity search**
  - **📄 From the source:** A key hurdle was “accurate and efficient vector similarity searches across extensive datasets.”
  - **📄 From HNSW paper:** HNSW is a common ANN structure for fast approximate nearest neighbor search in high dimensions.

- **Hybrid search**
  - **🧠 Engineering knowledge:** Combine keyword (BM25) with vector similarity to reduce false positives and improve recall.

- **Multi-tenancy**
  - **📄 From the source:** “150,000 customers, each with potentially thousands of users.”
  - **🧠 Engineering knowledge:** Multi-tenant systems need strict data isolation, per-tenant quotas, and careful noisy-neighbor control.

- **RBAC / ABAC / field-level masking**
  - **📄 From the source:** They plan “role-based access, attribute access, and field-level masking.”
  - **🧠 Engineering knowledge:** The hardest part is enforcing policies consistently across storage, indexes, caches, and retrieval pipelines.

## 2. The problem

- **📄 From the source: diversity of formats**
  - Audio, video, PDFs: require decomposition and processing.

- **📄 From the source: retrieval at scale**
  - Need accurate vector similarity search “across extensive datasets.”

- **📄 From the source: organizational/architectural integration**
  - Integrating Salesforce “monolithic core ecosystem” (large-scale Java service with rigorous quality cycle) with “microservice-based Data Cloud ecosystem” (agile cadence) without breaking customer experience.

- **🧠 Restate as engineering requirements**
  - **Ingest** huge quantities of documents/media.
  - **Transform** into searchable representations (chunks + embeddings).
  - **Index** for low-latency retrieval.
  - **Serve** retrieval in a way that respects tenant boundaries and user permissions.
  - **Operate** with observability, backpressure, and upgrade paths (model versions, index versions).

## 3. The solution at a glance

```mermaid
flowchart LR
  ING["Ingest (connectors/uploads)"] --> EX["Extract/Transcribe"]
  EX --> CH["Chunking"]
  CH --> EMB["Embedding generation"]
  EMB --> VIDX["Vector index (ANN)"]
  CH --> KIDX["Keyword index (optional)"]

  subgraph RET["Retrieval"]
    Q["Query"] --> HYB["Hybrid search (keyword+vector)"]
    HYB --> RES["Top-k chunks + metadata"]
  end

  VIDX --> HYB
  KIDX --> HYB

  GOV["Governance (RBAC/ABAC/masking)"] --> HYB
  OBS["Observability + quotas"] --> ING
  OBS --> HYB
```

**📄 From the source:** chunking + vectorization + vector similarity search; EMR on EKS for running models at scale; governance plans.  
**📄 From Data 360 architecture:** Data 360 describes unstructured pipelines (chunking, embedding generation, indexing) and mentions Milvus as a vector database managed by the Data Processing Controller (DPC).

## 4. How it works — step by step

### Running example: “answer questions from a PDF policy + call transcript”

Goal: A support agent asks: “What’s the refund policy for plan X if the service was down for 2 hours?”

Inputs:
- a PDF policy document
- a transcript from a call (audio/video → text)

Outputs:
- an answer with citations (retrieved chunks)

### Numbered pipeline flow

1. **Ingest**
   - **📄 From the source:** Data Cloud handles files like PDFs, audio, video.

2. **Extract / transcribe**
   - **🧠 Engineering knowledge:** PDFs need text extraction + layout handling; audio/video needs ASR (speech-to-text). This produces text plus metadata (timestamps, page numbers).

3. **Chunk**
   - **📄 From the source:** They break content into “smaller, manageable segments.”
   - **🧠 Engineering knowledge:** Common chunking strategies:
     - fixed token windows with overlap
     - semantic chunking by headings/paragraphs
     - time-based segments for transcripts (e.g., 30s windows)

4. **Vectorize (embed)**
   - **📄 From the source:** Convert to floating-point vectors.
   - **🧠 Engineering knowledge:** Store \((chunk\_id, embedding, metadata)\).

5. **Index**
   - **📄 From the source:** They optimized infrastructure for similarity search.
   - **📄 From Data 360 architecture:** mentions “Milvus (the vector database for unstructured data indexing)” under DPC-managed workloads.
   - **📄 From HNSW:** ANN indexes like HNSW accelerate nearest-neighbor queries.

6. **Query-time retrieval**
   - **🧠 Engineering knowledge:** Embed the user query, run top-k ANN search, optionally blend with keyword signals, then filter results by permissions.

7. **Governance enforcement**
   - **📄 From the source:** plans for RBAC/ABAC/masking.
   - **🧠 Engineering knowledge:** Must apply access control at retrieval time; otherwise the index becomes a data leak.

8. **Answer generation (if using an LLM)**
   - **🧠 Engineering knowledge:** The retrieval output feeds a generation step (RAG) that synthesizes an answer grounded in retrieved chunks.

### Sequence diagram: query → retrieval → answer

```mermaid
sequenceDiagram
  autonumber
  participant U as User ("agent / employee")
  participant A as App ("Salesforce UI / Agentforce")
  participant R as Retriever ("hybrid search")
  participant V as Vector index ("ANN")
  participant K as Keyword index
  participant G as Governance ("RBAC/ABAC")
  participant L as LLM ("optional")

  U->>A: Ask question
  A->>R: Retrieve(query, user_context)
  R->>G: Evaluate permissions(user_context)
  G-->>R: Allowed scopes/filters
  R->>V: ANN search(query_embedding, filters)
  V-->>R: Top-k chunk_ids + scores
  R->>K: Keyword search(query_text, filters)
  K-->>R: Keyword hits + scores
  R-->>A: Ranked chunks + citations
  A->>L: Generate answer (chunks + question)
  L-->>A: Answer + citations
  A-->>U: Final response
```

## 5. Deep dive — internals

### 5.1 Why chunking is the real “schema” for unstructured data

- **📄 From the source:** chunking is foundational.

- **🧠 Engineering knowledge: chunk design affects**
  - retrieval recall/precision
  - embedding compute cost
  - index size
  - user-perceived latency

- **💭 Practical chunking heuristics**
  - PDFs: split by headings/sections; preserve page numbers.
  - Transcripts: split by speaker turns + timestamps; keep overlap.
  - Add “document_id”, “tenant_id”, “access_level” metadata to every chunk.

### 5.2 Embedding generation at multi-tenant scale (why EMR on EKS shows up)

- **📄 From the source:** They “deploy[ed] models directly on Amazon EMR on EKS within Kubernetes clusters.”
- **📄 From AWS docs:** EMR on EKS runs EMR workloads on Kubernetes via virtual clusters and job submissions, separating EMR control plane from EKS compute.

**🧠 Engineering knowledge: what EMR-on-EKS buys you**
- Run Spark jobs for batch embedding/index builds.
- Use K8s primitives for isolation and autoscaling.
- Avoid managing dedicated EMR clusters per workload; share EKS while maintaining job isolation via namespaces/roles.

**💭 Interpreting “mini-models on every node” (source phrasing)**
- Could mean lightweight embedding/transcription models colocated with worker nodes to reduce network hops, or per-node executors processing tenant partitions independently.
- Exact mechanism is not described publicly; treat as an implementation detail.

### 5.3 Vector similarity search internals (HNSW in plain language)

- **📄 From HNSW paper:** HNSW builds a multi-layer graph where higher layers provide long-range navigation and lower layers provide local refinement.

**🧠 How a query works (conceptually)**
1. Start at an entry point in the top layer.
2. Greedily walk to closer nodes (by vector distance).
3. Drop to the next layer and repeat.
4. At the bottom, explore a neighborhood to collect top-k nearest vectors.

**🧠 Why it’s used**
- Exact kNN is too slow at scale.
- HNSW offers high recall with sublinear search, trading accuracy for speed in a controllable way (via parameters like `efSearch`).

### 5.4 Bridging monolith + microservices: “quality gates”

- **📄 From the source:** The monolith needs “rigorous quality cycle,” microservices want agility; they introduced “sophisticated sets of gates,” then refined to avoid excessive controls and focus on release “holy grails.”

**🧠 Engineering knowledge: what gates usually mean**
- contract tests between core and microservices
- staged rollouts (sandbox → limited tenants → broad)
- versioned APIs and backward compatibility
- explicit release criteria (SLOs, error budgets, security checks)

### 5.5 Governance: access control must be end-to-end

- **📄 From the source:** future goals include RBAC, ABAC, field-level masking; strengthening governance.

**🧠 The subtle problem:** if you embed content and index it, you’ve created *derived data*. You must ensure:
- embeddings don’t leak content across tenants
- retrieval enforces permissions before returning chunks
- caches/index replicas respect the same ACL filters

**💭 Practical patterns**
- Include `tenant_id` as a hard filter key in every index query.
- Store “document ACL” metadata and apply it as a post-filter.
- For high scale, maintain per-tenant partitions or per-tenant namespaces in the vector DB.

## 6. Scaling & performance math

### 6.1 Interpreting “250 trillion transactions weekly”

- **📄 From the source:** “~250 trillion transactions across Data Cloud tenants per week.”

Convert to per-second rate:
- \(250 \times 10^{12} / (7 \times 86{,}400) \approx 413 \times 10^{6}\) transactions/sec.

**🧠 Engineering knowledge:** This number is so large that “transaction” likely includes very fine-grained internal operations (not just external API calls). You should:
- treat it as an **order-of-magnitude** scale marker
- avoid assuming it maps to user QPS

### 6.2 Embedding/index sizing (hypothetical)

Assume:
- **💭** 1 billion chunks stored across tenants.
- **💭** embedding dimension \(d=768\), stored as FP16 (2 bytes).

Raw embedding storage:
- \(1{,}000{,}000{,}000 \times 768 \times 2 \approx 1.5 \text{ TB}\) just for vectors
  - plus metadata, index overhead, replicas, and snapshots (often multiple TB more).

**🧠 Bottlenecks:** index build time, replication bandwidth, and noisy-neighbor queries from hot tenants.

## 7. Design decisions & alternatives

| Decision | Salesforce direction (📄) | Alternatives (🧠) | Tradeoffs |
| --- | --- | --- | --- |
| Compute for models | EMR on EKS in Kubernetes | Dedicated GPU services; serverless batch; managed vector pipelines | EMR-on-EKS fits Spark-style batch; GPU services fit heavy model inference |
| Vector indexing | “vector similarity search” + (Data 360 mentions Milvus) | OpenSearch kNN; pgvector; Pinecone/managed vector DB | Milvus strong at vector workloads; managed services reduce ops but cost/lock-in |
| Retrieval | Chunk + embed + search | Knowledge graph extraction; pure keyword search | Vector retrieval handles semantics; KG gives structured reasoning but harder to build |
| Governance | RBAC/ABAC/masking | Tenant-isolated deployments; per-tenant clusters | Strong governance can avoid per-tenant infra explosion but is harder to get correct |

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
| --- | --- | --- | --- | --- |
| Hot tenant overloads index | Per-tenant QPS spikes; tail latency | Noisy neighbor; broad slowdown | Rate limit tenant; isolate shards | Per-tenant quotas; admission control; partitioning |
| Index rebuild / corruption | Recall drops; errors in query | Wrong/missing results | Rebuild from source chunks | Immutable source-of-truth chunks; periodic validation |
| Embedding model change | Metrics shift; drift in retrieval | Regression in relevance | Pin versions; dual-run | Canary eval; backfill embeddings gradually |
| Permission bug in retrieval | Security alerts; audit failures | Data leakage | Shut off retrieval; incident response | Defense-in-depth: hard tenant filters + ACL checks + tests |
| Pipeline backlog (embedding jobs) | Queue length; lag dashboards | Documents not searchable | Scale compute; prioritize | Backpressure; autoscaling; separate priorities |
| Monolith↔microservice contract break | Integration test failures | Feature outages | Roll back; hotfix | Versioned APIs; contract tests; staged rollouts |

## 9. Critical evaluation

- **Strengths (📄 + 🧠):**
  - **📄 Acknowledges the real challenges:** format diversity, retrieval at scale, and release-process mismatch between ecosystems.
  - **🧠 The described pipeline approach is the right mental model:** chunk→embed→index→retrieve with governance.

- **Gaps (🧠):**
  - The post doesn’t specify: index partitioning strategy, embedding model lifecycle, or how governance is enforced at retrieval time.
  - The scale number (250T/week) is hard to interpret without a definition of “transaction.”

- **Improvements (💭):**
  - Define “transaction” classes and publish separate SLOs (ingest, index build, query).
  - Formalize an embedding/index versioning policy (dual index, backfill, rollback).

## 10. Interview angle (Staff / Principal)

### How to present the design

Pitch it as a multi-tenant unstructured data platform with five pillars:
- **Ingestion** (connectors + uploads)
- **Transformation** (extract/transcribe, chunk, embed)
- **Indexing** (ANN + keyword)
- **Retrieval** (hybrid ranking + permissions)
- **Governance & operations** (RBAC/ABAC/masking, quotas, SLOs)

### Follow-up questions with model answers

- **Q:** Why is “vectorizing” necessary?
  - **A:** It enables semantic retrieval. Keyword search fails for paraphrases and implicit references; embeddings map meaning into a metric space for similarity search.

- **Q:** How do you prevent cross-tenant leakage in vector search?
  - **A:** Hard-filter by tenant at query time (and ideally at index partitioning), enforce ACL filters before returning chunks, and treat indexes/caches as sensitive derived data.

- **Q:** What’s the biggest operational risk?
  - **A:** Governance correctness under caching/indexing plus noisy neighbors from hot tenants. A close second is embedding/index version drift causing silent relevance regressions.

### Common mistakes

- Building an index without a plan for **rebuilds** and **versioning**.
- Assuming storage-level RBAC is enough (ignoring retrieval-time enforcement).
- Over-optimizing ANN parameters without measuring relevance + latency tradeoffs.

## 11. Key insights & reusable patterns

- Unstructured data becomes “queryable” only after you define a **chunk schema** and metadata.
- Embedding/index pipelines need **versioning** like any production API.
- Multi-tenant retrieval systems need **quotas + isolation + hard filters**.
- Governance must apply to **derived data** (embeddings, indexes), not just raw documents.

## 12. Common misconceptions

- **“Vector search is just a database feature.”**
  - **🧠:** It’s a pipeline + lifecycle problem (chunking, embedding versions, index builds, evaluation).

- **“If data is encrypted, retrieval is safe.”**
  - **🧠:** Encryption doesn’t prevent permission bugs. You still need correct access control enforcement at query time.

## 13. Revision cheat sheet

- **Pipeline:** ingest → extract/transcribe → chunk → embed → index → hybrid retrieval.
- **Compute:** EMR on EKS for scalable model/data processing.
- **Indexing:** ANN structures like HNSW for fast similarity search.
- **Governance:** RBAC/ABAC/masking + tenant isolation + quotas.
- **Scale:** 250T “transactions”/week (definition not provided).

## 14. Self-test questions

<details><summary>Why does chunk size matter so much?</summary>
Chunk size affects retrieval relevance and cost. Small chunks increase index size and can lose context; large chunks reduce precision and increase embedding compute. Overlap helps preserve context but increases storage and compute.</details>

<details><summary>What does EMR on EKS enable compared to a traditional EMR cluster?</summary>
EMR on EKS runs EMR/Spark jobs on Kubernetes, improving isolation and sharing of the underlying cluster while separating the EMR control plane. It can simplify multi-tenant job execution and autoscaling in K8s environments.</details>

<details><summary>What’s the minimal safe access-control strategy for vector retrieval?</summary>
Hard-filter by tenant in every retrieval query, enforce document/chunk ACL filtering before returning results, and treat embeddings/indexes/caches as sensitive derived data with the same (or stricter) controls as the source documents.</details>

## References

- Salesforce Engineering Blog — [The Unstructured Data Dilemma: How Data Cloud Handles 250 Trillion Transactions Weekly](https://engineering.salesforce.com/the-unstructured-data-dilemma-how-data-cloud-handles-250-trillion-transactions-weekly/)  
- AWS — [Amazon EMR on EKS documentation](https://docs.aws.amazon.com/emr/latest/EMR-on-EKS-DevelopmentGuide/emr-eks.html)  
- Salesforce Architects — [Data 360 architecture](https://architect.salesforce.com/fundamentals/data-360-architecture)  
- Salesforce Developer Docs — [Create Agentforce search index and retriever](https://developer.salesforce.com/docs/ai/ground-agentforce-on-website/guide/aes-create-search-index-and-retriever.html)  
- Malkov & Yashunin (2016) — [HNSW paper](https://arxiv.org/abs/1603.09320)
