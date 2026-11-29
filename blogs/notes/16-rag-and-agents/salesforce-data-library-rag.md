# Salesforce Agentforce Data Library for RAG (99.99% uptime) — Explained

> **Source:** [Optimizing AI Retrieval: How Agentforce Data Library powers RAG with 99.99% uptime](https://engineering.salesforce.com/optimizing-ai-retrieval-how-agentforce-data-library-powers-rag-with-99-99-uptime/) · Salesforce Engineering · Suban Petrie and Soumya Basu · Mar 10 (year not shown on the page)
> **Related sources used:** [Google SRE availability table](https://sre.google/sre-book/availability-table/) · [BM25 and Beyond (Robertson & Zaragoza, 2009)](https://www.staff.city.ac.uk/~sbrp622/papers/foundations_bm25_review.pdf) · [HNSW paper (Malkov & Yashunin, 2018)](https://doi.org/10.1109/tpami.2018.2889473) · [RRF (Cormack et al., 2009)](https://cormack.uwaterloo.ca/cormacksigir09-rrf) · [RAG retrieval & reranking guidance (Microsoft)](https://learn.microsoft.com/en-us/azure/architecture/ai-ml/guide/rag/rag-information-retrieval)
> **Access notes:** Fully accessible via `WebFetch`. The post provides high-level component names (Data Library, ingestion, hybrid retrieval, reranking, replication, 99.99% uptime) but does **not** disclose concrete index choices (HNSW/IVF/etc.), embedding models, token/chunk sizes, or exact multi-region topology. Internals below are general practice (🧠) or hypothetical (💭) unless stated in the source (📄).
> **Reading time:** ~60–75 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

**📄 From the source:** This Salesforce Engineering post is an “Engineering Energizers” Q&A featuring Lily Xiao (Director of Software Engineering). She explains how her team built and operates **Agentforce Data Library**, a retrieval system used by RAG-powered agents, and what they changed post-GA to improve **latency consistency**, **accuracy**, **multi-org integration**, and **99.99% uptime**.

**📄 Mission and pipeline.** Data Library is described as a full retrieval pipeline: **automated ingestion → normalization → structured indexing → optimized retrieval workflows**, tuned for high precision and low latency. It ingests sources like Salesforce knowledge articles, customer-uploaded files, and external web data.

**📄 Performance improvements after GA.** After GA, they observed inconsistent retrieval latency (some queries fast, others slow under load). They added **distributed tracing** and **API profiling** across the retrieval pipeline and found two main bottlenecks:
- **Redundant Data Cloud queries** coming from retriever selection logic
- **Sequential execution** of retrieval steps that should have run in parallel

They fixed this by optimizing query pre-filtering (remove redundant lookups), restructuring retriever execution to reduce unnecessary fallback dependencies, and refining the scoring model used for retriever prioritization. The goal was more predictable latency and less compute overhead.

**📄 Reducing hallucinations and improving accuracy.** Lily attributes hallucinations largely to **low-confidence retrieval** (the model isn’t grounded in good sources). The team introduced:
- **Confidence-weighted retriever selection**: each retriever produces a confidence score from historical accuracy, document credibility, and contextual relevance, and the agent prioritizes high-confidence outputs.
- **Context-enriched indexing**: embed extra metadata into retrieved docs so the model gets structured context (reducing ambiguity).
- **Stepwise query refinement**: if retrieval confidence is low, rerun an adjusted query iteratively to improve precision.

**📄 Multi-org + CRM integration challenges.** Enterprises have many Salesforce orgs with different permissions and requirements. Two key challenges and solutions:
- **Sandbox parity**: a **metadata replication system** lets sandbox instances inherit retrieval configuration, indexing rules, and security policies from production automatically, enabling realistic testing without manual setup.
- **Cross-org retrieval**: **context-aware retrieval policies** enforce boundaries so retrieval respects auth scopes, data-sharing agreements, and field-level security.

**📄 How they hit 99.99% uptime.** The post describes a distributed retrieval architecture with:
- **Asynchronous processing** so retrieval tasks don’t block other operations
- **Load balancing** across compute nodes
- **Real-time monitoring dashboards** for success rates, latency, failure patterns
- **Automated failover** to redirect traffic to healthy nodes during degradation

**📄 Shipping fast without breaking trust.** The team uses a progressive rollout strategy: internal testing → sandbox deployments → early access via feature flags → GA after benchmarking confirms stability. Security controls include end-to-end encryption at storage and retrieval layers, plus static analysis and manual security review for sensitive changes. They also run benchmarking tests (precision/recall) and rely on observability to catch anomalies quickly.

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| **Agentforce Data Library** | Salesforce’s retrieval platform used to power RAG-style access to enterprise knowledge with high availability. |
| **RAG (Retrieval-Augmented Generation)** | Retrieve relevant knowledge first, then generate responses grounded in that retrieved context. |
| **Ingestion / normalization** | Bringing data from many sources into a consistent representation with metadata for indexing. |
| **Structured indexing** | Building indexes over normalized content to support predictable, low-latency retrieval. |
| **Retriever selection** | Choosing which retrieval strategies to run (or prioritize) for a given query. |
| **Confidence-weighted selection** | Prefer retrieval results from retrievers that are likely to be correct for this query/context. |
| **Context-enriched indexing** | Storing extra structured metadata alongside chunks to reduce ambiguity at generation time. |
| **Stepwise query refinement** | Iteratively adjusting a query when retrieval confidence is low to improve precision/grounding. |
| **Distributed tracing / profiling** | Observability methods to see where latency/compute time is spent across services. |
| **99.99% uptime** | Availability target implying a very small error budget, requiring redundancy and safe degradation. |
| **Multi-org / sandbox** | Enterprise pattern where many Salesforce orgs exist and sandboxes must mirror production configuration safely. |
| **Context-aware retrieval policies** | Rules that enforce security boundaries (scopes, field-level security, sharing agreements) during retrieval. |

## TL;DR (5 bullets max)

- **Agentforce Data Library is a production RAG retrieval platform**: ingestion → chunking → embeddings → indexing → hybrid retrieval → reranking, built to run continuously with **99.99% uptime**. (📄)
- **The hard part of RAG at enterprise scale is not embeddings; it’s operations**: multi-tenancy, strict authorization filtering, index freshness, and predictable tail latency. (🧠)
- **Hybrid retrieval is usually “lexical + vector + fusion”**: BM25 for exact terms/IDs, dense vectors for paraphrase/semantic intent, then fuse and rerank. (🧠 + refs)
- **Reranking is a precision step** that can improve answer quality but adds latency and can hurt if mis-tuned; benchmark on your queries. (📄 + 🧠)
- **99.99% uptime implies a tiny error budget** (~52.6 min/year time-based), so you need layered fallbacks, isolation, and safe degradation. (📄 + ref)

## 1. Prerequisites — concepts you need first

### Chunking

- **What it is**: splitting documents into “retrieval units” (chunks) so retrieval can return small, relevant text instead of entire documents.
- **Why you need it here**: chunking controls recall/precision *and* cost/latency; enterprise RAG lives or dies on predictable tail latency and grounding quality. (🧠)
- **How it works**: choose a chunk size (tokens/words), overlap, and metadata strategy; store each chunk as an indexable unit.
- **Worked example (💭)**: a 2,000-word policy doc → 8 chunks of 250 words with 50-word overlap. Query “refund window” should retrieve the chunk containing “refund window is 30 days”.
- Mini mental model:
  | Choice | Tends to help | Tends to hurt |
  |---|---|---|
  | Smaller chunks | precision | recall (answers spanning chunks), overhead |
  | Larger chunks | recall | precision, prompt bloat |

### Embeddings

- **What it is**: converting text into a vector \(v \in \mathbb{R}^d\) such that semantic similarity corresponds to vector similarity (cosine/dot/L2).
- **Why you need it here**: embeddings enable semantic retrieval (paraphrases), which is critical for natural language enterprise queries. (🧠)
- **How it works**: embed each chunk offline, embed the query online, search nearest neighbors in the vector index.
- **Worked example (💭)**: “reset password” and “forgot my password” map near each other, so retrieval finds the right help article even without exact keyword overlap.
- **Practical note (🧠)**: keep embedding model versioning consistent or you’ll get index/query vector mismatch (“vector drift”).

### Vector index (ANN)

- **What it is**: an approximate nearest neighbor index that finds “good enough” nearest vectors without scanning everything.
- **Why you need it here**: at enterprise scale, brute-force vector scans are too slow/expensive; ANN is what keeps p95/p99 latency sane. (🧠)
- **How it works**: HNSW builds a multi-layer proximity graph and searches down to layer 0 with a beam-like traversal; parameters trade speed for recall. (📄) ([Malkov & Yashunin, 2018](https://doi.org/10.1109/tpami.2018.2889473))
- **Worked example (💭)**: with 100M chunks, ANN can return approximate top-\(k\) in milliseconds by exploring only a tiny subset of nodes.
- **Operational note (🧠)**: replication, warmup, and update/rebuild strategy matter for stable tail latency.

### BM25 (lexical retrieval)

- **What it is**: a classic lexical ranking function that rewards term matches with TF saturation + length normalization. (📄) ([Robertson & Zaragoza, 2009](https://www.staff.city.ac.uk/~sbrp622/papers/foundations_bm25_review.pdf))
- **Why you need it here**: enterprise queries often include IDs, codes, or rare tokens where exact matching beats embeddings. (🧠)
- **How it works**: tokenize query/doc, compute per-term scores, sum and normalize.
- **Worked example (💭)**: “case 0049217 ZEKO” is often better handled lexically than semantically.

### Hybrid retrieval and fusion

- **What it is**: run dense retrieval + lexical retrieval, then combine results (e.g., Reciprocal Rank Fusion). (📄)
- **Why you need it here**: dense and lexical retrievers fail differently; fusion reduces brittleness and improves coverage. (🧠)
- **How it works**: get ranked lists from each retriever, fuse scores \(\sum_r \frac{1}{k + rank_r(d)}\). ([Cormack et al., 2009](https://cormack.uwaterloo.ca/cormacksigir09-rrf))
- **Worked example (💭)**: dense finds paraphrases (“cancel subscription”), lexical catches “SKU-7781”, fusion keeps both strong signals.

### Reranking

- **What it is**: a second-stage model that reorders retrieved candidates to improve precision (often a cross-encoder).
- **Why you need it here**: better precision means better grounding, fewer hallucinations, and smaller prompts—but reranking adds latency. (🧠)
- **How it works**: retrieve top-50 cheaply, rerank to top-8 with a more expensive model using query+chunk pairs. (📄) ([Microsoft RAG retrieval phase](https://learn.microsoft.com/en-us/azure/architecture/ai-ml/guide/rag/rag-information-retrieval))
- **Worked example (💭)**: reranker boosts chunks that directly answer the question over generic policy chunks.

### Availability / SLO

- **What it is**: availability targets (e.g., 99.99%) expressed as an error budget; for services, “request success rate” is usually more meaningful than “time up”. (🧠)
- **Why you need it here**: if retrieval is down or slow, agents either hallucinate or must refuse; retrieval SLOs become product SLOs. (🧠)
- **How it works**: define SLOs (success + latency), monitor error budget burn, and build failover/graceful degradation paths.
- **Worked example (💭)**: 99.99% implies ~52.6 minutes/year time-based unavailability ([Google SRE table](https://sre.google/sre-book/availability-table/)), and with 10M requests/day you can only “lose” ~1,000/day before violating availability (ignoring latency SLOs).

## 2. The problem

### Context and requirements (functional + non-functional)

- 📄 From the source: Agentforce needs retrieval that can serve many customers with high reliability. “Data Library” powers RAG with **99.99% uptime**, and includes ingestion, indexing, hybrid retrieval, reranking, and replication.
- 🧠 Enterprise retrieval requirements:
  - **Multi-tenancy and isolation**: one customer’s corpus must not leak to another.
  - **Authorization-aware retrieval**: retrieval must respect identity and permissions (not just generation time).
  - **Freshness**: knowledge bases and CRM records change continuously.
  - **Predictable tail latency**: retrieval latency spikes cascade into longer agent runs.
  - **High availability**: if retrieval is down, agents either hallucinate or must refuse/ask follow-ups.

### Previous architecture and why it broke

- 🧠 “Naïve RAG” commonly starts as:
  - A single vector DB.
  - One embedding model.
  - Simple top-K by cosine similarity.
  - No tenant isolation beyond “namespace”.
  - Minimal ops: no backfill controls, no replay, no SLO-driven rollouts.
- 🧠 At enterprise scale it breaks via:
  - Index rebuild downtime or long ingestion backlogs.
  - Per-tenant hot partitions and noisy neighbors.
  - Authorization mistakes (the worst failure).
  - Large-context “stuff everything” prompting that bloats cost and worsens accuracy.

### Why the new solution is necessary

- 📄 The source frames Data Library as a production-grade retrieval platform (not “just embeddings”), designed for high uptime and operational resilience.

## 3. The solution at a glance

```mermaid
flowchart LR
  subgraph ING["Ingestion plane"]
    SRC["Sources (docs, KB, CRM, files)"] --> NORM["Normalize + metadata"]
    NORM --> CH["Chunker"]
    CH --> EMB["Embedding service"]
    CH --> LEX["Lexical indexing"]
    EMB --> VEC["Vector indexing"]
    META["Metadata store"] <--> NORM
  end

  subgraph QRY["Query plane"]
    Q["Query text + principal"] --> AUTH["AuthZ prefilter"]
    AUTH --> DENSE["Dense retriever"]
    AUTH --> BM["BM25 retriever"]
    DENSE --> FUSE["Fusion (e.g., RRF)"]
    BM --> FUSE
    FUSE --> RR["Reranker"]
    RR --> TOP["Top-N chunks for LLM"]
  end

  subgraph REL["Reliability plane"]
    REP["Replication (metadata/index)"]
    CACHE["Caches (query, embedding, results)"]
    FB["Fallback modes"]
  end

  ING --> QRY
  ING --> REP
  QRY --> CACHE
  QRY --> FB
```

One-paragraph explanation:

- 📄 From the source: Data Library ingests and indexes enterprise content, supports hybrid retrieval and reranking, and is operated for **99.99% uptime** with replication and reliability mechanisms.
- 🧠 Engineering knowledge: treat retrieval as a **two-plane system**:
  - **Ingestion plane**: produces searchable artifacts (chunks, embeddings, lexical postings).
  - **Query plane**: serves queries under tight SLOs with strict authz + multi-stage ranking.

## 4. How it works — step by step

### Running example (used throughout)

💭 Assumption / hypothetical scenario: A support agent asks:

> “What’s the policy and step-by-step process to enable MFA reset for a Community user, and does it differ for partner portals?”

The answer likely spans:
- KB articles (unstructured docs).
- Configuration guides (unstructured docs).
- Possibly org-specific policy notes (tenant scoped).

### End-to-end flow

1. **Ingestion**
   - 📄 The source describes ingestion into Data Library.
   - 🧠 Pull content from sources (KB, docs, CRM notes).
2. **Normalization + metadata**
   - 🧠 Attach tenant/org IDs, doc type, ACL/permissions, timestamps, language, product area.
3. **Chunking**
   - 📄 The source calls out chunking.
   - 🧠 Split by structure when available (headings/sections) + token limits.
4. **Embeddings**
   - 📄 The source calls out embeddings.
   - 🧠 Compute \(v \in \mathbb{R}^d\) per chunk; store vector + metadata.
5. **Indexing**
   - 📄 The source calls out indexing and hybrid retrieval.
   - 🧠 Build:
     - Lexical inverted index (BM25).
     - Vector ANN index (e.g., HNSW).
6. **Query-time authorization**
   - 🧠 Apply authz filters *before* retrieval ranking to avoid leaking restricted docs via scores/snippets.
7. **Hybrid retrieval**
   - 🧠 Run dense + lexical retrieval, then fuse.
   - 📄 The source mentions hybrid retrieval; fusion method not specified.
8. **Reranking**
   - 📄 The source mentions reranking.
   - 🧠 Apply a cross-encoder or LLM reranker to top candidates, then pick top-N chunks.
9. **Return context**
   - 🧠 Provide chunks + citations/IDs + confidence signals back to the agent runtime.

### Sequence diagram (query plane)

```mermaid
sequenceDiagram
  participant A as Agent runtime
  participant DL as Data Library (query API)
  participant AUTH as AuthZ service
  participant LEX as Lexical index (BM25)
  participant VEC as Vector index (ANN)
  participant RR as Reranker
  participant C as Cache

  A->>DL: retrieve(query, principal)
  DL->>C: lookup cached result
  alt Cache hit
    C-->>DL: cached top-N
  else Cache miss
    DL->>AUTH: compute scope filters
    AUTH-->>DL: filter predicates
    par Dense retrieval
      DL->>VEC: ANN search (filtered)
      VEC-->>DL: top-K_dense
    and Lexical retrieval
      DL->>LEX: BM25 search (filtered)
      LEX-->>DL: top-K_lex
    end
    DL->>DL: fuse rankings (e.g., RRF)
    DL->>RR: rerank top-M
    RR-->>DL: reranked list
    DL->>C: store result
  end
  DL-->>A: top-N chunks + scores + citations
```

## 5. Deep dive — internals

## 5.1 Ingestion plane: correctness and backfill

📄 From the source: Data Library covers ingestion and indexing, and must be reliable.

🧠 In practice you need to answer:
- How do you **detect changes** (polling, webhooks, CDC)?
- How do you handle **re-embeddings** when the embedding model changes?
- How do you prevent **partial updates** where metadata and indexes disagree?

💭 Hypothetical ingestion model (common pattern):

- Write normalized chunks to an append-only log.
- Derive:
  - Lexical postings.
  - Embedding vectors.
  - Index updates.
- Commit with a checkpoint so query plane can serve a consistent view.

### 5.2 Chunking: the “unit of retrieval” problem

📄 Chunking is explicitly mentioned.

🧠 Chunking tradeoffs:

- **Too small**
  - Good precision but poor recall (answer spans multiple chunks).
  - Larger prompt overhead due to stitching.
- **Too large**
  - Good recall but noisy context, worse reranking, higher token cost.

💭 Practical chunking heuristics:

- Prefer **structure-aware chunking** (headers, lists, code blocks).
- Keep chunks within a token budget (e.g., 200–600 tokens) with overlap (e.g., 10–20%).
- Add **metadata prefixes** to each chunk (title, section path, product, version) so lexical retrieval helps.

### 5.3 Embeddings: dimension, cost, and drift

📄 Embeddings are part of Data Library.

🧠 Operational realities:

- **Embedding drift**: changing the model changes the vector space; you must re-embed or keep multiple spaces.
- **Cost**: embedding every doc revision can dominate compute if you don’t dedupe or batch.
- **Security**: embeddings can leak sensitive content if exposed; treat them as protected data.

### 5.4 Lexical retrieval (BM25): why it still matters

📄 From references: BM25 saturates term frequency and normalizes by doc length. ([Robertson & Zaragoza, 2009](https://www.staff.city.ac.uk/~sbrp622/papers/foundations_bm25_review.pdf))

🧠 Why agents need BM25:
- Users paste error codes, IDs, object names, or exact policy terms.
- Dense retrieval can miss rare tokens because they’re downweighted in semantics.

### 5.5 Vector retrieval and HNSW: what you’re trading off

📄 HNSW is multi-layer, graph-based ANN; it supports incremental insertion and tunable recall/speed. ([Malkov & Yashunin, 2018](https://doi.org/10.1109/tpami.2018.2889473))

🧠 Production tradeoffs:

- **Recall vs latency**: parameter \(ef\) (or similar) increases recall but increases time and memory touches.
- **Memory footprint**: graph edges cost memory; HNSW is often memory-heavy.
- **Multi-tenancy**: you can’t let one tenant’s index growth evict everyone else from cache.

### 5.6 Hybrid retrieval + fusion (RRF)

- 📄 RRF formula and \(k=60\) are explicitly described in the original paper. ([Cormack et al., 2009](https://cormack.uwaterloo.ca/cormacksigir09-rrf))
- 🧠 Why fusion helps:
  - Lexical finds exact match chunks.
  - Dense finds paraphrases and semantic neighbors.
  - Fusion hedges both failure modes.

💭 Example with small numbers:

Assume we retrieve 3 candidates from each retriever.

- Dense ranking: \(d_1, d_2, d_3\)
- Lex ranking: \(d_2, d_4, d_1\)

With \(k=60\),

- \(score(d_1)=\frac{1}{61}+\frac{1}{63}\)
- \(score(d_2)=\frac{1}{62}+\frac{1}{61}\)
- \(score(d_3)=\frac{1}{63}\)
- \(score(d_4)=\frac{1}{62}\)

So \(d_2\) rises because it’s strong in both lists, which is often what you want before reranking.

### 5.7 Reranking: precision step (and why it can backfire)

- 📄 Microsoft’s RAG guidance: reranking improves precision, but adds latency; cross-encoders score (query, chunk) pairs jointly and should be benchmarked. ([Microsoft](https://learn.microsoft.com/en-us/azure/architecture/ai-ml/guide/rag/rag-information-retrieval))

🧠 Two common rerankers:
- **Cross-encoder**: accurate but runs per-candidate (expensive).
- **LLM reranker**: flexible but even more expensive and harder to constrain.

💭 Guardrail heuristic:
- Only rerank when initial scores are ambiguous (low margin) or when the question type is high-risk (compliance/security).

### 5.8 “99.99% uptime”: what it forces you to build

- 📄 From the source: 99.99% uptime is a headline property.
- 📄 From SRE: 99.99% corresponds to ~52.6 minutes/year time-based unavailability. ([Google](https://sre.google/sre-book/availability-table/))

🧠 In practice, retrieval services hit 4-nines by combining:

- **Redundancy**: multiple replicas across failure domains.
- **Isolation**: per-tenant quotas and noisy-neighbor protection.
- **Backpressure**: reject load early instead of collapsing.
- **Fallback modes**:
  - Serve from cache.
  - Skip reranking.
  - Reduce top-K.
  - Degrade to lexical-only retrieval.
  - Fail closed for protected content (prefer “I can’t access that” over leaking).

## 6. Scaling & performance math

### 6.1 Downtime budget for 99.99%

Using time-based intuition (📄):

- 99.99% ⇒ 0.01% downtime/year
- Year minutes: 525,600
- Allowed downtime: \(525{,}600 \times 0.0001 = 52.56\) minutes/year (📄, matches Google’s table)

### 6.2 Latency budget: why reranking is dangerous

💭 Hypothetical p95 target for retrieval in an interactive agent:

- AuthZ filtering: 10–50 ms (cacheable)
- Dense ANN: 30–150 ms
- BM25: 20–120 ms
- Fusion: ~1–5 ms
- Rerank top-50 with cross-encoder: 50×(2–10 ms) ⇒ 100–500 ms

So reranking can easily dominate p95. This is why production systems often rerank only top-20 or use smaller rerankers. (🧠)

### 6.3 Throughput math: candidate explosion

If you do:
- Dense top-200 + lexical top-200
- Fuse ⇒ rerank top-200
…then your reranker throughput must scale with query volume, even if the LLM itself is fine.

## 7. Design decisions & alternatives

### 7.1 Index choices (vector)

| Index | Pros | Cons | When to use |
| --- | --- | --- | --- |
| HNSW (graph) | great recall/latency; incremental | memory heavy | latency-sensitive, memory-rich |
| IVF/PQ (inverted + quantization) | compresses vectors; lower memory | tuning complexity; rebuilds | very large corpora, memory-limited |

📄 Only HNSW is referenced here as a common industry baseline; the Salesforce post does not disclose its choice.

### 7.2 Retrieval strategy

| Strategy | Pros | Cons |
| --- | --- | --- |
| Dense-only | simple | misses exact tokens/IDs |
| Lexical-only (BM25) | strong for exact match | weak for paraphrase/semantic |
| Hybrid + fusion | robust | more moving parts; more latency |
| Hybrid + reranking | better precision | latency + cost; needs tuning |

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
| --- | --- | --- | --- | --- |
| Ingestion backlog | lag metrics, queue depth | stale knowledge | scale workers; pause low-priority tenants | capacity planning; backpressure |
| Embedding service outage | error rate spikes | missing vectors; recall drops | serve from prior embeddings; lexical-only | multi-zone deployment; circuit breakers |
| Index inconsistency | canary queries mismatch | wrong results | roll back index version | atomic publish of index snapshots |
| AuthZ bug | security audit alerts | data leak | block service / fail closed | defense-in-depth: filter before + after retrieval |
| Reranker meltdown | p95 latency spike | agents slow/fail | disable reranking dynamically | feature flags; budgets |
| Noisy neighbor | per-tenant latency skew | SLO violations | tenant quotas; isolation | per-tenant rate limits + shard balancing |

Operational best practices (🧠):
- Dual-write + verify during migrations (new embedding model, new index).
- Offline evaluation harness (gold queries + relevance labels).
- “Shadow mode” new retriever/reranker before enabling.

## 9. Critical evaluation

- **What the source communicates well (📄)**
  - RAG reliability is an SRE problem (99.99% uptime).
  - Hybrid retrieval and reranking are first-class concerns.

- **What’s missing (📄)**
  - Exact retrieval stack (index types, embedding/reranker models).
  - Security details: how permissions are enforced across ingestion and query.
  - Concrete SLO definitions (time-based vs request-based).

- **Likely hidden complexity (🧠)**
  - Tenant isolation and authz-aware retrieval dominate engineering effort.
  - The “ingestion plane” is essentially a streaming data platform with strict correctness needs.

## 10. Interview angle (Staff / Principal)

### How to present this design

- Call it what it is: **a multi-tenant information retrieval platform** with SLOs, not “a vector DB”.
- Show the two planes (ingestion vs query) and the reliability plane (fallbacks/replication).
- Emphasize **authz-first retrieval** (security correctness > relevance).

### Follow-up questions with model answers

1. **How do you ensure authz correctness in RAG?**
   - 🧠 Apply authorization filters before retrieval ranking, avoid leaking via snippets/scores, and add post-filter validation. Treat violations as Sev-0.

2. **What do you do when reranking makes p95 worse?**
   - 🧠 Gate reranking by query type/confidence; feature-flag it; degrade dynamically under load; benchmark relevance vs latency.

3. **How do you roll out a new embedding model?**
   - 🧠 Dual-index (old + new), shadow queries for evaluation, then switch with gradual ramp; keep rollback path.

### Common mistakes

- Treating hybrid retrieval as “always better” without evaluation.
- Forgetting that ingestion correctness issues surface as “retrieval bugs”.
- Logging sensitive chunks into tracing pipelines.

## 11. Key insights & reusable patterns

- Retrieval is a pipeline: prefilter → retrieve → fuse → rerank → return.
- Multi-tenancy + authz are not add-ons; they’re the core of enterprise RAG.
- 4-nines uptime pushes you toward safe degradation, not all-or-nothing behavior.

## 12. Common misconceptions

- “Vector search replaces keyword search.”
  - 🧠 In enterprise, lexical retrieval remains essential for IDs/codes and compliance phrasing.
- “Reranking always improves quality.”
  - 📄 + 🧠 It can help, but it adds latency and can hurt if misaligned with your domain; benchmark first.

## 13. Revision cheat sheet

- **BM25**: lexical ranking with tf saturation + length norm.
- **HNSW**: graph ANN; tune recall/latency via ef-style params.
- **RRF**: simple fusion \(\sum \frac{1}{k+rank}\), often \(k=60\).
- **99.99%**: ~52.6 min/year time-based budget; in practice use request success rate SLOs.
- **Ops**: fallbacks (cache/skip rerank/lexical-only), isolation, replication, safe deploys.

## 14. Self-test questions

<details><summary>Why must authorization filtering happen before retrieval ranking?</summary>
Because otherwise restricted documents can influence ranking scores/snippets and leak information even if you later filter the final list; “leak by side channel” is a real risk in enterprise retrieval.</details>

<details><summary>What’s the main reason reranking hurts production latency?</summary>
Rerankers score (query, chunk) pairs per candidate; even “only” reranking top-50 can add hundreds of milliseconds at p95, and it scales with query volume.</details>

<details><summary>What’s a safe degradation path when the vector index is unhealthy?</summary>
Serve from caches when possible; fall back to lexical-only BM25 retrieval; reduce top-K and skip reranking; and fail closed if you can’t enforce security scope.</details>

## ✅ Source coverage map

| Source section / question | What it says (1 line) | Where covered in this note |
|---|---|---|
| Intro (Engineering Energizers) | Q&A featuring Lily Xiao and the Data Library mission | `## 📰 The blog in plain English` |
| Mission | End-to-end pipeline: ingestion, indexing, optimized retrieval workflows | `## 📰 The blog in plain English`, `## 3. The solution at a glance`, `## 4. How it works` |
| Data sources | Knowledge articles, uploaded files, external web data; normalize for structured indexing | `## 📰 The blog in plain English`, `## 5.1 Ingestion plane (sources → chunks → indexes)` |
| Performance optimization | Precomputed vector indices; retriever selection prioritizes high-confidence sources | `## 📰 The blog in plain English`, `## 5.3 Retriever selection + confidence scoring` |
| Multi-modal retrieval | Working on image-based extraction and vector image indexing | `## 📰 The blog in plain English`, `## 5.5 Multimodal retrieval (images)` |
| Post-GA challenge | Inconsistent latency under heavy workloads | `## 📰 The blog in plain English`, `## 8. Failure scenarios & operations` |
| Diagnosis | Distributed tracing + API profiling to find bottlenecks | `## 📰 The blog in plain English`, `## 8. Failure scenarios & operations` |
| Bottlenecks | Redundant Data Cloud queries; sequential steps instead of parallel | `## 📰 The blog in plain English`, `## 5.4 Parallelism and avoiding redundant fetches` |
| Fixes | Optimize pre-filtering, restructure execution, refine scoring/prioritization | `## 📰 The blog in plain English`, `## 5.4 ...`, `## 6. Scaling & performance math` |
| Hallucination reduction | Low-confidence retrieval drives hallucinations | `## 📰 The blog in plain English`, `## 2. The problem` |
| Confidence-weighted selection | Confidence scores based on past accuracy/credibility/relevance | `## 📰 The blog in plain English`, `## 5.3 Retriever selection + confidence scoring` |
| Context-enriched indexing | Embed extra metadata into docs to reduce ambiguity | `## 📰 The blog in plain English`, `## 5.2 Context-enriched indexing` |
| Stepwise refinement | Rerun adjusted query when low confidence | `## 📰 The blog in plain English`, `## 4. How it works — step by step` |
| Multi-org integration | Sandboxes should mirror prod retrieval workflows | `## 📰 The blog in plain English`, `## 5.6 Multi-org + sandbox replication` |
| Metadata replication | Sandboxes inherit config/indexing/security policies automatically | `## 📰 The blog in plain English`, `## 5.6 ...` |
| Cross-org retrieval | Respect org boundaries, scopes, sharing agreements, field-level security | `## 📰 The blog in plain English`, `## 5.7 Authorization + policy enforcement` |
| High availability | Distributed architecture, async processing, load balancing, monitoring, failover | `## 📰 The blog in plain English`, `## 8. Failure scenarios & operations` |
| Shipping safely | Progressive rollout, benchmarking, encryption, security reviews, observability | `## 📰 The blog in plain English`, `## 8. Failure scenarios & operations`, `## 9. Critical evaluation` |

## References

- Salesforce Engineering — “Optimizing AI Retrieval: How Agentforce Data Library powers RAG with 99.99% uptime” · `https://engineering.salesforce.com/optimizing-ai-retrieval-how-agentforce-data-library-powers-rag-with-99-99-uptime/`
- Google SRE Book — “Availability Table” · `https://sre.google/sre-book/availability-table/`
- S. Robertson, H. Zaragoza (2009) — “The Probabilistic Relevance Framework: BM25 and Beyond” · `https://www.staff.city.ac.uk/~sbrp622/papers/foundations_bm25_review.pdf`
- Yu A. Malkov, D. A. Yashunin (2018) — “Efficient and Robust Approximate Nearest Neighbor Search Using Hierarchical Navigable Small World Graphs” · `https://doi.org/10.1109/tpami.2018.2889473`
- Gordon V. Cormack, Charles L. A. Clarke, Stefan Büttcher (SIGIR 2009) — “Reciprocal Rank Fusion…” · `https://cormack.uwaterloo.ca/cormacksigir09-rrf`
- Microsoft Azure Architecture Center — “RAG information retrieval phase” · `https://learn.microsoft.com/en-us/azure/architecture/ai-ml/guide/rag/rag-information-retrieval`

