# Platform Engineering at Gusto (2-part series) — Explained
> **Source:** [Platform Engineering at Gusto: Part 1](https://engineering.gusto.com/platform-engineering-at-gusto-part-1-d86d13a3f5bd) · Gusto · Jul 9, 2024; [Platform Engineering at Gusto: Part 2 — Accelerating customer value through vertical slicing](https://engineering.gusto.com/platform-engineering-at-gusto-part-2-01cfb46855f7) · Gusto · Jun 24, 2025
> **Concept:** 11-developer-productivity
> **Related sources used:** none
> **Access notes:** Medium-hosted, but both parts were available via local cached copies. Images were not captured in the cache, diagrams are recreated below (Mermaid/ASCII).
> **Reading time:** ~55 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

This is a 2-part series by Jose Miguel Colella about building a “platform engineering” function at Gusto by focusing on a very concrete product problem: **customer communications**, especially **notifications** (in-app “tasks” and emails).

### 📰 Part 1 — Improving customer communications and engineering productivity

📄 From the source: Gusto needs to tell customers “urgent action items” so they can run payroll, manage employees, and keep their business running smoothly. Historically, Gusto relied mostly on:

- **In-app notifications** shown on the main dashboard (called **tasks**) with a call-to-action that links into the workflow that resolves the issue.
- **Emails** that might (or might not) correspond to the in-app task.

📄 From the source: As more product features shipped, this “tasks + emails” model didn’t scale and started causing several problems.

📄 From the source: **Problem 1 — Poor dashboard performance for larger customers.**

- The initial in-app notifications used **run-time evaluation** to decide which tasks a customer should see.
- As more tasks were added, the dashboard load time increased **linearly** with the number of tasks evaluated.
- Because tasks only existed as run-time logic, there was **no visibility** into the task lifecycle (creation → resolution).
- The dashboard “often timed out” for larger customers.

📄 From the source: **Problem 2 — Inconsistent experience between email and in-app notifications.**

- Because email and in-app tasks were **loosely coupled**, customers might receive one without the other.
- This led to missed action items (customers who don’t log in often), mismatched calls-to-action, and “some emails with no corresponding in-app notification.”

📄 From the source: **Problem 3 — High ownership burden on product teams.**

Product engineering teams had to do too much “communications plumbing” themselves:

- Maintain email templates.
- Ensure content guidelines.
- Instrument analytics to understand the end-to-end customer experience.

This increased development time, created ad-hoc email maintenance, and reduced end-to-end visibility.

📄 From the source: **Solution move — create a dedicated platform team.**

Gusto created the **Comms Platform** team, an engineering platform team focused on “one-to-many communication” to help Gusto send the right message to the right user at the right time, via the right channel, at scale. The team builds **APIs, tools, shared experiences, and guidance** for other product teams.

📄 From the source: **Fix #1 — move from run-time evaluation to event-driven persisted tasks.**

Instead of computing tasks on every dashboard page load, the team built an **event-driven** system that:

- Listens to product events (“something happened that requires user action”).
- Creates or resolves **persisted** task records in a database.
- Lets the dashboard simply query for existing tasks.

📄 From the source: The post illustrates this with an example: **AutoPilot™ is disabled due to account changes**.

- When the customer makes account changes, an **event is emitted**.
- A **subscriber** consumes the event and **persists a task** in a database.
- Next time the customer loads the dashboard, the persisted task is shown.
- When the customer completes the linked workflow, another event is emitted and the task is **resolved**.
- Once resolved, it no longer appears on the dashboard.

📄 From the source: **Fix #2 — unify emails with in-app tasks via configuration.**

To reduce inconsistency and product-team burden, the Comms Platform team built a way for product teams to **configure** task metadata so that **email delivery** is defined “as part of the in-app notification creation process.”

📄 From the source: With a “simple configuration change,” product teams could choose email behaviors such as:

- **Dedicated emails** for urgent, time-sensitive tasks.
- **Digest** of newly created tasks.
- **Weekly digest** highlighting upcoming and overdue tasks.

📄 From the source: This yielded:

1. More cohesive customer experiences across channels.
2. Product teams no longer maintaining ad-hoc emails.
3. End-to-end visibility via out-of-the-box instrumentation across channels.
4. Email content that follows guidelines/best practices.

📄 From the source: **How they measured success.**

The series anchors success on two “critical metrics”: **customer experience** and **adoption rate among product teams**.

They report concrete outcomes:

- 📄 From the source: **Performance**: \(P90\) of “loading all to-dos on the homepage” dropped to **~500 ms** from **~1.1 s**, and dashboard load issues were “virtually eliminated.”
- 📄 From the source: **Engagement**: During busy periods, the new system had a **2–3× higher click rate** than legacy emails.
- 📄 From the source: **Product-team efficiency**: reduced development overhead, improved journey visibility, and content consistency.

📄 From the source: The post ends by foreshadowing the question Part 2 answers: how the team navigated ambiguity and still delivered incremental value to both customers and product engineers.

### 📰 Part 2 — Accelerating customer value through vertical slicing

📄 From the source: Part 2 is about **process**: what the team changed in their development practice to deliver end-user value faster in ambiguous platform projects.

📄 From the source: **Problem framing — big projects have complexity and ambiguity.**

If you don’t manage those, you get “decision paralysis,” slow momentum, and overhead.

📄 From the source: **Tool #1 — a Clarity vs. Dependency matrix (a variation of Impact vs. Effort).**

The team used a 2×2 matrix to categorize requirements on two axes:

- **Clarity axis (horizontal)**: “High Ambiguity” → “High Clarity.”
- **Dependency axis (vertical)**: “Blockers” (things that unblock others) vs “Blocked Tasks” (things waiting on others).

📄 From the source: They populated it via a workshop with product, engineering, and design:

- Step 1: individuals place items along clarity (this surfaces misalignment, e.g., designs may feel “clear” while engineering flags implementation ambiguity).
- Step 2: discuss placements and align on shared understanding.
- Step 3: map items vertically based on dependencies.

📄 From the source: The matrix became a “strategic roadmap”:

- High-ambiguity items get research/technical spikes.
- High-clarity + low-dependency items become prime candidates for immediate development.

📄 From the source: **Tool #2 — vertical slicing as the delivery methodology.**

Using the roadmap, the team adopted **vertical slicing**, meaning: break a big project into small slices where each slice is a fully functional end-to-end feature. Each slice is shippable and testable and provides real value.

📄 From the source: **Contrast — horizontal slicing / waterfall.**

Horizontal slicing organizes work by technical layers (database first, then services, then UI). The blog uses a “car” analogy: a waterfall approach provides user value only at the very end when the full car exists.

📄 From the source: **Why vertical slicing helped the Comms Platform team.**

By delivering complete increments, they:

- Delivered value more frequently.
- Got feedback earlier and adjusted direction.
- Stayed motivated by “achievable wins,” while sequencing later slices that needed more disambiguation.

They give concrete examples of early value:

- Payroll admins could get **dedicated emails with to-dos**.
- Customer support could **preview emails** in the administration app.

📄 From the source: **Lessons learned.**

1. Large projects always have unknowns, formalize a process to manage ambiguity (their matrix created shared language and turned risks into a plan).
2. Vertical slicing helps execute: build small end-to-end features to deliver value early and learn faster.
3. Vertical slicing can accumulate interim technical debt; plan deliberate refactoring and abstraction as patterns emerge.

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| Platform engineering | Building internal platforms (APIs, tooling, paved paths) that let product teams ship faster with more consistency. |
| Comms Platform team | Gusto’s platform team focused on customer communications across channels (in-app + email), providing APIs/tools/guidance to product teams. |
| Customer communications | Messages sent to customers to prompt required actions (e.g., resolve payroll blockers). |
| Channel | A delivery surface for a message, here primarily in-app notifications and email. |
| In-app notification | A notification shown inside the product UI. In this series, these are called “tasks” shown on the dashboard. |
| Task (in-app) | Gusto’s in-app notification object shown on the main dashboard, with a call-to-action into a workflow. |
| Call to action (CTA) | The link/button that takes the user to the workflow that resolves the task. |
| Run-time evaluation | Computing eligibility for each task at page load time by evaluating task logic per customer. |
| Linear slowdown | When dashboard latency grows roughly proportionally to the number of tasks evaluated at runtime. |
| Task lifecycle visibility | Being able to observe when tasks are created, delivered, clicked, and resolved end-to-end. |
| Event | A record that “something happened” in the system (e.g., account changed) used to trigger downstream behavior. |
| Event-driven architecture | A style where producers emit events and consumers/subscribers react asynchronously, often via a broker or bus. |
| Subscriber | A consumer that listens to relevant events and performs actions (e.g., create/resolve task records). |
| Persisted task | A task stored as a row/document in a database rather than computed on the fly at dashboard load time. |
| Task resolution | Marking a persisted task as completed/closed so it no longer shows to the user. |
| AutoPilot™ | A Gusto feature name used in the example scenario, “disabled due to account changes,” to illustrate a task trigger. |
| Configuration (task metadata) | A declarative setup product teams use to define task behavior, including whether and how email is sent. |
| Dedicated email | A standalone email sent for an urgent/time-sensitive task. |
| Digest email | An email that batches multiple tasks (e.g., “new tasks” digest). |
| Weekly digest | A scheduled digest that highlights upcoming and overdue tasks. |
| Content guidelines | Rules/best practices for consistent messaging (tone, structure, correct CTA) enforced by the platform. |
| Instrumentation | Built-in tracking (events/metrics) that makes the user journey observable end-to-end. |
| Adoption rate (product teams) | How widely product teams choose to use the platform instead of rolling their own communications. |
| P90 | The 90th percentile latency, i.e., a slow-ish user experience but not the very worst outliers. |
| Click rate | Proportion of recipients who click the CTA; the blog reports 2–3× improvements vs legacy emails during busy periods. |
| Ambiguity | Uncertainty about requirements, implementation, or constraints that slows decision-making. |
| Complexity | Intrinsic complication from many moving parts, interactions, and edge cases. |
| Decision paralysis | Getting “stuck” due to uncertainty, leading to slow progress and churn. |
| Impact vs Effort matrix | A prioritization tool; the team used a variation focused on clarity and dependencies. |
| Clarity axis | Horizontal axis used to place tasks from high ambiguity to high clarity. |
| Dependency axis | Vertical axis used to place tasks based on whether they block or are blocked by other work. |
| Blocker | Work that unblocks other work; doing it early can enable many downstream tasks. |
| Blocked task | Work that can’t proceed until prerequisites are met. |
| Workshop | A structured cross-functional meeting to align on requirements and sequencing. |
| Technical spike | Time-boxed research/prototyping to reduce ambiguity before committing to a design. |
| Vertical slicing | Delivering end-to-end shippable increments that provide real user value each iteration. |
| Horizontal slicing | Delivering layer-by-layer (DB then service then UI), often delaying user value until the end. |
| Waterfall model | A phased approach akin to horizontal slicing, where value is realized only after full completion. |
| Refactoring | Improving internal structure without changing external behavior, used to pay down debt after iterative slicing. |
| Interim technical debt | Short-term “messiness” accrued during fast iteration, to be cleaned up deliberately later. |

## TL;DR (5 bullets max)

- **Gusto’s Comms Platform team moved in-app “tasks” from run-time evaluation to event-driven persisted records**, eliminating dashboard timeouts and improving \(P90\) to-do load from ~1.1s to ~500ms. (📄)
- **They unified in-app tasks and emails via configuration**, enabling dedicated and digest emails while enforcing content guidelines and providing end-to-end instrumentation. (📄)
- **They measured success as customer experience + platform adoption**, reporting 2–3× higher click rate during busy periods vs legacy emails. (📄)
- **To ship ambiguous platform work faster, they used a Clarity vs Dependency matrix** to sequence work and identify where to spike vs build. (📄)
- **They adopted vertical slicing** to deliver small, complete, end-to-end increments (value + feedback early), while planning for refactoring as patterns emerged. (📄)

## 1. Prerequisites — concepts you need first

### 1.1 Event-driven systems (pub/sub)

**What it is:** Producers emit events (“AutoPilot disabled”), and subscribers react asynchronously.  
**Why it matters here:** The platform creates/resolves tasks at event time, not at dashboard load time.  
**How it works (tiny example):** A producer emits `{type:"autopilot.disabled", accountId:"A1"}`. A subscriber receives it and inserts a `tasks` row. The UI later fetches `SELECT * FROM tasks WHERE account_id='A1' AND status='OPEN'`.

### 1.2 Persisted state vs run-time computation

**What it is:** Persisted state is stored data (rows/documents). Run-time computation recomputes results on each request.  
**Why it matters here:** Run-time evaluation makes dashboard latency scale with “number of task rules.” Persisted tasks make the dashboard mostly a read query.  
**How it works (tiny example):** Instead of evaluating 200 rules on each page load, you store 3 tasks for account `A1`. The dashboard reads those 3 rows.

### 1.3 Percentiles (P90) as a latency target

**What it is:** \(P90\) is the latency under which 90% of requests fall.  
**Why it matters here:** The blog reports \(P90\) improvement (~1.1s → ~500ms) as a customer experience metric.  
**How it works (tiny example):** If 1000 dashboard loads are measured, sort by latency; the 900th slowest value is \(P90\). Improving \(P90\) helps many users, not just averages.

### 1.4 Idempotency for event consumers

**What it is:** Processing the same event twice yields the same end state (no duplicate tasks).  
**Why it matters here:** Real event systems can deliver duplicates (retries). Without idempotency, you’d create multiple identical tasks and annoy customers.  
**How it works (tiny example):** Use a dedupe key like `(event_id)` or `(task_type, account_id, entity_id)` with a unique constraint; consumer does “insert if not exists.”

### 1.5 Vertical vs horizontal slicing

**What it is:** Vertical slices deliver a thin end-to-end product increment; horizontal slices deliver a technical layer.  
**Why it matters here:** Part 2 argues vertical slicing is how the team shipped value while managing ambiguity.  
**How it works (tiny example):** Vertical slice: “send dedicated email for one task type end-to-end” (config → create task → email → tracking). Horizontal slice: “build the entire email templating system” (no user value until later).

### 1.6 Instrumentation as an end-to-end feedback loop

**What it is:** Emitting analytics events/metrics across steps so you can see funnel health (created → delivered → clicked → resolved).  
**Why it matters here:** One complaint was “no visibility” and another goal was “out-of-the-box instrumentation.”  
**How it works (tiny example):** Emit `task.created`, `email.sent`, `email.clicked`, `task.resolved` with shared identifiers so dashboards can compute conversion rates.

## 2. The problem

📄 From the source: Gusto’s customer communications initially grew organically and became hard to scale.

- **Functional requirements**
  - Notify customers of required actions, both in-app and via email.
  - Keep calls-to-action consistent across channels.
  - Allow product teams to define when tasks should exist.

- **Non-functional requirements**
  - Dashboard should load quickly even for large customers.
  - The system should provide end-to-end visibility into the customer journey.
  - Product teams should not need to hand-roll templates, analytics, or channel logic.

📄 From the source: The previous architecture evaluated tasks at run-time on dashboard load, causing linear slowdown and timeouts, and emails were loosely coupled, causing inconsistencies and maintenance burden.

## 3. The solution at a glance

```mermaid
flowchart LR
  %% Recreated from Part 1 (images not captured) + engineering knowledge to fill generic components.
  P["Product systems<br/>(e.g., account changes)"] -->|"emit domain events"| EB["Event bus / stream"]

  EB -->|"subscribe to relevant events"| CP["Comms Platform<br/>task orchestrator"]
  CP -->|"create/resolve tasks"| DB["Tasks DB<br/>(persisted task records)"]

  U["Customer loads dashboard"] --> UI["Dashboard UI"]
  UI -->|"fetch open tasks"| API["Tasks API"]
  API -->|"query"| DB

  CP -->|"based on task config"| EC["Email composer<br/>(dedicated/digest/weekly)"]
  EC -->|"send"| ESP["Email service provider"]

  CP -->|"emit journey analytics"| M["Instrumentation/metrics"]
  API -->|"emit view/click events"| M
  EC -->|"emit send/click events"| M
```

In simple terms: **compute tasks once (when events happen), store them, then read them fast**—and define email behavior as configuration attached to the same task so customers get consistent experiences and teams get visibility “out of the box.” (📄)

## 4. How it works — step by step

We’ll trace one running example end-to-end: **AutoPilot™ is disabled due to account changes**, so the customer must take an action.

### 4.1 Running example data (concrete payloads)

💭 Assumption / hypothetical: The domain event might look like this (the blog does not specify schema; the “shape” is representative).

```json
{
  "event_id": "evt_123",
  "type": "account.autopilot_disabled",
  "account_id": "acct_42",
  "user_id": "user_9",
  "occurred_at": "2025-06-24T10:15:00Z",
  "reason": "account_changes"
}
```

💭 Assumption / hypothetical: The persisted task row might look like:

```json
{
  "task_id": "task_9001",
  "account_id": "acct_42",
  "task_type": "AUTOPILOT_DISABLED",
  "status": "OPEN",
  "cta_url": "/settings/autopilot/fix",
  "created_from_event_id": "evt_123",
  "created_at": "2025-06-24T10:15:05Z",
  "resolved_at": null
}
```

### 4.2 Numbered end-to-end flow

1. 📄 From the source: The customer action triggers a **domain event** (“AutoPilot disabled due to account changes”).
2. 📄 From the source: A **subscriber** in the Comms Platform consumes the event.
3. 🧠 Engineering knowledge: The subscriber maps event → task type, and **persists** an `OPEN` task record.
4. 📄 From the source: On the next dashboard load, the UI shows the **persisted task** (no rule evaluation loop).
5. 📄 From the source: The customer clicks the CTA and completes the workflow.
6. 📄 From the source: That completion emits another event; the subscriber consumes it and marks the task **resolved**.
7. 📄 From the source: The resolved task no longer appears on the dashboard.
8. 📄 From the source: Email delivery can be configured alongside the task:
   - For urgent tasks: send a dedicated email.
   - Otherwise: include it in “new tasks” digest or weekly upcoming/overdue digest.
9. 📄 From the source: Instrumentation tracks the journey end-to-end (creation → delivery → engagement → resolution).

### 4.3 Sequence diagram

```mermaid
sequenceDiagram
  participant Prod as Product system
  participant Bus as Event bus
  participant Orchestrator as Comms Platform orchestrator
  participant Store as Tasks DB
  participant Dashboard as Dashboard UI
  participant API as Tasks API
  participant Mail as Email composer
  participant ESP as Email provider

  Prod->>Bus: Publish autopilot_disabled event
  Bus->>Orchestrator: Deliver event to subscriber
  Orchestrator->>Store: Upsert OPEN task (idempotent)
  Orchestrator->>Mail: Decide email mode (dedicated/digest/weekly)
  Mail->>ESP: Send email (if configured)

  Dashboard->>API: Load dashboard, fetch open tasks
  API->>Store: Query OPEN tasks by account
  Store-->>API: Return persisted tasks
  API-->>Dashboard: Render tasks with CTA

  Dashboard->>Prod: User completes CTA workflow
  Prod->>Bus: Publish task_resolved event
  Bus->>Orchestrator: Deliver event to subscriber
  Orchestrator->>Store: Mark task RESOLVED
```

## 5. Deep dive — internals

### 5.1 Why run-time evaluation fails at scale (and why persisted tasks help)

In simple terms: run-time evaluation makes every dashboard load do “too much thinking,” while persisted tasks make it do “simple reading.” (📄 + 🧠)

📄 From the source: dashboard latency increased linearly as more tasks were added.

🧠 Engineering knowledge (worked example): Suppose a dashboard load evaluates \(N\) task rules. If each rule takes ~2 ms of DB/API work on average:

- With \(N=50\): ~100 ms (fine).
- With \(N=300\): ~600 ms (starting to hurt).
- With \(N=600\): ~1.2 s (matches the order of magnitude of the reported \(P90\) ~1.1 s).

With persisted tasks, the dashboard can do:

- `SELECT ... WHERE status='OPEN' LIMIT k` and render \(k\) tasks.
- Cost scales with “number of open tasks for this account,” which is usually far smaller than “all possible task rules in the system.”

### 5.2 Task creation/resolution as an event-consumer problem

In simple terms: the Comms Platform subscribes to product events and turns them into durable task state transitions. (📄)

#### State machine (ASCII)

```
          +------------------+
          |      OPEN        |
          | (visible in UI)  |
          +---------+--------+
                    |
                    | resolve event
                    v
          +------------------+
          |    RESOLVED      |
          | (hidden in UI)   |
          +------------------+
```

🧠 Engineering knowledge: You typically also need “suppressed,” “expired,” or “dismissed,” but the blog only describes create + resolve.

#### Idempotency patterns (table)

| Risk | What happens | Mitigation (typical) |
|---|---|---|
| Duplicate delivery | Two identical tasks appear | Unique key per “task instance” + upsert |
| Out-of-order events | Resolve arrives before create | Buffer/retry, or create-on-resolve as no-op |
| Subscriber crash | Tasks not created/resolved | Replay from bus + at-least-once processing |

💭 Assumption / hypothetical: A minimal idempotent upsert is “insert task if not exists; else keep existing OPEN/RESOLVED status consistent with event ordering rules.”

### 5.3 Data model: from “rules” to “records”

In simple terms: instead of encoding tasks as code paths evaluated on every request, you encode tasks as data that can be queried, audited, and instrumented. (📄 + 🧠)

💭 Assumption / hypothetical: A minimal schema that supports the blog’s claims:

| Column | Purpose |
|---|---|
| `task_id` | Unique identifier |
| `account_id` | Who the task is for |
| `task_type` | Which task it is (e.g., `AUTOPILOT_DISABLED`) |
| `status` | `OPEN` or `RESOLVED` |
| `cta_url` | Where the user goes to fix it |
| `created_from_event_id` | Dedupe + traceability |
| `created_at/resolved_at` | Lifecycle visibility + analytics joins |

### 5.4 Unifying emails and in-app tasks via configuration

In simple terms: the task becomes the “source of truth,” and email becomes an optional delivery projection configured alongside that task. (📄)

📄 From the source: product teams can configure email delivery “as part of the in-app notification creation process,” including dedicated emails, new-task digests, and weekly digests.

#### Example config object (recreated)

💭 Assumption / hypothetical (representative of what the screenshot implies; exact fields not provided):

```json
{
  "task_type": "AUTOPILOT_DISABLED",
  "cta": {
    "label": "Fix AutoPilot settings",
    "url": "/settings/autopilot/fix"
  },
  "email": {
    "mode": "DEDICATED",
    "template": "autopilot_disabled_v1",
    "content_guidelines": "comms-platform-defaults"
  }
}
```

🧠 Engineering knowledge: Config-driven comms usually becomes a product surface:

- It can be validated (required CTA fields present).
- It can be linted against content guidelines.
- It can be versioned and rolled out gradually.

### 5.5 Instrumentation: making the lifecycle visible

In simple terms: once tasks are persisted, you can instrument the lifecycle reliably and attribute engagement to consistent identifiers. (📄)

📄 From the source: a key win was “out-of-the-box instrumentation of channels” and “end-to-end visibility.”

🧠 Engineering knowledge (tiny funnel example): With IDs that tie together task + email, you can compute:

- Task creation count per day.
- Email sent rate for dedicated/digest/weekly.
- Click-through rate by email mode.
- Resolution rate and time-to-resolution.

That’s extremely hard when tasks are ephemeral rules evaluated at request time.

### 5.6 Part 2’s prioritization tool applied to Comms Platform

In simple terms: the matrix is a shared-language tool that helps decide what to build now, what to spike, and what is blocked. (📄)

Recreated matrix (ASCII):

```
Dependency
  ^
  |   (Blockers)
  |     [A] High ambiguity + blocker: "Define task/event taxonomy"
  |     [B] High clarity  + blocker: "Persist tasks in DB + query API"
  |
  |   (Blocked tasks)
  |     [C] High clarity  + blocked: "Admin UI: preview emails"
  |     [D] High ambiguity + blocked: "Weekly digest personalization"
  +-------------------------------------------------> Clarity
        High ambiguity                         High clarity
```

💭 Assumption / hypothetical: The bracketed examples illustrate how the team could place typical platform work items; the blog does not list the exact items.

### 5.7 Vertical slicing: what “a slice” looks like for notifications

In simple terms: a vertical slice is one thin end-to-end comms outcome that is usable by real users. (📄)

Vertical slices for the running example (concrete):

1. 📄 + 💭: Slice 1 — persisted task appears on dashboard for `AUTOPILOT_DISABLED` (event → DB → UI).
2. 📄 + 💭: Slice 2 — dedicated email is sent for that task type (config → send → click tracking).
3. 📄 + 💭: Slice 3 — customer support can preview that email in an admin tool (internal user value).
4. 📄 + 💭: Slice 4 — digest mode for multiple tasks (batching + content rules).
5. 📄 + 💭: Slice 5 — weekly upcoming/overdue digest (scheduling + selection semantics).

Recreated vertical vs horizontal slicing (ASCII):

```
Vertical slicing (end-to-end each time):
  [Event->Task DB->Dashboard] -> ship
  [Event->Task DB->Email send] -> ship
  [Event->Task DB->Email send->Admin preview] -> ship

Horizontal slicing (layer by layer):
  [Build Task DB schema] -> no user value yet
  [Build subscriber framework] -> no user value yet
  [Build dashboard UI] -> partial
  [Build email system] -> maybe value at the end
```

📄 From the source: the benefit is frequent value + early feedback, but you must plan refactoring to avoid compounding technical debt.

## 6. Scaling & performance math

📄 From the source: \(P90\) “loading all to-dos on the homepage” improved from ~1.1 seconds to ~500 ms.

### 6.1 Where the time likely went (hypothetical, but realistic)

💭 Assumption / hypothetical: The original runtime evaluation might do:

- Evaluate \(N\) task rules.
- Each rule does a small number of reads (feature flags, eligibility queries, etc).

If:

- \(N = 400\) rules (growing over time),
- average per-rule incremental cost is \(2\) ms (cache misses, DB reads, service calls),

Then runtime work is \(400 \times 2\text{ ms} = 800\text{ ms}\) plus baseline rendering and network overhead → roughly the 1.1s \(P90\) region.

### 6.2 Why persisted tasks compress latency variance

With persisted tasks, dashboard work is closer to:

- One query for open tasks for this account, returning \(k\) tasks where \(k\) is typically small.
- One render pass.

So the worst-case is more driven by “how many open tasks does this customer currently have” (and DB/index health), not “how many task types exist globally.”

### 6.3 10× / 100× growth thought experiment

💭 Assumption / hypothetical:

- If Gusto adds 10× more task types (rules), runtime evaluation cost grows ~10× unless you heavily optimize or precompute.
- With persisted tasks, adding more task types mostly increases:
  - event consumer work (create task instances when applicable),
  - storage volume,
  - background throughput,
  but **not** dashboard latency for a given account (unless open-task counts explode).

The real bottleneck shifts from synchronous request-time computation to:

- event-consumer throughput and reliability,
- task-store indexing and retention,
- instrumentation volume.

## 7. Design decisions & alternatives

### 7.1 Persisted tasks vs run-time evaluation

| Option | Pros | Cons | When to choose |
|---|---|---|---|
| Run-time evaluation | Simple at first, no storage | Latency scales with rule count, low lifecycle visibility (📄) | Very small task catalog, low scale, little need for analytics |
| Persisted tasks (event-driven) | Fast reads, visibility, decoupling from dashboard load (📄) | More moving parts (events, consumers), idempotency needed | Many tasks, large customers, strong need for consistency and observability |

### 7.2 Unified comms platform vs product-team ownership

| Option | Pros | Cons |
|---|---|---|
| Product teams own templates + analytics | Local autonomy, minimal coordination | Inconsistent UX, duplicated work, hard to enforce guidelines (📄) |
| Shared platform APIs/tools | Consistency, economies of scale, better instrumentation (📄) | Platform can become a bottleneck, needs strong product sense and adoption strategy |

### 7.3 Vertical slicing vs horizontal slicing

| Option | Pros | Cons | Best for |
|---|---|---|---|
| Vertical slicing | Early value + feedback, reduces ambiguity over time (📄) | Can incur interim tech debt, requires intentional refactoring (📄) | Ambiguous platform work with many stakeholders |
| Horizontal slicing | Clean layering and large upfront design | Delays user value, higher risk of misbuilding | Highly stable requirements, heavy architecture constraints |

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| Event not processed (consumer down) | Lag metrics, missing `task.created` counts | Tasks/emails not created, customers miss CTAs | Replay from bus, restart consumers | Autoscaling, alerts on lag, runbooks |
| Duplicate events | Spike in duplicate task rows, repeated emails | Customer annoyance, inconsistent UI | Dedupe by event_id, retroactive cleanup | Idempotent upserts + unique constraints |
| Out-of-order events | Task shows open after resolution | Confusing UX | Reconcile from source of truth, reorder logic | Ordering keys, state-machine guards |
| Misconfigured email mode | Wrong email/digest behavior | Inconsistent channel experience (one of original problems) | Roll back config, disable mode | Config validation + safe rollout |
| DB slow/unavailable | Dashboard task load degrades | Regress to timeouts | Fail open (hide tasks) or degrade gracefully | Indexing, caching, DB SLOs |
| Instrumentation missing | Analytics gaps | Can’t measure success/adoption | Backfill if possible | Standardized events + schema enforcement |
| Interim technical debt accumulates (vertical slicing) | Rising change cost, more bugs | Slower iteration, reliability risk | Refactor sprint | Planned “abstraction points” (📄) |

## 9. Critical evaluation

- **Strengths (📄):**
  - Anchors platform work on a concrete customer pain (dashboard timeouts + comms inconsistency).
  - Uses measurable outcomes (latency \(P90\), click rate lift) and adoption focus.
  - Couples process (Part 2) directly to delivery constraints (ambiguity + cross-functional alignment).

- **What the blog doesn’t specify (and what you’d ask in practice) (🧠):**
  - What event infrastructure is used (Kafka? internal bus?), and delivery guarantees.
  - How they ensure exactly-once-like behavior for tasks/emails (dedupe keys, retries).
  - How they handle task expiration, snoozing, audience targeting, localization, and permissions.
  - How they prevent the platform from becoming a central bottleneck (SLAs, self-service tooling).

- **Potential improvements (💭):**
  - Provide a self-serve “task simulator” so product teams can test eligibility + email rendering before shipping.
  - Define a clear compatibility policy for task config versions to avoid breaking changes.
  - Add “reconciliation jobs” to fix drift (e.g., tasks that should have been resolved but weren’t).

## 10. Interview angle (Staff / Principal)

### 10.1 How to present this in an interview

Frame it as: “We turned an N-per-request rules engine into a persisted, observable lifecycle, and paired it with an execution model (vertical slicing) that lets a platform team ship through ambiguity.”

### 10.2 Follow-up questions (with answers)

1) **Why does persisting tasks improve performance?**  
<details><summary>Answer</summary>
Because dashboard reads become proportional to “open tasks for this account” instead of “all possible task rules.” You move compute to write-time (event processing) and keep request-time hot paths simple. This also reduces tail latency variance.
</details>

