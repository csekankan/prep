# Unified Grid: How We Re-Architected Slack for Our Largest Customers — Explained

> **Source:** [Unified Grid: How We Re-Architected Slack for Our Largest Customers](https://slack.engineering/unified-grid-how-we-re-architected-slack-for-our-largest-customers/) · Slack Engineering · 2024-07-31  
> **Related sources used:** [Vitess: VSchema](https://vitess.io/docs/25.0/reference/features/vschema/) · [Vitess: Vindexes](https://vitess.io/docs/25.0/reference/features/vindexes/) · [Vitess: Execution plans (scatter queries)](https://vitess.io/docs/25.0/concepts/execution-plans/)  
> **Access notes:** Source + related docs were accessible.  
> **Reading time:** ~55–75 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

Slack’s engineers tell a story about **architecture drift**: software that was designed around one set of assumptions (in 2013) slowly got forced into very different user behavior (by 2023), until the “small fixes” path became more expensive than revisiting the foundation.

### Who/what this is about
- **Slack (the product)** started in **2013** assuming “a user is in one workspace at a time.” A **workspace** is the original tenant boundary (roughly, one customer environment).
- In **2017**, Slack introduced **Enterprise Grid** for its largest customers: one **org** (organization) can contain many workspaces, and users can be members of several workspaces.

### The problem they hit (and why users cared)
Over time, Enterprise Grid users increasingly belonged to **multiple** workspaces, and Slack also built features that inherently cross workspace boundaries (e.g., **Threads** and **Unreads** views and **cross-workspace channels**). The old “pick a workspace first” UX caused:
- lots of context switching (users miss activity because they’re in the “wrong” workspace view),
- bugs from trying to keep “org-wide” state synchronized across many workspace-specific client stores,
- and performance issues because clients might need **many** API requests to load data for multiple workspaces.

Slack asked: if data and workflows are already shared across workspaces in the same Grid, why not give users **one unified view** across everything they can access in their org?

### Why this was hard (the core technical trap)
Slack’s original backend and clients used **workspace context** as a foundational primitive:
- A session token (“workspace token”) contained `user_id + workspace_id`.
- The backend parsed `workspace_id` and used it for three jobs at once:
  1) **routing** (sending DB queries to the right shard),  
  2) **association** (knowing which workspace the request “belongs to”),  
  3) **access control** (permissions).
- On the client, data for each workspace lived in separate stores, with separate “logged in” sessions.

Enterprise Grid complicated this because some data moved to **org scope** (stored on an org shard), and permissions could be granted at **workspace scope and/or org scope**. So the backend sometimes had to query both:
- the workspace shard, and if the object isn’t there,
- the org shard (for org-scoped objects like cross-workspace channels),
and then also check permissions at both levels.

So Unified Grid wasn’t a “new screen.” It threatened to touch **thousands of APIs, queries, and permission checks**.

### What changed in Slack’s infrastructure that made Unified Grid feasible
Slack says several earlier infrastructure investments opened a path:
- **Vitess migration** let them shard important tables by keys other than workspace/org ID. That meant some queries could route using a key like **channel ID** without needing a workspace chosen up front.
- **RTM (real-time messaging) stack improvements** removed the need to fan out org-wide data into every workspace (important because some customers have **thousands of workspaces**).
- Clients already had some ability to share org-wide data across workspaces.

### What they built: Unified Grid

Unified Grid is Slack’s shift to an **org-wide client experience**: instead of “pick a workspace, then see data,” users boot into a single view that spans all workspaces in the org. The blog calls out concrete user-facing destinations that become natural in this model: **DMs**, **Activity**, and **Save it for Later**, with an optional workspace filter for focus.

### How they shipped it (step by step)
Slack’s approach is explicitly “don’t start with a massive rewrite.” They call their method **prototyping the path** (build something end-to-end early, use it internally, learn what breaks, then industrialize the migration).

