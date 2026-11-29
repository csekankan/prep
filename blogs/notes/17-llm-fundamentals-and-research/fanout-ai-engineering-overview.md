# Fanout AI Engineering course overview — Explained

> **Source:** [AI Engineering Course: RAG, LLM Internals, Agents — Fanout](https://fanout.sh/ai-engineering/overview) · Fanout · n.d.  
> **Related sources used:** [Model Context Protocol (MCP) spec — basic overview](https://modelcontextprotocol.io/specification/2026-07-28/basic/index) · [JSON Schema Draft 2020-12](https://json-schema.org/draft/2020-12/) · [Attention Is All You Need](https://arxiv.org/abs/1706.03762) · [RAG (Lewis et al., 2020)](https://arxiv.org/abs/2005.11401) · [FAISS](https://arxiv.org/abs/1702.08734) · [HNSW](https://arxiv.org/abs/1603.09320) · [FlashAttention](https://arxiv.org/abs/2205.14135) · [vLLM / PagedAttention](https://arxiv.org/abs/2309.06180) · [ReAct](https://arxiv.org/abs/2210.03629) · [Chain-of-Thought](https://arxiv.org/abs/2201.11903) · [Tree of Thoughts](https://arxiv.org/abs/2305.10601)  
> **Access notes:** The Fanout overview page is publicly accessible and lists modules + lesson titles. Most individual lessons are gated video; the public pages typically show only a short summary / “Key ideas”. This note treats the module/lesson list as **📄 From the source**, and supplies missing implementation depth as **🧠 Engineering knowledge** from primary papers/docs above.  
> **Reading time:** ~60–75 min · **Level:** Beginner → Intermediate (with Staff/Principal production framing)

## 📰 The blog in plain English (read this instead of the original)

**📄 From the source (public overview page):** Fanout presents “AI Engineering” as a curriculum for building production AI applications. The publicly accessible overview page is mostly a **table-of-contents**: it lists the major modules (from fundamentals to agents and production readiness) and positions the course as a practical guide for engineers.

**📄 Access limitation:** The full lesson pages are mostly gated behind `learn.fanout.ai`. This note therefore:
- fully covers every point on the **public overview** page, and
- **🧠 supplements** the gated material using well-known primary papers and docs that the curriculum commonly relies on (and that this note cites explicitly).

**📄 What the public overview emphasizes:**
- The curriculum is end-to-end: foundations (Transformers) → retrieval (RAG) → agents/tool use → evaluation → deployment/operations.
- The goal is “AI engineering”: not only prompts/models, but also **systems concerns** (latency, reliability, security, observability, cost).

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| **AI engineering** | Building production AI systems, combining models with data, retrieval, tools, evaluation, and operations. |
| **Transformer** | The dominant neural architecture for LLMs, based on self-attention. |
| **Attention** | Mechanism that mixes token representations using similarity scores between queries and keys. |
| **RAG** | Retrieve relevant knowledge before generation to improve factual grounding. |
| **Embedding** | Vector representation of text used for similarity search. |
| **Vector database / ANN** | Data structure for approximate nearest neighbor search over embeddings at scale. |
| **Agent** | A loop that chooses actions (tool calls), observes results, and iterates to completion. |
| **Tool calling** | Structured invocation of external functions/APIs by an LLM runtime. |
| **Evaluation (evals)** | Measuring quality (accuracy, helpfulness, safety) and catching regressions. |
| **Observability** | Tracing/metrics/logs needed to debug and operate AI pipelines in production. |

## TL;DR (5 bullets max)

- 📄 From the source: The course is organized into **9 modules** spanning embeddings/retrieval, LLM foundations/internals, Transformer mechanics/optimizations, model tradeoffs, reasoning, and agents/MCP.
- 🧠 Engineering knowledge: The “map” is essentially a **full production pipeline**: data → embeddings → vector search → RAG → model serving internals → optimization → reasoning (test-time compute) → agents/tools (MCP).
- 🧠 Engineering knowledge: For Staff/Principal readiness, the hidden work is less “prompt craft” and more **latency/cost math, failure modes, evals, and security** across the whole pipeline.
- 🧠 Engineering knowledge: Use one running project through all modules (below) so every concept has a concrete “why”.
- 🧠 Engineering knowledge: Suggested study order depends on goals, but a strong default is **02 → 03 → 01 → 04 → 05 → 06 → 07 → 08 → 09** (build intuition fast, then go deep where it matters in production).

## 1. Prerequisites — concepts you need first

### Token

- **What it is**: a token is a unit the model processes (subword piece, byte-pair unit, etc.).
- **Why you need it here**: in production, **latency and cost** scale with total tokens processed: prompt tokens (prefill) + generated tokens (decode). (🧠)
- **How it works (high level)**: the tokenizer maps text → token IDs; the model runs attention/MLP layers over those IDs.
- **Worked example (💭)**: if a request uses 2,000 input tokens and generates 300 output tokens, you pay for ~2,300 tokens. If you add 5 retrieved docs and double context length, cost and latency can roughly double too (depending on batching/attention optimizations).

### Embedding

- **What it is**: a learned vector representation (e.g., \(d=768\)) where semantic similarity corresponds to geometric closeness (cosine/dot product).
- **Why you need it here**: embeddings are the core primitive behind RAG retrieval and semantic search in most AI engineering stacks. (🧠)
- **How it works**: embed chunks offline, embed query online, compare vectors.
- **Worked example (💭)**: “reset password” and “forgot password” embed near each other, so retrieval can find the right help doc even if the keywords differ.

### Vector index (ANN)

- **What it is**: approximate nearest neighbor search structures (e.g., IVF, HNSW) that trade exactness for speed/memory.
- **Why you need it here**: without ANN, large embedding corpora become too slow/expensive to search at interactive latencies. (🧠)
- **How it works**: the index narrows candidate search and avoids scanning every vector; parameters trade recall for speed.
- **Worked example (💭)**: with 50M chunks, brute-force cosine scans are impractical; ANN returns approximate top-\(k\) in milliseconds.

### RAG (retrieval-augmented generation)

- **What it is**: retrieve relevant documents first, then condition generation on those documents to improve grounding.
- **Why you need it here**: enterprise apps need private, up-to-date knowledge and auditable grounding; RAG is the standard baseline before fine-tuning. (🧠)
- **How it works**: query → retrieve → (optional) rerank → prompt with context → generate.
- **Worked example (💭)**: “What is our PTO policy?” retrieves the HR policy doc and answers using those excerpts, reducing hallucinations.

### KV cache

- **What it is**: in decoder-only Transformers, keys/values for prior tokens are cached so later tokens don’t recompute attention over the entire prefix each step.
- **Why you need it here**: KV cache size and management often dominate memory usage and throughput when serving long-context agents. (🧠)
- **How it works**: prefill computes K/V for the prompt; decoding appends new K/V per generated token.
- **Worked example (💭)**: if you generate 500 tokens, you append 500 steps of K/V; longer contexts and higher concurrency increase KV memory pressure.

### Tool calling / agent loop

- **What it is**: the model proposes actions (tool calls), the runtime executes them, and tool results feed back into the model until a terminal answer.
- **Why you need it here**: “AI engineering” includes safe side effects and workflow orchestration, which require tool policies, idempotency, and observability. (🧠)
- **How it works**: model → tool → observation → model (repeat) with step/time budgets.
- **Worked example (💭)**: an agent might call `search_docs`, then `create_ticket`, then `post_slack_update` before answering the user.

## 2. The problem

- **Context and requirements (functional + non-functional)**  
  📄 From the source: The curriculum spans RAG, LLM internals, and agents, implying the goal is to make an engineer capable of building end-to-end LLM systems rather than isolated prompts.  
  🧠 Engineering knowledge: In production, your system must satisfy:
  - **Correctness/groundedness**: answers should cite and follow retrieved sources.
  - **Latency**: interactive p95/p99.
  - **Cost**: tokens/sec, GPU utilization, tool calls, retrieval load.
  - **Reliability**: timeouts, retries, degraded modes.
  - **Security**: prompt injection, data exfiltration, tool abuse.
  - **Maintainability**: evaluation harnesses, regression testing, observability.

- **Previous architecture and why it broke**  
  🧠 Engineering knowledge: Teams often start with “LLM in a box” (single prompt, no retrieval, no tools). This breaks when:
  - the model lacks private knowledge,
  - answers must be auditable,
  - latency/cost explode with long context,
  - tools must be called safely and reliably.

- **Why a roadmap is necessary**  
  🧠 Engineering knowledge: Each layer has its own failure modes. Without a map, teams “optimize prompts” while the real bottleneck is usually **data + retrieval + serving + tool safety**.

## 3. The solution at a glance

### The “AI engineering map” as a system

```mermaid
flowchart LR
  subgraph M2["02 Embeddings & retrieval"]
    D["Docs & data"] --> CH["Chunking + cleaning"]
    CH --> EMB["Embedding model"]
    EMB --> IDX["Vector index (HNSW/IVF)"]
    Q["User query"] --> QEMB["Query embedding"]
    QEMB --> RET["Top-k retrieval"]
    IDX --> RET
  end

  subgraph M3["03 LLM foundations"]
    LLM["LLM call\n(prefill + decode)"]
    TOK["Tokenization + sampling"]
  end

  subgraph M1["01 Map + stack"]
    SYS["System boundary:\nUI ↔ API ↔ services"]
  end

  subgraph M4_M7["04–07 Internals → optimizations → tradeoffs"]
    KV["KV cache"] --> OPT["FlashAttention / PagedAttention / quantization"]
    OPT --> TRADE["Accuracy ↔ cost ↔ latency ↔ risk"]
  end

  subgraph M8["08 Reasoning & verification"]
    COT["CoT / self-consistency"]
    TOT["Tree/search at inference"]
    VER["Verifiers / checks"]
  end

  subgraph M9["09 MCP & agents"]
    TOOLS["Tools (APIs)"]
    MCP["MCP server(s)"]
    LOOP["Agent loop"]
  end

  RET --> LLM
  SYS --> RET
  LLM --> TOK
  LLM --> COT
  COT --> VER
  VER --> LOOP
  LOOP --> TOOLS
  MCP --> TOOLS
  LOOP --> LLM
  KV --> LLM
```

🧠 Engineering knowledge: This diagram is the core “roadmap”: retrieval feeds the LLM; LLM internals/optimizations determine latency/cost; reasoning/verification improves quality; agent/tool integration makes the system act; MCP standardizes tool/context connectivity.

## 4. How it works — step by step

### Running example (one project for the whole course)

💭 Assumption / hypothetical: You are building an internal **“Support Copilot”** for an enterprise:

- It answers questions about **policies** (PDFs), **incident postmortems**, and **runbooks**.
- It can **open a ticket** and **page on-call** via tools, but only with explicit user approval.
- It must be **fast** (<2s p95 for most queries), **cheap**, and **auditable**.

### End-to-end flow

1. 🧠 Engineering knowledge: Ingest docs → chunk → embed → index (Module 02).
2. 🧠 Engineering knowledge: At query time: embed query → vector search → return top-k chunks (Module 02).
3. 🧠 Engineering knowledge: Compose an LLM prompt with retrieved chunks + instructions (Module 03 / 01).
4. 🧠 Engineering knowledge: The model generates an answer (Module 03), whose performance depends on internals like attention + KV cache (Module 04) and optimizations (Module 06/07).
5. 🧠 Engineering knowledge: For hard questions, add a verification strategy (CoT/self-consistency/ToT) and checks (Module 08).
6. 🧠 Engineering knowledge: If action is needed, the model proposes a tool call; the runtime validates, executes, and returns tool results (Module 09).

```mermaid
sequenceDiagram
  participant U as User
  participant API as Copilot API
  participant VS as Vector DB
  participant LLM as LLM
  participant TO as Tools (ticket/pager)

  U->>API: Why did service X page last night?
  API->>VS: search(query_embedding, k=8)
  VS-->>API: top-k chunks (postmortem/runbook)
  API->>LLM: prompt(instructions + chunks)
  LLM-->>API: draft answer (+ optional tool_call)
  API->>API: validate citations / policies
  alt needs action
    API-->>U: Proposed action: create ticket
    U->>API: Approve
    API->>TO: create_ticket(...)
    TO-->>API: ticket_id
    API->>LLM: tool_result(ticket_id)
    LLM-->>U: final answer + ticket link
  else no action
    API-->>U: final answer with citations
  end
```

## 5. Deep dive — internals

### 5.1 📄 From the source: the 9 modules and lessons

In simple terms: Fanout’s public overview is mainly a curriculum map. It says “AI engineering” spans fundamentals, retrieval, agents, evaluation, and production—so you should expect to build *systems*, not just prompts.

**Visual (📄 + 🧠): curriculum map at a glance**

| Module | Theme | Why it matters in production (🧠) |
|---|---|---|
| 01 Start here | What AI engineering is, stack, end-to-end model call | Gives the mental model for where latency/cost/safety issues arise |
| 02 Embeddings & retrieval | Vectors, storage, compression, search/indexing | Retrieval is the grounding + latency bottleneck for most apps |
| 03 LLM foundations | What LLMs do, how they learn/generate, RAG | Prevents “prompt-only” thinking, connects to failure modes |
| 04 LLM internals | Attention, Transformers, KV cache | Explains why long context is expensive and how to optimize serving |
| 05 Data | Data quality, labeling, feedback loops | Data is the durable lever behind quality improvements |
| 06 Evaluation | Evals, metrics, regression tests | Keeps quality stable as prompts/models/tools change |
| 07 Agents & tools | Tool use, workflows, planning | Side effects require guardrails and observability |
| 08 Production | Deployment, monitoring, cost | Turns demos into reliable services |
| 09 Capstone | Integrate concepts | Forces an end-to-end build and tradeoff thinking |

📄 From the source: Fanout lists the curriculum as 9 modules with lesson titles and video durations:

- **01 Start here: the AI engineering map (3 lessons)**  
  - 01.01 What AI engineering is  
  - 01.02 The AI engineering stack  
  - 01.03 One model call, end to end

- **02 Embeddings and retrieval (9 lessons)**  
  - 02.01 From data to vectors  
  - 02.02 Vector embeddings and semantic space  
  - 02.03 Matching storage to your workload  
  - 02.04 Vector compression  
  - 02.05 Compression and quantization  
  - 02.06 Vector search  
  - 02.07 Indexing techniques that make vector search scale  
  - 02.08 Search execution from query to result  
  - 02.09 Inside a vector database

- **03 LLM foundations (5 lessons)**  
  - 03.01 What a large language model does  
  - 03.02 How LLMs learn and generate text  
  - 03.03 LLM text generation  
  - 03.04 Making a model useful  
  - 03.05 Retrieval-augmented generation

- **04 LLM internals (5 lessons)**  
  - 04.01 Positional embeddings  
  - 04.02 Attention  
  - 04.03 Transformer architecture  
  - 04.04 KV Cache  
  - 04.05 What attention changes

- **05 Transformer walkthrough (3 lessons)**  
  - 05.01 Masked attention  
  - 05.02 Multi-head attention  
  - 05.03 Trace the shapes through a transformer

- **06 LLM optimizations (4 lessons)**  
  - 06.01 Paged attention  
  - 06.02 Mixture of experts  
  - 06.03 FlashAttention  
  - 06.04 Work through a KV-cache allocation

- **07 Model tradeoffs (5 lessons)**  
  - 07.01 Quantization  
  - 07.02 Sparse attention  
  - 07.03 Teaching a smaller model  
  - 07.04 Speculative decoding  
  - 07.05 Match the optimization to the bottleneck

- **08 Reasoning and verification (5 lessons)**  
  - 08.01 Reasoning models with human feedback  
  - 08.02 Chain of thought  
  - 08.03 Tool usage in LLMs  
  - 08.04 Tree of thought  
  - 08.05 Diagnose four reasoning failures

- **09 MCP and agents (4 lessons)**  
  - 09.01 Context engineering  
  - 09.02 The agent loop  
  - 09.03 Model Context Protocol  
  - 09.04 Build an agent plan you can check

### 5.2 Module-by-module: what you should be able to do afterwards (and why it matters)

#### 01 Start here: the AI engineering map

🧠 Engineering knowledge: This module is about **systems thinking**. If you can’t draw the boundaries (where data comes from, how it’s stored, where latency comes from, how tools are executed), you can’t operate the system.

What “good” looks like for our running example:
- You can diagram the Support Copilot pipeline and identify where you need: caching, evals, policy checks, and fallback paths.

#### 02 Embeddings and retrieval

🧠 Engineering knowledge: This is the “data plane” for RAG and memory.

Key concepts you should internalize:
- **Chunking** (document → passages) is *part of the model*. Bad chunking kills retrieval recall.
- **Similarity**: dot product / cosine; beware vector normalization.
- **ANN indexes**:
  - IVF-like: coarse quantization then refine.
  - HNSW: graph navigation; high recall with memory cost.
- **Compression/quantization**:
  - product quantization (PQ) to store vectors compactly,
  - quantized embeddings to reduce RAM and improve cache locality.

Concrete skill for Staff/Principal:
- You can pick an index based on workload: \(QPS\), memory, update rate, recall target, multi-tenancy, and cost.

#### 03 LLM foundations

🧠 Engineering knowledge: You need the mental model of what happens inside “one model call”:
- **Prefill**: process the entire prompt once; cost roughly scales with prompt length.
- **Decode**: generate one token at a time; each step attends to the prefix using KV cache.
- **Sampling**: temperature, top-k/top-p; affects diversity and error rates.

RAG connection:
- Retrieved tokens increase prefill cost; quality requires fewer hallucinations but costs more.

#### 04 LLM internals

🧠 Engineering knowledge: This is where latency and capability come from:
- positional encodings (RoPE vs absolute),
- attention (why \(O(L^2)\) hurts),
- KV cache (why decode latency grows with context).

Production connection:
- Many incidents are “GPU OOM because KV cache grew” or “p99 latency because context got too large.”

#### 05 Transformer walkthrough

🧠 Engineering knowledge: This module makes the internals executable in your head:
- masked attention (causal),
- multi-head attention (multiple “views”),
- shapes (batch, heads, sequence length, hidden dim).

Why Staff/Principal cares:
- Without shape fluency, you can’t reason about memory, bandwidth, and kernel choices.

#### 06 LLM optimizations

🧠 Engineering knowledge: This is about turning “Transformer math” into “production throughput”:
- **PagedAttention** (vLLM): manage KV cache like virtual memory to reduce fragmentation and enable efficient batching.
- **FlashAttention**: compute attention with better memory locality to reduce HBM traffic.
- **MoE**: sparse activation of experts to increase capacity per FLOP, at the cost of routing complexity.

#### 07 Model tradeoffs

🧠 Engineering knowledge: Every knob is a trade:
- quantization: smaller/faster but can hurt accuracy or tool-call correctness,
- sparse attention: extend context with approximation,
- distillation (“teaching a smaller model”): reduce cost for common cases,
- speculative decoding: use a cheap draft model to propose tokens, then verify with the large model.

#### 08 Reasoning and verification

🧠 Engineering knowledge: This module is about **test-time compute** and **guardrails**:
- Chain-of-thought: allocate more tokens to reasoning.
- Self-consistency: sample multiple chains and majority-vote.
- Tree-of-thought: explore a search tree (BFS/DFS) with an evaluator.
- Diagnose failures: identify whether errors come from missing knowledge, reasoning slips, tool misuse, or retrieval issues.

#### 09 MCP and agents

🧠 Engineering knowledge: This module is about making systems **act safely**:
- agent loop (plan → act → observe → iterate),
- tool schemas (often JSON Schema),
- MCP: a standard transport and capability model (resources, prompts, tools) using JSON-RPC 2.0.

## 6. Scaling & performance math

### 6.1 Retrieval + generation cost (back-of-envelope)

💭 Assumption / hypothetical:
- Query: 200 tokens
- Retrieved context: 8 chunks × 250 tokens = 2000 tokens
- Output: 300 tokens

Total model tokens processed \(\approx 200 + 2000 + 300 = 2500\).

🧠 Engineering knowledge: If your average tokens per request doubles, your cost often roughly doubles and your p95 latency usually worsens (more prefill work + larger KV cache).

### 6.2 The real bottleneck in practice

🧠 Engineering knowledge: The bottleneck is often not raw FLOPs, but:
- embedding + vector search latency under load,
- feature/metadata joins,
- tail latency from tool calls (network),
- cache misses (embeddings, doc store),
- safety/validation steps that must run synchronously.

### 6.3 10x / 100x scale implications

🧠 Engineering knowledge:
- **10x**: you need batching, caching, and strict timeouts + fallbacks.
- **100x**: you need tiered architectures: cheap model for most queries, expensive reasoning only when needed; plus aggressive retrieval optimization and precomputation.

## 7. Design decisions & alternatives

| Decision point | Common options | When to choose |
|---|---|---|
| Vector index | HNSW vs IVF/PQ | HNSW for high recall and smaller corpora; IVF/PQ for large corpora with memory pressure |
| RAG strategy | “stuff top-k” vs summarize vs iterative retrieve | Stuff for simple Q&A; iterative for complex queries; summarize for long docs |
| Reasoning | single CoT vs self-consistency vs ToT | CoT for cheap boost; self-consistency when answers are stable under sampling; ToT when search/planning structure exists |
| Tool protocol | bespoke JSON vs OpenAI-style tools vs MCP | MCP when you want standardization across tools/servers and a capability model |

## 8. Failure scenarios & operations

| Failure | Detection | User impact | Recovery | Prevention |
|---|---|---|---|---|
| Retrieval miss (wrong chunks) | low citation overlap; eval set regressions | hallucinations or wrong answer | fallback to keyword search; ask clarifying question | better chunking, hybrid search, reranking |
| Context too long | token counts, p95/p99 latency, OOM | timeouts, empty answers | truncate; summarize; reduce k | strict budgets; dynamic retrieval |
| Tool call gone wrong | tool error rates; policy violations | wrong actions, security incidents | require approval; rollback action if possible | strict schemas; allowlists; sandboxing; audit logs |
| Training/serving skew in embeddings | drift metrics; embedding version mismatch | silent quality drop | reindex; roll back model | versioning; migration playbooks |
| Tail latency from dependencies | tracing | slow responses | circuit breakers; cached answers | SLOs, backpressure, retries with jitter |

## 9. Critical evaluation

- **Strengths**  
  📄 From the source: The map covers the whole stack, including retrieval, internals, optimizations, reasoning, and agents/MCP.  
  🧠 Engineering knowledge: That breadth matches what’s required in real systems: failures rarely respect module boundaries.

- **Weaknesses / gaps you still must fill**  
  🧠 Engineering knowledge: The map is necessary but not sufficient. To be Staff/Principal-ready you still need:
  - a real evaluation harness (offline + online),
  - threat modeling for tool use and data access,
  - cost accounting and GPU capacity planning,
  - incident response playbooks (timeouts, degradations).

## 10. Interview angle (Staff / Principal)

### How to present this roadmap in an interview

Talk in terms of **interfaces and failure budgets**:
- Retrieval interface (embed/query/index) and its recall/latency budget.
- LLM interface (prompt/response) and its token/cost budget.
- Tool interface (schema/permissions/audit) and its safety budget.

### Follow-up questions with model answers

1. **Where do you start when building an LLM product?**  
   🧠 Start with the minimal end-to-end loop plus evals. Then iterate where the bottleneck is: retrieval quality, latency, cost, or tool safety.

2. **What’s the most common reason RAG fails?**  
   🧠 Bad retrieval: wrong chunking, missing metadata filters, and no reranking/hybrid search. The model can’t answer from chunks it never saw.

3. **How do you keep costs under control?**  
   🧠 Token budgets, cached retrieval results, tiered models, and “expensive reasoning only when needed”.

### Common mistakes

- Treating “agent” as magic rather than a runtime loop with strict contracts.
- Optimizing prompts before you have evals and observability.
- Ignoring tail latency and synchronous dependency fanout.

## 11. Key insights & reusable patterns

- **One diagram** can connect the whole stack: retrieval → generation → verification → tools.
- **Budget everything**: tokens, latency, tool calls, and failure rates.
- **Make fallbacks first-class**: safe degraded behavior beats perfect answers that time out.

## 12. Common misconceptions

- “RAG is just adding documents to a prompt.”  
  🧠 It’s a retrieval system + data pipeline + evaluation problem.

- “Tool calling is solved by JSON.”  
  🧠 Tool calling is a distributed systems + security problem: timeouts, retries, idempotency, authZ, audit, and prompt injection.

## 13. Revision cheat sheet

- **Map**: data → embeddings → vector search → RAG → model internals/optimizations → reasoning → tools/agents (MCP).
- **Golden rule**: invest in evals + observability early; otherwise you can’t iterate safely.
- **Staff lens**: name bottlenecks and failure modes at every boundary.

## 14. Self-test questions

<details><summary>Q1: Why does “embedding + vector DB” belong before “prompting” in a roadmap?</summary>
🧠 Because prompting can’t inject private or up-to-date knowledge reliably; retrieval is how you scale knowledge access with control, citations, and budgets.
</details>

<details><summary>Q2: Name 3 production bottlenecks outside the model forward pass.</summary>
🧠 Retrieval latency under load, feature/doc store joins, and tail latency from tool/API calls (plus cache miss amplification).
</details>

<details><summary>Q3: What does MCP standardize, at a high level?</summary>
📄 From the MCP spec: It standardizes JSON-RPC message patterns and a capability model for servers to expose resources, prompts, and tools to clients/hosts.
</details>

## ✅ Source coverage map

| Source | Access | What we covered | Where in this note |
|---|---|---|---|
| 📄 Fanout public overview | Public | The 9-module curriculum map (titles/durations/themes) | `### 5.1 📄 From the source: the 9 modules and lessons` |
| 📄 Fanout lesson pages (`learn.fanout.ai`) | Mostly gated | Not directly accessible, we rely on public overview + primary papers below | **Access notes** (top), plus references in `## 5` |
| 📄 RAG paper (Lewis et al., 2020) | Public | Core idea: retrieve docs (dense retriever) then generate conditioned on them, enabling knowledge-intensive QA | `### 5.2 🧠 Engineering knowledge: a minimal “AI engineering stack”` (RAG section) |
| 📄 Transformer paper (Vaswani et al., 2017) | Public | Core idea: self-attention replaces recurrence, enabling parallel training and strong sequence modeling | `## 5` (LLM internals subsections) |
| 📄 FAISS (Johnson et al., 2017) | Public | Core idea: efficient similarity search on GPUs with indexing/compression options | `## 5` (Embeddings & retrieval subsections) |
| 📄 HNSW (Malkov & Yashunin, 2016) | Public | Core idea: graph-based ANN with multi-layer navigation for fast approximate kNN | `## 5` (Vector index subsection) |
| 📄 FlashAttention (Dao et al., 2022) | Public | Core idea: IO-aware attention that reduces HBM traffic via tiling, improving speed/memory | `## 5` (LLM internals/serving optimization subsection) |
| 📄 vLLM / PagedAttention (Kwon et al., 2023) | Public | Core idea: KV cache paging to improve throughput and avoid fragmentation/OOM | `## 5` (Serving + KV cache subsection) |
| 📄 Chain-of-Thought (Wei et al., 2022) | Public | Core idea: prompting for intermediate reasoning steps improves accuracy on reasoning tasks | `## 5` (Reasoning techniques subsection) |
| 📄 ReAct (Yao et al., 2022) | Public | Core idea: interleave reasoning and tool actions for grounded multi-step behavior | `## 5` (Agents/tool use subsection) |
| 📄 Tree of Thoughts (Yao et al., 2023) | Public | Core idea: search over reasoning branches, evaluate states, and pick best path | `## 5` (Reasoning/search subsection) |
| 📄 MCP spec | Public | Core idea: standard JSON-RPC protocol + capability model for tools/resources/prompts | `## 5` (Agents + MCP subsection), `## References` |
| 📄 JSON Schema | Public | Core idea: machine-validated contracts for tool arguments and outputs | `## 5` (Tool calling + schema subsection) |

## References

- Fanout. [AI Engineering Course: RAG, LLM Internals, Agents — overview](https://fanout.sh/ai-engineering/overview).
- Lewis et al. [Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks](https://arxiv.org/abs/2005.11401) (2020).
- Vaswani et al. [Attention Is All You Need](https://arxiv.org/abs/1706.03762) (2017).
- Johnson et al. [Billion-scale similarity search with GPUs (FAISS)](https://arxiv.org/abs/1702.08734) (2017).
- Malkov & Yashunin. [Efficient and robust approximate nearest neighbor search using HNSW](https://arxiv.org/abs/1603.09320) (2016).
- Dao et al. [FlashAttention](https://arxiv.org/abs/2205.14135) (2022).
- Kwon et al. [Efficient Memory Management for Large Language Model Serving with PagedAttention (vLLM)](https://arxiv.org/abs/2309.06180) (2023).
- Wei et al. [Chain-of-Thought Prompting Elicits Reasoning in Large Language Models](https://arxiv.org/abs/2201.11903) (2022).
- Yao et al. [ReAct: Synergizing Reasoning and Acting in Language Models](https://arxiv.org/abs/2210.03629) (2022).
- Yao et al. [Tree of Thoughts: Deliberate Problem Solving with Large Language Models](https://arxiv.org/abs/2305.10601) (2023).
- Model Context Protocol. [Specification (basic overview)](https://modelcontextprotocol.io/specification/2026-07-28/basic/index).
- JSON Schema. [Draft 2020-12](https://json-schema.org/draft/2020-12/).