2) **How do you prevent duplicate tasks when events are retried?**  
<details><summary>Answer</summary>
Make consumers idempotent: store a dedupe key (event_id or a natural task instance key), enforce uniqueness at the DB layer, and implement upsert semantics. Track and alert on dedupe collisions so you can detect producer bugs.
</details>

3) **How would you measure whether the platform is succeeding?**  
<details><summary>Answer</summary>
Customer outcomes: dashboard task load \(P90\), click-through and resolution rates, time-to-resolution. Adoption outcomes: number/percentage of product teams onboarding, number of task types configured via the platform, reduction in bespoke template ownership, and support-ticket trends related to comms.
</details>

4) **What’s the biggest risk with vertical slicing in platform work?**  
<details><summary>Answer</summary>
Accumulating interim technical debt or building inconsistent abstractions across slices. Mitigate by explicitly scheduling refactoring, establishing evolving standards (“paved paths”), and picking “abstraction milestones” once patterns are clear.
</details>

5) **What failure mode would you worry about most operationally?**  
<details><summary>Answer</summary>
Silent failures where tasks aren’t created or emails aren’t sent, because customers miss payroll-critical actions. You need strong lag monitoring, correctness dashboards (expected vs actual task counts), and replay/reconciliation capabilities.
</details>

### 10.3 Common mistakes candidates make