1. **Build an org-wide boot path.** They created a new **boot API** that returns data for *all* the workspaces and channels a user belongs to across the Grid. Clients were updated to store this as an **org-level** model (because you’re no longer “inside” one workspace by default).
2. **Add a compatibility lever in the API framework.** They updated their internal API framework so each API can be marked **Unified Grid compatible**, then started fixing APIs as they hit problems in day-to-day usage.
3. **Fix APIs using three strategies (in priority order):**
   - **Strategy 1: allow the API unchanged** if routing doesn’t depend on workspace context (for example, if a table can route by another key like `channel_id` after sharding changes).
   - **Strategy 2: require explicit workspace selection** when the action is inherently workspace-scoped (example: channel creation), so the client passes the needed workspace explicitly.
   - **Strategy 3: iterate over “relevant workspaces”** and try the query against each workspace shard when you can’t do either of the above. This works well for most users (who are only in a handful of workspaces), but it has a long tail.
     - **Reported number:** they **cap “relevant workspaces” at 50** and let users manually configure the list, because some users are in **hundreds** of workspaces (often administrators) and unrestricted fanout would be too slow and too expensive.
4. **Prove value with internal adoption.** They opted in more coworkers over time, including executives. The blog quotes then‑CEO Stewart Butterfield’s reaction: **“This is obviously better.”**
5. **Turn the prototype into an org-wide migration program.** Unified Grid impacted “every API and permission check invoked by the Slack client,” so they scaled the work with migration tooling:
   - **Spreadsheets** listing all APIs and permission checks, split across many teams.
   - **Two passes per API:** first make it good enough for internal use, later come back for integration tests, permissions correctness, and edge cases.
   - **Docs:** a step-by-step guide for making an API behave correctly in Unified Grid (including the three strategies above).
   - **Tests:** a **parallel integration test suite** that runs existing tests in **org context** instead of workspace context. They expected hundreds of suites to break initially; those failures became the to-do list.
   - **Helpers:** convenience helpers to fetch channels and compute permissions across all of a user’s workspaces (example: “is the user a workspace admin in any workspace this cross-workspace channel is shared with, or an org admin?”).
   - **Client infrastructure:** clients needed data-migration infrastructure to move from workspace-scoped stores toward org-level stores (each client did this differently).
6. **Coordinate with a second big product effort.** Unified Grid became a foundational component of **IA4** (a redesigned Slack client) so customers wouldn’t be hit by multiple major foundational changes separately.

