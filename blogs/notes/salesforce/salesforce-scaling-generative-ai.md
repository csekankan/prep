# Scaling Generative AI at Salesforce (Millions of Users) — Explained

> **Source:** [Scaling Generative AI: How Salesforce Supports Millions of Users Seamlessly](https://engineering.salesforce.com/scaling-generative-ai-how-salesforce-supports-millions-of-users-seamlessly/) · Salesforce Engineering · Dec 02, 2025 (as shown on the page)  
> **Related sources used:**  
> - RAG evaluation dimensions + metrics: [Evaluating Retrieval Augmented Generation — review (2026)](https://link.springer.com/article/10.1007/s42979-026-05134-x)  
> - End-to-end RAG benchmarking + groundedness metrics: [RAGPerf (VLDB)](https://www.vldb.org/pvldb/vol19/p3689-li.pdf)  
> - Practical RAG evaluation guidance: [Azure Architecture Center — RAG LLM evaluation phase](https://learn.microsoft.com/en-us/azure/architecture/ai-ml/guide/rag/rag-llm-evaluation-phase)  
> - Overload control patterns (relevant when scaling): [Load Shedding in Distributed Systems](https://seeitflow.com/core-concepts/core-patterns/load-shedding)  
> **Access notes:** The primary post is **partially accessible** via WebFetch (content appears truncated mid-article). I supplemented with **WebSearch excerpts** from the same URL and the references above for missing internals.  
> **Reading time:** ~65 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

**Who and what.** This Salesforce Engineering post is a short Q&A in the “Engineering Energizers” series. Scott Nyberg interviews **Swapna Kasula**, a Principal Software Engineer who leads the **AI Apps** team within **AI Cloud**. The piece is meant to spotlight the team’s mission and challenges, not to publish a deep infrastructure design with hard numbers.

**What their team builds.** Swapna lists AI-powered apps that show up directly in Salesforce workflows:
- **Service Replies** (help support agents draft consistent responses faster),
- **Service Email** and **knowledge-grounded email responses** (draft emails grounded in knowledge articles),
- **Article recommendations**,
- **Case classification** (route tickets efficiently),
- **Case wrap-up** and **voice wrap-up** (summaries of case work and calls).

**The first technical challenge: RAG retrieval errors.** They explain that their apps use **Retrieval-Augmented Generation (RAG)** [retrieve relevant content and include it in the prompt]. Retrieval sometimes fails and produces irrelevant or low-quality context, which leads to bad answers. Their stated response was:
- use **observability** [instrumentation + dashboards] to detect retrieval errors,
- run **regular evaluations** [repeatable tests] to ensure retrieved content stays accurate and relevant,
- improve matching with “**augmented indexing**” and “**optimized query embeddings**” (the post doesn’t specify exact techniques).

**The second challenge: LLM hallucinations.** They describe hallucinations [plausible but incorrect text] and list mitigations:
- improve retrieval (better evidence reduces hallucination risk),
- apply **task-specific fine-tuning** [adapt the model for a workflow],
- prompt engineering (they mention a “**chain-of-thought approach**”),
- incorporate **real-world user feedback** so models learn from usage patterns,
- **real-time monitoring** to detect and resolve inaccuracies quickly.

**Scaling: “millions of concurrent requests.”** They say a main scalability challenge was managing compute resources at very high concurrency. The strategies they cite are standard platform techniques applied to AI services:
- **autoscaling** to allocate resources based on demand,
- **containerized** deployments managed by **Kubernetes clusters**,
- **geographically distributed regions** for lower latency worldwide,
- **load balancing** across clusters,
- performance dashboards to monitor throughput/latency and find bottlenecks early.

**Shipping quickly without breaking trust/security.** They describe:
- **CI/CD pipelines** for automated deployment checks,
- **incremental rollouts** using **feature flags** (phased releases + fast rollback),
- operational monitoring with **Splunk** and **Grafana** (named explicitly),
- broad testing: **unit**, **integration**, **end-to-end (E2E)**, and **performance** testing.

**Ongoing R&D.** They mention continuing work on:
- indexing/retrieval and **chunking** methodologies,
- using explicit and implicit **feedback signals** (thumbs up/down; accepted/modified/declined) to refine responses, including exploring **reinforcement learning**,
- trying different **re-ranker models** for prioritizing higher-quality responses in edge cases,
- and automation pipelines for testing and evaluation.

**What the post doesn’t give.** No concrete latency, cost, or model/infra numbers are published; it’s intentionally a high-level Q&A about problems (retrieval errors, hallucinations, scaling) and the categories of mitigations used.

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| **Salesforce AI Apps team** | The team described in the source that builds and operates gen-AI features embedded in Salesforce products. |
| **AI Cloud** | Salesforce’s AI org/product area where the AI Apps team is based. |
| **Engineering Energizers** | The Q&A series format of the source post, which shapes the level of detail provided. |
| **Generative AI (gen-AI / GenAI)** | AI that generates content (draft replies, summaries) rather than only predicting a label. |
| **Large Language Model (LLM)** | The model class used to generate natural-language outputs in these apps. |
| **Service Replies** | Example feature: draft suggested replies for support agents. |
| **Service Email** | Example feature area: email drafting/assistance in support workflows. |
| **Knowledge-grounded email responses** | Draft emails that should be grounded in retrieved knowledge content, not fabricated. |
| **Article recommendations** | Suggesting relevant knowledge articles to help resolve cases faster. |
| **Case classification** | Categorizing/routing cases to the right queue/team. |
| **Case wrap-up** | Summarizing a case’s resolution/work to reduce agent toil and improve continuity. |
| **Voice wrap-up** | Summarizing voice interactions (calls) into a usable written artifact. |
| **Retrieval-Augmented Generation (RAG)** | System pattern: retrieve documents/snippets and include them in the prompt to ground the model’s output. |
| **Retrieval error** | When the retrieval stage returns irrelevant/low-quality context, degrading the downstream answer. |
| **Hallucination** | Confident model output that isn’t supported by evidence or truth. |
| **Observability** | Logs/metrics/traces and dashboards used to detect errors and regressions in production pipelines. |
| **Evaluation / evals** | Repeatable tests (offline/online) that track retrieval and answer quality across changes. |
| **Augmented indexing** | Index-time changes intended to improve document matching (the post names the idea, not the exact method). |
| **Query embeddings** | Vector representations of the user query used for semantic retrieval. |
| **Embeddings** | Vectors representing meaning used for similarity search in retrieval. |
| **Vector search** | Nearest-neighbor search over embeddings to fetch semantically relevant chunks. |
| **Chunking** | Splitting documents into retrievable passages; affects recall, relevance, and token budgets. |
| **Re-ranker model** | A model that reorders retrieved candidates to put the best evidence first (helps edge cases). |
| **Prompt engineering** | Prompt design techniques to steer the model (format, constraints, behavior). |
| **Chain-of-thought approach** | Prompting that encourages step-by-step reasoning; useful but handled carefully in enterprise settings. |
| **Task-specific fine-tuning** | Adapting a model for a specific task/workflow using real examples and feedback. |
| **User feedback signals** | Explicit ratings (thumbs up/down) and implicit signals (accepted/modified/declined) used to improve outputs. |
| **Reinforcement learning (RL)** | Using feedback signals to optimize model behavior over time. |
| **Real-time monitoring** | Live monitoring/alerting to catch issues quickly after releases. |
| **Splunk** | Monitoring/logging tool named in the source for tracking app health and anomalies. |
| **Grafana** | Metrics dashboard tool named in the source for tracking throughput/latency trends. |
| **Autoscaling** | Adjusting compute capacity dynamically based on demand. |
| **Containerization** | Packaging services as containers for consistent deployment and scaling. |
| **Kubernetes** | Orchestrator for deploying/scaling microservices, mentioned explicitly in the source. |
| **Microservices** | Modular services approach that helps independent development and reduces cross-impact of changes. |
| **Geographically distributed regions** | Multi-region deployments to reduce latency and improve global reliability. |
| **Load balancing** | Distributing traffic/work across clusters to avoid hotspots and bottlenecks. |
| **Performance dashboards** | Dashboards for throughput/latency used to identify and resolve bottlenecks proactively. |
| **CI/CD** | Automated pipelines for building, testing, and deploying changes. |
| **Feature flags** | Toggles enabling incremental rollout and fast rollback without a full redeploy. |
| **Incremental rollouts** | Gradual releases (small subset first) to reduce blast radius. |
| **Rollback** | Rapidly reverting a change when monitoring detects regressions. |
| **Unit / integration / E2E / performance testing** | Testing layers named in the source to ensure updates don’t break other components. |
| **Recall@k / MRR@k / nDCG** | Rank-aware retrieval metrics referenced later in the note for evaluating retrieval quality. |
| **Groundedness / faithfulness** | Generation-side eval concepts referenced later in the note: whether outputs are supported by retrieved evidence. |
| **RAGPerf** | Related source referenced for end-to-end RAG benchmarking and groundedness metrics. |
| **Azure Architecture Center (RAG evaluation)** | Related source referenced for practical guidance on evaluating RAG systems. |
| **Load shedding** | Related pattern referenced for overload control: shedding work to keep the system stable under spikes. |

## TL;DR (5 bullets max)

- **📄 From the source:** Salesforce’s AI Apps team builds gen-AI apps like **Service Replies, Knowledge-grounded emails, Article recommendations, Case classification, and Case wrap-up**, and focuses on scaling quality + reliability.  
- **📄 From the source:** Two big technical challenges were **RAG retrieval errors** (wrong/irrelevant context) and **LLM hallucinations** (plausible but wrong text).  
- **📄 From the source:** Mitigations included **augmented indexing**, **optimized query embeddings**, **task-specific fine-tuning**, prompt engineering (including “chain-of-thought approach”), and **real-time monitoring + user feedback** loops.  
- **🧠 Engineering knowledge:** At “millions of concurrent requests,” the core system problem becomes **resource governance**: admission control, caching, autoscaling, and multi-region failover — not just model quality.  
- **🧠 Engineering knowledge:** RAG quality must be treated like a production system with **stage-by-stage metrics** (retrieval recall/MRR, groundedness/faithfulness, latency, cost), canary rollouts, and fast rollback.

## 1. Prerequisites — concepts you need first

- **Generative AI app**
  - **🧠 Engineering knowledge:** A product feature that uses an LLM to generate text (reply drafts, summaries, classifications). The system must manage cost, latency, safety, and correctness.

- **RAG (Retrieval-Augmented Generation)**
  - **🧠 Engineering knowledge:** Instead of asking the LLM to “remember everything,” you retrieve relevant documents/snippets and include them in the prompt so the answer is grounded in up-to-date sources.
  - **📄 From related sources:** RAG has two core stages to evaluate: **retrieval** and **generation** (usage of retrieved evidence).

- **Embeddings**
  - **🧠 Engineering knowledge:** A model converts text into vectors; similarity search over those vectors retrieves relevant chunks.

- **Hallucination**
  - **🧠 Engineering knowledge:** The model generates confident text that is not supported by data/evidence. RAG reduces hallucination risk but doesn’t eliminate it.

- **Autoscaling**
  - **🧠 Engineering knowledge:** Dynamically add/remove compute (pods/instances/GPU workers) based on demand (QPS, queue depth, utilization).

## 2. The problem

### Context and requirements

- **📄 From the source:** Salesforce integrates predictive and generative AI across its product suite. These apps must be scalable and reliable for enterprise workflows.

### Key reliability challenges for “enterprise gen-AI”

- **📄 From the source:** RAG retrieval errors lead to irrelevant or low-quality outputs.
- **📄 From the source:** LLM hallucinations undermine trust.
- **📄 From the source:** Scaling to “millions of concurrent requests” requires careful computational resource management.

### Why these are hard (what’s happening under the hood)

- **🧠 Engineering knowledge:** RAG failure can happen at multiple stages:
  - query misunderstanding,
  - embedding mismatch,
  - vector search misses,
  - reranker drops the correct chunk,
  - context assembly truncates the key evidence (token limit),
  - generator ignores evidence or confabulates.
- **🧠 Engineering knowledge:** Under heavy load, LLM systems fail in distinctive ways:
  - queues build quickly (token generation is slow),
  - GPU memory (KV cache) becomes the bottleneck,
  - tail latency explodes if batching is poorly managed,
  - “retry storms” amplify overload.

## 3. The solution at a glance

```mermaid
flowchart TD
  U["User request"] --> GW["API gateway + auth"]
  GW --> ORCH["AI orchestration service"]

  ORCH --> RET["RAG retrieval"]
  RET --> GEN["LLM generation"]
  GEN --> OUT["Response + citations"]

  subgraph Q["Quality + reliability loop"]
    LOG["Trace + logs"] --> EVAL["Offline & online evals"]
    EVAL --> TUNE["Prompt/model/index tuning"]
    TUNE --> DEP["Canary deploy + rollback"]
    DEP --> ORCH
  end
```

**📄 From the source:** Salesforce applies observability, regular evaluation, retrieval improvements (indexing + embeddings), hallucination mitigations (retrieval + fine-tuning + prompting), and production scaling practices (autoscaling, monitoring, release discipline).

## 4. How it works — step by step

### Running example (consistent through the note)

**💭 Assumption / hypothetical:** A support agent opens a case and clicks “Draft reply.” The system must:
- ground the reply in knowledge articles + case history,
- keep latency low enough for an interactive UI,
- avoid hallucinating policy details.

### End-to-end flow

1. **Request arrives and is normalized**
   - **📄 From the source:** These apps are integrated into Salesforce products (Service Replies, etc.).
   - **🧠 Engineering knowledge:** Normalize inputs: user intent, locale, permissions, case metadata.

2. **Retrieve candidate evidence (RAG retrieval)**
   - **📄 From the source:** Retrieval errors were a major challenge; they used observability + evaluations to detect issues.
   - **📄 From the source:** They used “augmented indexing techniques” and “optimized query embeddings.”
   - **🧠 Engineering knowledge:** Typical retrieval pipeline:
     - chunk documents,
     - embed chunks,
     - vector search top-\(k\),
     - optional keyword hybrid search,
     - rerank candidates.

3. **Assemble context and generate**
   - **🧠 Engineering knowledge:** Build a prompt with:
     - system instructions (policy),
     - user question,
     - retrieved passages with citations,
     - output format contract.

4. **Apply hallucination mitigations**
   - **📄 From the source:** They enhanced retrieval, applied task-specific fine-tuning, used prompt engineering including “chain-of-thought approach,” and incorporated user feedback.
   - **🧠 Engineering knowledge:** Practical mitigations include:
     - “answer only from provided context; otherwise say ‘insufficient info’,”
     - citation requirements,
     - post-generation claim checking (LLM-as-judge or rules).

5. **Scale + operate**
   - **📄 From the source:** They used autoscaling to allocate resources based on demand, containerized microservices, Kubernetes orchestration, geo deployment, load balancing, and real-time monitoring.

### Sequence diagram (RAG + evaluation)

```mermaid
sequenceDiagram
  autonumber
  participant UI as Salesforce UI
  participant API as AI API
  participant R as Retriever
  participant V as Vector/keyword index
  participant LLM as LLM service
  participant Obs as Tracing + metrics
  participant Eval as Evaluation pipeline

  UI->>API: Draft reply request
  API->>R: Build query + permissions
  R->>V: Search top-k candidates
  V-->>R: Chunks + scores
  R-->>API: Context bundle (ranked)
  API->>LLM: Prompt(context + instructions)
  LLM-->>API: Draft + citations
  API-->>UI: Response
  API-->>Obs: Trace (retrieval + generation metadata)
  Obs-->>Eval: Sample logs for eval / regression tests
```

## 5. Deep dive — internals

## 5.1 Retrieval errors: what they are and how to diagnose them

**📄 From the source:** Retrieval errors caused irrelevant or low-quality outputs; they used observability and regular evaluations to ensure retrieved content remained accurate and contextually relevant.

**🧠 Engineering knowledge: common retrieval failure modes**
- **Retrieval miss:** the correct chunk isn’t in top-\(k\).
- **Rerank drop:** the right chunk is retrieved but pushed down/out.
- **Context drop:** correct chunk is retrieved but truncated (token budget).
- **Permission miss:** the right chunk exists but is filtered incorrectly by ACL rules.

**📄 From related sources:** Retrieval quality is commonly measured by rank-aware metrics like **Recall@k** and **MRR@k**, and generation quality by groundedness/faithfulness (claims supported by context).

## 5.2 “Augmented indexing” and “optimized query embeddings” (what that usually means)

**📄 From the source:** They leveraged augmented indexing and optimized query embeddings to improve document matching.

**🧠 Engineering knowledge: plausible techniques (not Salesforce-specific)**
- **Index-time augmentation**
  - add synonyms and domain terms,
  - add structured fields (product, region, policy version),
  - multi-vector representations (title embedding + body embedding).
- **Query-time embedding optimization**
  - prompt/transform the query into a “retrieval query” (short, keyword-like),
  - use a domain-tuned embedding model,
  - apply query expansion (add product names, error codes).

**Important:** The post doesn’t specify which techniques were used; treat the above as general patterns.

## 5.3 Hallucination mitigations: retrieval + fine-tuning + prompting + feedback

**📄 From the source:** Salesforce mitigated hallucinations by:
- enhancing retrieval,
- task-specific fine-tuning,
- prompt engineering (chain-of-thought approach),
- incorporating real-world user feedback,
- real-time monitoring for quick detection and resolution.

**🧠 Engineering knowledge: how these interact**
- Better retrieval reduces hallucinations by supplying evidence.
- Fine-tuning can help the model:
  - follow instructions (e.g., “cite sources”),
  - refuse when evidence is missing,
  - use enterprise tone and templates.
- Prompting can enforce:
  - structured outputs (JSON),
  - citations,
  - refusal behavior.
- Feedback provides the “long tail”: what users actually find wrong in production.

**Caution:** “Chain-of-thought approach” can mean different things (internal reasoning prompts vs prompting for step-by-step explanation). For enterprise apps, you often want the model to reason internally but expose only a concise explanation to users for privacy and prompt-injection resistance.

## 5.4 Scaling “millions of concurrent requests”: what matters most

**📄 From the source:** Autoscaling + Kubernetes + microservices + geo deployment + load balancing + monitoring.

**🧠 Engineering knowledge: key scaling constraints**
- **LLM inference throughput**: tokens/sec per GPU is finite; concurrency eats KV cache memory.
- **Tail latency**: batching helps throughput but can hurt p99 if queues are long.
- **Cost**: LLM cost scales roughly with total tokens (prompt + completion), not just request count.
- **Isolation**: one tenant’s giant prompts shouldn’t OOM shared GPUs.

**🧠 Engineering knowledge: typical architecture knobs**
- request admission control (rate limiting, load shedding),
- prompt size caps and truncation strategies,
- caching (prompt/result cache, embedding cache, retrieval cache),
- model routing (small model vs large model; fallback models),
- multi-region active/active or active/passive.

## 5.5 Evaluation as a first-class production system

**📄 From the source:** They automated testing & evaluation and used real-time monitoring.

**📄 From related sources:** RAG should be evaluated at both retrieval and generation stages:
- retrieval: Recall@k, MRR@k, nDCG
- generation: correctness, groundedness/faithfulness, citation quality

**🧠 Engineering knowledge: minimum viable eval pipeline**
- curated dataset of real user questions (with permissions considered),
- offline regression checks for:
  - retrieval quality,
  - groundedness,
  - latency and cost,
- online canaries / shadow traffic:
  - compare answers, citations, latency,
  - roll back fast if quality regresses.

## 6. Scaling & performance math

### 6.1 Turning “millions of concurrent” into capacity planning

**📄 From the source:** “Millions of concurrent requests” (no exact QPS/tokens numbers given).

**💭 Assumption / hypothetical:** Suppose peak is 50k requests/sec across all gen-AI apps, and each request uses:
- 2,000 prompt tokens
- 300 completion tokens

Total tokens/sec:
\[
50{,}000 \cdot (2{,}000 + 300) = 115{,}000{,}000 \text{ tokens/sec}
\]

That number is intentionally illustrative; real systems reduce this dramatically via:
- smaller prompts (aggressive chunking + compression),
- caching and retrieval tuning,
- routing simple tasks to smaller/faster models.

### 6.2 Identify the real bottleneck

**🧠 Engineering knowledge:**
- If you’re GPU-bound: tokens/sec per GPU is the limiting factor; optimize batching, KV cache reuse, quantization.
- If you’re retrieval-bound: vector DB p99 dominates; optimize ANN index, caching, and top-k.
- If you’re orchestration-bound: too many microservice hops; reduce network round-trips and payload sizes.

### 6.3 10× / 100× scaling

- **10× more traffic**
  - Admission control becomes mandatory.
  - Multi-region scaling plus caching is critical.

- **100× more documents**
  - Retrieval quality can degrade without index/version management.
  - You need index rollbacks, shadow indexing, and careful chunking strategies.

## 7. Design decisions & alternatives

| Choice | Why it works | Alternatives | Tradeoffs |
|---|---|---|---|
| RAG for grounding | reduces hallucinations, keeps answers current | fine-tuning only | RAG adds latency + pipeline complexity |
| Autoscaling + Kubernetes | handles demand fluctuations | fixed capacity | autoscaling can thrash without good signals |
| Task-specific fine-tuning | improves instruction following / templates | prompt-only | fine-tuning adds training/eval/rollout overhead |
| Real-time monitoring + evals | catches regressions fast | manual QA | requires strong telemetry + privacy controls |

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| Retrieval miss | low Recall@k; user “wrong answer” feedback | hallucinations/irrelevance | adjust embeddings/index; rerank | evaluate retrieval separately; monitor empty/low-score retrieval |
| Context truncation | high “unsupported claims” | wrong answer despite correct docs | shrink context; better chunking | token budgeting; chunk prioritization |
| Prompt injection in retrieved docs | security reviews; anomalous outputs | unsafe/incorrect behavior | sanitize + ignore instructions-in-docs | strict system prompts; allowlist citations |
| GPU OOM / KV cache exhaustion | infra metrics; crash loops | elevated errors/latency | shed load; restart pods | prompt caps; per-tenant limits; model routing |
| Autoscaler thrash | oscillating replica counts | p99 spikes | tune HPA signals | smooth signals; cooldown windows |
| Index version regression | eval deltas; canary failures | quality drop | roll back index alias | shadow traffic; staged rollouts |

## 9. Critical evaluation

- **Strengths**
  - **📄:** Explicitly calls out the real problems: retrieval errors and hallucinations.
  - **📄:** Treats scaling as an engineering discipline: autoscaling, monitoring, automated evaluation.

- **Weaknesses / missing details**
  - **📄:** The post is high-level; it doesn’t specify model choices, GPU strategy, vector DB architecture, or concrete latency/cost numbers.
  - **🧠:** Without concrete “budgets” (max prompt tokens, max p95 latency), teams often regress over time as features accumulate.

- **Improvements (generic)**
  - **🧠:** Publish internal SLOs per stage (retrieval p95, generation p95, groundedness score) and gate deploys on them.

## 10. Interview angle (Staff / Principal)

### How to present this design in an interview

- Describe the system as two coupled products:
  - a **RAG pipeline** (quality),
  - an **inference platform** (scaling + reliability).
- Show how telemetry + evals form a feedback loop that keeps quality stable during scaling.

### Follow-up questions with model answers

- **Q: What’s the first metric you’d add to debug “bad RAG answers”?**  
  **A:** Split metrics by stage: retrieval Recall@k/MRR@k and generation groundedness/faithfulness. Without stage separation you won’t know where the bug is.

- **Q: How do you reduce hallucinations without increasing cost too much?**  
  **A:** Improve retrieval precision/recall and enforce “answer only from context.” Use smaller models for simple tasks; fine-tune for instruction following; add citation checks.

- **Q: What breaks first at huge concurrency?**  
  **A:** Usually GPU memory (KV cache) and queueing tail latency. You need admission control, prompt caps, caching, and model routing.

### Common mistakes

- Treating RAG as “just vector search” without evaluation.
- Ignoring prompt token budgets until costs explode.
- No fast rollback for index/model/prompt changes.

## 11. Key insights & reusable patterns

- **RAG + eval + observability** is the backbone of trustworthy gen-AI in enterprises.
- Scaling gen-AI is mostly about **governance** (limits, admission control, caching, rollouts).
- Separate “quality incidents” (hallucinations, retrieval misses) from “platform incidents” (timeouts, OOM).

## 12. Common misconceptions

- “If we add RAG, hallucinations go away.”  
  **🧠:** RAG reduces risk, but retrieval can fail and the generator can still ignore evidence.

- “Autoscaling solves scaling.”  
  **🧠:** Autoscaling helps, but you still need good signals, cooldowns, and admission control to handle spikes gracefully.

## 13. Revision cheat sheet

- **Main problems:** retrieval errors + hallucinations + massive scale.
- **Main mitigations:** augmented indexing + better embeddings + fine-tuning + prompting + feedback + monitoring.
- **Production discipline:** stage-by-stage evaluation, canaries, rollback, autoscaling, load shedding.

## 14. Self-test questions

Q1: In a RAG pipeline, why is it critical to evaluate retrieval and generation separately?
<details><summary>Answer</summary>
Because a bad answer can be caused by missing/irrelevant context (retrieval failure) or by the model not using correct context (generation failure). Fixes are different.
</details>

Q2: What is a common reason scaling gen-AI systems have p99 latency spikes?
<details><summary>Answer</summary>
Queueing under bursty load and GPU contention (especially KV cache memory). If you don’t control concurrency, tail latency grows superlinearly.
</details>

Q3: Name two low-cost ways to reduce hallucinations.
<details><summary>Answer</summary>
Improve retrieval precision/recall (better embeddings + indexing), and enforce “answer only from provided context; otherwise refuse,” ideally with citation requirements.
</details>

Q4: Why can “more context” sometimes make answers worse?
<details><summary>Answer</summary>
Irrelevant context can distract the model and bury the crucial evidence; it also increases prompt tokens, cost, and latency. Retrieval should optimize relevance, not just volume.
</details>

## References

- Salesforce Engineering: [Scaling Generative AI: How Salesforce Supports Millions of Users Seamlessly](https://engineering.salesforce.com/scaling-generative-ai-how-salesforce-supports-millions-of-users-seamlessly/)  
- Springer (2026): [Evaluating Retrieval Augmented Generation — review](https://link.springer.com/article/10.1007/s42979-026-05134-x)  
- VLDB: [RAGPerf](https://www.vldb.org/pvldb/vol19/p3689-li.pdf)  
- Microsoft Learn: [RAG LLM evaluation phase](https://learn.microsoft.com/en-us/azure/architecture/ai-ml/guide/rag/rag-llm-evaluation-phase)  
- See It Flow: [Load Shedding in Distributed Systems](https://seeitflow.com/core-concepts/core-patterns/load-shedding)