- Treating “platform engineering” as purely tooling, not tied to concrete customer outcomes and adoption.
- Ignoring idempotency and delivery semantics when moving to event-driven persisted state.
- Shipping vertical slices without paying down debt (Part 2 explicitly warns about this).

## 11. Key insights & reusable patterns

- **Move computation off the hot path:** precompute/persist what you can so reads are fast and observable.
- **Unify multi-channel experiences around one source of truth:** one task definition drives in-app and email.
- **Design for adoption:** platform success depends on making the “right way” the easy way.
- **Use explicit ambiguity management:** align cross-functionally on what’s clear vs unknown, then sequence accordingly.
- **Ship end-to-end slices:** value + feedback loops beat layer-complete “big bang” delivery in uncertain domains.

## 12. Common misconceptions

- “Platform engineering means building a generic platform first.”  
  Not here—Part 1 shows it started from a specific customer pain (dashboard timeouts) and product-team burden.

- “Vertical slicing means no design up front.”  
  Part 2 pairs vertical slicing with a planning matrix and calls out deliberate refactoring/abstraction.

- “Persisted tasks solve everything.”  
  They shift complexity: you now operate event consumers, idempotency, and data correctness.

## 13. Revision cheat sheet

- **Old model:** dashboard evaluates \(N\) task rules at run time → latency ~O(\(N\)) and low visibility.  
- **New model (Part 1):** product events → Comms Platform subscriber → persisted tasks DB → dashboard query; email delivery is configured with the task.  
- **Success metrics:** \(P90\) to-do load ~1.1s → ~500ms, click rate 2–3× during busy periods, adoption by product teams.  
- **Execution model (Part 2):** map work by clarity + dependencies, spike ambiguous blockers, and ship via vertical slices; refactor intentionally.

