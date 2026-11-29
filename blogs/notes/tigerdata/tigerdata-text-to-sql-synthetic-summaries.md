# Enhancing Text-to-SQL with synthetic summaries — Explained

> **Source:** [Enhancing Text-to-SQL With Synthetic Summaries: A Few-Shot Learning Approach](https://www.tigerdata.com/blog/enhancing-text-to-sql-with-synthetic-summaries) · Tiger Data (Timescale) · 2024-12 (page shows 2024)  
> **Related sources used:** BIRD benchmark: [BIRD website](https://bird-bench.github.io/) · [NeurIPS 2023 BIRD paper (PDF)](https://proceedings.neurips.cc/paper_files/paper/2023/file/83fc8fab1710363050bbd1d4b8cc0021-Paper-Datasets_and_Benchmarks.pdf)  
> **Access notes:** Fully accessible via WebFetch.  
> **Reading time:** ~65 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

**Who and what.** This Tiger Data (Timescale) post argues that many “text-to-SQL” failures are not primarily caused by weak SQL generation. Instead, they come from a weaker *retrieval* step: selecting the right few-shot examples from a repository of SQL queries so the LLM is guided by the organization’s real business logic.

**The core idea.** For each canonical SQL query in your repository, generate a **synthetic natural-language summary** [LLM-written description of what the query does]. Index and retrieve these summaries (not the raw SQL). At runtime:
1. Embed the user’s natural-language question.
2. Retrieve top-\(k\) summaries whose embeddings are closest.
3. Use the associated SQL snippets as few-shot examples in the prompt so the LLM writes SQL in the “house style” and preserves business rules.

**Why this helps (their motivation example).** They show a “month-over-month growth” request that looks simple, but in real businesses requires logic like:
- revenue recognition rules (only “completed/shipped”, only “paid”, exclude returns),
- non-calendar reporting windows (their example uses **28‑day fiscal periods**),
- rolling windows and lag comparisons.

The point is: the “right SQL” is full of business policy. A good system should retrieve the canonical query that already encodes those rules, rather than trying to reinvent it from scratch.

**How they tested it (and how their test got stricter over time).**
- They first created simple synthetic queries/questions and got **recall@5 = 0.95**, which they considered “suspiciously high” (too easy).
- They switched to a harder dataset they call “BirdSQL” (they describe it as “over 1,500 queries working with 95 separate tables”).
- They noticed many questions were too specific (they “leak” details from the SQL), making retrieval artificially easy. So they used an LLM to **rewrite questions** into more generalized forms.

**What happened when they rewrote questions.** After rewriting questions to reduce leakage, retrieval got harder (which is the point), and the measured metrics dropped:
- **Recall@5 (snippets): 0.84 → 0.68** (20% decrease)
- **Recall@5 (summaries): 0.90 → 0.81** (10% decrease)
- **Recall@10 (snippets): 0.92 → 0.82** (11% decrease)
- **Recall@10 (summaries): 0.95 → 0.92** (4% decrease)

**How they built labels.** They needed a way to score retrieval, so they used GPT to generate **relevancy labels** (“is this snippet/table relevant to this question?”) to create a dataset for measuring recall@k.

**How they improved the summaries.** They iterated on the prompt used to generate summaries. Their “final” summary prompt asks for: objective, tables used, key operations, calculations/metrics, filters/conditions, expected output + business relevance, 2–3 modifications/extensions, and possible questions the query answers.

**The headline numbers they report.**
- Their summary-based retrieval improved **recall@5 from 81% to 90%** (one of their early “promising results”).
- After iterative prompt improvements, they report a **final recall@5 of 0.91**, which they describe as a **54% improvement** over embedding the code example itself.
- In one table comparing “noise robustness,” they report:
  - with **10% irrelevant data**: summaries **92%** vs snippets **85%**
  - with **50% irrelevant data**: summaries **90%** vs snippets **68%**

**Prompt variants and their metrics.** They show an evaluation table (recall@k and a “similarity score”) for different summary prompts:
- **Just SQL**: recall@5 **0.69**, recall@10 **0.82**
- **Simple prompt**: recall@5 **0.59**, recall@10 **0.74**, similarity **0.45**
- **Role-based prompt**: recall@5 **0.70**, recall@10 **0.76**, similarity **0.57**
- **Detailed prompt**: recall@5 **0.91**, recall@10 **0.94**, similarity **0.67**

Their stated lesson is counterintuitive for many teams: for retrieval, **longer, more structured summaries** can be better because they create more “hooks” that match how people ask questions.

**Practical production tips they call out.**
- **Prompt caching**: reuse the static part of the prompt (instructions/examples) to reduce cost and latency.
- **Batching**: summarize many queries together; they claim batching can be **~50% cheaper** than doing single requests (provider/pricing dependent).

**Access / caveats.** The post is explicit that the point is not SQL-generation tricks. It’s about “feature engineering for retrieval”: translate SQL into the language your users speak (natural language), then evaluate rigorously with a test set that is hard enough to expose failures.

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| **Tiger Data / TimescaleDB** | The company/blog publishing the source post (TimescaleDB is rebranded as Tiger Data). |
| **Text-to-SQL** | Turning a natural-language question into an executable SQL query. |
| **Few-shot learning / in-context learning** | Supplying a few examples in the prompt so the LLM imitates the task and style. |
| **Retrieval (example retrieval)** | Selecting relevant examples from a library based on the user question; treated as a first-class bottleneck. |
| **Two-stage text-to-SQL** | The framing used in the post: retrieval of examples first, then LLM generation of SQL. |
| **SQL repository (canonical queries)** | A curated library of trusted SQL that encodes business definitions and can be reused. |
| **Business logic (in SQL)** | The real policy/definitions embedded in filters/joins/windows (e.g., how revenue is recognized). |
| **Synthetic summary** | An LLM-generated natural-language description of what a SQL query does, used as the retrieval target. |
| **Embedding** | Mapping text to a vector so similar meanings are close in vector space. |
| **Vector** | The numeric embedding representation stored and queried for similarity. |
| **Vector search** | Finding nearest neighbors to the query vector to retrieve relevant items. |
| **Top-\(k\)** | Retrieving the \(k\) best matches from the vector index (e.g., top 5 or top 10). |
| **Cosine similarity / dot product** | Common similarity measures used to rank embedding vectors by closeness. |
| **Vector index** | The data structure used to search embeddings efficiently (often ANN-based). |
| **ANN (approximate nearest neighbor)** | Search methods that trade a bit of accuracy for much faster retrieval at scale. |
| **HNSW / IVF** | Common ANN index families mentioned in the note as scale considerations (graph-based vs inverted-file based). |
| **Recall@k** | Metric used heavily in the blog: fraction of queries where a relevant example appears in the top \(k\) results. |
| **Recall@5 / Recall@10** | Specific recall@k settings used in the post and note to measure retrieval quality. |
| **MRR@k** | A rank-aware retrieval metric referenced elsewhere in the note (mean reciprocal rank). |
| **nDCG** | Rank-aware retrieval metric referenced elsewhere in the note (rewards correct ordering of multiple relevant results). |
| **Noise robustness** | Testing retrieval when irrelevant examples are added to the library, to see if quality holds up. |
| **Month-over-month growth** | The motivating example: a seemingly simple question that hides complex business logic. |
| **Revenue recognition** | Rules deciding what counts as revenue (e.g., paid, shipped/completed, not returned). |
| **Fiscal period (28-day)** | The example’s reporting window choice, showing that business calendars may differ from months. |
| **Window function / LAG** | SQL features used in the example to compare current vs previous period values. |
| **CTE (WITH clause)** | SQL scaffolding used in complex queries; highlighted as “syntax noise” for embeddings. |
| **Join / filter / aggregation** | Core SQL operations that affect query intent and results, often buried in syntax. |
| **Token mismatch** | The blog’s rationale: natural-language questions don’t match SQL tokens/boilerplate well. |
| **Prompt (summary-generation prompt)** | The instructions given to the LLM to produce summaries suitable for retrieval. |
| **Role-based prompt** | A prompt variant that assigns the LLM an expert persona (data analyst) to improve summary quality. |
| **Detailed prompt** | The best-performing prompt style in the post: structured fields + examples, producing higher recall. |
| **Similarity score** | A metric in the post’s prompt-comparison table (used alongside recall@k). |
| **Evaluation dataset / test suite** | The curated set of questions and labels used to measure retrieval changes objectively. |
| **Data leakage (in eval)** | When questions contain details too close to the SQL, inflating metrics without reflecting real users. |
| **Question rewriting / generalization** | Using an LLM to rewrite dataset questions to remove overly specific details and make eval harder. |
| **BIRD / BirdSQL** | The harder benchmark dataset used to mirror real-world complexity; the note references its official stats. |
| **NeurIPS 2023** | The conference/year of the referenced BIRD benchmark paper. |
| **Relevancy labels** | Labels indicating which snippets/tables are relevant to a question, needed to compute recall@k. |
| **GPT (labeling)** | The LLM used in the post to generate relevancy labels automatically. |
| **Label bias** | Risk that an LLM labeler is systematically wrong (e.g., too optimistic), distorting recall metrics. |
| **Execution accuracy (exec accuracy)** | Practical end-to-end metric suggested in the note: whether the generated SQL runs and returns correct results. |
| **Prompt caching** | Reusing static prompt parts to cut cost/latency when summarizing many queries. |
| **Batching** | Sending many summarization jobs in one request to reduce overhead; the post claims up to ~50% cost savings. |
| **Prompt length (token blowup)** | Operational risk: few-shot examples and long summaries can increase tokens, latency, and cost. |
| **Sharding / partitioning** | Scaling techniques for very large example libraries and vector indexes. |
| **Prompt injection (SQL comments)** | Security risk discussed in the note: untrusted text inside examples can try to override instructions. |

## TL;DR (5 bullets max)

- 📄 The post’s core claim: for text-to-SQL systems that use few-shot examples, **retrieving “synthetic summaries” of SQL queries** can beat retrieving raw SQL snippets (recall@5 improved from ~0.81→0.90 in their tests; later 0.91 with a better prompt).
- 📄 They treat text-to-SQL as a 2-stage system: **retrieval of relevant examples + LLM generation**. They focus on improving retrieval quality, not the SQL generator itself.
- 📄 They build an evaluation dataset using **BIRD**-style complex SQL, then make it harder by using an LLM to **generalize questions** (reduce “leakage” from overly specific questions).
- 📄 They use an LLM to generate (a) **summaries** for indexing and (b) **relevancy labels** for evaluating recall@k; then iterate on the summary prompt until metrics improve.
- 🧠 Why summaries help: embeddings over natural-language summaries align better with natural-language questions than embeddings over SQL tokens, especially for business logic encoded in filters/joins.

## 1. Prerequisites — concepts you need first

- **Text-to-SQL**: converting a natural-language question into an executable SQL query. (📄)
- **Few-shot learning (in-context learning)**: put a few examples in the prompt to steer an LLM’s output. (📄)
- **Retrieval**: selecting relevant examples from a library given the user question. (📄)
- **Embedding**: mapping text to a vector; similar meanings map to nearby vectors. (🧠)
- **Vector search / top‑k**: find the k nearest vectors to a query vector by cosine similarity / dot product. (🧠)
- **Recall@k**: fraction of queries where a relevant item appears in the top k retrieved results. (📄)

## 2. The problem

### Context and requirements

- 📄 Real businesses have lots of “SQL that matters” (canonical metrics, finance logic, compliance filtering).
- 📄 A useful text-to-SQL system should not only generate syntactically valid SQL; it should generate SQL that matches **business definitions**.
- 📄 A common practical approach: maintain a repository of trusted SQL examples and retrieve the most relevant ones for few-shot prompting.

### Why retrieving raw SQL often underperforms

🧠 Embedding raw SQL has mismatches with natural language:

- SQL contains many tokens that don’t correlate with user intent: join syntax, alias names, boilerplate filters, CTE scaffolding.
- Business logic is frequently encoded as *compound conditions* and *window functions*, which embeddings may not “read” as intentful English.
- Many user questions use business terms not present verbatim in SQL (e.g., “active revenue” might mean “paid and not returned”).

So the retrieval stage becomes the bottleneck: you can have a strong generator, but if you retrieve the wrong examples, you’ll steer the model wrong.

## 3. The solution at a glance

```mermaid
flowchart LR
  Q["User question (NL)"] --> QE["Embed question"]
  subgraph IDX["Example library"]
    SQL["SQL snippet"] --> SUM["Synthetic summary (LLM)"]
    SUM --> EV["Embed summary"]
    EV --> VDB["Vector index"]
  end

  QE -->|"#quot;top-k#quot;"| VDB
  VDB --> EX["Retrieved summaries + SQL"]
  EX --> PROMPT["Few-shot prompt"]
  PROMPT --> LLM["LLM generates SQL"]
```

One-paragraph explanation:

- 📄 For each stored SQL query, generate a **synthetic natural-language summary** that captures objective, tables, calculations, filters, and suggested modifications. Index the summaries (not raw SQL) for retrieval. At query time, embed the user question, retrieve top‑k summaries, then include those examples in the prompt to the SQL-generating LLM.

## 4. How it works — step by step

### Running example: “month-over-month growth” is not what it sounds like

📄 The post gives an example where a naive query computes month-over-month revenue, but a “finance-accurate” query uses:

- revenue recognition rules (paid, shipped/completed, not returned),
- 28-day fiscal periods,
- rolling windows and lags.

That’s the key motivation: the “right SQL” is shaped by business logic and is best reused from a repository.

### 4.1 Index construction (offline)

1. 📄 Take an existing SQL query from your repository.
2. 📄 Use an LLM to generate a detailed synthetic summary of what it does.
3. 🧠 Embed the summary into a vector (e.g., 768–3072 dims depending on the model).
4. 🧠 Store vector + metadata (SQL text, tables referenced, tags, owner) in a vector index.

### 4.2 Retrieval at runtime

1. 📄 User asks a question (NL).
2. 🧠 Embed the question.
3. 🧠 Do vector top‑k search over *summaries*.
4. 📄 Insert retrieved examples into the prompt as few-shot context.
5. 📄 LLM outputs SQL (optionally with explanation).

### 4.3 Evaluation loop

📄 They iterate like this:

1. Build a test set (start with synthetic; then use more complex data).
2. Add noise (irrelevant examples) to test robustness.
3. Measure recall@5 / recall@10 for:
   - embedding SQL directly (baseline),
   - embedding synthetic summaries generated by different prompts.
4. Improve the summary-generation prompt until recall improves.

## 5. Deep dive — internals

### 5.1 What exactly is a “synthetic summary”?

📄 In their final prompt, the summary includes:

1. main objective,
2. tables used,
3. key operations,
4. metrics/calculations,
5. filters/conditions,
6. expected output + business relevance,
7. 2–3 modifications/extensions,
8. possible questions the query answers.

🧠 Why these fields help retrieval:

- They create *multiple lexical hooks* that match the way users ask questions.
- They normalize away SQL syntax differences (aliases, join style).
- Suggested modifications act like “nearby intents,” improving recall for adjacent queries.

### 5.2 Why “embedding the SQL” is a weaker retrieval signal

🧠 Two reasons:

1. **Token mismatch**: users ask “paid, not returned” while SQL uses `payment_status = 'paid' AND return_date IS NULL`.
2. **Noise dominance**: in vector models, long sequences with lots of boilerplate can dilute semantically critical parts.

Summaries turn the SQL into a compact intent description closer to question language.

### 5.3 Worked example: cosine similarity with summary vs SQL

💭 Hypothetical setup:

- Query intent: “Revenue for paid, non-returned orders, grouped by 28-day fiscal period, compare to previous period.”
- User question: “What is our 4-week revenue growth, excluding refunds?”

Let:

- \(e_q\) = embedding(question)
- \(e_{sql}\) = embedding(raw SQL text)
- \(e_{sum}\) = embedding(summary text)

We rank by cosine similarity:

\[
\cos(e_q, e_x) = \frac{e_q \cdot e_x}{\|e_q\|\|e_x\|}
\]

💭 Typical qualitative outcome:

- \( \cos(e_q, e_{sum}) \) is higher because the summary explicitly contains “exclude returned/refunded”, “4‑week/28‑day period”, “growth vs previous period”.
- \( \cos(e_q, e_{sql}) \) is lower because SQL includes a lot of syntax and “28” appears as window frames and date arithmetic, not explicitly as “4‑week”.

Important: this is not guaranteed; it depends on your embedding model, summary prompt quality, and how well summaries avoid hallucination.

### 5.4 Building the test set: why they switched to BIRD

📄 They first used simple synthetic queries and got “suspiciously high” scores (recall@5 ~0.95), indicating the test was too easy.

📄 They moved to the BIRD dataset (they call it “BirdSQL”), which is designed for large-scale, value-grounded text-to-SQL.

📄 Official BIRD stats (paper/site):

- **12,751** question–SQL pairs
- **95** databases
- **33.4 GB** total DB size
- many professional domains (paper + website)  
  (BIRD paper/site)

Note: 📄 the blog text mentions “over 1,500 queries”; the official benchmark reports 12,751 pairs. Treat “1,500” as either a subset or an imprecision in the blog; do not rely on it for sizing decisions.

### 5.5 Preventing evaluation leakage by rewriting questions

📄 They observed many dataset questions were too specific (they “leak” query details), which inflates retrieval metrics.

📄 They used an LLM to rewrite questions into more generalized versions (intent without exact constants/clauses).

🧠 This is a critical evaluation practice:

- If your questions contain column names, literal values, and clause structure, you’re measuring string similarity, not intent matching.

### 5.6 Labeling relevancy with an LLM (and the risk)

📄 Because BIRD didn’t include question–snippet relevancy labels in the format they needed, they used GPT to label whether a snippet/table is relevant to a question.

🧠 Risks and mitigations:

- **Label bias**: the model might be systematically optimistic (“everything seems relevant”).
- **Label leakage**: if the labeler sees the gold SQL, it may overfit.
- **Mitigations (💭)**: use double-labeling + disagreement review; hold out a human-labeled subset; test label stability across prompts/models.

### 5.7 Prompt evolution: why the “detailed prompt” won

📄 They tried:

- a simple prompt (short summary) → recall@5 worse than baseline,
- a role-based prompt (data analyst persona) → modest improvement,
- a detailed prompt with explicit fields and examples → best recall@5 (~0.91) and recall@10 (~0.94).

🧠 Key principle: **retrieval wants discriminative descriptors**, not “shortness.”

### 5.8 Productionization tips: caching and batching

📄 They call out:

- **Prompt caching**: reuse static instructions/examples; only send the variable part (the SQL query) to reduce cost/latency.
- **Batching**: summarize many queries in one request to reduce per-call overhead and cost (they mention up to ~50% cost savings for batching, depending on provider/pricing).

## 6. Scaling & performance math

💭 Suppose you have 50,000 canonical SQL queries (large org).

- Summary length: ~600 tokens average.
- Embedding vector: 1536 floats (common), 4 bytes/float = ~6 KB/vector.
- Vector storage: \(50{,}000 \times 6\text{ KB} \approx 300\text{ MB}\) raw vector memory (plus index overhead).

This fits on a single node, but recall that ANN indexes (HNSW/IVF) add overhead. At 10× (500k queries), you’re in multi-GB territory and need sharding/partitioning.

Performance bottlenecks:

- **Embedding latency**: per user query (online) + per summary (offline).
- **Index query latency**: usually <10–50 ms for moderate sizes.
- **Prompt length**: few-shot examples can explode token count; summaries can be long. You may need top‑k tuning and truncation.

## 7. Design decisions & alternatives

### Summary-index vs SQL-index vs hybrid

| Retrieval target | Pros | Cons | When it wins |
|---|---|---|---|
| 📄 Summary index | Better NL alignment; captures business logic | Summaries can hallucinate; requires prompt iteration | Business-heavy analytics; many domain terms |
| 🧠 SQL index | No hallucination in indexed text | Poor NL alignment; syntax noise | Power users ask with column names; small schema |
| 🧠 Hybrid (summary + SQL + schema) | Best of both; robust | More infra; more tuning | Large orgs; high stakes accuracy |

### Alternatives to retrieval-based few-shot

- 🧠 Fine-tune a model on internal SQL: strong but expensive; brittle across schema changes; needs governance.
- 🧠 Rule-based templates: reliable for narrow tasks; doesn’t scale to arbitrary queries.
- 🧠 Tool-augmented agents: can iteratively query schema/catalog and refine SQL, but needs tight guardrails.

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| Summary hallucination (wrong tables/filters) | Low exec accuracy; retrieval returns “nonsense” examples | Wrong SQL generation | Regenerate summaries; tighten prompt; add validation | Use schema-aware summarization; unit tests on summaries |
| Evaluation leakage | Unusually high recall | Overestimates real quality | Harden dataset; rewrite questions | Strict splits; remove constants/column names |
| Drift: SQL repository changes | Retrieval degrades over time | Wrong examples | Re-embed; re-summarize | Incremental pipelines; versioning |
| Long prompts (token blowup) | High latency/cost | Slow responses | Reduce k; truncate; summarize summaries | Budgeted prompting; caching |
| Poisoned examples / prompt injection in SQL comments | Security review findings | Data exfiltration / wrong queries | Sanitize inputs; strip comments | Treat SQL repo as untrusted input; policy checks |

## 9. Critical evaluation

- **Strengths**
  - 📄 Simple idea with measurable gains; focuses on the real bottleneck (retrieval).
  - 📄 Emphasizes evaluation discipline (noise robustness, harder datasets).
  - 🧠 Fits well with Postgres-based stacks (pgvector + SQL repo + metadata).

- **Weaknesses / hidden assumptions**
  - 📄 They use LLMs for both summaries and labels; this risks a “model grades itself” feedback loop.
  - 🧠 Summaries can encode *interpretations* not present in the SQL; if you treat them as truth, you can mislead generation.

- **Improvements (hypothetical)**
  - 💭 Add automated checks: parse SQL, extract tables/columns, ensure summary mentions them (consistency tests).
  - 💭 Use a small human-labeled eval set to calibrate recall metrics and labeler bias.

## 10. Interview angle (Staff / Principal)

### How to present this design

- 📄 “We treat text-to-SQL as retrieval + generation. We improved retrieval by generating natural-language summaries of canonical SQL queries and indexing those summaries. This improved recall@k and robustness to noise, which downstream improved generation accuracy.”

### Follow-up questions with model answers

- **Q: Why not just embed SQL?**  
  🧠 SQL embeddings often underperform because user questions are NL and SQL has lots of syntax noise; summaries align better with intent and business language.

- **Q: How do you prevent summary hallucinations from hurting you?**  
  🧠 Add consistency checks between SQL parse results and summary; version summaries; monitor exec accuracy; fall back to SQL-index when summary confidence is low.

- **Q: What metric do you optimize?**  
  📄 They optimize recall@k for retrieval; in production you’d also track end-to-end execution accuracy and user satisfaction.

### Common mistakes

- Using an easy test set and shipping a “90% recall” result that collapses in the real world.
- Measuring retrieval recall but not measuring end-to-end correctness (exec accuracy).
- Ignoring prompt-length and cost constraints.

## 11. Key insights & reusable patterns

- 📄 Summarization can be a **retrieval feature engineering** step, not just UX.
- 🧠 If your retriever and queries are in different languages (SQL vs NL), translate one side (summaries).
- 📄 Build an evaluation loop early; it will guide prompt design.

## 12. Common misconceptions

- “Better SQL generation solves text-to-SQL.”  
  📄 Often retrieval is the bottleneck when you rely on few-shot examples and canonical business logic.

- “Shorter summaries are always better.”  
  📄 Their results show detailed, structured summaries can improve recall.

## 13. Revision cheat sheet

- **System**: NL question → retrieve examples → few-shot prompt → generate SQL
- **Trick**: generate synthetic summaries of SQL; embed summaries for retrieval
- **Evaluate**: recall@5 / recall@10, robustness to irrelevant examples
- **Harden**: rewrite questions to reduce leakage; watch hallucination + label bias

## 14. Self-test questions

1) Why can embedding summaries outperform embedding SQL for retrieval?  
<details><summary>Answer</summary>
🧠 Summaries translate SQL into natural language aligned with user questions and reduce syntax noise, so vector similarity better reflects intent and business logic.
</details>

2) What is recall@5 in this context?  
<details><summary>Answer</summary>
📄 For each test question, check whether at least one “relevant” example appears in the top 5 retrieved items; recall@5 is the fraction of questions where that’s true.
</details>

3) Why rewrite dataset questions for evaluation?  
<details><summary>Answer</summary>
📄 To reduce leakage: if the question contains query constants/structure, retrieval is artificially easy and the measured recall won’t reflect real user questions.
</details>

## References

- Tiger Data — [Enhancing Text-to-SQL With Synthetic Summaries: A Few-Shot Learning Approach](https://www.tigerdata.com/blog/enhancing-text-to-sql-with-synthetic-summaries)
- BIRD benchmark — [bird-bench.github.io](https://bird-bench.github.io/)
- BIRD paper (NeurIPS 2023) — [Can LLM Already Serve as A Database Interface?](https://proceedings.neurips.cc/paper_files/paper/2023/file/83fc8fab1710363050bbd1d4b8cc0021-Paper-Datasets_and_Benchmarks.pdf)

