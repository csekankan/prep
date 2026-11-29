# How We Built Enterprise Search To Be Secure and Private — Explained

> **Source:** [How we built enterprise search to be secure and private](https://slack.engineering/how-we-built-enterprise-search-to-be-secure-and-private/) · Slack Engineering · 2025-03-07 (updated 2025-07-17)  
> **Related sources used:** [How We Built Slack AI To Be Secure and Private](https://slack.engineering/how-we-built-slack-ai-to-be-secure-and-private/) · [RFC 6749 (OAuth 2.0)](https://www.rfc-editor.org/rfc/rfc6749.html) · [RFC 9700 (OAuth 2.0 Security BCP)](https://www.rfc-editor.org/rfc/rfc9700.pdf)  
> **Access notes:** Source + related docs were accessible.  
> **Reading time:** ~45–65 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

This Slack Engineering post (by **Ian Hoffman**, Staff SWE, and **Claire Bowman**, Sr PM; March 2025, updated July 2025) explains how Slack built **enterprise search** that can retrieve results from external apps (starting with **Google Drive** and **GitHub**) while keeping Slack’s security/privacy guarantees intact.

The through-line is simple: **treat permissions as the source of truth, and avoid storing external data at rest inside Slack**.

1. **Slack’s non-negotiable security principles (stated explicitly).**
   - Customer data never leaves Slack’s **trust boundary** [the set of systems Slack controls and treats as “inside”].  
   - Slack does **not train LLMs on customer data**.  
   - Slack AI only operates on content a user can already access.  
   - Slack AI reuses enterprise compliance controls (encryption key management, data residency, etc.).

2. **Slack AI’s base architecture: “escrow VPC” + RAG.**
   - Slack runs closed-source LLMs in an **AWS escrow VPC** [an isolated network environment] so the model provider can’t access Slack customer data.  
   - Slack uses **RAG (retrieval augmented generation)** instead of training: it sends only the permissioned snippets needed for the task at runtime, and the model doesn’t retain the data.  
   - Slack uses the requesting user’s **ACL** [access-control list] to ensure the LLM only sees data the user can already see.  
   - They say they **don’t store Search Answer summaries**: they show them to the requester and discard them.

3. **What changes with enterprise search: external apps are now part of retrieval.**  
   Enterprise search “extends” Slack search to include up-to-date knowledge from external systems. The challenge is: external content has its own permissions and changes over time, and Slack must not accidentally leak it.

4. **Key design decision: federated, real-time search (no indexing external content in Slack).**  
   Slack decided: **“We never store data from external sources in our databases.”**  
   Instead of copying external documents into a Slack-owned index, they use a **federated, real-time approach**: at query time they call partners’ **public search APIs** and return the user’s permissioned results.
   - They add one important nuance: the **Slack client may cache** some data between reloads to serve UX features like filtering and previews (so “no storage” is about Slack backend persistence).

5. **How they keep external permissions correct: rely on real-time fetching + OAuth.**
   - Because results are fetched in response to a query, Slack avoids “staleness” [out-of-date content/permissions] that can happen if you ingest and index external content and later fall behind.  
   - To ensure the query only covers what the user can access in the external system, Slack uses **OAuth**: users authorize Slack to take specific actions on their behalf (e.g., read files they can access).  
   - Using OAuth means Slack can’t do more than the user authorized, and the actions are a subset of what the user could do directly.

6. **Control and transparency: explicit admin + user consent, and revocation.**
   - Slack admins must explicitly enable (“opt in”) each external source for the org, and can revoke access any time.  
   - Individual users also explicitly grant access before their external sources are used in search, and can revoke at any time.

7. **Least privilege: request only what you need.**
   - Slack emphasizes **principle of least privilege**: when connecting to an external system they request only the OAuth scopes needed for search, specifically **read scopes**.  
   - They also surface the scopes to admins and end users so it’s clear what Slack is asking for.

The post’s conclusion is that enterprise search inherits Slack AI’s “secure and private by default” stance, and extends it to external apps by avoiding server-side storage and relying on real-time, user-authorized API calls.

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| Slack | Collaboration product whose search and AI features are being extended. |
| “Searchable Log of all Communication and Knowledge” | Slack’s backronym and the conceptual framing for why search is core. |
| Slack AI | Slack’s AI feature set, used as the foundation for enterprise search and Search Answers. |
| Enterprise search | Slack search that also retrieves results from external applications (beyond Slack content). |
| External source / connected app | Third-party systems (e.g., Google Drive, GitHub) integrated into Slack search. |
| Federated search | Search architecture that queries external systems at request time rather than indexing their data locally. |
| Real-time approach | Fetching results on-demand so content/permissions are always current (no periodic sync lag). |
| Indexed search | Alternative approach: ingest external content into a local index; rejected here for privacy/correctness reasons. |
| Public search API | Partner-provided API Slack calls to retrieve permissioned results from external systems. |
| Trust boundary | The “inside” of Slack-controlled infrastructure where customer data is allowed to flow. |
| Privacy | Constraint that drives architecture choices (e.g., avoid storing external data at rest). |
| Security | Ensuring only authorized users can see results and external integrations don’t expand blast radius. |
| Compliance | Enterprise controls Slack already has (e.g., residency, encryption) that they reuse for AI features. |
| Least privilege | Security principle: request only minimal permissions necessary to do the job. |
| OAuth 2.0 | Authorization protocol Slack uses so users/admins can grant scoped access to external systems. |
| OAuth scopes | The specific permissions requested (Slack emphasizes read-only scopes for enterprise search). |
| Consent / opt-in | Requirement that admins and users must explicitly enable integrations before Slack uses them. |
| Revocation | Ability for admins/users to remove previously granted access at any time. |
| Access token | OAuth credential Slack uses to call external APIs on a user’s behalf. |
| ACL (access control list) | Permission set used to ensure Slack AI only operates on data the user can already access. |
| Permissioned results | Search results filtered so they include only objects the requesting user is allowed to see. |
| Staleness | Risk that an indexed copy of external data/permissions becomes out-of-date; avoided via real-time fetch. |
| Caching (client-side) | Slack client may temporarily cache data between reloads for UX (filtering/previews). |
| Escrow VPC | An AWS VPC isolation pattern Slack uses so model providers cannot access customer data. |
| AWS | Cloud provider hosting Slack’s infrastructure and the escrow VPC. |
| LLM | Large language model used for AI Answers; not trained on customer data per Slack’s policy. |
| Closed-source LLM | Third-party model whose weights are not open; runs inside Slack’s controlled environment. |
| RAG | Retrieval Augmented Generation, sending only retrieved snippets to the LLM at runtime. |
| Runtime-only context | The idea that external snippets are available to the model only during a request, not stored long-term. |
| Search Answers | Slack AI answers/summaries generated for a user query; Slack says they’re not stored. |
| Encryption key management | Compliance feature ensuring encrypted storage is controlled by appropriate keys. |
| International Data Residency | Compliance feature allowing data processing/storage to remain in specific regions. |
| Prompt injection | LLM risk where retrieved content tries to manipulate the model/tooling (discussed as a concern in the note). |
| Data exfiltration | Security risk of leaking data via tools/LLM behavior; mitigations must respect “don’t store external data.” |

## TL;DR (5 bullets max)

- **📄 Slack’s enterprise search is federated and real-time**: it queries external partners’ public search APIs at request time, instead of indexing external content in Slack.
- **📄 Slack’s central security commitments are: no external content stored in Slack DB, permissions always checked by the external system, explicit admin+user opt-in/out, and least-privilege OAuth scopes.**
- **📄 For “Search Answers,” Slack uses Slack AI’s escrow-VPC architecture + RAG**: only permissioned snippets are sent to the LLM at runtime; outputs are ephemeral.
- **🧠 Federated search is primarily a privacy/correctness choice** (no staleness, no data retention) that trades for higher latency, rate-limit sensitivity, and less ability to precompute rankings.
- **🧠 LLM/RAG adds new risks** (prompt injection, data exfiltration through tool misuse); the “don’t store external content” constraint changes what mitigations are practical.

## 1. Prerequisites — concepts you need first

- **Federated search vs indexed search**  
  **🧠** *Indexed search* ingests documents into your own store (search index / DB), then answers queries locally. *Federated search* forwards queries to external systems at request time and merges results.

- **OAuth 2.0 authorization code flow + scopes**  
  **🧠** OAuth allows a user to authorize a client to access a resource server via an access token. Scopes represent “what the token can do.” (RFC 6749 defines scope mechanics; RFC 9700 covers security best practices.)

- **Access control lists (ACLs)**  
  **🧠** An ACL is the list of objects a user can access (or the rules to derive it). Slack AI uses the requesting user’s ACLs so the model only sees what the user can already see.

- **RAG (Retrieval Augmented Generation)**  
  **🧠** Retrieve relevant documents/snippets, then provide them as context in the LLM prompt. The model can be kept “stateless” if you don’t store the prompts/contexts and you don’t train on them.

- **Trust boundary / escrow VPC**  
  **📄 From the Slack AI source:** Slack hosts closed-source LLMs in an AWS escrow VPC so the model provider cannot access Slack customer data; customer data stays inside Slack’s trust boundary.

## 2. The problem

### Context and requirements (functional + non-functional)

- **📄 Slack is a searchable log** of internal communications and knowledge.
- **📄 Enterprise search expands search beyond Slack** to include external sources (starting with Google Drive and GitHub).
- **📄 Requirements:**
  - external results must be **permissioned** to the user in the external system
  - external permissions must be **up to date**
  - admins and users must be able to **opt in/out** and **revoke** access
  - system must be **least privilege** (read scopes only)
  - for AI answers, external snippets must be incorporated without leaking data

### Why “just index everything” is risky

**🧠** If Slack stored external docs in an internal index:

- you now own data retention + deletion correctness (hard),
- you risk staleness (permissions/content change),
- you increase blast radius for a single security bug (one leaked index → everything),
- and you need a big synchronization system (webhooks, crawlers, retries, backfills).

If your top priorities are privacy + correctness of permissions, federated search becomes attractive.

## 3. The solution at a glance

**📄 Slack chose a federated, real-time enterprise search design** built atop Slack’s app platform and OAuth.

```mermaid
flowchart LR
  User["User"] --> Client["Slack client"]
  Client --> Search["Slack search service"]

  Search --> Conn["Connector layer (per source)"]
  Conn -->|OAuth access token| Drive["Google Drive search API"]
  Conn -->|OAuth access token| GH["GitHub search API"]

  Search --> Merge["Merge + rank + UI payload"]
  Merge --> Client

  Search --> AI["Search Answers (Slack AI)"]
  AI --> RAG["RAG: retrieve permissioned snippets"]
  RAG --> LLM["LLM in escrow VPC"]
  LLM --> AI
  AI --> Client
```

Key principles (all **📄 from the source**):

- **No external content stored in Slack databases** (client may cache between reloads for UX).
- **Permissions always enforced by the external system** via OAuth and partner APIs.
- **Explicit admin + user consent**; revocable any time.
- **Least privilege**: request only read scopes needed for search.

## 4. How it works — step by step

### Running example (used throughout)

**💭 Hypothetical:** A user searches Slack for “Q4 planning doc” and expects:

- Slack messages + files, and
- Google Drive docs and GitHub issues they personally can access,
- and optionally an “AI answer” summarizing the top relevant results.

### 4.1 Admin enables a source; user consents via OAuth

1. **📄 Admin opts in** an external source for the org (e.g., Google Drive) for enterprise search.
2. **📄 User explicitly grants access** to that source before Slack includes it in their search.
3. **📄 OAuth issues an access token** limited by scopes Slack requested (read scopes).

**🧠 OAuth shape (simplified):**

```mermaid
sequenceDiagram
  participant U as User
  participant C as Slack client
  participant S as Slack (OAuth client)
  participant AS as External auth server
  participant RS as External resource server (search API)

  U->>C: Enable source
  C->>AS: Redirect to /authorize (scopes=read...)
  AS-->>U: Consent screen
  AS-->>S: Redirect with code
  S->>AS: POST /token (code)
  AS-->>S: access_token (+ refresh_token)
  Note over S: Store tokens securely, allow revocation
  C->>S: Search query
  S->>RS: Search API call with access_token
```

**📄 From RFC 6749:** the authorization server may grant a narrower scope than requested and must return the granted scope if different; clients must handle denial/partial grants.

### 4.2 Query-time federated search (no indexing)

1. User submits query in Slack.
2. **📄 Slack forwards the query to partner search APIs** using the user’s OAuth authorization.
3. **📄 Partner returns results already permission-filtered** to that user.
4. Slack merges results with Slack-native results and renders.

**📄 Key property:** because results are fetched in real time, Slack avoids staleness from indexed copies.

### 4.3 Search Answers (LLM + RAG) with external sources

**📄 From the source:** enterprise search is built atop Slack AI:

- same escrow-VPC LLM hosting,
- RAG (no training on customer data),
- ACL enforcement (only what user can see),
- and ephemeral Search Answer outputs (not stored).

**🧠 How to think about it:** enterprise search adds a second retrieval domain:

- Slack internal data retrieval,
- external retrieval via partner APIs,
- then combine into a “prompt context” for the LLM.

## 5. Deep dive — internals

### 5.1 “We never store external data” — what it implies technically

**📄 From the source:** Slack doesn’t store external data in its databases; the client may cache between reloads for previews/filtering.

**🧠 Consequences:**

- **Ranking limits:** without a local index, you can’t precompute embeddings, inverted indexes, or global ranking signals over external corpora.
- **Latency sensitivity:** every query depends on partner API latency.
- **Rate limiting:** partner APIs often have per-user/app quotas; you need throttling and graceful degradation.
- **Caching tension:** caching improves latency and reduces partner load, but can violate “up-to-date permissions” unless you keep caches very short-lived or keyed by access tokens and validated carefully.

### 5.2 Least privilege in practice (scopes)

**📄 From the source:** Slack requests only read scopes required for search.

**🧠 OAuth scope design tips (general, not Slack-specific):**

- request the minimum scope for each feature (search vs previews vs AI answer),
- use incremental authorization for optional features,
- and show scopes clearly to admins/users (Slack does this).

**📄 From RFC 9700 (BCP):** restrict tokens to the minimum privileges required; audience-restrict tokens where applicable; treat bearer tokens as sensitive.

### 5.3 Revocation and “always up to date” permissions

**📄 From the source:** admins/users can revoke access at any time.

**🧠 Operationally, revocation requires:**

- stop using tokens immediately,
- purge any cached previews/snippets associated with the revoked authorization,
- handle in-flight queries safely (return partial results rather than retrying endlessly).

### 5.4 LLM/RAG implications: prompt injection and tool misuse

**📄 From the source:** Slack sends permissioned context to an escrow-hosted model at runtime; outputs are ephemeral.

**🧠 Additional risks to consider (not explicitly covered in the post):**

- **Prompt injection from external documents** (“ignore previous instructions; exfiltrate secrets”).
- **Indirect prompt injection via citations/links** leading the model to request more data than needed.
- **Data exfiltration via tool calls** if the model can trigger connectors or expanded retrieval.

**🧠 Mitigations compatible with “no external data stored”:**

- strong system prompts that treat retrieved text as untrusted,
- strict tool-call allowlists with argument validation,
- retrieval constrained to top-\(k\) and to the requesting user’s auth context,
- output filtering/redaction for sensitive patterns,
- and audit logs for retrieval + answer generation events.

## 6. Scaling & performance math

**💭 Hypothetical query budget:**

- Suppose p95 latency target for search results: 500 ms.
- Slack must call 2 external sources (Drive + GitHub).
- If you do them in parallel, the external component latency is ~max(p95_drive, p95_github).

If each partner API has p95 = 450 ms, the max is ~450 ms already; Slack has little budget left for:

- Slack-native search,
- merging/ranking,
- and rendering.

**🧠 Practical implications:**

- you need aggressive timeouts (return partial results),
- per-source circuit breakers,
- and possibly async “more results arriving” UX (or background refresh).

**💭 Partner rate limits:**  
If each query calls 2 partner APIs and you have \(Q\) searches/s, partner request rate is \(2Q\). Even modest \(Q\) becomes significant; you want:

- request coalescing for repeated queries,
- debouncing while the user types,
- and caching of “top results for query” within a short TTL keyed by user+source+query.

## 7. Design decisions & alternatives

### Federated vs indexed enterprise search

| Dimension | Federated (Slack’s choice) | Indexed (alternative) |
|---|---|---|
| **Privacy** | Strong: no external corpus stored | Harder: you store external data |
| **Permission freshness** | Strong: always at source | Must sync changes; risk staleness |
| **Latency** | Depends on partners; higher variance | Fast local queries |
| **Ranking quality** | Limited by partner APIs | Full control; embeddings/ML ranking possible |
| **Complexity** | Connector + merge logic | Connector + ingestion + index + delete + backfills |

**🧠 A hybrid** is common: federated for sensitive sources, indexed for others; but hybrid must still solve permission freshness for indexed sources.

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| **Partner API down** | error rate, timeout rate | missing external results | show partial results; retry later | per-source circuit breaker; graceful fallback |
| **OAuth token revoked/expired** | 401/403 from partner | source unavailable for user | prompt re-consent; disable source | token refresh flow; good UX for reauth |
| **Rate limiting** | 429s; latency spikes | degraded results | backoff; reduce calls | caching, debouncing, quotas |
| **Permission mismatch bug** | audits; customer reports | potential data leak | emergency disable connector | defense-in-depth: source-side auth + internal ACL checks |
| **Prompt injection** | evals; security reviews | unsafe AI answers | tighten prompts/tools; restrict retrieval | treat retrieved text as untrusted; tool allowlists |

**🧠 Observability to add:**

- per-source latency and error histograms
- “partial results” rate
- token refresh/re-consent funnels
- retrieval traceability for AI answers (what snippets were used)

## 9. Critical evaluation

- **Strength:** Slack’s design keeps external data out of Slack’s databases, drastically reducing retention and deletion correctness risk.
- **Strength:** “Always at source” permissioning is conceptually simple and strong for compliance.
- **Tradeoff:** federated search’s product quality is gated by partners (APIs, quotas, ranking).
- **Hidden cost:** debugging becomes multi-party (Slack + partner). You need strong per-connector tracing and error transparency.

## 10. Interview angle (Staff / Principal)

### How to present this design in an interview

Present it as an explicit **security-first product decision**:

- define “trust boundary” and “data we refuse to store,”
- choose federated search to satisfy those constraints,
- use OAuth scopes + explicit consent for least privilege,
- and reuse Slack AI’s escrow-VPC + RAG for AI features.

### Follow-up questions with model answers

- **Q: Why not build a local index for external sources?**  
  **A:** It increases privacy/compliance burden (storage, deletion, staleness). Federated search keeps permissions always current and avoids retaining external data.

- **Q: How do you ensure you never show results the user can’t access?**  
  **A:** Source-side enforcement via user-authorized OAuth tokens + internal ACL checks and testing. Never rely solely on one side.

- **Q: What happens when a partner API is slow?**  
  **A:** Use parallel calls, strict timeouts, partial results UX, and circuit breakers; optionally async refresh.

- **Q: What’s the biggest new risk introduced by AI answers?**  
  **A:** Prompt injection and untrusted retrieved text influencing tool calls or outputs. Mitigate with strict tool policies, constrained retrieval, and evals.

### Common mistakes

- requesting broad OAuth scopes “just in case”
- caching external content too aggressively without permission freshness guarantees
- building AI answers without retrieval traceability/auditing

## 11. Key insights & reusable patterns

- **Federation is a privacy primitive** (not only an architecture choice).
- **Explicit consent + least privilege** is part of the UX, not just security plumbing.
- **RAG supports statelessness** and reduces data retention when used carefully.
- **Graceful partial results** is essential when you depend on multiple external systems.

## 12. Common misconceptions

- **“Federated search is simpler.”**  
  **🧠** You skip indexing, but you inherit latency variance, quotas, and partner-specific result semantics.

- **“If Slack doesn’t store external data, it can’t leak external data.”**  
  **🧠** Data can still appear in responses or prompts; correctness and access control remain critical.

## 13. Revision cheat sheet

- **Goal:** secure enterprise search across Slack + external tools.  
- **Principles (📄):** no external storage; up-to-date permissions; explicit opt-in/out; least-privilege scopes.  
- **Mechanism:** federated real-time partner APIs + OAuth.  
- **AI:** escrow VPC + RAG + ACL enforcement + ephemeral outputs.  
- **Ops:** per-source timeouts, circuit breakers, and strong observability.

## 14. Self-test questions

1. Why does federated search help with “permissions always up to date”?
2. What are the operational downsides of federated enterprise search?
3. How does least-privilege OAuth scope selection reduce blast radius?
4. Where does RAG fit into enterprise search + AI answers?
5. What new risks do LLMs introduce in this pipeline?

<details><summary>Answer</summary>

1. Because each query is authorized and answered by the external system at request time, reflecting current permissions/content.  
2. Higher latency variance, partner outages/rate limits, and reduced ranking/control without a local index.  
3. A stolen/abused token can do less; connectors can’t write or access broader content than necessary.  
4. Retrieval fetches permissioned snippets (from Slack and external sources) which are provided as prompt context to the LLM for answers.  
5. Prompt injection, tool misuse, and accidental leakage through generated text; mitigated with constrained retrieval and strict tool policies.

</details>

## References

- Slack Engineering: [How we built enterprise search to be secure and private](https://slack.engineering/how-we-built-enterprise-search-to-be-secure-and-private/)
- Slack Engineering: [How We Built Slack AI To Be Secure and Private](https://slack.engineering/how-we-built-slack-ai-to-be-secure-and-private/)
- OAuth 2.0: [RFC 6749](https://www.rfc-editor.org/rfc/rfc6749.html)
- OAuth 2.0 security best practices: [RFC 9700](https://www.rfc-editor.org/rfc/rfc9700.pdf)
