# Building a Secure RAG with Python, LangChain, and OpenFGA — Explained

> **Source:** [Building a Secure RAG with Python, LangChain, and OpenFGA](https://auth0.com/blog/building-a-secure-rag-with-python-langchain-and-openfga/) · Auth0 · (accessed 2026-11-29)
> **Related sources used:** [OpenFGA Concepts](https://openfga.dev/docs/concepts) · [OpenFGA Configuration Language (and Zanzibar mapping)](https://openfga.dev/docs/configuration-language) · [Zanzibar: Google’s Consistent, Global Authorization System (PDF)](https://research.google/pubs/pub48190/) · Sample code: `auth0-ai-samples/authorization-for-rag/langchain-python` ([`main.py`](https://raw.githubusercontent.com/auth0-samples/auth0-ai-samples/main/authorization-for-rag/langchain-python/main.py), [`fga_init.py`](https://raw.githubusercontent.com/auth0-samples/auth0-ai-samples/main/authorization-for-rag/langchain-python/scripts/fga_init.py), [`memory_store.py`](https://raw.githubusercontent.com/auth0-samples/auth0-ai-samples/main/authorization-for-rag/langchain-python/helpers/memory_store.py))
> **Access notes:** The Auth0 post was fully fetchable as text; inline diagrams were referenced but not embedded in fetched text. OpenFGA docs were accessible. Zanzibar paper was accessible.
> **Reading time:** ~45–60 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

**📄 From the source:** Auth0/Okta’s Juan Cruz Martinez walks through securing a Python **RAG** pipeline so users only see content they’re authorized to view. The key constraint is that the **LLM must never receive unauthorized text in its prompt context**.

**📄 The authorization challenge in RAG.** RAG retrieves relevant chunks from a dataset and uses them to answer questions. If the dataset contains confidential docs, a naïve vector retriever can pull back restricted text for the wrong user. The post says authorization must be:
- **Accurate**: only allowed data passes.
- **Performant**: checks are fast even on large datasets.
- **Adaptive**: permissions/relationships change over time (roles move, projects change, docs get shared/unshared).

**📄 Proposed workflow.** The workflow is:
1. Retrieve top-\(k\) candidate documents using embeddings + similarity search.
2. For each candidate document, ask an FGA system whether the user has a “can view” relationship.
3. Drop unauthorized documents.
4. Prompt the LLM with only the authorized context and generate the answer.

**📄 The components used.**
- **LangChain**: composes the RAG pipeline pieces (loading docs, embeddings/vector store, prompting, LLM call).
- **LLMs (OpenAI in the demo)**: generate embeddings for similarity search and generate the final response text (the post notes you can swap providers).
- **OpenFGA / Okta FGA**: a fine-grained authorization service that decides whether a user has a relationship like `viewer` on a document.
  - The post distinguishes **direct relationships** (stored) vs **indirect relationships** (inferred via the model).

**📄 Implementation (step-by-step, as shown).**
- **Prereqs**: Python 3.8.1+, an Okta FGA account, and an OpenAI API key.
- **Clone & install**: clone `auth0-ai-samples`, create a venv, install dependencies.
- **Repo structure**: `main.py` defines the chain, `docs/*.md` contains sample public/private docs, helpers build an in-memory vector store, and `scripts/fga_init.py` initializes the authorization model and tuples.
- **RAG chain**: `main.py` wires a chain that uses an `FGARetriever` (from the Auth0 AI SDK for Python) to wrap the base retriever and build a `ClientBatchCheckItem` per candidate document, asking whether `user:<id>` has `viewer` on `doc:<id>`.
- **Okta FGA setup**: in the Okta FGA dashboard, create a store (if prompted), create an authorized client, then copy the `Store ID`, `Client ID`, and `Client Secret` into `.env` (plus `FGA_API_URL`, `FGA_API_AUDIENCE`, and the OpenAI key).
- **Configure model & tuples**: run `python ./scripts/fga_init.py`.
  - **📄 Model shown**: types `user` and `doc`; relations on `doc` are `owner` and `viewer`, and `viewer` allows `[user, user:*]`.
  - **📄 Tuples shown**: one tuple makes a “public doc” viewable by everyone (`user:*`), and one tuple grants the “admin” user access to the private doc.
- **Query demo**: ask the same question (“What is the forecast for ZEKO?”) as two users: `juan` and `admin`.
  - **📄 Output shown**: Juan’s response says the retrieved context doesn’t contain a forecast (because he can’t access the private doc). Admin’s response includes a bearish forecast with concrete numbers (because he can).

**📄 Conclusion.** The post frames this as a flexible pattern you can adapt to other vector stores and LLMs, and emphasizes that coupling retrieval with authorization prevents data leaks and supports security/compliance requirements.

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| **RAG (Retrieval-Augmented Generation)** | Retrieve relevant docs/chunks at query-time (often via vector similarity search) and feed them as context to the LLM. |
| **Authorization-aware retrieval** | Ensuring only authorized retrieved text is used to build the LLM prompt. |
| **FGA (Fine-Grained Authorization)** | Permission checks at the level of individual resources and relationships (e.g., `viewer` on a specific `doc`). |
| **OpenFGA / Okta FGA** | Zanzibar-inspired authZ engine using an authorization model + relationship tuples to answer allow/deny queries. |
| **Authorization model** | Declarative type/relation schema that defines how access is computed (direct and inferred). |
| **Relationship tuple** | A stored fact like `(user, relation, object)` used to grant access. |
| **`user:*`** | Wildcard principal meaning “any user”, used for public access in the tutorial. |
| **LangChain** | Library for composing LLM apps (document loading, vector stores, prompts, chains). |
| **Embeddings** | Numeric vectors representing meaning, used for similarity search. |
| **Vector store / similarity search** | An index over embeddings that returns nearest items to a query vector. |
| **FAISS** | Vector similarity library used as the sample’s vector store backend. |
| **Auth0 AI SDK (Python)** | The sample uses its retriever wrapper to integrate authorization into retrieval. |
| **`FGARetriever`** | Retriever wrapper that filters retrieved docs by querying OpenFGA per candidate doc. |
| **`ClientBatchCheckItem`** | The check request item created per doc candidate, containing `(user, relation, object)`. |
| **Prompt injection** | Malicious instructions embedded in docs that try to override the model’s intended behavior. |

## TL;DR (5 bullets max)

- **Secure RAG requires authorization-aware retrieval**: don’t just “retrieve then answer”—ensure the model never sees unauthorized chunks. (📄)
- **OpenFGA implements a Zanzibar-style relationship graph** (tuples + a model) that can answer “can user U view doc D?” at request time, and can also list all docs U can view. (📄/🧠)
- **The tutorial’s core pattern is post-retrieval filtering**: run vector search, then batch-check each candidate doc in OpenFGA and drop unauthorized results before building the LLM prompt. (📄)
- **Pre-retrieval filtering is often faster/cleaner at scale**: restrict the candidate set *before* vector search using `ListObjects` or index partitioning, but it has its own complexity. (🧠)
- **Production-ready designs need caching, “deny by default”, and failure-mode thinking**: treat FGA as part of your safety boundary and plan for outages/latency. (🧠)

## 1. Prerequisites — concepts you need first

### RAG (Retrieval-Augmented Generation)

- **What it is**: a pattern where you retrieve relevant documents/chunks (often via embeddings/vector search) and then prompt an LLM with the retrieved text as context.
- **Why you need it here**: RAG is the *leak boundary*—anything placed into `{context}` is text the model can see. Secure RAG means *unauthorized text never reaches the prompt*. (📄/🧠)
- **How it works (high level)**:
  1. Embed the question.
  2. Retrieve top-\(k\) chunks.
  3. Filter/authorize chunks.
  4. Build a prompt with only authorized context.
  5. Generate an answer.
- **Worked example (💭)**: ask “What is the forecast for ZEKO?” If the “forecast” only exists in a private doc, a secure RAG system must return “I don’t have that info in my accessible context” for a non-admin user.

### Vector embeddings + similarity search

- **What it is**: convert text into vectors \(v \in \mathbb{R}^d\), then retrieve nearest vectors to the query vector using cosine/dot/L2.
- **Why you need it here**: embeddings are how the tutorial retrieves “candidate docs” *before* authorization filtering; without auth-aware design, the retriever can pick forbidden docs. (📄/🧠)
- **How it works (high level)**:
  - Offline: embed each chunk and store in a vector index (FAISS in the sample).
  - Online: embed the query and perform approximate top-\(k\) nearest neighbor search.
- **Worked micro-example (💭)**: if \(q=[1,0]\), \(d_1=[0.9,0.1]\), \(d_2=[0,1]\), then \(q \cdot d_1 > q \cdot d_2\), so \(d_1\) is retrieved first.

### RBAC vs ABAC vs ReBAC (three common authorization models)

- **What it is**:
  - **RBAC**: users have roles, roles grant permissions.
  - **ABAC**: policies evaluate attributes (user, resource, context).
  - **ReBAC**: permissions are implied by graph relationships (who is connected to what).
- **Why you need it here**: real document sharing often looks like ReBAC (teams, folders, org graphs). That’s why Zanzibar/OpenFGA-style systems show up in secure RAG patterns. (🧠)
- **How it works (worked example, 💭)**:
  1. RBAC: `role=admin` → can view private docs.
  2. ABAC: allow if `user.department == doc.department`.
  3. ReBAC: allow if `user ∈ team` and `team owns folder` and `doc ∈ folder`.

### Zanzibar-style authorization (relationship tuples + a model)

- **What it is**: a global authorization model where access is derived from relationship tuples plus a declarative model describing how relations imply permissions. (📄)
- **Why you need it here**: it’s designed to answer large numbers of “can user U do X on object O?” checks (or list allowed objects) efficiently, which matches request-time filtering for RAG. (🧠)
- **How it works (worked example, 🧠)**:
  ```
  user:alice viewer doc:123
  ```
  A “check” evaluates whether a tuple exists (directly or via computed relations) granting `viewer` on that doc.

### OpenFGA / Okta FGA (an FGA engine inspired by Zanzibar)

- **What it is**: an authorization system that evaluates access decisions using an **authorization model** (types/relations) + **tuples** (facts). (📄)
- **Why you need it here**: the tutorial uses OpenFGA as the enforcement point that decides which retrieved documents are safe to include in the prompt context. (📄)
- **How it works (worked example, 📄)**:
  ```
  type doc
    relations
      define viewer: [user, user:*]
  ```
  Then a batch of checks (one per candidate doc) returns allow/deny, and the retriever drops unauthorized docs.

## 2. The problem

### Context and requirements

- **Functional requirement**: answer user questions using internal documents, *but only* using documents the user is allowed to see. (📄)
- **Security requirement**: the LLM must not be exposed to unauthorized context (prompt data leakage). (📄)
- **Operational requirement**: authorization changes (a doc is shared/unshared) should take effect quickly without rebuilding the vector index. (🧠)

### Previous architecture and why it broke

- **Naïve RAG**: embed all docs → vector search → stuff top-\(k\) chunks into the prompt → answer.
- **Why it breaks** (🧠):
  - Retrieval doesn’t know about ACLs/permissions, so unauthorized chunks can be retrieved.
  - “Filter after generation” (only hide the final answer) is too late—the model already saw the secret.
  - “Pre-filter by metadata” works only if permissions can be expressed as a simple attribute filter (often false in real org graphs).

### Why the new solution is necessary

- **We need authorization integrated into retrieval** so “context” is always permission-safe. (📄/🧠)
- **We need relationship-based authorization** to model real sharing semantics (teams, orgs, folders, public docs, etc.). (🧠)

## 3. The solution at a glance

### High-level diagram

```mermaid
flowchart LR
  U["User (id: juan)"] -->|question| API["RAG API (Python/LangChain)"]
  API --> E["Embeddings + Vector Search (FAISS)"]
  API --> FGA["OpenFGA (Zanzibar-style authZ)"]

  E -->|top-k candidate docs| API
  API -->|"BatchCheck: can user view doc?"| FGA
  FGA -->|allowed/denied per doc| API
  API -->|authorized context only| LLM["LLM (ChatOpenAI)"]
  LLM -->|answer| API --> U
```

### One-paragraph explanation

📄 From the source: the tutorial wraps a normal LangChain retriever with an `FGARetriever` that, for each retrieved document candidate, asks OpenFGA whether `user:<id>` has relation `viewer` on `doc:<doc_id>`. Only documents that pass authorization checks are included in the prompt.

## 4. How it works — step by step

### Running example (we’ll use this throughout)

We have two markdown documents:

- `doc:public-doc` — contains public information
- `doc:private-doc` — contains a private “ZEKO forecast”

We have two users:

- `user:juan` — should only see public docs
- `user:admin` — can see both docs

The question is:

- “What is the forecast for ZEKO?”

### End-to-end flow (numbered)

1. **User asks a question**: `question="What is the forecast for ZEKO?"`. (📄)
2. **Vector store retrieves candidates**: FAISS returns top-\(k\) documents by embedding similarity. (📄)
3. **Authorization filter runs**: for each candidate doc, build an OpenFGA `check` request for relation `viewer`. In the sample code this is a `ClientBatchCheckItem` constructed from doc metadata. (📄)
4. **Unauthorized docs are dropped**: only authorized docs remain. (📄)
5. **LLM is prompted with safe context**: prompt template includes `{context}` from authorized docs. (📄)
6. **Answer is generated** and returned to the user. (📄)

### Sequence diagram

```mermaid
sequenceDiagram
  autonumber
  participant U as User
  participant R as RAG service
  participant VS as Vector store (FAISS)
  participant F as OpenFGA
  participant L as LLM

  U->>R: question
  R->>VS: similarity_search(question, k)
  VS-->>R: [docA, docB, ...]
  R->>F: BatchCheck(user, relation="viewer", objects=[docA, docB, ...])
  F-->>R: allowed set (subset of docs)
  R->>L: prompt(question + authorized context)
  L-->>R: answer
  R-->>U: answer
```

## 5. Deep dive — internals

### 5.1 What the tutorial’s code actually does

📄 From the source (mirrored in the public sample code):

- Build a vector store from `Document` objects using FAISS + OpenAI embeddings.
- Wrap the retriever with `FGARetriever`, providing a `build_query` function that converts each doc into an OpenFGA check item:
  - `user = f"user:{user_id}"`
  - `object = f"doc:{doc.metadata['id']}"`
  - `relation = "viewer"`

This is visible in the sample `main.py`:

```python
# (From auth0-ai-samples) FGARetriever wraps a retriever and runs auth checks per doc
FGARetriever(
  retriever=self.vector_store.as_retriever(),
  build_query=lambda doc: ClientBatchCheckItem(
    user=f"user:{user_id}",
    object=f"doc:{doc.metadata.get('id')}",
    relation="viewer",
  ),
)
```

📄 From the sample `fga_init.py`, the authorization model is deliberately minimal:

- Types: `user`, `doc`
- Relations on `doc`: `owner`, `viewer`
- The `viewer` relation allows `user` and `user:*` (type-bound public access) as directly related user types.
- Tuples:
  - `user:* viewer doc:public-doc` (everyone can view the public doc)
  - `user:admin viewer doc:private-doc` (only admin can view the private doc)

### 5.2 OpenFGA / Zanzibar model (what’s happening under the hood)

In simple terms: **OpenFGA answers “can this user do this action on that object?” by evaluating a typed relationship graph** defined by a model (rules) plus tuples (facts).

📄 From OpenFGA docs and the Zanzibar paper:

- **Authorization model**: a declarative “schema” defining object types and relations, plus rules for how relations are computed (e.g., unions, intersections, tuple-to-userset).
- **Relationship tuples**: facts of the form \((user, relation, object)\), e.g. \((user:admin, viewer, doc:private-doc)\).
- **Check**: answers `allowed=true/false` for a specific `(user, relation, object)` triple.
- **ListObjects / ListUsers**: derived queries that return all objects a user can access, or all users with access.

🧠 Engineering knowledge: Zanzibar-style engines typically evaluate authorization as graph reachability over a typed relationship graph:

- A “relation” like `viewer` can be:
  - **direct** (a tuple exists), and/or
  - **computed** (implied via other relations), and/or
  - **tuple-to-userset** (permissions inherited across object links, e.g. folder → doc)

Even if your model is simple today (direct tuples), the core value is that you can evolve to richer ReBAC without rewriting your app logic.

**Worked example (💭 tiny, but matches the tutorial’s shape):**

- Tuples:
  - `user:* viewer doc:public-doc`
  - `user:admin viewer doc:private-doc`
- Question: does `user:admin` have `viewer` on `doc:private-doc`?

Evaluation is basically: “is there a tuple that directly grants it (or is it implied by model rules)?”

```mermaid
flowchart TD
  Q["Check(user:admin, viewer, doc:private-doc)"]
  Model["Authorization model, defines valid types/relations"]
  Tuples["Tuple store, e.g. user:admin viewer doc:private-doc"]
  Eval["Evaluator, resolves direct + computed relations"]
  Allow["allowed = true"]
  Deny["allowed = false"]

  Q --> Model
  Q --> Tuples
  Model --> Eval
  Tuples --> Eval
  Eval -->|"direct tuple found"| Allow
  Eval -->|"no path found"| Deny
```

### 5.3 Post-retrieval vs pre-retrieval filtering (the key design choice)

The tutorial demonstrates **post-retrieval filtering**:

- 📄 From the source: retrieve candidates first, then check each candidate doc with OpenFGA and keep only allowed docs.

#### Post-retrieval filtering (shown in the article)

- **Algorithm** (🧠):
  1. Run vector search → top-\(k\) doc IDs.
  2. Call OpenFGA `BatchCheck` for those \(k\) doc IDs.
  3. Keep allowed docs; drop the rest.
  4. Prompt LLM with allowed docs only.

- **Pros** (🧠):
  - Easy to bolt onto existing RAG stacks (no index rebuild).
  - Works with complex permissions (graph-based) without encoding them into the vector index.
  - If \(k\) is small, the extra authZ cost can be modest.

- **Cons** (🧠):
  - You might retrieve mostly unauthorized docs, wasting vector search work and potentially increasing latency.
  - You must be careful about *side channels*: even if unauthorized docs are dropped, logs/metrics must not leak their contents or IDs inappropriately.

#### Pre-retrieval filtering (often needed at scale)

Pre-retrieval filtering tries to ensure vector search only considers authorized docs.

Common approaches (🧠):

- **Approach A: “Authorize then search” via `ListObjects`**
  - Ask OpenFGA: “list all `doc` objects where `user:juan` has `viewer`”.
  - Use that set as a filter for vector search (or as a candidate set to search over).
  - Works well when each user’s accessible doc set is not huge.

- **Approach B: Partitioned indexes**
  - Maintain separate vector indexes per tenant/org, or per coarse access segment.
  - Then do fine-grained OpenFGA checks only within the partition.

- **Approach C: Hybrid**
  - Use cheap metadata filters first (tenant/org), then post-filter with OpenFGA for fine-grained rules.

Trade-off summary (🧠):

- Post-filter is simplest and robust.
- Pre-filter reduces wasted retrieval work but needs careful engineering around large accessible sets, caching, and consistency.

### 5.4 Why this is “secure” (and what is still your job)

In simple terms: **it’s “secure” because the system enforces “no unauthorized text enters the prompt”, but you still need defense-in-depth around docs, tools, and logs.**

📄 From the source: the model never sees unauthorized context because the filter is applied before prompt construction.

🧠 Engineering knowledge: “secure RAG” is bigger than filtering.

You still need to handle:

- **Prompt injection via authorized docs**: a doc the user *is* allowed to see can still contain malicious instructions. Mitigate with system prompts, tool sandboxing, and output constraints.
- **Data exfiltration via tools**: if your agent has tools, ensure tool authorization is independent of doc access control.
- **Logging**: never log raw retrieved context (or do so only in redacted/secured sinks).

**Threats and mitigations (🧠):**

| Boundary | What can go wrong | What to do |
|---|---|---|
| **Retrieval boundary** (vector search → candidates) | Unauthorized docs are retrieved (expected) and accidentally passed onward | Always gate prompt construction on allow-list; treat deny as “drop” |
| **Authorization dependency** (OpenFGA) | Timeouts/outage cause “fail-open” leakage | Fail closed for sensitive corpora, add circuit breaker + clear UX messaging |
| **Prompt boundary** (authorized docs → model) | Prompt injection in authorized docs | System prompt hardening, content filtering, instruction hierarchy, eval/red-team |
| **Tool boundary** (agent actions) | Tools can access data the user can’t | Separate tool authZ from doc authZ, enforce per-tool scopes |
| **Observability boundary** | Logs/metrics/traces leak doc contents or IDs | Redact, hash, or avoid logging retrieved text, restrict access to telemetry |

## 6. Scaling & performance math

💭 Assumption / hypothetical: you serve 200 QPS of RAG queries, you retrieve \(k=20\) candidate docs per query, and you use OpenFGA `BatchCheck` for all \(k\) docs.

- **AuthZ check volume**: \(200 \times 20 = 4{,}000\) doc checks/sec.
- **If OpenFGA p95 for a batch-check is 10 ms** (hypothetical), this is feasible, but you must capacity-plan:
  - CPU for graph evaluation
  - cache hit rates
  - tail latency amplification under spikes

Key bottlenecks (🧠):

- **BatchCheck fanout**: you want *one* network hop per query, not \(k\) separate calls.
- **Vector retrieval wasted work**: if only 10% of retrieved docs are authorized, you’ll often need to fetch more than \(k\) to end up with enough authorized context; that increases both vector and authZ load.

Mitigations (🧠):

- Cache `(user, relation, object)` results for short TTLs (seconds/minutes) with invalidation on permission writes if possible.
- Consider pre-filtering for high-cardinality/low-sharing datasets.
- Use “deny by default” on errors: if OpenFGA is down, return “cannot answer” rather than risk leakage.

## 7. Design decisions & alternatives

### Why OpenFGA / Zanzibar-style ReBAC here?

- 📄 From the source: it’s used to enforce fine-grained permissions over documents in RAG.
- 🧠 Engineering knowledge: ReBAC is a good fit because document access usually depends on relationships (org membership, teams, folder inheritance, sharing links, etc.).

### Alternatives

- **Embed ACLs into the vector store metadata** (🧠)
  - Works for simple ACLs (tenant_id, department)
  - Breaks down for graph permissions (“viewer if member of team that owns parent folder…”)

- **Generate a per-user vector index** (🧠)
  - Very secure; retrieval is automatically scoped
  - Expensive to maintain if many users and frequent permission changes

- **Policy engines (OPA/Rego) + attributes** (🧠)
  - Good for ABAC-style checks
  - Harder for deep relationship graphs unless you implement graph traversal yourself

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
| --- | --- | --- | --- | --- |
| **OpenFGA latency spike** | p95/p99 authZ latency metrics, timeouts | Slow RAG, higher tail latency | Fail closed (no context), degrade to “no answer” | Caching, BatchCheck, autoscaling |
| **OpenFGA outage** | health checks fail | Risk of either outage or data leak if fail-open | Prefer fail-closed | HA deployment, circuit breakers |
| **Stale permissions** | user reports / audits | User sees too much/too little | Reconcile tuples/model, replay events | Strong write-path durability, monitoring on tuple writes |
| **Vector store returns wrong doc IDs** | tests, anomalies | Missing context or wrong context | Rebuild index, validate metadata | Deterministic doc IDs + integrity checks |
| **Prompt injection in authorized docs** | red-teaming, evals | Model follows malicious instructions | Add guardrails | Content scanning, prompt hardening |

Operational notes (🧠):

- Treat OpenFGA as part of your *security boundary*; version and audit your authorization model changes.
- Add **authorization unit tests**: known users + docs should produce expected allow/deny.
- Add **RAG safety tests**: ensure unauthorized doc content never appears in prompts/answers.

## 9. Critical evaluation

- **Strength**: the post demonstrates the “minimum viable” secure RAG pattern: authorization gate before prompt. (📄)
- **Hidden assumption**: documents are retrieved as whole documents; real systems do chunk-level retrieval, so you must decide whether you authorize at document, section, or chunk granularity. (🧠)
- **Likely improvement**: combine coarse pre-filter (tenant/org) with fine-grained OpenFGA post-filter to reduce wasted retrieval. (🧠)
- **Open question**: how to model permissions for *derived artifacts* (summaries, embeddings, cached answers). If you cache answers, the cache must be permission-aware. (🧠)

## 10. Interview angle (Staff / Principal)

### How to present this design in an interview

Explain it as “defense-in-depth for RAG”:

- **Goal**: prevent data leakage through retrieval.
- **Approach**: enforce authorization at the retrieval boundary with a Zanzibar-style engine.
- **Key design choice**: post-filter vs pre-filter and how you scale it.
- **Reliability stance**: fail closed on authZ errors; treat authZ as a hard dependency for sensitive datasets.

### Follow-up questions with model answers

- **Q: Why not just filter the final answer?**  
  **A:** Because leakage happens when the model sees unauthorized context. Post-generation filtering is too late.

- **Q: How do you reduce authorization overhead?**  
  **A:** Batch checks, caching with short TTLs, and pre-filtering (ListObjects or partitions) when appropriate.

- **Q: What about chunk-level embeddings?**  
  **A:** Either authorize at document-level and inherit to chunks, or authorize each chunk if permissions differ inside a doc; the latter increases check volume and usually needs caching + grouping.

### Common mistakes

- Treating “secure RAG” as only an LLM prompt problem (it’s mainly a data access problem).
- Failing open when authZ is degraded.
- Logging retrieved context in plaintext.

## 11. Key insights & reusable patterns

- **Authorization-aware retrieval** is the core reusable idea.
- **Zanzibar/FGA** is a flexible way to model real-world sharing semantics.
- **Batching + caching** are mandatory once you hit real traffic.

## 12. Common misconceptions

- “If the user can’t see the final answer, it’s safe.” (False; the model already consumed secrets.)
- “Metadata filters are enough.” (Only for simple ABAC-style permissions.)

## 13. Revision cheat sheet

- **Post-filter**: vector search → `BatchCheck` → prompt.
- **Pre-filter**: `ListObjects`/partition → vector search within allowed set.
- **Fail closed**: if authZ can’t be evaluated, don’t answer with potentially sensitive context.

## 14. Self-test questions

<details><summary>Answer</summary>
What is the minimum requirement for “secure RAG” in this context?

You must ensure the LLM prompt context is built only from documents the user is authorized to view (authorization before generation).
</details>

<details><summary>Answer</summary>
Why does the tutorial’s approach count as “post-retrieval filtering”?

Because it retrieves candidate documents using vector similarity first, then checks permissions for those retrieved candidates and drops unauthorized ones.
</details>

<details><summary>Answer</summary>
Name one scenario where pre-retrieval filtering is clearly better.

When users can only access a tiny subset of a huge corpus and post-filtering would waste most retrieval work (and auth checks) on unauthorized candidates.
</details>

## ✅ Source coverage map

| Source section / point | What it says (1 line) | Where covered in this note |
|---|---|---|
| TL;DR | Authorization-aware filtering must happen before docs reach the model | `## 📰 The blog in plain English`, `## 3. The solution at a glance`, `## 4. How it works — step by step` |
| Intro: what is RAG | Retrieve domain data and feed it to an LLM for better answers | `## 📰 The blog in plain English`, `## 1. Prerequisites — concepts you need first` |
| The challenge | Ensure each user only accesses authorized information | `## 📰 The blog in plain English`, `## 2. The problem` |
| Accurate / Performant / Adaptive | Authorization requirements for secure RAG | `## 📰 The blog in plain English`, `## 6. Scaling & performance math` |
| Proposed solution overview | Integrate retrieval + user-specific authorization filtering + LLM generation | `## 📰 The blog in plain English`, `## 3. The solution at a glance` |
| LangChain section | LangChain assembles the RAG components | `## 📰 The blog in plain English`, `## 📖 Keywords used in this note` |
| LLMs section | Use embeddings + text generation, can swap providers | `## 📰 The blog in plain English`, `## 1. Prerequisites — concepts you need first` |
| FGA section | Relationships can be direct or inferred via the model | `## 📰 The blog in plain English`, `## 5.2 OpenFGA / Zanzibar model (what’s happening under the hood)` |
| Prereqs list | Python, Okta FGA account, OpenAI key | `## 📰 The blog in plain English` |
| Clone/install snippet | Clone repo, create venv, install requirements | `## 📰 The blog in plain English` |
| Sample repo structure | `main.py`, `docs/*.md`, helper scripts | `## 📰 The blog in plain English`, `## 5.1 What the tutorial’s code actually does` |
| Architecture diagram (referenced) | Diagram of the RAG architecture in the post | `## 3. The solution at a glance` (Mermaid recreation) |
| RAG chain code | `RAG` class sets up vector store, prompt, LLM, and chain | `## 5.1 What the tutorial’s code actually does` |
| `FGARetriever` explanation | Wrapper abstracts retriever from FGA query logic | `## 📰 The blog in plain English`, `## 5.1 What the tutorial’s code actually does` |
| Store creation note | First-time login may prompt store creation | `## 📰 The blog in plain English` |
| Create client steps | Create authorized client and copy credentials | `## 📰 The blog in plain English` |
| `.env` instructions | Fill FGA vars and OpenAI key | `## 📰 The blog in plain English` |
| Configure model | Run init script and verify model in explorer | `## 📰 The blog in plain English`, `## 5.1 What the tutorial’s code actually does` |
| Model text | Types `user`, `doc`, relations `owner`, `viewer: [user, user:*]` | `## 📰 The blog in plain English`, `## 5.1 What the tutorial’s code actually does` |
| Tuple creation | Public doc accessible to `user:*`, private doc accessible to `user:admin` | `## 📰 The blog in plain English`, `## 4. How it works — step by step` |
| Query snippet | Query as Juan then as Admin | `## 📰 The blog in plain English`, `## 4. How it works — step by step` |
| Example outputs | Juan can’t retrieve forecast, Admin can | `## 📰 The blog in plain English` |
| Conclusion | Secure, flexible, scalable authorization-aware RAG | `## 📰 The blog in plain English`, `## 11. Key insights & reusable patterns` |

## References

- Auth0: [Building a Secure RAG with Python, LangChain, and OpenFGA](https://auth0.com/blog/building-a-secure-rag-with-python-langchain-and-openfga/)
- OpenFGA docs: [Concepts](https://openfga.dev/docs/concepts)
- OpenFGA docs: [Configuration Language (includes Zanzibar mapping)](https://openfga.dev/docs/configuration-language)
- Google: [Zanzibar: Google’s Consistent, Global Authorization System](https://research.google/pubs/pub48190/)
- Sample code: [`auth0-ai-samples/authorization-for-rag/langchain-python`](https://github.com/auth0-samples/auth0-ai-samples/tree/main/authorization-for-rag/langchain-python)
