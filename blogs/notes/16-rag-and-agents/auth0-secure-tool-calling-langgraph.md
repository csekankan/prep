# GenAI Tool Calling: Build an Agent that Calls Gmail Securely with LangGraph, Vercel AI, and Next.js — Explained

> **Source:** [GenAI Tool Calling: Build Agent that Calls Gmail Securely with LangGraph, VercelAI & Next.js](https://auth0.com/blog/genai-tool-calling-build-agent-that-calls-gmail-securely-with-langgraph-vercelai-nextjs/) · Auth0 · (accessed 2026-11-29)
> **Related sources used:** Auth0 Token Vault docs: [Get Token (Token Exchange)](https://auth0.com/docs/api/authentication/token-vault-token-exchange/get-token) · [Access Token Exchange with Token Vault](https://auth0.com/docs/secure/call-apis-on-users-behalf/token-vault/access-token-exchange-with-token-vault) · IETF: [RFC 8693 (OAuth 2.0 Token Exchange)](https://www.rfc-editor.org/rfc/rfc8693) · LangGraph.js docs: [`createReactAgent`](https://langchain-ai.github.io/langgraphjs/reference/functions/langgraph.prebuilt.createReactAgent.html) · Vercel AI SDK docs: [Next.js App Router](https://ai-sdk.dev/docs/getting-started/nextjs-app-router) · Sample code: `auth0-assistant0` (step-4) ([`agent.ts`](https://raw.githubusercontent.com/auth0-samples/auth0-assistant0/step-4/src/lib/agent.ts), [`auth0-ai.ts`](https://raw.githubusercontent.com/auth0-samples/auth0-assistant0/step-4/src/lib/auth0-ai.ts))
> **Access notes:** The Auth0 post was fully fetchable as text; diagrams were referenced but not embedded in fetched text. Auth0 docs, RFC, LangGraph and Vercel docs were accessible.
> **Reading time:** ~55–75 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

**📄 From the source:** Deepu K Sasidharan (Auth0) builds a “personal assistant” that can use both **unauthenticated tools** (calculator, web search) and **authenticated tools** (Gmail). The point is not “how to call Gmail”, but **how to do it without leaking Google credentials or OAuth tokens to the browser or the model**. The core security primitive is **Auth0 Token Vault**, which brokers Google access tokens via a standardized **token exchange** flow.

**📄 What you build.** A Next.js “Assistant0” app where the server-side route handler runs a LangGraph agent loop. The agent can:
- stream responses to the UI (Vercel AI SDK),
- call unauthenticated tools safely,
- and call Gmail tools by obtaining a Google access token from Token Vault at runtime.

**📄 Technology stack (as listed).**
- Next.js (Assistant0 starter)
- LangGraph.js + LangChain (agent loop + tools)
- Vercel AI SDK (streaming tokens/messages to the browser)
- Auth0 Next.js SDK + Auth0 AI SDK (auth + secured third-party API access)

**📄 Prerequisites (as listed).**
- Bun v1.2 or Node.js v20
- Auth0 for AI Agents account
- OpenAI API key (or another LangChain-supported provider)
- Optional SerpAPI key (for web search)
- A Google account (Gmail/Calendar/Drive), preferably a test account

**📄 Getting started (repo + local dev).** Clone `auth0-assistant0`, switch to `step-1` (UI is already built so you can focus on the agent), install dependencies, add env vars (at minimum an OpenAI key), run the dev server, then chat with the assistant in the browser.

**📄 A peek into the code.** The post highlights the Next.js route handler (`src/app/api/chat/route.ts`) where:
- a system prompt defines the “Assistant0” persona,
- a `ChatOpenAI` model is created,
- a prebuilt LangGraph agent is created via `createReactAgent`,
- events are streamed (`agent.streamEvents(..., { version: "v2" })`),
- tool-call data is logged in development,
- and the stream is adapted to Vercel AI SDK’s streaming response.

**📄 Adding tools: start unauthenticated.**
- Add a **calculator** tool from `@langchain/community` and register it in the tool list.
- Ask the assistant a math question (example given: `what is (2+56) x 200`) and observe tool-call logs.
- Optionally add **web search** (SerpAPI) to let the assistant fetch web results (the post notes SerpAPI is optional for the tutorial).

**📄 Adding Gmail as a secured tool (the main part).** Before adding Gmail tools, the post has you:
- add **Auth0 authentication** to the app (Auth0 Next.js quickstart steps),
- **enable the Token Vault grant** in the Auth0 application,
- configure Auth0/Google so Auth0 can obtain Gmail tokens for a Google social connection (the post points to Auth0’s “Call Others’ APIs on Users’ Behalf” guide steps),
- configure the **Auth0 AI SDK** (`@auth0/ai-langchain`) so the server can request a Google access token via Token Vault using a **Custom API Client**.

Then you add two Gmail tools:
- **📄 Gmail search tool**: read-only Gmail scopes, implemented via LangChain community Gmail tools, wrapped so the tool obtains an access token from Token Vault first.
- **📄 Gmail draft tool**: write/compose Gmail scopes, separately wrapped so you can enforce stricter policy for write-like actions.

**📄 Next steps + FAQ.** The post ends by positioning this tutorial as part of a series, and includes a short FAQ explaining (a) why Token Vault is safer than storing Gmail credentials/tokens in the agent environment, (b) what Token Vault is, and (c) why calculator tooling is different from secured Gmail tools.

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| **Tool calling / function calling** | The model emits structured “call tool X with args Y”, and your runtime executes it and returns results back as messages. |
| **LangGraph.js** | A LangChain ecosystem library for building agent flows as an explicit state machine/graph, useful for multi-step tool loops. |
| **`createReactAgent`** | A prebuilt LangGraph agent constructor used in the tutorial to implement a ReAct-style tool loop. |
| **ReAct** | A common agent pattern where the model alternates between reasoning steps and tool actions. |
| **Next.js App Router** | Next.js’ routing model where server-side route handlers (e.g. `/app/api/chat/route.ts`) can run the agent and stream results. |
| **Vercel AI SDK** | Library utilities for streaming model output and intermediate steps to a Next.js UI. |
| **Auth0 Token Vault** | Auth0 feature that stores third-party tokens (e.g., Google refresh tokens) and brokers short-lived access tokens on demand. |
| **OAuth 2.0 access token** | Short-lived bearer token used to call an API (e.g., Gmail API). |
| **OAuth 2.0 refresh token** | Long-lived credential used to mint new access tokens without re-prompting the user. |
| **RFC 8693 (OAuth 2.0 Token Exchange)** | Standard for exchanging one token (subject token) for another (requested token). |
| **`subject_token`** | The token presented to the token exchange endpoint (in this tutorial, an Auth0 token). |
| **`requested_token_type`** | Token exchange parameter describing what token you want back (here, a federated connection access token). |
| **Custom API Client** | A confidential client credential pair used by your backend when calling Auth0’s Token Vault exchange endpoint. |
| **OAuth scopes** | Permission strings attached to tokens that constrain what the Gmail tools can do (read vs compose/write). |
| **LangChain community Gmail tools** | Prebuilt tool wrappers (e.g., search, create draft) that call Gmail APIs when given an access token. |
| **SerpAPI** | Optional web search provider the tutorial uses to add a “web search” tool. |

## TL;DR (5 bullets max)

- **The real security problem in tool calling is credential handling**: agents need external API tokens (Gmail), but you don’t want those tokens in the browser, in prompts, or broadly reusable by arbitrary services. (📄/🧠)
- **Auth0 Token Vault implements OAuth 2.0 Token Exchange (RFC 8693)** so a backend can exchange an Auth0 token for a provider token (Google access token) *on demand*, without storing Google tokens in your app DB. (📄)
- **LangGraph provides an explicit agent loop** (a state machine): model → (tool call?) → tool execution → model … until termination. This makes tool boundaries auditable and testable. (📄/🧠)
- **Vercel AI SDK handles multi-step “tool roundtrips” in Next.js** by streaming model output and tool results back to the UI. (📄)
- **Production hardening** requires least-privilege scopes, tool allowlists, per-tool authorization, and fail-closed behavior when token exchange fails. (🧠)

## 1. Prerequisites — concepts you need first

### LLM tool calling (function calling)

- **What it is**: the model emits a structured “call tool X with args Y” message; your runtime executes the tool and returns the result to the model as another message.
- **Why you need it here**: Gmail access should never be “inside the model”. The server runtime is the boundary where you enforce permissions, validate arguments, and keep secrets out of prompts/logs. (🧠)
- **How it works (high level)**:
  1. Model outputs a tool name + JSON args.
  2. Your server executes the tool (e.g., Gmail API call).
  3. The tool result is appended as a message.
  4. The model continues with the observation.
- **Worked example (💭)**:
  ```
  tool=gmail_search
  args={ "query": "from:alice subject:Q4" }
  ```

### OAuth 2.0 access tokens vs refresh tokens

- **What it is**:
  - **Access token**: short-lived bearer token used to call an API (e.g., Gmail).
  - **Refresh token**: longer-lived token used to mint new access tokens without re-consent.
- **Why you need it here**: refresh tokens are “keys to the kingdom”. In a secure architecture, your app shouldn’t store or expose provider refresh tokens; a vault should. (🧠)
- **How it works (worked example, 🧠)**:
  1. User consents once → provider issues refresh token.
  2. Vault stores refresh token.
  3. Each tool call requests a short-lived access token with least-privilege scopes.

### Token exchange (RFC 8693)

- **What it is**: a standard protocol to exchange a `subject_token` for a different `requested_token` type. (📄)
- **Why you need it here**: Token Vault uses token exchange so your backend can obtain a provider access token at runtime without holding provider refresh tokens itself. (📄/🧠)
- **How it works (worked example, 🧠)**:
  1. Backend receives an Auth0 token for the user session.
  2. Backend exchanges it (with client auth) for a Google access token.
  3. Gmail tools use that access token.

### Next.js App Router route handlers

- **What it is**: server-side code (e.g. `/app/api/chat/route.ts`) that can call models/tools and stream responses.
- **Why you need it here**: authenticated tools (Gmail) must run server-side so tokens never reach the browser. Route handlers are also a natural place to enforce per-user budgets, rate limits, and safe logging. (🧠)
- **How it works (worked example, 💭)**:
  1. Browser POSTs messages to `/api/chat`.
  2. Handler runs the agent loop and streams events back.
  3. Tools execute on the server with server-held secrets and per-user access checks.

### LangGraph agent loops

- **What it is**: a graph/state-machine framework for building agentic flows with explicit state transitions.
- **Why you need it here**: explicit graphs make tool calling easier to constrain (tool allowlists, termination, retries) and easier to observe (spans per node). (🧠)
- **How it works (worked example, 🧠)**: `model → tool → model` repeated with a `max_steps` guard, plus a “tools allowed for this user/run” allowlist.

## 2. The problem

### Context and requirements (functional + non-functional)

📄 From the source: the tutorial builds an agent that can search and draft emails in Gmail on behalf of a logged-in user.

Non-functional requirements (🧠):

- **Credential safety**: Google tokens must not be exposed to the browser, logged, or leaked into prompts.
- **Least privilege**: grant only the Gmail scopes needed for the tools you expose.
- **Auditable boundaries**: tool calls should be observable, rate-limited, and authorized.
- **Blast radius control**: if the model is jailbroken or prompt-injected, it should still be constrained by tool permissions.

### Previous architecture and why it broke

The “classic” naive tool-calling architecture (🧠):

- SPA gets a Google OAuth token directly and stores it in browser storage.
- Frontend calls Gmail APIs directly (or forwards token to backend).

Why it breaks (🧠):

- Tokens in the browser are high risk (XSS, compromised extensions, storage leaks).
- Tokens can accidentally reach logs, prompts, analytics.
- Backend cannot centrally enforce policy if the frontend calls tools directly.

### Why the new solution is necessary

📄 From the source: the tutorial uses Auth0 Token Vault so your backend can obtain Google access tokens as needed, without your app needing to store/manage those provider tokens.

## 3. The solution at a glance

### Architecture diagram

```mermaid
flowchart LR
  UI["Next.js UI (browser)"] -->|Auth0 login| Auth0["Auth0 (Authorization Server)"]
  UI -->|chat messages| API["Next.js Route Handler /api/chat"]
  API -->|"Auth0 Access Token (aud=backend)"| API

  API -->|"Token Exchange (RFC 8693)"| Auth0
  Auth0 -->|"Google Access Token (from Token Vault)"| API

  API --> Agent["LangGraph Agent Loop"]
  Agent --> LLM["LLM (tool calling)"]
  Agent --> Tools["Tool executors (Gmail)"]
  Tools -->|Google API calls| Google["Google APIs (Gmail)"]

  Agent -->|streamed tokens + tool results| API --> UI
```

### One-paragraph explanation

📄 From the source: the user logs in and connects their Google account via Auth0 so Google tokens are stored in Token Vault. When the agent needs to call Gmail, the backend exchanges an Auth0 token for a Google access token (Token Vault token exchange) and uses it to call Gmail APIs from server-side tools. The agent itself is implemented as a LangGraph loop that repeatedly asks the model what to do next; if it requests a tool, the runtime executes the tool and feeds the result back to the model.

## 4. How it works — step by step

### Running example

User asks:

> “Find the latest email from Alice about the Q4 plan, and draft a reply acknowledging it and asking for a 15-minute follow-up meeting next week.”

We expose tools:

- `gmail_search(query)` → returns message metadata/snippets
- `gmail_get_message(id)` → returns body (or a safe subset)
- `gmail_create_draft(to, subject, body)` → creates draft

### Numbered execution flow

1. **User authenticates** with Auth0 and completes “Connected Accounts” to connect Google. (📄)
2. **Browser calls `/api/chat`** with chat history. (📄)
3. **Backend validates Auth0 access token** (issuer, audience, expiry, scopes). (📄 — described in Token Vault docs for backend API validation)
4. **Agent loop starts**: LangGraph runs the model step with the conversation + tool schema. (📄)
5. **Model requests a tool call** (e.g. `gmail_search`). (📄/🧠)
6. **Backend exchanges token** via Auth0 Token Vault to obtain a Google access token:
   - `grant_type=urn:auth0:params:oauth:grant-type:token-exchange:federated-connection-access-token` (📄)
   - `subject_token` is the Auth0 token (access or refresh depending on flow). (📄)
7. **Tool executes** server-side using the Google token and returns results to the agent loop. (📄/🧠)
8. **Model sees tool result** and may call more tools (multi-step). (📄)
9. **When done, the agent streams the final response** back to the UI. (📄)

### Sequence diagram (multi-step tool calls)

```mermaid
sequenceDiagram
  autonumber
  participant UI as Browser UI
  participant API as Next.js /api/chat
  participant A as LangGraph Agent
  participant Auth0 as Auth0 Token Vault
  participant G as Gmail API

  UI->>API: POST /api/chat (messages + Auth0 access token)
  API->>A: run agent(messages)
  A->>A: LLM decides tool call: gmail_search
  A->>API: execute gmail_search(args)
  API->>Auth0: POST /oauth/token (RFC 8693 token exchange)
  Auth0-->>API: Google access_token
  API->>G: Gmail search (Authorization: Bearer google_token)
  G-->>API: results
  API-->>A: tool result
  A->>A: LLM decides: gmail_create_draft
  A->>API: execute gmail_create_draft(args)
  API->>Auth0: token exchange (maybe reuse cached google token)
  Auth0-->>API: Google access_token
  API->>G: create draft
  G-->>API: draft id
  API-->>A: tool result
  A-->>API: final assistant message
  API-->>UI: streamed response
```

## 5. Deep dive — internals

### 5.1 Token Vault token exchange (what it *actually* is)

📄 From Auth0 docs:

- Token Vault uses **OAuth 2.0 Token Exchange (RFC 8693)**.
- Endpoint is **`POST /oauth/token`**.
- The Token Vault grant type is:
  - `urn:auth0:params:oauth:grant-type:token-exchange:federated-connection-access-token` (📄)
- You send:
  - `subject_token` (an Auth0 access token or refresh token, depending on variant) (📄)
  - `requested_token_type=http://auth0.com/oauth/token-type/federated-connection-access-token` (📄)
  - `connection=google-oauth2` (📄)
- You receive:
  - `access_token` (the provider token) + `expires_in` + `scope`. (📄)

**Request/response shape (🧠, simplified):**

```
POST https://YOUR_DOMAIN/oauth/token
Content-Type: application/x-www-form-urlencoded

grant_type=urn:auth0:params:oauth:grant-type:token-exchange:federated-connection-access-token
&subject_token=eyJ...AUTH0_TOKEN...
&requested_token_type=http://auth0.com/oauth/token-type/federated-connection-access-token
&connection=google-oauth2
&client_id=YOUR_CUSTOM_API_CLIENT_ID
&client_secret=YOUR_CUSTOM_API_CLIENT_SECRET
```

```
200 OK
{
  "access_token": "ya29...GOOGLE_ACCESS_TOKEN...",
  "expires_in": 3599,
  "scope": "https://www.googleapis.com/auth/gmail.readonly"
}
```

📄 From RFC 8693: token exchange defines:

- **subject token**: the token you present
- **requested token**: the token you want
- optional **actors** / **token type** parameters for standardization

🧠 Engineering knowledge: the security win is *indirection + confinement*:

- Your app doesn’t store Google refresh tokens; Auth0 stores them in Token Vault.
- Your backend obtains short-lived Google access tokens only when needed.
- Exchange requests can be centrally rate-limited, logged, and policy-checked at Auth0.

### 5.2 Why the backend acts as both “resource server” and “client”

📄 From Auth0 docs (Access Token Exchange with Token Vault):

- Backend validates the Auth0 access token as a **resource server** (issuer/audience/expiry/scope).
- Backend authenticates to Auth0 as a **client** (Custom API Client) to perform the exchange. (📄)

**Two “hats” the backend wears (🧠):**

| Backend responsibility | What credential it uses | What it is proving | Why it matters |
|---|---|---|---|
| **Resource server** (your API) | The **user’s Auth0 access token** | “This request is from user U and is within allowed scopes” | Prevents unauthenticated callers from triggering tool calls |
| **OAuth client** (to Token Vault) | The backend’s **Custom API Client credentials** | “This caller is *the backend app* allowed to do token exchange” | Prevents token exchange from being usable by random clients |

```mermaid
sequenceDiagram
  autonumber
  participant UI as Browser
  participant API as Backend (/api/chat)
  participant Auth0 as Auth0 Token Vault
  participant Gmail as Gmail API

  UI->>API: Request (Auth0 access token)
  API->>API: Validate token (iss/aud/exp/scope)
  API->>Auth0: Token exchange (subject_token=user token) + client auth
  Auth0-->>API: Google access token (scoped, short-lived)
  API->>Gmail: Call Gmail API (with Google access token)
  Gmail-->>API: Gmail response
  API-->>UI: Stream tool result + assistant text
```

🧠 Practical implication:

- Even if an attacker steals a user’s Auth0 access token, they still can’t exchange it for a Google token unless they also can authenticate as your backend’s client to Auth0 (or otherwise meet the configured client authentication constraints).

### 5.3 LangGraph agent loop and tool calling internals

📄 From LangGraph docs: `createReactAgent` creates a **compiled StateGraph** agent that relies on a chat model with tool calling; it streams state updates as it runs. The docs also note the API moved to `langchain` as `createAgent`. (📄)

🧠 Engineering knowledge: conceptually, a ReAct-style tool agent loop is:

1. Provide tools as JSON schema (name, description, input schema).
2. Model outputs either:
   - normal text, or
   - a structured tool call with arguments.
3. Runtime executes the tool deterministically.
4. Tool result is appended to the message history.
5. Repeat until the model outputs a final answer or a stop condition triggers.

Key hardening knobs (🧠):

- **Stop conditions**: max steps, max tool calls, max wall-clock time.
- **Tool allowlist**: expose only tools you intend.
- **Argument validation**: strict schema validation (e.g., Zod) before tool execution.
- **Per-tool authZ**: user may be allowed to *search* but not *send* email.

### 5.4 Vercel AI SDK multi-step tool “roundtrips”

📄 From Vercel AI SDK docs (Next.js App Router):

- Route handler receives `UIMessage[]`, converts them to model messages via `convertToModelMessages`.
- `streamText` produces a streaming result, returned via `createUIMessageStreamResponse` + `toUIMessageStream`. (📄)

🧠 Engineering knowledge: tool calling in a streamed UI has an extra requirement:

- The user should see intermediate steps (tool calls/results) in a safe way (no secrets).
- The server must maintain a consistent “conversation state” so the model sees tool results that the UI might not fully display.

**Worked pseudo-code (🧠, shaped like the tutorial):**

```
// 1) Build the agent (LLM + tools)
const agent = createReactAgent({ llm, tools, messageModifier: systemPrompt });

// 2) Run the agent and stream events (model tokens + tool calls + tool results)
const eventStream = agent.streamEvents({ messages }, { version: "v2" });

// 3) Optional dev-only logging (must not log secrets in prod)
const safeStream = logToolCallsInDevelopment(eventStream);

// 4) Adapt LangChain/LangGraph stream to Vercel AI SDK stream response
return LangChainAdapter.toDataStreamResponse(safeStream);
```

```mermaid
flowchart LR
  UI["Browser UI"] -->|"POST /api/chat"| API["Route handler"]
  API -->|"streamEvents"| Agent["LangGraph agent"]
  Agent -->|"tool call"| Tool["Server tool (Gmail)"]
  Tool -->|"result"| Agent
  Agent -->|"event stream"| API -->|"stream"| UI
```

## 6. Scaling & performance math

💭 Assumption / hypothetical:

- 50 QPS chat traffic
- each request triggers ~2 Gmail tool calls on average
- each tool call needs a token exchange + one Gmail API call

Then:

- **Token exchanges/sec**: \(50 \times 2 = 100\)
- **Google API calls/sec**: \(50 \times 2 = 100\)

Where latency comes from (🧠):

- LLM latency dominates, but token exchange can become a tail-latency contributor if it’s done per tool call.

Mitigations (🧠):

- Cache Google access tokens in memory per user/session until `expires_in` (with a safety buffer).
- Batch Gmail operations if possible (e.g., fetch multiple message IDs).
- Apply backpressure: limit concurrent tool calls per user and globally.

## 7. Design decisions & alternatives

### Design decisions in the tutorial (why they make sense)

- 📄 Token Vault: avoids your app storing provider tokens.
- 📄 Server-side tools: keeps credentials off the client.
- 📄 LangGraph: makes the agent loop explicit and testable.

### Alternatives and tradeoffs

- **Store Google refresh tokens yourself** (🧠)
  - Pros: independence from Token Vault
  - Cons: high security/operational risk; rotation/revocation complexity; higher compliance burden

- **Pure frontend Gmail calls** (🧠)
  - Pros: fewer backend components
  - Cons: token leakage risk; weak central policy; hard to audit

- **Use a workflow orchestrator for tools** (🧠)
  - Pros: stronger step boundaries, retries, idempotency
  - Cons: higher latency; more infra

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
| --- | --- | --- | --- | --- |
| **Token exchange fails (401/403)** | Auth0 error rates | Tools can’t run | Surface “reconnect Google” | Monitor connected accounts, clear UX |
| **Google API rate limits** | 429s | Partial tool failures | Retry with backoff; degrade | Per-user quotas, batching |
| **Model loops / tool spam** | high step counts | Cost + abuse | Stop condition; tool budget | `max_steps`, tool policies |
| **Prompt injection** | evals | Unintended tool calls | constrain tools, confirmations | allowlists, human-in-loop for risky tools |
| **Leaky logs** | audits | token/content exposure | incident response | structured logging + redaction |

Operational practices (🧠):

- Do not return raw email bodies unless necessary; summarize server-side or apply redaction.
- Use separate scopes for read vs write; require higher assurance for write/send tools.
- Consider “draft-only” default; require explicit user confirmation before sending.

## 9. Critical evaluation

- **Strength**: the design treats provider tokens as a “vaulted secret” and keeps them server-side. (📄)
- **Hidden assumption**: your backend is trusted and can safely hold ephemeral provider tokens in memory. In practice you must harden the backend (secrets mgmt, least privilege, secure logging). (🧠)
- **Potential gap**: tool authorization is not automatically solved by token vaulting; you still need *application-level policy* for when the model may call which tool. (🧠)

## 10. Interview angle (Staff / Principal)

### How to pitch this

Frame it as a secure tool-calling platform:

- **Control plane**: Auth0 + Token Vault governs identity and provider-token access.
- **Data plane**: your backend executes tools with least privilege.
- **Policy**: per-tool authorization, step budgets, audit logs, confirmations.

### Follow-up questions with model answers

- **Q: Why is Token Vault safer than storing provider tokens yourself?**  
  **A:** It reduces secret-handling surface area: provider refresh tokens live in a specialized vault; the app only obtains short-lived access tokens on demand via standardized token exchange.

- **Q: How do you prevent the model from sending an email to the wrong person?**  
  **A:** Use strict schemas, tool constraints, allowlists, and human confirmation for send-like actions; keep tools granular (draft vs send).

- **Q: What’s the difference between tool calling and function calling?**  
  **A:** Function/tool calling is the structured output mechanism; “tools” are the runtime-executed actions with side effects and authorization.

### Common mistakes

- Putting provider access tokens in the browser.
- Exposing a “generic HTTP request tool” to the model.
- Treating tool output as trusted (it may contain prompt-injection strings).

## 11. Key insights & reusable patterns

- **Vaulted token exchange** + **server-side tools** is a reusable secure pattern for any OAuth-backed API (Gmail, Slack, GitHub).
- **Explicit agent loop** (LangGraph) helps with observability, budgeting, and testing.

## 12. Common misconceptions

- “If the model calls tools, it’s automatically safe.” (No—tools define your blast radius.)
- “OAuth tokens are fine in local storage.” (Often false for high-value integrations.)

## 13. Revision cheat sheet

- **Never** let browser hold provider tokens for tool calls.
- Use **RFC 8693 token exchange** to mint provider access tokens server-side.
- Keep tools small, scoped, schema-validated, and policy-checked.

## 14. Self-test questions

<details><summary>Answer</summary>
What is the key security advantage of Token Vault token exchange in this tutorial?

Your app doesn’t store provider refresh tokens; it exchanges an Auth0 token for a short-lived provider access token only when needed, keeping provider credentials vaulted.
</details>

<details><summary>Answer</summary>
Why do you need stop conditions in an agent loop?

To prevent infinite loops / tool spamming that can cause runaway cost, rate-limit issues, and unintended side effects.
</details>

<details><summary>Answer</summary>
Name two tool-level controls that matter even if tokens are vaulted.

Tool allowlisting (only expose intended tools) and per-tool authorization/confirmation (e.g., drafting allowed, sending requires approval).
</details>

## ✅ Source coverage map

| Source section / point | What it says (1 line) | Where covered in this note |
|---|---|---|
| Title + TL;DR | Build an assistant with web + Gmail tools, secured with Token Vault | `## 📰 The blog in plain English`, `## TL;DR` |
| “Agents and operators…” intro | Tools can be unauthenticated or authenticated (Gmail/Calendar/Drive) | `## 📰 The blog in plain English`, `## 2. The problem` |
| Technology Stack | Next.js + LangGraph/LangChain + Vercel AI SDK + Auth0 SDKs | `## 📰 The blog in plain English`, `## 📖 Keywords used in this note` |
| Prerequisites list | Bun/Node, Auth0 for AI Agents, OpenAI, SerpAPI optional, Google account | `## 📰 The blog in plain English`, `## 1. Prerequisites — concepts you need first` |
| Getting started commands | Clone `auth0-assistant0`, switch steps, install, set `.env.local`, run dev server | `## 📰 The blog in plain English`, `## 4. How it works — step by step` |
| “Peek into the code” | `route.ts` defines system prompt, `createReactAgent`, streams events to UI | `## 📰 The blog in plain English`, `## 4. How it works — step by step`, `## 5.4 ...` |
| High-level architecture diagram (referenced) | Shows Next.js server, agent loop, tools | `## 3. The solution at a glance` (Mermaid recreation) |
| Add calculator tool | Install community tools, register calculator, see tool-call logs | `## 📰 The blog in plain English`, `## 4. How it works — step by step` |
| SerpAPI optional note | Web search tool is optional for this step | `## 📰 The blog in plain English`, `## 4. How it works — step by step` |
| Add Gmail secured tool (setup warning) | Must configure Auth0 correctly or auth fails | `## 📰 The blog in plain English`, `## 4. How it works — step by step` |
| Add Auth0 authentication | Follow Auth0 Next.js quickstart or manual app creation | `## 📰 The blog in plain English`, `## 4. How it works — step by step` |
| Enable Token Vault grant | Turn on Token Vault grant type in Auth0 app settings | `## 📰 The blog in plain English`, `## 5.1 Token Vault token exchange ...` |
| Configure Auth0 for Gmail | Configure My Account API + Google creds + Gmail API + social connection | `## 📰 The blog in plain English`, `## 4. How it works — step by step` |
| Configure Auth0 AI SDK | Use `@auth0/ai-langchain` and Custom API client for token exchange | `## 📰 The blog in plain English`, `## 5.1 ...`, `## 5.2 ...` |
| Add Gmail search tool | Obtain access token via Token Vault and call Gmail search tool | `## 4. How it works — step by step`, `## 5.1 ...` |
| Add Gmail draft tool | Use a separate, stricter scope/tool wrapper for drafting | `## 4. How it works — step by step`, `## 7. Design decisions & alternatives` |
| Next steps | Move toward a more production-ready architecture with more tools | `## 📰 The blog in plain English`, `## 9. Critical evaluation` |
| FAQ | Summarizes why Token Vault + scoped tokens are safer than storing creds | `## 📰 The blog in plain English`, `## 5.1 ...`, `## 13. Revision cheat sheet` |

## References

- Auth0: [GenAI Tool Calling: Build Agent that Calls Gmail Securely with LangGraph, VercelAI & Next.js](https://auth0.com/blog/genai-tool-calling-build-agent-that-calls-gmail-securely-with-langgraph-vercelai-nextjs/)
- Auth0 docs: [Get Token (Token Vault token exchange)](https://auth0.com/docs/api/authentication/token-vault-token-exchange/get-token)
- Auth0 docs: [Access Token Exchange with Token Vault](https://auth0.com/docs/secure/call-apis-on-users-behalf/token-vault/access-token-exchange-with-token-vault)
- IETF: [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693)
- LangGraph.js docs: [`createReactAgent`](https://langchain-ai.github.io/langgraphjs/reference/functions/langgraph.prebuilt.createReactAgent.html)
- Vercel AI SDK docs: [Next.js App Router](https://ai-sdk.dev/docs/getting-started/nextjs-app-router)
- Sample code: [`auth0-assistant0` (step-4)](https://github.com/auth0-samples/auth0-assistant0/tree/step-4)