### Timeline and outcome (numbers they report)
- **By Summer 2023:** much of Slack (the company) was using Unified Grid day to day.
- **Fall 2023 → March 2024:** customer rollout started in Fall 2023 and **completed in March 2024**.
- Their conclusion: big rewrites are usually avoided, but when your assumptions drift far enough from reality, it can be worth revisiting the foundation—as long as you **prototype the path** and then invest in the migration factory.

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| Architecture drift | The gap that grows when a system’s original assumptions (e.g., “one workspace context”) no longer match how users actually use the product, forcing increasingly awkward workarounds. |
| Slack | The product and the engineering org building the backend + desktop/mobile clients described in the blog. |
| Workspace | Slack’s original tenant boundary, a container for channels/messages where the early architecture assumes the user is “in” exactly one workspace at a time. |
| Enterprise Grid | Slack’s enterprise product (launched 2017) where one org can contain many workspaces and users can belong to several workspaces. |
| Org (organization) | The parent container above workspaces in Enterprise Grid, used for org-level data and org-level permissions. |
| Unified Grid | The re-architecture to make the client experience org-wide by default (one view across all workspaces in the Grid), with optional workspace filtering. |
| UX (user experience) | The user-facing behavior, such as reduced context switching and unified tabs like DMs/Activity/Later. |
| Context switching | Users having to manually move between workspaces to see messages/updates, which causes missed activity and cognitive overhead. |
| DMs tab | A client tab that aggregates direct messages across the org when in Unified Grid mode. |
| Activity tab | A client tab that aggregates notifications/activity across the org. |
| Save it for Later / Later tab | A client feature/tab that aggregates saved items across the org. |
| Session token / workspace token | The authentication credential that historically contained `user_id + workspace_id`, anchoring routing and permission checks to a workspace. |
| `workspace_id` | The workspace identifier embedded in tokens and commonly used as the default routing/authorization context in the original system. |
| Shard | One database server/partition holding a subset of data (historically, all data for one workspace lived on one shard). |
| DB routing | Choosing which shard(s) to query for a request based on IDs in the request (originally workspace_id). |
| Routing key | The column/ID used to determine where data lives (e.g., workspace_id vs channel_id). |
| Access control | Enforcing “who can do what,” historically tied to workspace context and later expanded to org+workspace scope. |
| Authz (authorization) | Shorthand for authorization checks, especially permission logic that must be correct across org and workspace scopes. |
| Org-scoped data | Data stored at the org level (on an org shard) that is visible across multiple workspaces, like cross-workspace channels. |
| Cross-workspace (XWS) channel | A channel shared across multiple workspaces in an org, which forces permissions and data access to span workspaces. |
| Org shard | The database shard holding org-level objects; Enterprise Grid requests may need to query this in addition to workspace shards. |
| Boot API | A backend API that returns the initial data needed to start the client; for Unified Grid it returns org-wide memberships/channels across workspaces. |
| Org-level store | A client-side data store keyed by org (not by workspace) so the UI can function without a single active workspace. |
| API framework | Slack’s internal infrastructure for implementing APIs, which they extended so an API can be flagged “Unified Grid compatible.” |
| Unified Grid compatible (API flag) | A marker that an API can be safely called in org context, and that routing/permissions semantics are correct without implicit workspace context. |
| Vitess | A MySQL clustering/sharding system Slack uses to route queries across shards; it enabled new sharding axes beyond workspace/org ID. |
| MySQL | The underlying relational database technology Vitess typically fronts and shards. |
| Sharding “along other axes” | Changing partitioning so tables can route by keys like channel_id rather than needing workspace_id/org_id for every request. |
| `channel_id` | A channel identifier used as a routing key after sharding changes, enabling message fetches without workspace context. |
| Messages table | The database table storing messages; the blog notes it is now sharded by channel ID, enabling efficient routing for message fetch. |
| RTM (real-time messaging) | Slack’s system for delivering real-time updates; improvements reduced the need to replicate org-wide data into every workspace. |
| Fan-out | Sending the same data/update to many recipients or contexts (e.g., across thousands of workspaces), which becomes expensive at large scale. |
| Relevant workspaces | The subset of a user’s workspaces the system will iterate over when it can’t route directly; used to bound worst-case work. |
| Cap of 50 workspaces | A reported limit Slack set for “relevant workspaces” fanout to keep performance reasonable for users in hundreds of workspaces. |
| Outliers / long tail | The small set of enterprise users (often admins) who belong to very many workspaces and would otherwise trigger huge fanout. |
| Prototyping the path | Slack’s approach of building an end-to-end proof early, using it internally, and only then scaling up the migration work with tooling. |
| Proof of concept (PoC) | The early version of Unified Grid built to validate feasibility and benefits before committing to the full migration. |
| IA4 | Slack’s redesigned client initiative; Unified Grid became a foundational component to avoid stacking big migrations on customers. |
| Permission check | A specific rule evaluation deciding whether an action is allowed; Unified Grid required updating many such checks for org context. |
| Workspace admin / org admin | Permission roles used in examples, where authorization can be satisfied by being an admin in any shared workspace or at org level. |
| Helper library / helpers | Shared code added so many APIs/clients can reuse consistent routing/permission logic instead of re-implementing it differently. |
| Parallel integration test suite | A test harness that reruns existing integration tests under org context (instead of workspace context) to find and prevent regressions. |
| Org context | Executing requests assuming an org-wide view, where APIs cannot rely on an implicit single workspace selected in client state. |
| Data migration (client) | The work of moving client state from workspace-scoped repositories toward org-level stores without breaking users or losing data. |
| VSchema | Vitess configuration describing logical tables and how they map to shards, used by VTGate for routing. |
| Vindex | A Vitess “virtual index” mapping a column value (e.g., channel_id) to a keyspace ID so VTGate can target the correct shard(s). |
| VTGate | Vitess’ query router/proxy that uses VSchema and Vindexes to route SQL to the right shard(s). |
| Scatter query | A query that must be sent to many/all shards because routing predicates are missing or non-routable, typically slower and more expensive. |
| Keyspace ID | Vitess’ internal shard-routing identifier produced by a Vindex, used to choose the destination shard. |
| Bounded parallelism | Running many shard/workspace queries in parallel but with a fixed concurrency limit to control load and tail latency. |
| p95 latency | The response time under which 95% of requests fall; used in the note’s performance math to reason about fanout cost. |

## TL;DR (5 bullets max)