## 14. Self-test questions

1) What does “run-time evaluation” mean in this blog, and why does it cause linear slowdown?  
<details><summary>Answer</summary>
It means evaluating every possible task rule at dashboard load to decide what to show. As the number of rules grows, the work per request grows roughly proportionally, increasing tail latency and timeouts.
</details>

2) Why does persisting tasks improve “lifecycle visibility”?  
<details><summary>Answer</summary>
Persisted tasks have durable identifiers and timestamps (created/resolved), enabling instrumentation and analytics across the full journey. Ephemeral rules are hard to audit and measure reliably.
</details>

3) What’s the key coupling change that fixes email/in-app inconsistency?  
<details><summary>Answer</summary>
Defining email delivery as configuration attached to the same task creation process, so emails and in-app tasks derive from a unified definition rather than separate ad-hoc implementations.
</details>

4) How does a Clarity vs Dependency matrix reduce decision paralysis?  
<details><summary>Answer</summary>
It makes uncertainty explicit and shared: you can see what’s ambiguous, what blocks others, and where to invest in spikes vs building. That turns vague risk into a sequencing plan.
</details>

5) Give one example of a vertical slice for the notifications platform.  
<details><summary>Answer</summary>
“Dedicated email for one task type end-to-end”: event → persisted task → email send → click tracking → task resolution, all shippable and testable as a unit.
</details>

