# Grab AI Gateway: Connecting Grabbers to multiple GenAI providers — Explained

> **Source:** [Grab AI Gateway: Connecting Grabbers to multiple GenAI providers](https://engineering.grab.com/grab-ai-gateway) · Grab Engineering · Feb 19, 2025  
> **Related sources used:**  
> - OpenAI API (OpenAI-compatible “chat completions” schema): [`/chat/completions`](https://developers.openai.com/api/reference/resources/chat/subresources/completions/methods/create)  
> - AWS Bedrock OpenAI-compatible surface + quotas: [Chat Completions API](https://docs.aws.amazon.com/bedrock/latest/userguide/inference-chat-completions.html), [Quotas (bedrock-runtime)](https://docs.aws.amazon.com/bedrock/latest/userguide/quotas-runtime.html)  
> - Azure OpenAI quota + 429 headers: [Quota](https://learn.microsoft.com/en-us/azure/foundry/openai/how-to/quota)  
> - Google Cloud OpenAI-migration auth example (ADC token as “api_key”): [Auth & credentials](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/migrate/openai/auth-and-credentials)  
> **Access notes:** Source page was fully accessible.  
> **Reading time:** ~60 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

**Who and what.** This Grab Engineering post introduces **Grab AI Gateway**, an internal “GenAI access layer” for employees (“Grabbers”). The goal is to make multiple LLM providers feel like one provider, while centralizing the enterprise controls that otherwise get duplicated (and inconsistently implemented) across teams.

**The core problem Grab faced.** Once multiple teams start building GenAI features, direct “app → provider” integrations create recurring problems:
- **Authentication sprawl**: each provider has different auth mechanisms (API keys vs cloud credentials), and keys end up scattered across many services.
- **Authorization inconsistency**: every team re-implements “who can call which model/endpoints” differently.
- **Quota contention**: one high-volume workload can consume shared quotas and cause throttling for other services.
- **Cost opacity**: without centralized attribution you can’t answer “who spent what on which model, and why?”
- **Slow experimentation**: switching providers/models requires code changes (SDKs, endpoints, payload shapes, auth).

**What they built.** Grab’s solution is “a set of reverse proxies” (their words). Developers point their clients at the gateway and use a **unified OpenAI-like API**; the gateway then:
- authenticates the caller and enforces **request-path-based authorization**,
- performs **rate limiting**,
- chooses a provider/region/model through **routing**,
- translates requests/responses where providers don’t match the unified schema,
- audits and attributes cost by logging request/response + metadata into a data lake.

They emphasize **minimal processing** of requests/responses as a deliberate design choice: providers evolve quickly, and heavy transformations would create lag and operational risk.

**Onboarding and governance.** Access starts with a manual review (a small RFC/checklist), and some use cases go through a deeper AI governance review. The point is to validate what data is sent to third parties, what comes back, and how outputs are used.

**Keys, environments, and a safe ramp.** They separate experimentation from production:
- **Exploration keys**: short-lived (days), staging-only, stricter limits, requested via a Slack bot.
- **Production service keys**: long-lived keys intended for real services.

The post gives one concrete adoption number: **over 3,000 Grabbers requested exploration keys**. The intent is to let people experiment broadly while limiting blast radius.

**How a request flows (conceptually).**
1. A service calls the gateway with a gateway-issued key (not a provider key).
2. The gateway authenticates the key, checks the authorization policy (which paths/models are allowed), and checks rate limits.
3. The gateway swaps the gateway key for the correct provider authentication (API key, SigV4/IAM, OAuth/ADC token) and forwards the request.
4. Routing logic can direct traffic across providers/regions to make better use of reserved capacity and reduce throttling.
5. The gateway records request/response and metadata (model name, token usage, path) to the data lake for auditing and cost attribution.

**Routing as a quota/capacity tool.** They describe routing as a way to pool and utilize **reserved capacity** and to **load balance across regions** to avoid region-specific throttling. They state that this reduced rate limiting.

**Auditing + cost attribution.** They archive request/response bodies and metadata for auditing (including investigating prompt injection) and compute per-request costs after the response. For costs that can’t be computed inline, they run a daily job. They aggregate spend per service for dashboards (“showback”) and alerts.

**What the post doesn’t give.** The post is clear about *what* the gateway does (controls + unified interface) and *why* (governance, quotas, cost), but it intentionally avoids deep implementation specifics (exact routing algorithms, storage/retention policies, or detailed performance numbers).

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| **Grab AI Gateway** | Grab’s internal service that centralizes access to multiple GenAI/LLM providers behind one interface. |
| **Grabbers** | Grab’s term for employees/users of internal platforms; the gateway is meant to be broadly usable by them. |
| **GenAI provider** | External or internal model providers (OpenAI, Azure OpenAI, Bedrock, Vertex AI, etc.) accessed via the gateway. |
| **Reverse proxy** | The core implementation form stated in the source: terminate client requests, enforce policies, forward upstream. |
| **Unified API / OpenAI-like API** | The “one provider” interface: clients can use an OpenAI-style request format regardless of upstream provider. |
| **Base URL switch** | Practical developer experience goal: switching providers feels like changing endpoints, not rewriting code. |
| **OpenAI `POST /chat/completions`** | Canonical schema referenced in the note as the baseline request/response shape for chat LLM calls. |
| **Payload translation** | Converting request/response formats between the unified schema and each provider’s specific API. |
| **Minimal processing** | Grab’s explicit design choice: keep transformations light so the gateway tracks fast provider changes. |
| **AuthN (authentication)** | Proving who the caller is (valid key/service identity). |
| **AuthZ (authorization)** | Enforcing what the caller is allowed to do (which models/endpoints/environments, max tokens, etc.). |
| **Request-path authorization** | The policy pattern described in the note: allow/deny based on API path/features per key. |
| **Exploration keys** | Short-lived staging-only keys for safe experimentation; requested via a Slack bot in the source. |
| **Production service keys** | Long-lived keys intended for production services with stronger governance and attribution. |
| **Slack bot onboarding** | The automation mechanism mentioned for issuing exploration keys quickly while enforcing constraints. |
| **Rate limiting** | Gatekeeping request rates to protect shared capacity and prevent noisy neighbors. |
| **Quota contention** | The failure mode where shared provider quotas are exhausted by one workload, impacting others. |
| **TPM / RPM** | Tokens per minute / requests per minute throttling dimensions used by providers to limit usage. |
| **Token-aware limits** | Improvement direction discussed in the note: limiting by token usage (cost) rather than only request count. |
| **Admission control** | Deciding which requests to accept/reject/queue under load to preserve system stability. |
| **Routing** | Selecting provider/region/model for a request, used for capacity pooling and throttling mitigation. |
| **Reserved capacity pooling** | Using reserved provider capacity efficiently by distributing requests across capacity pools. |
| **Region load balancing** | Routing across regions to avoid region-specific throttling and reduce latency. |
| **Fallback** | Routing strategy where failures/throttling trigger retries or alternate provider selection. |
| **Provider authentication** | Upstream auth mechanisms (API keys, IAM/SigV4, OAuth/ADC tokens) abstracted by the gateway. |
| **AWS Bedrock** | One supported provider; its auth/quota behavior is referenced via AWS docs in the note. |
| **SigV4** | AWS Signature Version 4 signing, often required to call AWS services with IAM credentials. |
| **Azure OpenAI** | One supported provider; quota behavior and 429 headers are referenced via Microsoft docs in the note. |
| **HTTP 429** | “Too Many Requests” error code returned when throttled; a key operational signal for routing/limits. |
| **Rate-limit headers** | Response headers (noted for Azure) that indicate quota windows and reset timing. |
| **Vertex AI** | Google Cloud model platform mentioned as a provider behind the gateway. |
| **ADC (Application Default Credentials)** | Google Cloud auth mechanism referenced in the note’s migration example (token used as an API key). |
| **Auditing** | The governance motivation: record what was sent/returned for incident review, safety, and compliance. |
| **Audit logging (request/response archiving)** | The gateway behavior described: archive bodies + metadata into a data lake. |
| **Data lake** | Central storage destination for audit and cost records. |
| **Token usage** | Metadata captured for cost attribution and capacity planning (input/output tokens). |
| **Cost calculator** | The gateway component that computes per-request cost after receiving the provider response. |
| **Showback** | Attribution/reporting of costs to internal services/teams to drive accountability (not necessarily charging). |
| **Daily cost job** | The batch mechanism described for computing/aggregating costs that aren’t computed inline. |
| **Alert thresholds** | Operational guardrail: alert when spend crosses configured limits for a service/team. |
| **SDK integration tests** | Grab’s practice described in the note: test common provider SDKs against the gateway to catch drift. |
| **Streaming (SSE)** | A tricky compatibility area for unified APIs: providers stream tokens differently, affecting clients. |
| **Compatibility drift** | Ongoing maintenance problem: provider APIs/SDKs change; translation and tests must keep up. |
| **Prompt injection investigations** | One reason they keep audit records: diagnose cases where retrieved/user text tries to override instructions. |
| **Safe logging** | The operational/security requirement implied by the note: prompts/responses can contain sensitive data. |

## TL;DR (5 bullets max)

- **📄 From the source:** Grab’s AI Gateway is **a set of reverse proxies** that makes many providers (OpenAI, Azure, Bedrock, Vertex AI, others) feel like “one provider” via base URL changes.  
- **📄 From the source:** It centralizes **authN/authZ, request-path authorization, rate limiting, auditing (request/response archived), and cost attribution**; it also offers a **unified OpenAI-like API** with payload translation.  
- **📄 From the source:** Routing is used for **reserved capacity pooling** and **region/model load balancing** to reduce throttling.  
- **🧠 Engineering knowledge:** The hardest problems are (a) **safe logging** (requests/responses can contain sensitive data), (b) **token-aware fairness** across workloads, and (c) **compatibility drift** as providers/SDKs change.  
- **🧠 Engineering knowledge:** Treat this as a “cloud API gateway,” but with GenAI-specific controls: **TPM-aware admission control, prompt-injection guardrails, and per-use-case showback**.

## 1. Prerequisites — concepts you need first

- **Reverse proxy**
  - **🧠 Engineering knowledge:** A proxy terminates the client connection and forwards the request upstream. It can inject headers, enforce policies, and capture metrics without changing clients.

- **AuthN vs AuthZ**
  - **🧠 Engineering knowledge:** AuthN = who you are; AuthZ = what you’re allowed to do (which models, endpoints, max tokens, environments).

- **OpenAI-compatible API surface**
  - **📄 From the source:** Grab chose the OpenAI API scheme for its unified interface.
  - **📄 From the source (OpenAI docs):** `POST /chat/completions` takes `{ "model": "...", "messages": [...] }` and returns `choices` + `usage`.

- **TPM/RPM throttling**
  - **📄 From the source (AWS/Azure docs):** Providers can throttle by TPM and sometimes RPM; Azure additionally returns rate-limit response headers and bursts can trigger 429s.

- **Cost attribution / showback**
  - **🧠 Engineering knowledge:** “Showback” means attributing cost to internal teams/services (not necessarily charging them), which changes behavior by making spend visible.

## 2. The problem

### What Grab needed

**📄 From the source:** Grab wanted every “Grabber” to have easy access to GenAI across multiple providers to build many applications.

### Why direct-to-provider access doesn’t scale

**📄 From the source:** Providers differ in authentication methods (API keys vs instance roles vs cloud credentials).

**🧠 Engineering knowledge:** At enterprise scale, direct integrations tend to fail in predictable ways:

- **Security sprawl**
  - API keys get copied into many services; rotations become risky.
  - Each team re-implements least-privilege differently (or not at all).

- **Quota contention**
  - One noisy workload can consume shared provider quotas and take down others.

- **Cost opacity**
  - Without unified tagging + metering, you can’t answer: “who spent this and why?”

- **Slow experimentation**
  - Switching providers/models means rewriting code paths, SDKs, auth, and payload shapes.

## 3. The solution at a glance

```mermaid
flowchart LR
  DEV["Developer / Service"] -->|OpenAI-like requests| GW["Grab AI Gateway"]

  GW --> IAM["AuthN/AuthZ (API keys + path-based policy)"]
  GW --> RL["Rate limiting (key-level)"]
  GW --> RT["Routing (provider/model/region)"]
  GW --> AUD["Audit logging (request/response + metadata)"]
  GW --> COST["Cost calculator + showback dashboards"]

  GW --> P1["Provider: OpenAI"]
  GW --> P2["Provider: Azure OpenAI"]
  GW --> P3["Provider: AWS Bedrock"]
  GW --> P4["Provider: Vertex AI"]
  GW --> OSS["Provider: In-house / OSS models"]

  AUD --> DL["Data lake"]
  COST --> DL
```

**📄 From the source:** The gateway is “a set of reverse proxies” and aims to do **minimal processing** of requests/responses so it can keep up with fast-changing providers.

## 4. How it works — step by step

### Running example: “incident summary” internal tool

One consistent example:

- A production incident channel needs a summary + action items.
- The tool calls a chat completion model with the last 200 messages.
- Requirements:
  - staging experimentation first, then prod,
  - cost attribution to the owning team,
  - rate limits so it can’t DoS other apps.

### 4.1 Onboarding / governance

**📄 From the source:** Onboarding includes a manual review stage (mini-RFC + checklist), and sometimes deeper AI Governance review.

**🧠 Engineering knowledge:** The review exists because GenAI apps are often *data products*:
- what data is sent to third parties,
- what data can be generated back,
- and how outputs are used (automations can be harmful).

### 4.2 Keys and environments (exploration vs production)

**📄 From the source:**
- “Exploration keys” are short-lived (days), staging-only, stricter limits, requested via a Slack bot.
- Over 3,000 Grabbers requested exploration keys.
- Production uses “long-term service keys.”

**🧠 Engineering knowledge:** This is an enterprise-safe “ramp”:
- exploration keys reduce blast radius while learning,
- prod keys tie to a service identity and showback.

### 4.3 Request-path authorization + key swapping

**📄 From the source:** The gateway implements request-path-based authorization: keys can be granted access to specific providers or features; it replaces the internal key with the provider key and executes on behalf of the user.

**🧠 Engineering knowledge:** A concrete model:

- **Client request**
  - `Authorization: Bearer <gateway_key>`
  - `POST /openai/v1/chat/completions` (or a provider-specific path)
- **Gateway policy engine**
  - verify key → look up policy: allowed paths, models, environments, max tokens, rate limits
- **Upstream request**
  - strip gateway key
  - attach provider auth (API key, SigV4, OAuth token)
  - forward

### 4.4 Unified API translation (OpenAI-like to provider-specific)

**📄 From the source:** Users can switch providers by changing the `model` parameter; the gateway translates payloads into provider-specific schemas, forwards to reverse proxies, then translates responses back.

**🧠 Engineering knowledge:** The core challenge is compatibility drift:
- providers add fields (tool calling, JSON schema outputs),
- streaming formats differ,
- error payloads differ (429 reasons, “model not ready”, etc).

### 4.5 Dynamic routing and fallback

**📄 From the source:** Routing is used to (a) utilize reserved capacity pools efficiently and (b) load balance across regions to mitigate region-specific quotas; this reduced rate limiting.

**🧠 Engineering knowledge:** Routing is typically controlled by:
- model class (“high-quality” vs “cheap/fast”),
- region latency + quota headroom,
- time of day (batch windows),
- and failure signals (circuit breakers).

### 4.6 Auditing + cost attribution

**📄 From the source:**
- The gateway records request + response bodies and metadata (token usage, URL path, model name) into Grab’s data lake for auditing.
- It calculates per-request cost after the response is received; async costs via a daily job; costs aggregated per service for dashboards + showback; alerts on thresholds.

**🧠 Engineering knowledge:** This is powerful but dangerous unless you implement:
- **data minimization** (don’t log more than needed),
- **redaction** (PII, secrets, auth headers),
- **retention controls** (shorter retention for raw prompts),
- **access controls** (audit logs are themselves sensitive).

### Sequence diagram: one chat completion call

```mermaid
sequenceDiagram
  autonumber
  participant S as Service (client)
  participant G as AI Gateway
  participant Q as Quota/Rate limiter
  participant R as Router
  participant P as Provider (e.g., Bedrock)
  participant D as Data lake

  S->>G: POST "/chat/completions" + gateway key
  G->>G: authN + policy lookup (path/model allowlist)
  G->>Q: check limits (key-level)
  alt over limit
    Q-->>G: reject (429 or policy error)
    G-->>S: error
  else allowed
    G->>R: choose provider/region/model
    R-->>G: route decision
    G->>P: forward (provider auth injected)
    P-->>G: response + usage
    G->>D: write audit record + cost attribution
    G-->>S: return response (minimal processing)
  end
```

## 5. Deep dive — internals

### 5.1 Why “minimal processing” is a strategic choice

**📄 From the source:** The gateway is designed as a lightweight interface, with minimal processing of responses.

**🧠 Engineering knowledge:** This reduces:
- feature lag when providers ship new capabilities,
- operational risk from complex transformations,
- and performance overhead.

But you still need a few “deep” features that can’t be minimal:
- authZ/policy enforcement,
- rate limiting & fairness,
- safe logging & cost accounting,
- and reliable routing/fallback.

### 5.2 Rate limiting: why key-level RPM is not enough

**📄 From the source:** Current limits are request-rate based at key level; they plan smarter limits based on token usage or monthly cost.

**🧠 Engineering knowledge:** GenAI workloads vary enormously per request:
- “summarize 50 lines” vs “summarize 2000 lines” have very different token costs.

Practical improvements:
- token-aware budgets (TPM per key/use-case),
- concurrency caps (max in-flight),
- queueing with timeouts (avoid retry storms),
- priority classes (interactive > batch).

### 5.3 Fair distribution of shared provider quota

**📄 From the source:** Batch use cases interfered with uptime of online services; gateway must distribute quota fairly.

**🧠 Engineering knowledge:** Common approach: two-stage control:

1. **Admission control** per workload class (interactive vs batch)
2. **Scheduling** within admitted requests (weighted fair queuing)

If you only do “global QPS,” batch traffic can starve interactive workloads because it fills concurrency slots and TPM.

### 5.4 Provider auth differences (and why swapping keys is tricky)

**📄 From the source:** Providers vary in authentication; gateway abstracts it.

**📄 From the source (AWS docs):** Bedrock can require SigV4 signing (IAM credentials).  
**📄 From the source (Google Cloud docs):** ADC access tokens expire (often ~1 hour) and must be refreshed.  

**🧠 Engineering knowledge:** Operational implications:
- token refresh must be reliable (no thundering herd),
- credentials must be stored in a secure system (KMS/secret manager),
- and upstream auth failures must be distinct from throttling failures.

### 5.5 Unified interface translation: edge cases you must test

**📄 From the source:** They encountered SDK edge cases from missing paths/config; they run integration tests with SDKs before deploys.

**🧠 Engineering knowledge:** High-value integration tests:
- OpenAI SDKs (Python/TS/Go) against the gateway base URL
- streaming responses (SSE chunk parsing)
- tool calling / structured outputs
- file upload / fine-tuning endpoints (if exposed)
- error mapping (429, 5xx, timeouts) without breaking clients

### 5.6 Auditing: logging request/response bodies safely

**📄 From the source:** They archive request/response body to the data lake for auditing and prompt-injection investigations.

**🧠 Engineering knowledge:** Safe logging patterns:
- store **structured metadata** always (tokens, model, latency, key id, route)
- store **raw prompts** only for sampled traffic, or behind strong access controls
- encrypt at rest, restrict queries, enforce retention
- redact secrets/headers aggressively at ingest time (before the lake)

## 6. Scaling & performance math

### 6.1 Why you need token-aware capacity planning

**💭 Assumption / hypothetical:**
- 2,000 requests/min peak across the org
- average total tokens/request (in+out) = 1,200

Tokens/min \(=\) \(2{,}000 \times 1{,}200 = 2.4\) million TPM

**🧠 Engineering knowledge:** If a provider quota is (say) 500K TPM in one region for a model tier, you need:
- routing across regions/providers,
- caching,
- or workload shaping (batch windows, shorter contexts).

### 6.2 Latency overhead budget for a gateway

**🧠 Engineering knowledge:** A well-built gateway should add only a few milliseconds for:
- authZ lookup,
- rate limit check,
- routing decision,
- log enqueue.

If it adds 50–100ms, it becomes user-visible for interactive apps and amplifies tail latency under load.

## 7. Design decisions & alternatives

| Approach | Pros | Cons |
|---|---|---|
| Direct-to-provider for each app | Fast initial build | Security/key sprawl, inconsistent policy, hard showback |
| Central AI Gateway (Grab’s choice) | Unified authZ, routing, audit, showback | Needs strong engineering ownership; compatibility maintenance |
| Commercial LLM gateway | Faster features | Cost + integration + less tailored governance |
| Full internal “platform” (gateway + RAG + eval) | End-to-end control | Highest build/on-call cost |

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| Provider 429 / quota | 429 rate, rate-limit headers, TPM dashboards | Errors or slowdowns | Backoff + queue; route to alternate region/provider | Token-aware limits; reserved capacity pooling; routing |
| Provider API changes | Integration test failures | Client breakages | Hotfix translation layer | Contract tests; pinned SDK versions |
| Gateway policy misconfig | Spike in denies/permits | Outage or data leak risk | Roll back policy; audit | Policy as code + reviews |
| Audit log contains sensitive data | Security alerts | Compliance incident | Purge + rotate keys | Redaction at ingest; strict retention & ACLs |
| Batch workload starves online | Latency SLO burn | Customer-facing degradation | Priority scheduling; separate pools | Workload classes; per-key budgets |

## 9. Critical evaluation

- **Strengths (📄):**
  - Clear focus on **platformization**: shared capacity, governance onboarding, unified interface, auditing, and cost attribution.

- **Risks (🧠):**
  - Storing request/response bodies is a double-edged sword; the audit store can become the most sensitive dataset.
  - “Minimal processing” can conflict with future “out-of-box governance” unless guardrails are carefully layered.

- **Likely next technical inflection (🧠):**
  - Token-aware fairness + cost caps become mandatory as usage scales and agents increase call fanout.

## 10. Interview angle (Staff / Principal)

### How to pitch this system

“We built a **GenAI control plane** that standardizes access to many providers while enforcing policy, fairness, and cost visibility.”

### Follow-up questions with model answers

1. **How do you implement per-use-case cost caps?**  
   **Answer:** Compute estimated cost on request admit (tokens_in + `max_tokens` cap), enforce budgets per time window, and reconcile with actual usage post-response; clamp or degrade gracefully.

2. **How do you keep compatibility with provider SDKs?**  
   **Answer:** Contract tests against the gateway base URL using upstream SDKs + replay tests + canary deployments.

3. **How do you avoid audit logs becoming a privacy disaster?**  
   **Answer:** Minimize raw bodies, redact at ingest, encrypt, restrict access, set retention, and sample intelligently.

## 11. Key insights & reusable patterns

- **Reverse proxy as platform primitive**: unify authZ, routing, metering without changing clients.
- **Quota is a shared resource**: build fairness and priority early.
- **Logging is a product**: auditability enables governance, but it must be safe-by-design.

## 12. Common misconceptions

- **“Rate limiting by QPS is enough.”**  
  Token costs vary; you need TPM and concurrency controls.

- **“Logging prompts is always bad.”**  
  It’s sometimes necessary for security/auditing, but must be minimized and protected.

## 13. Revision cheat sheet

- **Gateway responsibilities**: authN/authZ, routing, rate limits, auditing, cost attribution  
- **Unified interface**: OpenAI-like schema + translation adapters  
- **Fairness**: workload classes + token-aware admission control  
- **Ops**: SDK integration tests + safe logging + dashboards/alerts

## 14. Self-test questions

1. Why does a reverse-proxy gateway help experimentation?
2. What’s the minimum you must log for cost attribution without storing raw prompts?
3. Why do batch jobs interfere with online apps under shared quotas?
4. What does “request-path authorization” buy you?

<details><summary>Answer</summary>

1. Clients keep the same code; switching providers is a base URL/model change, and the gateway handles auth and translation.  
2. Key/service id, model/provider/region, tokens in/out, latency, status code, timestamp, and route decision.  
3. They consume TPM and concurrency, causing throttling and tail latency; without priority, interactive requests get starved.  
4. Fine-grained control: a key can call only certain endpoints/features/providers, reducing blast radius and enforcing policy.

</details>

## References

- Grab Engineering: [Grab AI Gateway](https://engineering.grab.com/grab-ai-gateway)  
- OpenAI API Reference: [`POST /chat/completions`](https://developers.openai.com/api/reference/resources/chat/subresources/completions/methods/create)  
- AWS Bedrock: [OpenAI-compatible Chat Completions API](https://docs.aws.amazon.com/bedrock/latest/userguide/inference-chat-completions.html)  
- AWS Bedrock: [Quotas for the bedrock-runtime endpoint](https://docs.aws.amazon.com/bedrock/latest/userguide/quotas-runtime.html)  
- Microsoft Learn: [Azure OpenAI quota](https://learn.microsoft.com/en-us/azure/foundry/openai/how-to/quota)  
- Google Cloud: [Auth & credentials (OpenAI migration)](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/migrate/openai/auth-and-credentials)