- **📄 Slack’s early architecture assumed “workspace context” for everything**: auth tokens contained a workspace ID used for DB routing and permissions.
- **📄 Enterprise Grid introduced an org layer and org-scoped data**, forcing the backend to query both workspace shards and the org shard and to check permissions at both levels.
- **📄 Several infrastructure changes (notably Vitess sharding along other axes and RTM improvements) made an org-wide client feasible**, enabling Unified Grid: one view across all workspaces in an org.
- **📄 Unified Grid required a systematic migration across thousands of APIs and permission checks**, supported by: API-compat flags, helper libraries, and a parallel integration test suite running in org context.
- **🧠 The key Staff-level lesson is “architecture drift”**: when user behavior changes enough, the cheapest path can become revisiting foundational assumptions—if you prototype the path, measure value, and build migration tooling.

## 1. Prerequisites — concepts you need first

- **Slack workspace / channel / user (basic domain model)**  
  **🧠** A workspace is a tenancy boundary in Slack’s original model. Users belong to workspaces; channels and messages are scoped to a workspace.

- **Enterprise Grid: org contains many workspaces**  
  **🧠** Enterprise customers may have many workspaces under an org for admin, billing, and security policies.

- **Sharding and “routing keys”**  
  **🧠** When data is partitioned across DB shards, each request must be “routed” to the correct shard(s). Early systems often route by a single ID (e.g., workspace_id). As requirements change, the best routing key can change (e.g., channel_id).

- **Vitess (high-level)**  
  **🧠** Vitess is a database clustering system for MySQL that provides sharding, query routing, and operational tooling.  
  **🧠** VTGate uses a **VSchema** and **Vindexes** to map query predicates (like `WHERE channel_id = ...`) to shard(s). When it can’t route, it performs a **scatter query** to multiple/all shards (expensive).

- **Authorization models: RBAC + multi-scope permissions**  
  **🧠** If permissions can be granted at org scope and workspace scope, you need a clear “effective permission” calculation and you need to ensure every API uses the same rules.

## 2. The problem

### Context and requirements (functional + non-functional)

- **📄 Users in large orgs increasingly belong to multiple workspaces** on the same Grid.
- **📄 Slack clients added cross-workspace features** (Threads, Unreads, cross-workspace channels, etc.) which forced the client to “see” data across workspaces.
- **📄 Requirement:** provide a unified, org-wide UX (DMs tab, Activity, Save it for Later) while still allowing workspace filtering.
- **Non-functional requirements (🧠):**
  - performance (fewer redundant API calls, less client state duplication)
  - correctness (remove bugs from syncing org-wide data across workspaces)
  - migration safety (don’t break existing workspaces or APIs)

### Previous architecture and why it broke

#### 2013: workspace-centric architecture

- **📄 Each workspace’s data lived on one database “shard.”**
- **📄 Session tokens (“workspace tokens”) contained user_id + workspace_id.**
- **📄 Backend used workspace_id to:**
  - associate the request with a workspace,
  - route DB queries to that workspace shard,
  - perform access control.
- **📄 Clients stored each workspace’s data separately**, with distinct login sessions.

```mermaid
flowchart LR
  Client["Client (workspace-scoped UI)"] --> API["Slack API"]
  API --> Parse["Parse token → workspace_id"]
  Parse --> Route["Route to workspace shard"]
  Route --> DBW["Workspace DB shard"]
```

#### 2017+: Enterprise Grid adds org-scoped data

- **📄 New concept:** org as “parent” of workspaces.
- **📄 Some data stored at org level** (example: cross-workspace channels), visible across multiple workspaces.
- **📄 Backend must query workspace shard, and if missing, query org shard.**
- **📄 Permissions can be granted at workspace and/or org scope**, so checks must consider both.

```mermaid
flowchart LR
  API["Slack API (workspace token request)"] --> WShard["Workspace shard"]
  API --> OShard["Org shard (Enterprise Grid only)"]
  WShard --> Merge["Merge/resolve data"]
  OShard --> Merge
  Merge --> Resp["Response"]
```

**🧠 The core “drift”:** users want org-level workflows (unreads/activity across workspaces), but the architecture still assumes a single active workspace context.

## 3. The solution at a glance

**📄 Unified Grid:** clients boot into an org-wide view where a user can access all workspaces/channels across the Grid without constantly switching workspace context.

```mermaid
flowchart TD
  Boot["New org boot API"] --> ClientOrg["Client org-level store"]
  ClientOrg --> Tabs["Tabs: #quot;DMs#quot; / #quot;Activity#quot; / #quot;Later#quot; (org-wide)"]
  ClientOrg --> Filter["Workspace filter (optional)"]

  ClientOrg --> APIs["APIs marked #quot;Unified Grid compatible#quot;"]
  APIs --> Helpers["Shared helpers: channel fetch + permission checks"]
  APIs --> Fanout["Fallback: iterate relevant workspaces (cap 50)"]
```