6) What operational property becomes essential when shifting to event-driven creation?  
<details><summary>Answer</summary>
Idempotency and correctness under retries/duplicates, plus observability for consumer lag and missing-processing detection.
</details>

7) Why can vertical slicing create technical debt?  
<details><summary>Answer</summary>
Because early slices may use pragmatic shortcuts or inconsistent abstractions to ship quickly. Without deliberate refactoring, these shortcuts accumulate and slow future work.
</details>

## ✅ Source coverage map

| Source section / point | What it says (1 line) | Where covered in this note |
|---|---|---|
| **Part 1: Improving customer communications and engineering productivity** | **Row group: Part 1** | **Rows below** |
| “Communicating the right message…” | Customer comms across channels is critical to running businesses | 📰 Part 1; §2 |
| “Those who don’t know history…” | Historical context: in-app tasks + emails as primary channels | 📰 Part 1 |
| In-app notifications screenshot | Tasks appear on the main dashboard with CTAs | 📰 Part 1; Keywords `Task (in-app)` |
| Email screenshot | Customers might get emails prompting CTAs | 📰 Part 1 |
| Poor performance for larger customers | Runtime evaluation caused linear slowdown and timeouts | 📰 Part 1; §5.1; §6 |
| No visibility into lifecycle | Runtime eval prevented lifecycle visibility | 📰 Part 1; §5.5 |
| Inconsistent email vs in-app | Loose coupling caused mismatched/missing comms | 📰 Part 1; §2; §5.4 |
| Reasons inconsistency matters (bullets) | Missed action items, mismatched CTA, emails without tasks | 📰 Part 1 |
| High ownership from product teams | Teams maintained templates, guidelines, analytics | 📰 Part 1; §2; §7.2 |
| Ownership consequences (bullets) | Increased dev time, ad-hoc emails, lack of visibility | 📰 Part 1 |
| Need for a platform team | Created Comms Platform team with APIs/tools/guidance | 📰 Part 1; Keywords `Comms Platform team`; §3 |
| Flexi-tape image | Visual metaphor: fixing communication leaks | 📰 Part 1 (noted as metaphor) |
| Event-driven persisted tasks | Events create/resolve persisted tasks in DB | 📰 Part 1; §3; §4; §5.2 |
| AutoPilot™ example steps (bullets) | Emit event → subscriber persists task → dashboard shows → resolve event hides | 📰 Part 1; §4 (flow + sequence); §5.2 |
| Architecture diagram (tasks system) | Diagram of event emission/consumption to create/resolve persisted records | §3 diagram; §4.3 sequence |
| Consistent communication across channels | Cohesion between in-app + email; streamline experience | 📰 Part 1; §5.4 |
| Task configuration screenshot | Product teams configure task metadata including email | §5.4 (recreated config); Keywords `Configuration` |
| “Simple configuration change…” | Product teams choose email types alongside tasks | 📰 Part 1; §5.4 |
| Email options screenshot | Dedicated, new-task digest, weekly upcoming/overdue digest | 📰 Part 1; Keywords `Dedicated email`, `Digest email`, `Weekly digest` |
| “This approach ensures…” list | Cohesion, no ad-hoc emails, instrumentation, guideline compliance | 📰 Part 1; TL;DR; §5.5 |
| “What was it all for?” | Success metrics: customer experience + adoption | 📰 Part 1; TL;DR |
| Performance number | \(P90\) to-do load ~500ms from ~1.1s | 📰 Part 1; TL;DR; §6 |
| Engagement number | 2–3× higher click rate vs legacy emails | 📰 Part 1; TL;DR; Keywords `Click rate` |
| Reduced overhead / visibility / content consistency | Platform reduced burden and improved insights | 📰 Part 1; §2; §5.5; §7 |
| Conclusion + Part 2 teaser | Asks: how did they deliver amid ambiguity? | 📰 Part 1 lead-in to Part 2 |
| **Part 2: Accelerating customer value through vertical slicing** | **Row group: Part 2** | **Rows below** |
| Part 2 intro | Recaps Part 1 improvements and need to optimize practices | 📰 Part 2 |
| “A process for managing uncertainty” | Big projects face complexity + ambiguity; risk of paralysis | 📰 Part 2; Keywords `Decision paralysis` |
| Matrix framing | Variation of Impact vs Effort matrix | 📰 Part 2; Keywords `Impact vs Effort matrix` |
| Clarity axis image | Horizontal axis: high ambiguity → high clarity | 📰 Part 2; §5.6 (ASCII matrix) |
| Dependency axis image | Vertical axis: blockers vs blocked tasks | 📰 Part 2; §5.6 (ASCII matrix) |
| Clarity vs Dependency matrix image | Full 2×2 matrix visualization | §5.6 (ASCII matrix) |
| Workshop participants | Product + engineering + design held workshop | 📰 Part 2 |
| Workshop Step 1 | Individual placements surface differing perspectives | 📰 Part 2 |
| Workshop Step 2 | Discuss placements, align understanding | 📰 Part 2 |
| Workshop Step 3 | Map items vertically based on dependencies | 📰 Part 2 |
| Quadrants → roadmap | Spike ambiguity; ship high-clarity/low-dependency items | 📰 Part 2; §5.6 |
| “Delivering value faster…” | Matrix implied a mandate for immediate development candidates | 📰 Part 2 |
| “What is Vertical Slicing?” | Slices are end-to-end functional increments | 📰 Part 2; Prereq §1.5; §5.7 |
| Vertical slicing illustration | Visual: incremental transportation value before a full car | §5.7 (ASCII explanation) |
| “What is the alternative?” | Horizontal slicing by layers | 📰 Part 2; Prereq §1.5; §5.7 |
| Horizontal slicing illustration | Visual: each layer must finish before next | §5.7 (ASCII) |
| Waterfall car illustration | Value only after full car is built | 📰 Part 2; §5.7 |
| Early value examples | Payroll admins got dedicated to-do emails; support previewed emails | 📰 Part 2; §5.7 |
| Sequencing ambiguity image | Projects sequenced from less ambiguous to more ambiguous | 📰 Part 2; §5.7 (slice ordering discussion) |
| Motivation/achievable wins | Smaller slices kept team motivated and focused | 📰 Part 2 |
| Lesson 1 | Formalize uncertainty management to avoid paralysis | 📰 Part 2; §11 |
| Lesson 2 | Vertical slicing enables frequent value + feedback | 📰 Part 2; §11 |
| Lesson 3 | Vertical slicing can create interim debt; plan refactoring | 📰 Part 2; §8; §10; §11 |
| Wrap-up | Transformed challenges into successful outcome | 📰 Part 2 conclusion; §11 |

## References

- [Platform Engineering at Gusto: Part 1](https://engineering.gusto.com/platform-engineering-at-gusto-part-1-d86d13a3f5bd)
- [Platform Engineering at Gusto: Part 2 — Accelerating customer value through vertical slicing](https://engineering.gusto.com/platform-engineering-at-gusto-part-2-01cfb46855f7)
