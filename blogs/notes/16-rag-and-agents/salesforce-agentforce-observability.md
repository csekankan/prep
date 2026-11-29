# Salesforce Agentforce Observability & Scaling — Explained

> **Source:** [Agentforce: Scaling Agentic AI for Enterprise Automation & Observability—Powering 2 Billion Predictions Monthly](https://engineering.salesforce.com/agentforce-scaling-agentic-ai-for-enterprise-automation-observability-powering-2-billion-predictions-monthly/) · Salesforce Engineering · Jayesh Govindarajan · Mar 26 (year not shown on the page)
> **Related sources used:** [OpenTelemetry Trace Data Model](https://opentelemetry.io/docs/specs/otel/trace/data-model/) · [W3C Trace Context](https://www.w3.org/TR/trace-context/) · [Google SRE availability table](https://sre.google/sre-book/availability-table/)
> **Access notes:** Fully accessible via `WebFetch`. The post is a short Q&A and does **not** provide concrete internal architecture diagrams, exact latency budgets, or component names beyond “Atlas Reasoning Engine”, “Agent API”, and high-level concepts. Deeper internals below are either general industry practice (🧠) or explicitly hypothetical (💭).
> **Reading time:** ~45–60 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

**📄 From the source:** This Salesforce Engineering “Engineering Energizers” Q&A features Jayesh Govindarajan (EVP of Software Engineering). He describes how Salesforce scaled **Agentforce**—an agentic AI system that can plan, reason, and execute enterprise workflows—to **1000 customers in ~3 months**, while supporting up to **2 billion AI-driven predictions per month**. The focus is scaling + observability: onboarding guardrails, dynamic load balancing, and execution tracing across distributed systems.

**📄 Predictive → generative → agentic: what changed.**
- **Predictive AI** was described as classification/decision-tree style systems (structured but limited).
- **Generative AI** introduced the need for **RAG** so responses are grounded in enterprise context, which forces careful tradeoffs between precision and recall. The post says they used **multi-tiered document indexing** and **precomputed semantic embeddings** to balance these.
- **Agentic AI** adds autonomous planning and multi-step execution. The post credits the **Atlas Reasoning Engine** with understanding intent, choosing actions, and sequencing across Salesforce Data Cloud, MuleSoft, and external APIs.

**📄 Scaling to many customers: roadblocks and fixes.**
- **Onboarding failures:** many customers adopted agentic AI without prior AI experience, so misconfigured automation caused workflow failures. The team added **AI-guided configuration** and **guardrails** so novices can set up flows safely.
- **Performance bottlenecks across platforms:** Agentforce spans Salesforce Core, Data Cloud, and MuleSoft, so workloads need cross-platform coordination. They introduced **dynamic load balancing** to scale inference based on real-time demand.
- **Observability:** with “countless” daily sessions, debugging distributed failures required real-time visibility. They built an **execution tracing system** that “maps every AI request to its processing path” for proactive failure detection and debugging.

**📄 RAG at Data Cloud scale: precision, recall, and latency.**
- **Multi-tiered indexing** pre-filters document clusters before running full-text search.
- **Entity extraction at indexing time** (not query time) reduces overhead.
- **Multi-source retrieval** integrates Data Cloud, API-driven KBs, and external web content; they apply **ranking intelligence** and **context-aware ranking** to prioritize real-time enterprise data.
- **Low latency** is supported via query batching, embedding semantic search, and caching frequent request patterns.

**📄 Reliability and execution failures.** The post describes a multi-layer recovery system:
- execution monitoring tracks every AI request and workflow dependencies,
- retries are performed based on failure type and system load,
- if retries aren’t viable, requests are rerouted to alternative agents or escalated to a failover workflow,
- distributed tracing + predictive failure detection identify anomaly patterns early,
- failure correlations are logged to reduce recurrence.

**📄 What’s next for AI observability.** The post calls out future challenges:
- tracing across multiple agents with parallel processing and dynamic delegation,
- proactive debugging + anomaly detection (workflow slowdowns, API failures, incorrect reasoning patterns),
- scaling telemetry without drowning engineers in false positives,
and suggests AI-driven monitoring tools for self-correcting workflows and predictive analytics.

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| **Agentforce** | Salesforce’s agentic AI system for autonomous enterprise workflow execution. |
| **Agentic AI** | LLM-driven systems that can plan and execute multi-step workflows via tools/APIs. |
| **RAG** | Retrieval-augmented generation, retrieving enterprise knowledge before generating. |
| **Multi-tiered indexing** | Pre-filtering/index layering to reduce search cost while keeping recall. |
| **Semantic embeddings** | Vector representations of text for semantic retrieval. |
| **Atlas Reasoning Engine** | The component credited with intent understanding and action sequencing. |
| **Dynamic load balancing** | Scaling inference workloads automatically based on real-time demand. |
| **Execution tracing** | Mapping each request to the end-to-end processing path across systems. |
| **Execution monitoring layer** | Tracks workflow dependencies and detects mid-execution failures. |
| **Failover workflow** | Alternate workflow/agent path used when retries aren’t viable. |
| **Context-aware ranking** | Ranking results by relevance and trust, prioritizing real-time enterprise data. |
| **Predictive alerting / anomaly detection** | Detecting failures/slowdowns early, ideally before user impact. |

## TL;DR (5 bullets max)

- **Agentforce is an enterprise agent runtime** that plans + executes multi-step workflows across Salesforce Core, Data Cloud, MuleSoft, and external APIs. (📄)
- **Scaling pain shifts from “model accuracy” to “distributed systems correctness”**: idempotency, partial failures, retries, and observability become the hard part. (🧠)
- **RAG at enterprise scale is mostly an IR system problem**: indexing strategy, caching, ranking, and strict security scoping matter as much as embeddings. (📄 + 🧠)
- **Observability for agents must be end-to-end**: one “user request” fans out into many LLM calls + tool calls; you need distributed tracing + structured events to debug. (📄 + 🧠)
- **Reliability requires staged fallbacks**: retryable failures, rerouting, failover workflows, and safe degradation when dependencies (retrieval/tooling/LLM) are unhealthy. (📄 + 🧠)

## 1. Prerequisites — concepts you need first

### Agentic AI

- **What it is**: an LLM-driven controller that decides *what to do next*, calls tools, reads results (“observations”), and repeats until it finishes.
- **Why you need it here**: the source is about scaling enterprise *automation*, which means the system isn’t just generating text—it’s executing workflows with side effects. Observability must therefore capture intermediate decisions, tool calls, and state transitions. (📄/🧠)
- **How it works (high level)**: an agent loop alternates between model steps and tool steps until a stop condition.
- **Worked example (💭)**: “Refund order 123 and notify the customer” → fetch order → validate policy → refund API → send email → update CRM notes. Each step can fail independently and must be retried safely.

### RAG (Retrieval-Augmented Generation)

- **What it is**: retrieve relevant enterprise documents/records first, then condition the LLM on that context to reduce hallucinations.
- **Why you need it here**: the source calls out precision/recall and low-latency retrieval at scale; retrieval quality and retrieval latency directly drive agent correctness and p95/p99. (📄/🧠)
- **How it works**: query → retrieval (lexical/vector/hybrid) → optional rerank → prompt with retrieved context → generate/plan.
- **Worked example (💭)**: “Status of case C-9912” should retrieve the case + recent activities, then generate a grounded summary (not guess).

### Distributed tracing

- **What it is**: track one logical request across many services using a shared trace ID and nested spans.
- **Why you need it here**: an agent run crosses boundaries (model provider, retrieval, enterprise APIs). Tracing is the only practical way to reconstruct end-to-end behavior and pin failures/latency to a specific step. (🧠)
- **How it works**: propagate `traceparent`/`tracestate` headers (W3C), create spans for plan/retrieve/tool calls, and correlate logs/metrics to spans. (📄) ([OpenTelemetry Trace Data Model](https://opentelemetry.io/docs/specs/otel/trace/data-model/), [W3C Trace Context](https://www.w3.org/TR/trace-context/))
- **Worked example (🧠)**:
  ```
  trace: agent_run/abcd...
    span: plan
    span: retrieve
    span: tool:refund_api
    span: final_answer
  ```

### Idempotency

- **What it is**: make retries safe—if a step runs twice (timeouts/retries), it must not create duplicate side effects.
- **Why you need it here**: agentic systems retry frequently (network flakiness, rate limits, dependency outages). Without idempotency, the system can double-charge, double-email, or create duplicate records. (🧠)
- **How it works**: use idempotency keys, deduplication tables, and “read-your-write” checks before applying side effects.
- **Worked example (💭)**: refund tool call includes `idempotency_key="refund:order:123"` so a retry returns the same refund transaction.

### SLO / error budget

- **What it is**: define targets like “99.99% success” and “p95 < X ms”, then manage an error budget (how much failure/latency you can “spend”). (🧠)
- **Why you need it here**: scaling to billions of predictions/month means small failure rates translate to huge absolute incident volume unless you engineer graceful degradation and failover. (🧠)
- **How it works**: set SLOs, alert on burn rate, and choose fallbacks (cached answers, partial execution, failover workflows).
- **Worked example (💭)**: 99.99% time-based availability is ~52.6 min/year ([Google SRE table](https://sre.google/sre-book/availability-table/)); with 100M runs/month, 0.01% failure is ~10,000 failed runs/month, which is often too many for enterprise automation without strong recovery paths.

## 2. The problem

### Context and requirements (functional + non-functional)

- 📄 From the source: Agentforce is meant to autonomously **plan, reason, and execute** enterprise workflows across Salesforce and external systems. It scaled to **1000 customers in ~3 months** and supports up to **2B predictions/month**.
- 🧠 Enterprise automation requirements are dominated by:
  - **Correctness with side effects**: “create case”, “update opportunity”, “refund order”, “send email” must be done exactly once (or at least safely).
  - **Security**: access must respect org boundaries, identity, field-level permissions, audit requirements.
  - **Low latency + predictability**: not just “fast average”, but stable p95/p99 so workflows don’t stall.
  - **Debuggability**: when something fails, you need to answer: *which step failed, why, and what the user saw*.

### Previous architecture and why it broke

- 📄 Predictive AI: structured classification/trees; good for scoring/ranking but can’t synthesize or execute. (📄)
- 📄 Generative AI: can synthesize responses, but needs enterprise context → RAG. (📄)
- 📄 Agentic AI: needs multi-step orchestration + tool execution; pushes complexity into distributed execution + reliability + observability. (📄)
- 🧠 Typical “breaks” when moving from genAI → agents:
  - One prompt/response becomes **N turns** (planning, retrieval, tool call(s), validation, final response).
  - Each tool call becomes a distributed transaction boundary (partial failure is the default).
  - Debugging can’t rely on “look at one log line”; you need request-scoped correlation over the whole run.

### Why the new solution is necessary

- 📄 Agentforce adds an “agentic layer” with the Atlas Reasoning Engine plus an Agent API to integrate with Salesforce and external apps.
- 🧠 Practically, you need:
  - **A workflow engine (explicit or implicit)** to track state and step execution.
  - **A safety envelope** around tools and data access.
  - **Observability primitives** tailored to agent runs (not just HTTP RPC calls).

## 3. The solution at a glance

### High-level architecture

```mermaid
flowchart LR
  U["User / App"] --> AAPI["Agent API"]

  subgraph AG["Agentforce runtime"]
    RE["Atlas reasoning / planning"]
    ORCH["Execution orchestrator"]
    RAG["Retrieval (RAG)"]
    TOOLS["Tool runner"]
    POL["Policy + guardrails"]
  end

  AAPI --> RE
  RE --> ORCH
  ORCH --> RAG
  ORCH --> TOOLS
  POL --> RE
  POL --> TOOLS

  subgraph DEP["Dependencies"]
    DC["Salesforce Data Cloud"]
    CORE["Salesforce Core (CRM)"]
    MS["MuleSoft / integration"]
    EXT["External APIs"]
    KB["Knowledge bases / files"]
  end

  RAG --> DC
  RAG --> KB
  TOOLS --> CORE
  TOOLS --> MS
  TOOLS --> EXT

  subgraph OBS["Observability plane"]
    TR["Execution tracing"]
    LG["Structured logs/events"]
    MT["Metrics + SLOs"]
    AL["Alerting/anomaly detection"]
  end

  ORCH --> TR
  ORCH --> LG
  ORCH --> MT
  TR --> AL
  MT --> AL
```

### One-paragraph explanation

- 📄 From the source: Agentforce uses RAG (multi-tier indexing, semantic embeddings, ranking) and an Atlas Reasoning Engine to plan/execute workflows, while supporting high reliability via retries/rerouting/failover plus execution tracing for observability.
- 🧠 Engineering knowledge: conceptually this is a **workflow engine + retrieval service + tool execution service** with an **observability plane** that correlates all steps under one “agent run”.

## 4. How it works — step by step

### Running example (used throughout)

💭 Assumption / hypothetical: A customer support agent asks:

> “This customer says they were double-charged. Find the order, confirm in billing history, and if true issue a refund and update the case with a summary.”

This is representative because it mixes:
- Retrieval over structured data (orders, payments).
- Retrieval over unstructured knowledge (refund policy).
- Side effects (refund + case update).
- Multiple dependencies (CRM + Data Cloud + payment provider).

### Step-by-step flow (one agent run)

1. **Request enters via Agent API**
   - 📄 Agentforce offers an Agent API for integration.
   - 🧠 The gateway should mint a **request ID** and attach a **trace context**.
2. **Intent understanding + plan**
   - 📄 Atlas can “dynamically understand user intent” and sequence actions across platforms.
   - 🧠 Output should be a *structured plan*, not free-form text (e.g., DAG of steps).
3. **RAG retrieval**
   - 📄 Multi-tier indexing + precomputed embeddings + ranking intelligence.
   - 🧠 Retrieve:
     - Structured facts: Order record, payment transactions, prior case history.
     - Policy: refund eligibility rules.
4. **Tool execution**
   - 📄 Actions can touch Data Cloud, MuleSoft, external APIs.
   - 🧠 Execute tools with:
     - Idempotency keys (for refund).
     - Strict allowlist + scoped credentials.
5. **Failure handling**
   - 📄 Retry based on failure type; reroute to alternative agents; failover workflows.
   - 🧠 “Retry” must be step-scoped; side effects must be exactly-once *semantically* (via idempotency + dedupe).
6. **Response generation**
   - 🧠 Use retrieved evidence + tool outputs; include citations / record IDs where appropriate.
7. **Observability emission**
   - 📄 Execution tracing maps every AI request to its processing path.
   - 🧠 Emit:
     - Trace spans for each step.
     - Structured “agent events” (plan chosen, tools called, guardrail decisions).
     - Metrics (latency by step, tool error rates, retrieval hit rate).

### Sequence diagram (what you would trace)

```mermaid
sequenceDiagram
  participant U as User/App
  participant API as Agent API
  participant ORCH as Execution orchestrator
  participant RAG as RAG retrieval
  participant TOOL as Tool runner
  participant DEP as CRM/Data Cloud/External APIs
  participant OBS as Tracing/Logs/Metrics

  U->>API: "double-charged refund" request
  API->>ORCH: start run (traceparent)
  ORCH->>OBS: span("run.start")

  ORCH->>RAG: retrieve(order, policy)
  RAG->>DEP: query records / docs
  DEP-->>RAG: results
  RAG-->>ORCH: top-K context + scores
  ORCH->>OBS: span("retrieval") + attrs(hit_rate, top_k)

  ORCH->>TOOL: issue_refund(idempotency_key)
  TOOL->>DEP: refund API call
  DEP-->>TOOL: refund result
  TOOL-->>ORCH: tool output
  ORCH->>OBS: span("tool.issue_refund") + status

  ORCH->>TOOL: update_case(summary)
  TOOL->>DEP: CRM update
  DEP-->>TOOL: ok
  TOOL-->>ORCH: ok
  ORCH->>OBS: span("tool.update_case") + status

  ORCH-->>API: final response
  API-->>U: response
  ORCH->>OBS: span("run.end")
```

## 5. Deep dive — internals

### 5.1 From predictive → generative → agentic: what actually changes

**Visual (🧠): capability jump**

| Era | Primary output | Typical loop | Core risk |
|---|---|---|---|
| **Predictive AI** | label/score | one-shot inference | bias + data drift |
| **Generative AI** | text/code | prompt → generate | hallucination, grounding |
| **Agentic AI** | actions + text | plan → tool calls → iterate | side effects, retries, security |

```mermaid
flowchart LR
  P["Predictive: features → model → label"] --> G["Generative: prompt (+RAG) → model → text"]
  G --> A["Agentic: model → (tool calls ↔ observations) → side effects + answer"]
```

- 📄 Predictive AI: “statistical classification and decision trees” produce structured outputs (scores/classes).
- 📄 Generative AI: produces text; needs grounding → RAG.
- 📄 Agentic AI: adds **control flow + tool execution**.
- 🧠 Systems view:
  - Predictive: \(f(x)\rightarrow y\)
  - Generative: \(f(\text{prompt} + \text{context}) \rightarrow \text{text}\)
  - Agentic: \(f(\text{state}) \rightarrow (\text{next action}, \text{updated state})\) in a loop, where “action” may invoke tools.

### 5.2 RAG at scale: why “multi-tier indexing” matters

- 📄 From the source: multi-tier document indexing, precomputed semantic embeddings, entity extraction at indexing time, ranking intelligence, query batching, caching.
- 🧠 Interpretation (typical design):
  - **Tier 0: cheap prefilter** (metadata filters, org/user scope, doc type, recency).
  - **Tier 1: lexical retrieval** (BM25 / inverted index) for exact identifiers, product codes.
  - **Tier 2: vector retrieval** (ANN index) for semantic similarity.
  - **Tier 3: reranking** (cross-encoder / LLM reranker) when precision matters.
  - **Caching** at multiple levels:
    - Query → candidate IDs.
    - Embedding of common queries.
    - Hot documents in memory.

💭 Hypothetical retrieval pipeline pseudo-structure (not claimed Salesforce impl):

```python
def retrieve(query, principal):
    scope = authz_scope(principal)                # org/user/field filtering
    candidates = prefilter(scope, query)          # metadata + cheap lexical
    dense = vector_search(query_embedding(query), candidates)
    lexical = bm25_search(query, candidates)
    fused = rrf_fuse(dense, lexical, k=60)
    top = rerank_if_needed(query, fused[:50])     # precision stage
    return top[:8]
```

### 5.3 Execution tracing: what “map every AI request to its processing path” implies

**Worked trace sketch (🧠):**

```
trace: agent_run/abcd...
  span: plan
  span: retrieve
    span: vector_search
    span: rerank
  span: tool:crm_get_case
  span: tool:refund_api
  span: final_answer
```

- 📄 From the source: they “developed an execution tracing system that mapped every AI request to its processing path”.
- 🧠 If you try to do this with only classic HTTP tracing, you miss the core:
  - A single agent run emits *multiple* LLM calls, tool calls, parallel branches, retries, and compensations.
  - You must treat an “agent run” as a **first-class trace root** and model each step as spans + events.

#### Trace IDs and propagation (standards-backed)

- 📄 W3C Trace Context defines `traceparent` (version, trace-id, parent-id, flags) and optional `tracestate`. ([W3C Trace Context](https://www.w3.org/TR/trace-context/))
- 📄 OpenTelemetry defines a trace as spans sharing a `TraceId`; each span has its own `SpanId` and parent reference. ([OpenTelemetry Trace Data Model](https://opentelemetry.io/docs/specs/otel/trace/data-model/))

#### Agent-specific additions (beyond generic tracing)

🧠 Engineering knowledge: you typically need to add *semantic agent attributes* so traces answer debugging questions fast:

- **Run identifiers**
  - `agent.run_id`, `agent.session_id`, `tenant.org_id`, `user.id`
- **Planning**
  - `agent.plan.version`, `agent.plan.steps`, `agent.plan.selected_path`
- **Retrieval**
  - `rag.top_k`, `rag.hit_rate`, `rag.source_types`, `rag.cache_hit`
- **Tool calls**
  - `tool.name`, `tool.args_hash`, `tool.idempotency_key`, `tool.retry_count`
- **Safety**
  - `guardrail.policy_id`, `guardrail.decision` (allow/deny/require-approval)
- **Model usage**
  - `llm.model`, `llm.tokens_in/out`, `llm.latency_ms`

#### Why this matters in practice

- 🧠 Without step-level tracing, two common incidents become unsolvable:
  - **Silent partial failures**: the user got “done”, but one side effect failed (e.g., refund issued but case not updated).
  - **Duplicate side effects**: tool retries caused multiple refunds because idempotency wasn’t enforced end-to-end.

### 5.4 Reliability: retries, rerouting, failover workflows

- 📄 From the source:
  - Retry tasks “based on failure type and system load”.
  - Reroute to alternative agents.
  - Escalate to a failover workflow for mission-critical failures.
  - “Predictive failure detection” via anomaly patterns.

🧠 Engineering knowledge: the core design choice is **where you put the retry loop**:

- **Bad**: retry the whole run (“start over”) → duplicates side effects and inflates cost.
- **Better**: retry *per step* with idempotency and compensation.

💭 Hypothetical state machine for one tool step:

```text
PENDING -> RUNNING -> (SUCCEEDED)
                  -> (FAILED_RETRYABLE -> backoff -> RUNNING)
                  -> (FAILED_FATAL -> COMPENSATE? -> FAILED)
```

### 5.5 Load balancing + scaling to “2B predictions/month”

**Visual (🧠): autoscaling control loop**

```mermaid
flowchart TD
  Traffic["Agent traffic (runs/sec)"] --> LB["Load balancer"]
  LB --> Pool["Inference + tool workers"]
  Pool --> Metrics["Metrics (queue depth, p95 latency, error rate)"]
  Metrics --> Autoscaler["Autoscaler"]
  Autoscaler --> Pool
```

- 📄 From the source: they introduced “dynamic load-balancing mechanisms that scaled inference workloads automatically based on real-time demand”.

🧠 What “inference workload” means for agents

“Predictions” might include:
- Pure model inference calls (classification, ranking).
- LLM generations.
- Retrieval model scoring / reranking.

Because the post doesn’t define it, treat any per-call math as 💭.

### 5.6 Observability bottlenecks unique to agents

**Failure taxonomy (🧠):**

| Failure class | Symptom | Root cause example | Observability signal |
|---|---|---|---|
| Tool timeout | Agent “hangs” mid-run | Downstream API slow | Long tool span, retries |
| Rate limiting | Frequent retries | API quotas exceeded | 429s, backoff spans |
| Wrong tool choice | Low-quality outcomes | Poor routing/planning | Tool-call distribution shift |
| Retrieval miss | Hallucination/low confidence | Index stale, bad chunking | Low retrieval scores, empty context |
| Prompt injection | Forbidden actions | Untrusted input | Policy violations, blocked calls |

🧠 Agents stress observability in three ways:

- **High-cardinality dimensions**
  - Tenant/org IDs, tool names, agent types, plan variants.
  - If you naïvely index everything, your metrics backend melts.
- **Telemetry volume**
  - One run can generate tens/hundreds of spans/events.
- **Security constraints**
  - Traces may include sensitive data (PII, internal docs). You need redaction + access control.

## 6. Scaling & performance math

### 6.1 Converting “2B predictions/month” into throughput

📄 From the source: “up to 2 billion AI-driven predictions per month”.

💭 Assumption / hypothetical math (30-day month):

- Predictions/month: \(2\times 10^9\)
- Seconds/month: \(30\times 24\times 3600 = 2{,}592{,}000\)
- **Average predictions/sec**:
  \[
  \frac{2\times 10^9}{2{,}592{,}000} \approx 771 \text{ predictions/s}
  \]

If peak is 10× average (common in enterprise SaaS), peak could be ~7.7k/s (💭).

### 6.2 Latency budget decomposition (agent run)

💭 Hypothetical p95 budget for an interactive workflow:

- Retrieval: 200–600 ms (cache dependent)
- LLM planning: 300–1500 ms
- Tool calls: 200 ms–seconds (external APIs dominate)
- Final response: 300–1500 ms

Bottleneck is usually **tool latency variance** + **tail retries**, not raw model speed. (🧠)

### 6.3 Telemetry cost math (why sampling exists)

💭 If each run emits 40 spans on average and you execute 10k runs/sec at peak, that’s 400k spans/sec. You will likely need:
- Tail-based sampling (keep slow/error traces).
- Aggressive attribute scrubbing.
- Metrics-first alerting, traces-on-demand debugging.

## 7. Design decisions & alternatives

### 7.1 Observability choices

- **Distributed tracing (OpenTelemetry/W3C)** (📄 + 🧠)
  - Pros: standard correlation across services.
  - Cons: span volume; PII leakage risk; high-cardinality blowups.
- **Structured “agent events” (domain log schema)** (🧠)
  - Pros: captures plan/tool/guardrail semantics.
  - Cons: must be designed + versioned; easy to drift.

### 7.2 Alternative: fixed workflows vs agentic workflows

| Approach | When it wins | Why |
| --- | --- | --- |
| **Deterministic workflow** | steps are stable and known | cheaper, easier to test, fewer surprises |
| **Agentic orchestration** | steps depend on context/observations | more flexible; handles long tail cases |
| **Hybrid** | stable backbone + agent chooses parameters | best of both: predictable + adaptable |

## 8. Failure scenarios & operations

### Failure table (agentic systems)

| Failure | Detection | Impact | Recovery | Prevention |
| --- | --- | --- | --- | --- |
| Tool timeout (external API) | span errors + p95 spikes | run stalls or partial completion | step retry with backoff; circuit breaker | SLAs, bulkheads, timeouts |
| Duplicate side effects | idempotency-key collisions; audit anomalies | double refunds / duplicate updates | dedupe + compensation | idempotency end-to-end |
| Retrieval returns wrong scope | security audit + “data leak” signals | data exposure | block response; incident | strict authz filtering at retrieval |
| RAG empty / low confidence | retrieval hit-rate drops | hallucinations, wrong answers | fallback retriever; ask user for more info | corpus health monitoring |
| Run loops (agent keeps trying) | max-steps metric | cost blowup | stop + escalate to human | budget caps + termination policies |
| Telemetry overload | dropped spans/logs | blind debugging | sampling + throttles | cardinality controls |

### Ops and rollout practices

- 📄 From the source: guardrails + “AI-guided configurations” to prevent onboarding misconfig; tracing for proactive debugging.
- 🧠 Recommended additional practices:
  - Canary new agent versions per tenant.
  - Replay-based evaluation (offline) on real anonymized sessions.
  - “Kill switch” per tool and per agent.

## 9. Critical evaluation

- **Strengths (📄 + 🧠)**
  - Recognizes that observability is a first-class problem for agents.
  - Emphasizes multi-layer recovery (retry/reroute/failover), which is essential with side effects.
  - Treats RAG as an optimization problem (indexing, ranking, caching), not just “add embeddings”.

- **Weaknesses / unknowns (📄)**
  - The post does not specify:
    - How they avoid duplicate side effects (idempotency strategy).
    - What “prediction” counts as.
    - Concrete SLOs (latency/error-rate), sampling strategy, or telemetry architecture.

- **Improvements to consider (🧠)**
  - Explicitly model “agent run” as a workflow with persisted state (enables safe resume).
  - Separate “debug traces” from “billing traces” (different retention/security).
  - Use cost budgets per run (token + tool + time) as guardrails.

## 10. Interview angle (Staff / Principal)

### How to present this design in an interview

- Start with the **problem shift**: model accuracy matters, but the *hardest* part is distributed execution correctness + observability.
- Frame Agentforce as a **workflow engine** with:
  - Planning (LLM)
  - Retrieval (IR system)
  - Tool execution (side effects)
  - Observability (trace + events + metrics)
  - Safety (policies + guardrails)

### Follow-up questions with model answers

1. **How do you prevent double-execution of a refund tool call?**
   - 🧠 Use idempotency keys at the tool boundary, persist step state, and dedupe retries. If the external system lacks idempotency, store a “once” record keyed by business identifier and perform read-before-write.

2. **What do you trace: only HTTP calls, or agent semantics too?**
   - 🧠 Both. Standard spans + domain events: plan version, tool args hash, guardrail decisions, retrieval scores, and retry reasons.

3. **How do you keep telemetry from exploding?**
   - 🧠 Tail sampling (errors/slow), cardinality controls, redaction, and aggregate metrics for alerting.

4. **How do you degrade safely when retrieval is down?**
   - 🧠 Fail closed for protected data; fall back to cached or lexical results; ask clarifying questions; avoid hallucinating authoritative answers.

### Common mistakes

- Treating the agent as “just a prompt” (no durable state).
- Retrying the entire run instead of step-level retries.
- Logging raw prompts/documents into traces (PII leakage).

## 11. Key insights & reusable patterns

- **Agent runs are workflows**: model them like distributed jobs, not chats.
- **RAG is an IR stack**: prefilter → lexical/dense → fusion → rerank → cache.
- **Observability needs semantics**: traces must encode plan/tool/guardrail context, not just RPCs.
- **Reliability is layered**: idempotency + step retries + fallback + failover + human escalation.

## 12. Common misconceptions

- “If we trace HTTP calls, we can debug agents.”
  - 🧠 Not enough; you need agent-step semantics and plan identity.
- “More context always reduces hallucinations.”
  - 🧠 Too much context can dilute signal; retrieval + reranking quality matters.
- “Retries improve reliability.”
  - 🧠 Retries without idempotency can create incidents (double side effects).

## 13. Revision cheat sheet

- **Agent run**: a workflow with state + steps + side effects.
- **RAG at scale**: multi-tier indexing, embeddings, ranking, caching.
- **Tracing**: W3C `traceparent`/`tracestate`; OpenTelemetry spans share a TraceId.
- **Reliability**: step retries + idempotency + failover workflows.
- **4 nines**: ~52.6 min/year time-based downtime allowance (but define availability as request success rate when partial failures exist).

## 14. Self-test questions

<details><summary>Why does agentic AI make observability harder than classic microservices?</summary>
Because one logical user request becomes a *dynamic* multi-step workflow with branching, parallelism, retries, and tool calls; you must correlate all of it, including agent semantics (plan, retrieval, tools), not just HTTP spans.</details>

<details><summary>What extra fields would you add to traces for agent runs?</summary>
Run/session IDs, plan version + chosen path, retrieval top-K/hit-rate/cache, tool name + args hash + idempotency key + retry count, guardrail policy + decision, model tokens and latency.</details>

<details><summary>What’s the most common way retries break agent workflows?</summary>
They duplicate side effects (e.g., double refund) when idempotency is missing or not enforced end-to-end across orchestration + tool boundaries.</details>

## ✅ Source coverage map

| Source section / question | What it says (1 line) | Where covered in this note |
|---|---|---|
| Intro | Scaled Agentforce to 1000 customers in ~3 months | `## 📰 The blog in plain English`, `## 6. Scaling & performance math` |
| Scale claim | Supports up to ~2B predictions/month | `## 📰 The blog in plain English`, `## 6. Scaling & performance math` |
| Predictive → generative → agentic | Evolution requires better grounding and orchestration | `## 📰 The blog in plain English`, `## 5.1 ...` |
| RAG improvements | Multi-tier indexing + embeddings to balance precision/recall | `## 📰 The blog in plain English`, `## 5.2 ...`, `## 5.4 ...` |
| Onboarding pain | Novices misconfigure automations, causing failures | `## 📰 The blog in plain English`, `## 8. Failure scenarios & operations` |
| Guardrails | AI-guided configuration and guardrails reduce failures | `## 📰 The blog in plain English`, `## 5.7 Guardrails and policy enforcement` |
| Cross-platform bottlenecks | Salesforce Core + Data Cloud + MuleSoft coordination is hard | `## 📰 The blog in plain English`, `## 3. The solution at a glance` |
| Dynamic load balancing | Scale inference based on real-time demand | `## 📰 The blog in plain English`, `## 5.5 ...` |
| Execution tracing | Map every AI request to its processing path | `## 📰 The blog in plain English`, `## 5.3 Execution tracing ...` |
| Low-latency techniques | Entity extraction at indexing time, query batching, caching | `## 📰 The blog in plain English`, `## 5.2 ...`, `## 5.4 ...` |
| Multi-source retrieval | Integrate Data Cloud, APIs, external web content with ranking | `## 📰 The blog in plain English`, `## 5.4 Multi-source retrieval` |
| Reliability + recovery | Monitoring, retries by failure type, rerouting to failover workflows | `## 📰 The blog in plain English`, `## 5.6 ...`, `## 8. Failure scenarios & operations` |
| Future observability | Multi-agent parallel delegation + anomaly detection + AI monitoring | `## 📰 The blog in plain English`, `## 9. Critical evaluation` |

## References

- Salesforce Engineering — “Agentforce: Scaling Agentic AI for Enterprise Automation & Observability—Powering 2 Billion Predictions Monthly” (Jayesh Govindarajan) · `https://engineering.salesforce.com/agentforce-scaling-agentic-ai-for-enterprise-automation-observability-powering-2-billion-predictions-monthly/`
- OpenTelemetry — “Traces Data Model” · `https://opentelemetry.io/docs/specs/otel/trace/data-model/`
- W3C — “Trace Context” · `https://www.w3.org/TR/trace-context/`
- Google SRE Book — “Availability Table” · `https://sre.google/sre-book/availability-table/`