**📄 Slack shipped this by:**

- prototyping end-to-end value internally (“prototyping the path”),
- then building migration frameworks: docs, helper libs, and a parallel test suite to make the work scalable.

## 4. How it works — step by step

### Running example (used throughout)

**📄 Scenario:** A user belongs to 3 workspaces in the same org (Grid). They want:

- a unified view of unreads and threads across those workspaces,
- to open a channel and fetch its messages,
- and to perform actions that are inherently workspace-scoped (like creating a channel).

We’ll trace what changes in:

- **boot**,  
- **API routing**,  
- and **permission checks**.

### 4.1 Booting the client in Unified Grid mode

- **📄 Slack built a new boot API** that returns data for **all workspaces and channels** the user belongs to across the Grid.
- **📄 Clients store boot data at org-level**, because navigation is no longer “inside one workspace at a time.”

```mermaid
sequenceDiagram
  participant C as Client
  participant B as Boot API
  participant S as Backend services
  participant DB as DB shards (workspace + org)

  C->>B: GET /boot (org context)
  B->>S: Fetch memberships, channels across Grid
  S->>DB: Read across routing keys (workspace/org/channel)
  DB-->>S: Results
  S-->>B: Aggregated org-wide boot payload
  B-->>C: Boot payload
  C->>C: Persist into org-level store
```

### 4.2 Making existing APIs work in org context

**📄 Slack updated their API framework** to mark APIs as “Unified Grid compatible,” then fixed breakages as they encountered them.

**📄 Strategies Slack used (ordered by preference):**

1. **If routing doesn’t depend on workspace context, allow the API.**  
   **📄 Example:** messages table sharded by **channel_id**, so fetching messages for a channel can route efficiently without workspace selection.
2. **If the API acts on a specific workspace, prompt the user to select a workspace** and pass it explicitly.  
   **📄 Example:** channel creation requires choosing a workspace because it can’t be inferred from client state.
3. **Fallback: iterate over relevant workspaces and query each shard.**  
   **📄 Slack found this is often performant because most users are in a handful of workspaces.**  
   **📄 For the long tail, Slack capped “relevant workspaces” at 50 and made it configurable.**

### 4.4 From prototype to production (migration mechanics)

**📄 From the source:** to justify the cost and reduce risk, Slack used “**prototyping the path**”: build incrementally, use it internally (Slack are heavy users), then broaden opt-in to gather feedback.

- **📄 Internal validation:** after opting in more coworkers (including executives), then-CEO Stewart Butterfield summarized: **“This is obviously better.”**
- **📄 Coordination:** Slack used spreadsheets listing:
  - all APIs invoked by clients, and
  - all permission checks performed by clients and backend,
  dividing the work across many teams.
- **📄 Two-pass process:** engineers made:
  - a first pass to make an API “good enough” for internal use, then
  - a later second pass to ensure tests, permissions, and edge cases were correct.
- **📄 Product tie-in:** Unified Grid became a foundational component of **IA4**, a client redesign introducing the Activity, DMs, and Later tabs, to avoid stacking multiple large changes on customers.
- **📄 Rollout timeline:** much of Slack used Unified Grid by **Summer 2023**; rollout to customers began **Fall 2023** and completed in **March 2024**.

### 4.3 Permission checks in a mixed org/workspace world

**📄 Unified Grid requires permissions that “compose” across scopes.** Slack added helpers to check permissions across all a user’s workspaces on the Grid, on both clients and backend.

**📄 Example from the source:** for actions in a cross-workspace channel, check if the user is:

- a workspace admin in **any** workspace the channel is shared with, **or**
- an org-level admin.

**🧠 Staff-level takeaway:** centralize “effective permission” logic in a single library; otherwise thousands of APIs will each implement slightly different rules.

## 5. Deep dive — internals

### 5.1 Why Vitess mattered: routing without workspace_id

**📄 From the source:** Slack’s Vitess migration enabled sharding along axes other than workspace/org ID for important tables. That made it possible to serve some APIs without workspace routing context.

**🧠 Vitess routing model (simplified):**

- A **Vindex** maps a column value (e.g., `channel_id`) to a **keyspace id**.
- VTGate uses VSchema + Vindexes to choose the target shard(s).
- If the query lacks usable predicates on vindexed columns, VTGate may need to **scatter** (send to many shards), which is slower/costlier.

**🧠 Why “messages sharded by channel_id” is powerful for Unified Grid:**  
If every message belongs to a channel, and channel_id is globally unique and vindexed, then:

- `SELECT ... FROM messages WHERE channel_id = X` routes directly, regardless of which workspace “owns” that channel.

This decouples read paths from workspace context.

### 5.2 Fanout across “relevant workspaces”: performance and safety

**📄 Slack’s fallback** iterates over relevant workspaces and tries to resolve data against each workspace shard.

**🧠 This is a controlled scatter across *workspaces*, not across *DB shards* inside one keyspace.** It’s still a form of fanout, and you must control:

- maximum fanout size (Slack used 50),
- per-shard timeouts,
- partial-result behavior,
- and caching/memoization (e.g., “which workspace has this object?”).

### 5.3 Migration tooling: making thousands of fixes possible

**📄 Slack’s scalable migration support:**

- **Docs:** a step-by-step guide for making an API behave correctly in Unified Grid.
- **Tests:** a parallel integration test suite that runs existing tests using org context instead of workspace context, initially breaking hundreds of suites (a to-do list).
- **Helpers:** shared helpers for cross-workspace channel fetch and permission checks.
- **Client migrations:** new infrastructure to migrate from workspace-scoped repositories to org-level stores (different per client).

**🧠 Pattern:** migration at this scale is mostly tooling. The “architecture” work is necessary but not sufficient; you need a factory for safely converting many endpoints.

## 6. Scaling & performance math

### Cost of the “iterate relevant workspaces” fallback

**📄 Slack caps the relevant-workspaces list at 50** to keep this tractable.

**💭 Hypothetical latency math:**

- Suppose an API needs to check up to \(k\) workspaces (worst-case \(k=50\)).
- Each shard query is \(p95 = 30\) ms when routed directly.

If done **sequentially**, worst-case adds up: \(50 \times 30\text{ms} = 1500\text{ms}\) plus overhead → too slow.

So you’d typically implement **bounded parallelism**:

**💭** With concurrency \(c=10\), you do ~5 “waves” → \(5 \times 30\text{ms} = 150\text{ms}\) plus fanout overhead, which might be acceptable for some background APIs but still risky for critical paths.

**🧠 Real bottleneck:** fanout amplifies:

- DB load (many queries),
- tail latency (slowest shard dominates),
- and failure probability (one shard timing out is more likely).

Thus, you want to minimize how often you fall back to fanout by:

- routing via better keys (like channel_id),
- caching “object → workspace” mappings,
- and designing APIs to accept explicit workspace_id where necessary.

## 7. Design decisions & alternatives

### Unified Grid (org-wide client) vs “keep workspaces separate”

| Option | Pros | Cons |
|---|---|---|
| **Unified Grid** | Better UX; fewer sync bugs; fewer API calls | Massive migration; permissions complexity; boot payload bigger |
| **Separate workspaces** | Simpler mental model; fewer API changes | Context switching; duplicated client state; cross-workspace features become fragile |

### Alternative architectures (🧠)

- **Index org-wide derived views server-side** (precompute “unreads across workspaces”): reduces client fanout but increases backend complexity and introduces staleness/invalidation challenges.
- **Hard multi-tenant boundary** (never unify): simplifies security but sacrifices enterprise workflows.

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| **API marked compatible but wrong routing** | integration tests; production errors | incorrect data / timeouts | roll back compat flag; patch routing | strict routing review; Vitess vindex checks |
| **Permission regression** | authz audits; bug reports | over-permission (security) or under-permission (broken UX) | hotfix helper; audit logs | centralized authz libs + test vectors |
| **Boot payload too large** | client metrics; TTFF regressions | slow startup | paginate/stream boot; caching | profile boot; incremental loading |
| **Fanout overload for power users** | elevated latency for admins | degraded UX | reduce relevant list; background queries | cap \(k\); bounded concurrency; caching |
| **Mixed client state migration bugs** | client crash/bug telemetry | data corruption / missing data | migration rollback; safe reindex | versioned migrations; backfills; idempotency |

## 9. Critical evaluation

- **Strength:** Slack didn’t start with a massive rewrite; they prototyped end-to-end, got real internal feedback, and built confidence before scaling effort.
- **Strength:** The three-strategy playbook for APIs is pragmatic and reusable for many multi-scope migrations.
- **Risk:** The long tail (users in hundreds of workspaces) is a classic “enterprise outlier” problem; caps and configurability are necessary, but you must ensure correctness doesn’t silently degrade.
- **Potential improvement (💭):** invest in “routing hints” services (object → home workspace) so fewer APIs ever need fanout.

## 10. Interview angle (Staff / Principal)

### How to present this design in an interview

Tell the story of **architecture drift**:

- original assumption: one workspace per user,
- product evolution: org with many workspaces + shared org data,
- pain: context switching, sync bugs, redundant API loads,
- solution: org-wide model + migration factory (tooling + tests + helpers),
- rollout: prototype → internal adoption → customer rollout.

### Follow-up questions with model answers

- **Q: Why is “workspace_id in token for routing” a liability?**  
  **A:** It hard-codes one routing dimension into every API and client state model. Once you need org-wide access, you either pass workspace_id explicitly everywhere or redesign routing keys.

- **Q: How does Vitess help here?**  
  **A:** By enabling sharding/routing on keys like channel_id via Vindexes, you can route many reads without needing workspace context.

- **Q: What’s the most dangerous bug class in this migration?**  
  **A:** Permission regressions. Over-permission is a security incident; under-permission breaks enterprise workflows. Centralized helpers and test suites are mandatory.

- **Q: How would you keep fanout from melting the DB?**  
  **A:** Cap fanout, parallelize with limits, cache “home workspace” mappings, and redesign APIs to accept explicit workspace_id where possible.

### Common mistakes

- underestimating permission-system complexity
- migrating APIs without automated tests
- allowing uncontrolled fanout (no caps, no timeouts)

## 11. Key insights & reusable patterns

- **“Prototyping the path” is a migration strategy**: prove value early; learn where the real breakages are.
- **Build a migration factory**: docs, helpers, and parallel tests enable many teams to make consistent changes.
- **Choose routing keys deliberately**: moving from workspace_id to channel_id routing is a major unlock.
- **Control fanout**: caps + bounded concurrency + caching.

## 12. Common misconceptions

- **“This is just a UX change.”**  
  **📄** It required updating thousands of APIs and permission checks, plus client storage migrations.

- **“Sharding solves everything.”**  
  **🧠** Sharding changes which things are easy. If you can’t route, you still scatter (or fanout), and the cost returns as latency + load.

## 13. Revision cheat sheet

- **Old world**: token contains workspace_id → route + authz by workspace.  
- **Enterprise Grid**: org adds org-scoped data + org-level permissions → dual reads + composed authz.  
- **Unified Grid**: org-wide boot + org-level client store + APIs compatible with org context.  
- **API migration strategies**: (1) allow if routing doesn’t need workspace, (2) prompt for workspace_id, (3) fanout to relevant workspaces (cap 50).  
- **Vitess concept**: VSchema + Vindexes route queries; scatter is expensive.  
- **Migration tooling**: helper libs + parallel integration tests + docs.

## 14. Self-test questions

1. What “hidden assumptions” made Slack’s initial architecture workspace-centric?
2. Why did Enterprise Grid force dual shard queries and more complex permission checks?
3. Why does routing by channel_id help Unified Grid?
4. When is the “iterate relevant workspaces” fallback appropriate, and what are its risks?
5. What migration tools reduce risk when changing thousands of APIs?

<details><summary>Answer</summary>

1. Tokens carried workspace_id and both clients and backend treated it as the primary routing and authorization context.  
2. Some objects moved to org scope (org shard) and permissions can be org- or workspace-scoped, so both data sources and both permission scopes must be considered.  
3. With a vindexed channel_id, message reads can route directly to the right shard without needing workspace context.  
4. It’s fine when users have few workspaces and the API isn’t on a critical path; risks are latency/load amplification and outliers with many workspaces.  
5. A compatibility flag framework, helper libraries for routing/authz, and a parallel integration test suite that runs in org context.

</details>

## References

- Slack Engineering: [Unified Grid: How We Re-Architected Slack for Our Largest Customers](https://slack.engineering/unified-grid-how-we-re-architected-slack-for-our-largest-customers/)
- Vitess docs: [VSchema](https://vitess.io/docs/25.0/reference/features/vschema/), [Vindexes](https://vitess.io/docs/25.0/reference/features/vindexes/), [Execution plans / scatter queries](https://vitess.io/docs/25.0/concepts/execution-plans/)
