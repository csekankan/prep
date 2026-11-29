# Building a notification platform at Coinbase — Explained

> **Source:** [Building a notification platform at Coinbase](https://www.coinbase.com/blog/building-a-notification-platform-at-coinbase) · Coinbase · Dec 14, 2022
> **Concept:** 13-notifications
> **Related sources used:** none
> **Access notes:** Source text was provided via local cache file; the blog’s embedded images/diagrams were not captured, so diagrams below are recreated from the text. (Ignored the unrelated “related posts” teaser at the very end of the cache.)
> **Reading time:** ~55 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

📄 From the source: Coinbase wanted to communicate with users in more personalized ways than “traditional channels” alone (they mention email and push notifications) and also while users are actively using Coinbase’s web or mobile apps.

📄 From the source: As Coinbase added more products (they name Coinbase Mobile, Coinbase Wallet, and Coinbase NFT), notification needs varied: user identifiers differ, endpoints differ, and teams want to send everything from transactional messages (buys/sells, security alerts) to product announcements and incentive offers.

📄 From the source: Coinbase built a **notification platform**: not one service, but an ecosystem of components “built upon the core notification service” that abstracts the messy parts of notifications: generating the message, delivering it, and collecting feedback.

📄 From the source: Before building, they extracted guiding **principles**:

- 📄 From the source: **Easy to integrate**
  - 📄 From the source: **Inputs** should be simple APIs with developer docs and examples so teams can onboard fast.
  - 📄 From the source: **Outputs** should expose events so other systems can listen/consume and run custom actions.
- 📄 From the source: **Product agnostic** so it can support multiple Coinbase products (with different user identifiers and endpoints).
- 📄 From the source: **Experimentative** (their term) so teams can test template variations by integrating with their in-house experimentation platform **CIFER**.
- 📄 From the source: **Reliable and scalable**, with guarantees appropriate to the use case (critical notifications need stricter deliverability/latency guarantees than low-priority messages). Load can change quickly, so it must scale up/down.

📄 From the source: Architecturally, they broke the platform into multiple building blocks. Each component does “well-defined functionality” and exposes an API so other components or external services can use it independently. Example: a team sending a transactional notification can call the notification service API directly.

📄 From the source: The **Notification Service** is the “workhorse” and foundation. It must:

- 📄 From the source: Personalize content per user (lookup user-specific information).
- 📄 From the source: Enforce **rate limits** and **preference checks**.
- 📄 From the source: Substitute **placeholders** in templates to render a final payload.
- 📄 From the source: Communicate with downstream **service providers** (email/SMS/push/etc.) to deliver.
- 📄 From the source: Collect feedback from providers (successful delivery, errors, and sometimes user interaction).

📄 From the source: Not all notifications are equal. They have “different queues” ranging from critically time sensitive to low priority. This prioritizes time-sensitive notifications (security alerts, transaction notifications) over things like announcements and digests. It also lets them control throughput per priority queue.

📄 From the source: The **Preferences Service** stores and retrieves user notification preferences and supports multiple preference models (because products vary). A notification worker checks preferences and stops/permits processing based on the user’s updates.

📄 From the source: The **Communication Storage Service** serves “pull-based” notifications (in-app notification hub, banners, announcements in drawers). Users “pull” this content while using the app. The notification service routes pull-based content to this storage service.

📄 From the source: This storage integration lets Coinbase reuse the same primitives (like segmentation and targeting) for in-app content personalization. The storage service must be highly reliable and scale to:

- 📄 From the source: Write-heavy loads targeting millions of users
- 📄 From the source: Read-heavy traffic as users browse app surfaces

📄 From the source: The **Targeting** component lets teams identify users and send communications “without the need to write code.” Non-engineers can specify criteria, author a template, configure experiments, and launch.

📄 From the source: Targeting criteria runs continuously to find newly eligible users and send them notifications. This eliminates the need for product teams to build custom services or embed notification logic into their core systems.

📄 From the source: The **Workflow Engine** enables custom workflows that react to user events, execute actions, and transition across states. This supports “omnichannel marketing” (their example: in-app incentive notification, transaction confirmation email, reminder popup before incentive expires).

📄 From the source: Workflows are expressed as a **DAG** in configuration files, with experimentation and branching based on conditions (experiment membership, user attributes, or results of earlier actions). Workflows are executed on **Temporal** and are triggered per user.

📄 From the source: The **Content Platform** makes it easy to author content that goes into notifications. Content is channel-specific (simple text for SMS/push vs. complex formatted content for emails or on-screen cards). It’s built on a **headless CMS** with a rich UI editor, preview, publish, and support for multiple variants and experimentation.

📄 From the source: The Content Platform integrates with the **Consensus Service** which blocks unvetted content from inadvertently being published. The consensus system requires approvals from at least one other reviewer and integrates with an internal role-based authorization system. Coinbase built this system to be extensible and capable of supporting consensus/approval workflow requirements of other internal systems.

📄 From the source: The content platform and consensus service together provide a publishing workflow that allows non-engineers to iterate on content and publish to production without engineering involvement.

📄 From the source: **Iris** is Coinbase’s web application which ties together all services that make up the notification platform into a coherent experience for internal teams to build notifications. In Iris:

- 📄 From the source: Notification content is authored using a CMS UI editor and published to the notification service.
- 📄 From the source: Users define SQL queries that select customers to target and tie that to templates, notification channels, and experiment configuration.
- 📄 From the source: The consensus workflow on Iris is used to review the targeting and notification configuration before the final launch.

📄 From the source: Coinbase saw a significant increase in adoption and usage after launching Iris (no number provided).

📄 From the source: Learnings from the journey:

- 📄 From the source: **API-first design**: clear, single-purpose APIs. Coinbase also built command line tools that use these APIs to enable testing and debugging; the same APIs make it easy to connect internal admin UIs or integrate other applications.
- 📄 From the source: **Iterative delivery**: ship an MVP with minimal dependencies so customers can start using it and provide feedback. Early versions used configuration files checked into code for templates and targeting definitions (engineer-only but simple deployments). Later versions improved usability by building a UI and storing templates in a datastore.
- 📄 From the source: **Design for reliability**: choose SLOs with customers and design systems to scale up/down while ensuring SLA guarantees; use legacy cost structure to find opportunities for cost savings.

📄 From the source: A concrete result: by switching from a managed notification channel provider to using the underlying channels directly, Coinbase reduced costs by **more than 50%** while handling **10×** more workload.

📄 From the source: Future work: improve notification experience and analytics, make services more efficient, improve reliability, and reduce operational costs.

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| Notification platform | The whole ecosystem Coinbase built: core send service plus storage, targeting, workflows, content authoring, approvals, and an internal UI. |
| Notification service | The “workhorse” API that turns an intent (“send X to user Y”) into an actual delivered message, including personalization, rate limiting, preferences, and provider delivery. |
| Transactional notification | A notification tied to a user action or system event (e.g., buys/sells, security alerts) that typically needs high reliability and low latency. |
| Priority queue | Separate work queues per urgency (critical → low) so time-sensitive notifications are processed ahead of marketing/low-priority work. |
| Deliverability guarantee | The promised behavior of “does it get delivered” under normal and degraded conditions (often expressed via an SLA). |
| Latency guarantee | The promised “how quickly after trigger” a notification should arrive (often captured as a percentile SLO). |
| SLO | A service level objective, e.g. “99% of critical notifications sent within 2 seconds” (example is hypothetical). |
| SLA | A customer-facing promise that may include penalties or internal commitments; typically derived from SLOs. |
| Rate limit | A control to prevent a user or system from being spammed or overwhelmed (e.g., max N notifications per user per hour). |
| Notification preference | Per-user settings for which notification categories/channels are allowed (e.g., “marketing emails off, security alerts on”). |
| Preference model | The schema/rules for preferences; Coinbase supports multiple models because products differ. |
| Preferences service | Service that stores and retrieves user preferences and is queried during notification processing. |
| Placeholder substitution | Template rendering where variables like `{{amount}}` are replaced with user-specific values to form the final message. |
| Notification worker | The component (described implicitly) that processes queued notification jobs and consults preferences/rate limits before sending. |
| Service provider (channel provider) | Downstream systems that actually deliver notifications (email/SMS/push). This can be a managed provider or direct channel integration. |
| Provider feedback | Delivery success/error signals and sometimes engagement signals that flow back from providers. |
| Pull-based notification | In-app surfaces where users fetch/read stored items (notification hub, banners, drawers) rather than receiving an immediate push. |
| Communication storage service | The storage + serving layer for pull-based notifications, optimized for massive fanout writes and high read traffic. |
| Notification hub | A UI surface that lists in-app notifications for a user (pull-based). |
| Banner / drawer announcement | In-app UI components that show messages within the app experience (pull-based). |
| Segmentation | Grouping users by attributes/behavior so content can be tailored (the blog references segmentation as a primitive). |
| Targeting | Selecting eligible users based on criteria and launching communications to that set. |
| Targeting criteria | The rules/query that define which users should receive a notification now. |
| Continuous evaluation | Running targeting criteria repeatedly over time so newly eligible users are detected automatically. |
| Experimentation | Running controlled tests (A/B or multivariate) across content variants to measure impact. |
| CIFER | Coinbase’s in-house experimentation platform used to run experiments on notification variants. |
| Workflow engine | A system that executes multi-step, stateful notification journeys per user (e.g., in-app → email → reminder). |
| Omnichannel | Coordinating multiple delivery channels within one user journey (in-app, email, popup, etc.). |
| DAG | Directed Acyclic Graph: a graph of steps/actions with dependencies, used to express workflow structure. |
| Temporal | A workflow orchestration system (open-source) used to execute workflows reliably with state, retries, and timers. |
| Triggered per user | Workflows run with an instance/state per user, so each user progresses independently through the DAG. |
| Content platform | The authoring system for notification content, supporting channel-specific formats and multiple variants. |
| Headless CMS | A content management system where content is managed centrally and delivered to clients/services via APIs rather than being tied to a website renderer. |
| Rich UI editor | A web editor that lets non-engineers write/format content and preview before publishing. |
| Consensus service | An approval gate that blocks unreviewed content/config from being published; requires at least one other reviewer. |
| Role-based authorization (RBAC) | Access control where permissions are granted based on roles (e.g., author vs approver). |
| Iris | Coinbase’s internal web UI that ties together targeting (SQL), templates, channels, experiments, and approvals into a launch workflow. |
| SQL targeting query | The SQL statement internal users write in Iris to select the target customer set. |
| API-first design | Building components as simple, single-purpose APIs first, then layering tools (CLI, UI) on top. |
| CLI tools | Command line utilities that call the same service APIs, used for testing and debugging. |
| MVP | A minimum viable product shipped early to collect feedback; Coinbase started with config-in-code before adding UI/datastores. |
| Datastore | A database/storage system used to persist templates/config instead of keeping them only as code files. |
| Managed provider | A third-party notification platform abstraction; Coinbase later switched to direct channel integration for cost savings. |

## TL;DR (5 bullets max)

- **Coinbase built a modular notification platform** with a core notification service plus preferences, storage for in-app pull notifications, targeting, workflows, content authoring, and approvals.
- **Different priority queues** ensure critical alerts (security/transactions) win over low-priority announcements and digests.
- **Non-engineers can launch campaigns** via Iris: SQL-based targeting, templates, channel config, experiments (CIFER), and a consensus approval flow.
- **Temporal runs per-user DAG workflows** for multi-step, omnichannel journeys with branching and experimentation.
- **A key outcome**: moving from a managed channel provider to direct channel integrations cut costs by **>50%** while handling **10×** more workload.

## 1. Prerequisites — concepts you need first

### 1.1 Push vs pull notifications (delivery semantics)
**What it is:** Push means the system sends a message to you immediately (email/SMS/push). Pull means the system stores items and the app fetches them when you open a screen (notification hub, banners).

**Why it matters here:** Coinbase explicitly splits responsibilities: the core notification service sends push messages and routes pull content to a dedicated communication storage service.

**How it works (tiny example):**
- A “BTC buy confirmation” is push: enqueue → send via provider → receive delivery result.
- A “new feature announcement banner” is pull: enqueue → write announcement record(s) → app queries `/me/announcements` and renders it.

### 1.2 Template rendering with placeholders (personalization)
**What it is:** A template is a message with variables. Rendering substitutes placeholders with user-specific values to produce a final payload.

**Why it matters here:** Coinbase’s notification service is responsible for substituting placeholders and producing the final per-user message.

**How it works (tiny example):**
- Template: `Hi {{first_name}}, your buy of {{amount}} {{asset}} is complete.`
- User data: `{first_name: "Riya", amount: "0.05", asset: "BTC"}`
- Rendered: `Hi Riya, your buy of 0.05 BTC is complete.`

### 1.3 Prioritization with multiple queues (protecting critical traffic)
**What it is:** Separate queues per urgency; workers drain critical queues first (or are provisioned separately) so backlog in low-priority work doesn’t delay critical work.

**Why it matters here:** Coinbase explicitly uses different queues from “critically time sensitive” to “low priority” to prioritize security/transaction notifications.

**How it works (tiny example):**
- Critical queue target: process within 2 seconds.
- Low-priority queue target: process within 1 hour.
- If a marketing blast creates 10 million low-priority jobs, critical workers and capacity remain reserved so security alerts still go out.

### 1.4 Preferences checks (user control)
**What it is:** Before sending, the system checks per-user settings (and often per-category/per-channel) to decide if sending is allowed.

**Why it matters here:** Coinbase’s notification worker consults a preferences service and “adapts to permit or stop further processing” based on user updates.

**How it works (tiny example):**
- Preference record: `marketing_email=false`, `security_push=true`.
- A “weekly digest email” is blocked; a “new login detected” push is allowed.

### 1.5 Rate limiting (protecting users and providers)
**What it is:** Enforcing limits like “no more than N notifications per user per time window” or “no more than X QPS to a provider.”

**Why it matters here:** Rate limits are called out as a notification-service responsibility and are essential when sending at very high volumes.

**How it works (tiny example):**
- Policy: max 3 marketing pushes per user/day.
- If a user qualifies for 5 campaigns in one day, only the first 3 send; the rest are dropped or deferred.

### 1.6 Workflows as DAGs (stateful journeys)
**What it is:** A workflow is a graph of steps and conditions. DAG means no cycles: steps depend on prior results, branch based on conditions, and converge.

**Why it matters here:** Coinbase’s workflow engine expresses workflows as DAGs, with branching based on experiment membership, user attributes, and previous action results.

**How it works (tiny example):**
- Step A: show in-app incentive.
- If user clicks → Step B: send confirmation email.
- Else after 24h → Step C: show reminder popup.

### 1.7 Temporal-style orchestration (retries, timers, per-user state)
**What it is:** Workflow orchestration systems run long-lived workflows with durable state, scheduled timers, and built-in retries.

**Why it matters here:** Coinbase executes workflows on Temporal and triggers them per user, which is a common way to achieve reliability for multi-step, time-based communications.

**How it works (tiny example):**
- A per-user workflow starts at event time.
- It schedules “wait 24h then check” as a timer.
- If an email send step fails transiently, it retries with backoff without losing workflow state.

## 2. The problem

📄 From the source: Coinbase needed a way for many internal teams to send personalized communications across multiple products and channels, including in-app experiences while users are active.

📄 From the source: The system had to be:

- **Easy to integrate** (simple APIs + docs; and output events for other systems)
- **Product-agnostic** (support different user IDs/endpoints across products)
- **Experiment-friendly** (integrate with CIFER)
- **Reliable and scalable** (different guarantees for critical vs low priority; scale rapidly with changing load)

🧠 Engineering knowledge: The hard part isn’t “send an email.” It’s everything around it:

- A consistent, auditable definition of who gets what message, on which channel.
- Guardrails (preferences, rate limits, approvals) to prevent user harm and compliance incidents.
- A scalable mechanism for massive fanout (targeting “millions of users”) without making every product team reinvent the wheel.
- Reliability and prioritization so marketing traffic can’t drown out security alerts.

📄 From the source: Coinbase also wanted non-engineers to be able to author content, define targeting, run experiments, and launch—without writing code.

## 3. The solution at a glance

```mermaid
flowchart TD
  %% Recreated from text description (no original image captured)

  subgraph Producers["Producers (internal services, product teams, marketers)"]
    SVC["Product service\n(transaction events)"]
    IRIS["Iris UI\n(SQL targeting, channels, experiments, approvals)"]
  end

  subgraph Core["Notification Platform"]
    NS["Notification Service\n(template render, rate limit, preference check, delivery, feedback)"]
    PQ["Priority queues\n(critical → low)"]
    PREF["Preferences Service\n(multi-model)"]
    CSS["Communication Storage Service\n(pull-based in-app content)"]

    TARG["Targeting\n(continuous eligibility)"]
    WF["Workflow Engine\n(DAGs on Temporal, per user)"]

    CP["Content Platform\n(headless CMS, preview, variants)"]
    CONS["Consensus Service\n(approval gate + RBAC)"]
    EXP["CIFER\n(experiments)"]
  end

  subgraph Channels["Delivery channels"]
    EMAIL["Email"]
    PUSH["Push"]
    SMS["SMS"]
    INAPP["In-app surfaces\n(hub, banners, drawers)"]
  end

  SVC -->|"send API"| NS
  IRIS -->|"author/publish"| CP
  CP --> CONS
  CONS -->|"publish approved templates"| NS
  IRIS -->|"launch targeting + config"| TARG
  IRIS -->|"configure experiments"| EXP

  TARG -->|"eligible users"| NS
  TARG -->|"start workflows"| WF
  WF -->|"actions"| NS

  NS --> PQ
  NS --> PREF
  NS -->|"pull-based route"| CSS

  NS --> EMAIL
  NS --> PUSH
  NS --> SMS
  CSS --> INAPP

  NS -->|"delivery + error feedback"| IRIS
```

📄 From the source: The core idea is to separate concerns into composable services with clear APIs: a central notification service for sending + enforcement; a preferences store; a storage system for in-app pull notifications; and higher-level products for targeting, workflows, content authoring, and approvals—unified by Iris.

## 4. How it works — step by step

### Running example: Launch an incentive offer with an in-app banner + email reminder

💭 Assumption / hypothetical: A growth team wants to offer “$10 in BTC” to eligible users. They want to:

- Show an in-app banner immediately when a user becomes eligible
- Email a reminder if the user doesn’t claim within 24 hours
- Test two banner variants (A/B) via CIFER
- Ensure a reviewer approves the campaign before launch

#### Step-by-step flow (end-to-end)

1. **Author content (variants)**
   - 📄 From the source: Content is authored in a headless CMS UI with preview.
   - 💭 Assumption / hypothetical: Variant A headline: “Claim $10 in BTC”, variant B: “Your $10 BTC reward is ready”.

2. **Get consensus approval**
   - 📄 From the source: Consensus service blocks unvetted content and requires approval from at least one other reviewer with RBAC.

3. **Define targeting**
   - 📄 From the source: In Iris, internal users define SQL queries to select customers to target.
   - 💭 Assumption / hypothetical: `SELECT user_id FROM users WHERE kyc_verified = true AND last_trade_at IS NULL`.

4. **Configure experiments**
   - 📄 From the source: The platform integrates with CIFER to make it easy to experiment with variations.

5. **Launch**
   - 📄 From the source: Iris ties templates, channels, experiments, and approvals into a coherent workflow.

6. **Continuous eligibility detection**
   - 📄 From the source: Targeting criteria runs continuously so newly eligible users automatically receive the notification.

7. **Notification creation and enforcement**
   - 📄 From the source: Notification service looks up user-specific info, enforces rate limits/preferences, renders the template, and routes to push/pull.
   - 🧠 Engineering knowledge: At this stage the service also needs idempotency keys (not mentioned explicitly) to prevent duplicates when retries happen.

8. **Delivery or storage**
   - 📄 From the source: Push-type notifications go to downstream providers; pull-based content is routed to the communication storage service.

9. **Feedback collection**
   - 📄 From the source: Notification service collects success/error (and sometimes interaction) feedback from providers.

10. **Workflow-based reminder**
   - 📄 From the source: Workflow engine uses DAGs on Temporal, triggered per user, and can branch based on conditions.
   - 💭 Assumption / hypothetical: If “claimed=false after 24h,” the workflow sends a reminder email.

### Sequence diagram (one user)

```mermaid
sequenceDiagram
  participant U as User
  participant I as Iris
  participant CP as Content platform
  participant CS as Consensus service
  participant T as Targeting
  participant W as Workflow engine (Temporal)
  participant N as Notification service
  participant P as Preferences service
  participant S as Communication storage
  participant E as Email provider
  participant A as App (in-app surfaces)

  I->>CP: Author banner variants
  CP->>CS: Request approval
  CS->>I: Approved

  I->>T: Launch SQL targeting + channels + experiment config
  T->>W: Start per-user workflow when eligible

  W->>N: Action, show in-app banner for user
  N->>P: Read preferences
  P->>N: Preferences allow in-app
  N->>S: Store pull-based banner item

  U->>A: Open app
  A->>S: Fetch pull-based notifications
  S->>A: Banner payload

  W->>W: Wait 24h
  W->>N: If not claimed, send reminder email
  N->>P: Read preferences
  P->>N: Preferences allow email
  N->>E: Send email
  E->>N: Delivery success/error
  N->>I: Aggregate feedback for operators
```

## 5. Deep dive — internals

### 5.1 Notification service

**In simple terms:** This is the platform’s “send brain.” Given “who + what + when + channel,” it enforces user controls, renders the final message, and delivers or stores it.

📄 From the source: Responsibilities include user lookup, rate limiting, preferences checks, placeholder substitution, provider delivery, and feedback collection.

#### What runs where (conceptual)

🧠 Engineering knowledge: A common decomposition is:

- **API layer**: validates requests, decides priority, writes jobs to queues.
- **Workers**: drain queues, render templates, call providers, store pull content.
- **Feedback ingest**: processes provider callbacks/receipts.

#### Priority queues (critical → low)

📄 From the source: Coinbase uses different queues to prioritize time-sensitive notifications.

🧠 Engineering knowledge: Two typical implementations:

- **Separate queues + separate worker pools** (strong isolation)
- **Single queue with a priority field** (simpler, but less isolation)

💭 Assumption / hypothetical: Separate worker pools per priority is a common way to guarantee critical latency.

#### Template rendering and payload construction

📄 From the source: The service substitutes placeholders in templates.

Worked example:

| Input | Example |
|---|---|
| Template | `Security alert: new login from {{device}} in {{city}}.` |
| User context | `{device: "iPhone", city: "Bengaluru"}` |
| Output payload | `Security alert: new login from iPhone in Bengaluru.` |

🧠 Engineering knowledge: At very high volume, you often cache compiled templates and constrain rendering complexity to keep p99 latency stable.

#### Feedback loop

📄 From the source: The service collects delivery success/errors and sometimes interaction feedback.

🧠 Engineering knowledge: Feedback supports alerting (provider incident detection), SLO measurement, and workflow branching based on delivery state.

### 5.2 Preferences service

**In simple terms:** A fast gatekeeper that answers, “Is this notification allowed for this user, for this product, category, and channel?”

📄 From the source: It supports multiple preference models across Coinbase products, and workers consult it during processing.

#### Why “multiple models” happens

📄 From the source: Products differ in user-id and notification endpoints. Preference models can also differ (categories and channel rules).

🧠 Engineering knowledge: A practical pattern is “normalize at the edges”:

- Store each product’s preferences in its native schema
- Provide a common API returning allow/deny + reason

Worked example (decision response):

```json
{
  "allowed": false,
  "reason": "marketing_email_disabled",
  "effective_channel": "email",
  "effective_category": "marketing"
}
```

### 5.3 Communication storage service (pull-based notifications)

**In simple terms:** This stores in-app notification items so the app can fetch them quickly and reliably later.

📄 From the source: It stores pull-based content like notification hub items and banners; it must handle write-heavy fanout to millions and read-heavy app traffic.

#### Data model sketch

💭 Assumption / hypothetical: A typical schema might be:

| Field | Meaning |
|---|---|
| `user_id` | Who sees it |
| `item_id` | Unique item |
| `surface` | hub / banner / drawer |
| `payload` | Rendered JSON for the UI |
| `created_at` | When stored |
| `expires_at` | When to stop showing |
| `read_at` | Optional read marker |

#### Fanout patterns

🧠 Engineering knowledge: At “millions of users,” fanout patterns dominate:

- **Fanout-on-write**: write an item per user at send time (fast reads; heavy writes)
- **Fanout-on-read**: store one campaign definition and compute eligibility at read time (lighter writes; heavier reads)

📄 From the source: They highlight both write-heavy and read-heavy scaling needs, which often pushes you toward careful partitioning and caching.

### 5.4 Targeting (no-code audience selection)

**In simple terms:** Targeting answers, “Which users should receive this notification right now?” and keeps that answer updated over time.

📄 From the source: It lets non-engineers configure criteria, templates, experiments, and launches; criteria runs continuously to catch newly eligible users.

#### Why “continuous” matters

🧠 Engineering knowledge: Without continuous evaluation, teams implement brittle cron jobs. Continuous targeting treats eligibility as an ongoing computation.

Worked example (eligibility evolution):

- At 10:00, user is not eligible (e.g., `kyc_verified=false`).
- At 10:05, user becomes eligible.
- Continuous targeting detects the change and triggers the notification.

### 5.5 Workflow engine (DAGs on Temporal)

**In simple terms:** This runs multi-step notification journeys per user and remembers state across hours/days.

📄 From the source: Workflows are DAGs in config files, with branching based on conditions; executed on Temporal; triggered per user.

#### A DAG example

```mermaid
flowchart LR
  START["Start (user eligible)"] --> A["Send in-app incentive"]
  A --> DEC{"Claimed within 24h?"}
  DEC -->|"Yes"| DONE["End"]
  DEC -->|"No"| B["Send reminder email"]
  B --> DONE
```

🧠 Engineering knowledge: Temporal provides durable state, timers, retries, and observability for long-lived workflows.

### 5.6 Content platform (headless CMS)

**In simple terms:** This is where humans author notification content (per channel) with previews and variants, then publish it for the sending system to use.

📄 From the source: Content varies by channel (SMS/push vs email vs on-screen cards). The platform supports multiple variants and experimentation, built on top of a headless CMS.

#### Channel-specific content

🧠 Engineering knowledge: Channel formats differ dramatically:

- SMS: tiny text payload
- Push: title + body + optional deep link
- Email: HTML + layout
- In-app: structured JSON describing cards/banners

#### Worked example: one campaign, three channels

💭 Assumption / hypothetical: The same “incentive offer” content is stored once, but rendered per channel.

| Channel | What the author edits | Example payload shape |
|---|---|---|
| Push | Title, body, deep link | `{title, body, deeplink}` |
| Email | Subject, preheader, HTML blocks | `{subject, html, tracking}` |
| In-app card | Card title, body, CTA button, image ref | `{card: {title, body, cta, image}}` |

🧠 Engineering knowledge: Separating “authoring” from “rendering” lets you keep a single campaign definition while adapting the final payload to each channel’s constraints.

### 5.7 Consensus service (approval + RBAC)

**In simple terms:** This is a safety gate that prevents one person from pushing risky or incorrect content/config live.

📄 From the source: It requires approvals from at least one other reviewer and integrates with role-based authorization; it blocks unvetted content from being published.

#### Why consensus is crucial for notifications

🧠 Engineering knowledge: Notification mistakes have high blast radius (wrong audience, wrong content, wrong frequency). Requiring review is a pragmatic scalable control.

#### Approval state flow (recreated)

```mermaid
flowchart TD
  D["Draft"] --> R["Review requested"]
  R -->|"Approve (reviewer)"| A["Approved"]
  R -->|"Request changes"| D
  A --> P["Published"]
  P --> RB["Rollback or unpublish (optional)"]
```

💭 Assumption / hypothetical: The consensus service stores who approved, when, and what version was approved (content hash or version ID) so audits can tie a launch to an immutable artifact.

### 5.8 Iris UI (internal control plane)

**In simple terms:** Iris is the “cockpit” internal teams use to author, target, approve, experiment, and launch notifications.

📄 From the source: Iris ties services together, uses SQL to select customers, connects queries to templates/channels/experiments, and uses consensus workflows to review before launch.

#### Launch flow in Iris (recreated)

```mermaid
flowchart LR
  A["Author content in CMS"] --> B["Request consensus approval"]
  B --> C["Define SQL targeting"]
  C --> D["Choose channels"]
  D --> E["Configure CIFER experiment"]
  E --> F["Launch"]
  F --> G["Continuous targeting runs"]
  G --> H["Notification service sends or stores"]
  H --> I["Feedback and monitoring"]
```

Worked example (what a launch config might contain):

| Field | Example |
|---|---|
| `campaign_id` | `incentive_offer_2026w48` |
| `targeting_sql` | `SELECT user_id ...` |
| `channels` | `["in_app_banner","email"]` |
| `experiment_id` | `cifer-1234` |
| `requires_consensus` | `true` |

#### Why SQL is powerful (and risky)

🧠 Engineering knowledge:

- SQL expresses complex segmentation quickly.
- SQL can also be expensive or subtly wrong without guardrails.

💭 Assumption / hypothetical: Guardrails commonly include preview counts, cost estimation, row caps, and approval (which Coinbase explicitly uses).

## 6. Scaling & performance math

📄 From the source: The notification service must be capable of scaling to handle **millions of notifications per minute**.

💭 Assumption / hypothetical: Suppose peak is **2 million notifications/minute**.

- Throughput: \(2,000,000 / 60 \approx 33,333\) notifications/second.

### 6.1 Push path throughput

💭 Assumption / hypothetical:

- 70% push (email/SMS/push), 30% pull (stored for in-app)
- Push QPS: \(0.7 * 33,333 \approx 23,333\)/s

Likely bottlenecks:

- Provider API throughput and rate limits
- Network overhead per message
- Template rendering CPU

How the design helps:

- Priority queues isolate urgent traffic.
- Simple, single-purpose APIs enable separate scaling of send, preferences, and storage.

### 6.2 Pull path storage throughput

💭 Assumption / hypothetical:

- Pull writes: \(0.3 * 33,333 \approx 10,000\) writes/s

Likely bottlenecks:

- Hot partitions
- Storage write amplification
- Read amplification across multiple in-app surfaces

### 6.3 10× / 100× thought experiment

📄 From the source: Coinbase handled **10×** more workload after switching provider strategy.

- 10× peak: 20 million/min → ~333k/s.
- 100× (hypothetical): 200 million/min → ~3.33M/s.

🧠 Engineering knowledge: At 100×, you often need to reduce fanout-on-write, increase batching, and shift more experiences to pull-based surfaces.

### 6.4 Cost insight from the blog

📄 From the source: Moving from a managed channel provider to direct channel integrations reduced costs by **>50%** while handling **10×** more workload.

🧠 Engineering knowledge: This typically trades dollars for engineering complexity and on-call burden.

## 7. Design decisions & alternatives

### 7.1 Platform vs “every team builds their own”

| Option | Pros | Cons | When to choose |
|---|---|---|---|
| Central platform (Coinbase approach) | Shared primitives and controls; economies of scale | Platform complexity; multi-tenant requirements | Many teams/products at high scale |
| Per-team bespoke | Fast for one team | Duplicated effort; inconsistent safety | Low scale or very narrow needs |

### 7.2 Managed provider vs direct channels

| Option | Pros | Cons | When to choose |
|---|---|---|---|
| Managed provider | Faster time-to-market | Higher costs; less control | Early stage / low volume |
| Direct channels | Lower cost at scale; more control | More engineering + ops | High scale / strict requirements |

📄 From the source: Coinbase chose direct channels and got **>50%** cost reduction at **10×** workload.

### 7.3 Config-in-repo MVP vs UI + datastore

| Option | Pros | Cons | When to choose |
|---|---|---|---|
| Config in code repo | Simple deployments | Engineer-only usage | MVP to learn fast |
| UI + datastore | Enables non-engineers | More moving parts | Broad adoption |

📄 From the source: Coinbase started with config-in-repo then built Iris and persisted templates in a datastore.

### 7.4 Temporal vs custom workflows

| Option | Pros | Cons | When to choose |
|---|---|---|---|
| Temporal | Durable state, timers, retries | Operational learning curve | Long-lived per-user journeys |
| Custom scheduler | Can be simpler initially | Rebuild reliability primitives | Very simple flows |

📄 From the source: Workflows are executed on Temporal.

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| Provider outage / elevated errors | Provider feedback error spike | Push notifications delayed/dropped | Retry with backoff; fail over if possible | Circuit breakers; multi-provider strategy |
| Low-priority backlog surge | Queue depth/latency metrics | Digests/announcements delayed | Add low-priority capacity; shed | Separate priority pools; autoscaling |
| Critical queue latency breach | SLO monitoring | Security/transaction alerts late | Add capacity; pause low priority | Hard isolation of critical capacity |
| Preferences service degraded | Timeouts/latency metrics | Sends slowed or blocked | Fail-closed for non-critical | Caching; strict timeouts; resiliency patterns |
| Duplicate sends | Dedup metrics; user reports | Spam/trust loss | Dedup downstream; suppress | Idempotency keys; retry discipline |
| Storage hot partition | Storage p99 spikes | In-app notifications slow/missing | Repartition; throttle | Good partition keys; load tests |
| Bad targeting SQL | Review + anomaly monitoring | Wrong audience | Rollback; invalidate | Preview counts; caps; approvals |
| Temporal backlog | Task queue metrics | Reminders delayed | Add workers; tune | Capacity planning; rate limits |
| Unsafe content publish | Approval audit trail | Wrong content in prod | Rollback version | Consensus + RBAC + previews |

📄 From the source: Coinbase emphasizes designing for reliability with SLOs/SLA guarantees chosen with customers.

## 9. Critical evaluation

**Strengths**

- 📄 From the source: Composable components with clear APIs enable broad reuse.
- 📄 From the source: Priority queues reflect real-world urgency.
- 📄 From the source: Iris + CMS + consensus enables safe non-engineer iteration.
- 📄 From the source: Direct channel integrations produced major cost savings.

**Weaknesses / hidden assumptions**

- 🧠 Engineering knowledge: The platform team becomes a bottleneck if APIs and tooling don’t evolve quickly.
- 🧠 Engineering knowledge: SQL targeting needs strong guardrails to avoid privacy and performance incidents.
- 🧠 Engineering knowledge: Multi-product preference models can drift without clear contracts.

**Improvements to consider (hypothetical)**

- 💭 Assumption / hypothetical: Blast-radius controls (progressive rollout, auto-pause on anomalies).
- 💭 Assumption / hypothetical: Stronger privacy policy enforcement on targeting attributes.
- 💭 Assumption / hypothetical: Unified analytics across push + pull engagement.

## 10. Interview angle (Staff / Principal)

### How to present this design

- Start with the **problem**: many products and teams need reliable, personalized notifications, with different urgency classes.
- Present the **solution** as primitives + control plane: notification service, preferences, pull storage, targeting, workflow engine, content authoring, consensus approvals, Iris.
- Call out **operations**: SLOs, priority isolation, feedback loops, and approvals.
- Close with **impact**: faster iteration + adoption; **>50%** cost reduction at **10×** workload.

### Follow-up questions (with model answers)

**Q1: How do you keep marketing notifications from delaying security alerts?**

<details><summary>Answer</summary>
Use separate priority queues and isolate worker pools/capacity for critical traffic. Enforce admission control per priority. Alert on critical queue latency SLO breaches.
</details>

**Q2: How do you prevent duplicate notifications during retries?**

<details><summary>Answer</summary>
Use idempotency keys per (user, notification, triggering event). Deduplicate at enqueue and at delivery/storage boundaries. Accept that external providers are not truly exactly-once and aim for “effectively-once” user experience.
</details>

**Q3: Why separate pull-based notifications into a dedicated storage service?**

<details><summary>Answer</summary>
Push delivery is latency- and provider-throughput-heavy, while pull-based experiences need read-optimized storage and fanout patterns. Splitting allows independent scaling and tuned data models.
</details>

**Q4: What guardrails do you put around SQL targeting?**

<details><summary>Answer</summary>
Preview audience size, sampling, query cost estimation, row caps, required predicates, dry runs, and a required approval workflow. Add monitoring and automatic pause if delivery rates or audience size deviates from expectations.
</details>

**Q5: Why use Temporal for workflows?**

<details><summary>Answer</summary>
Because user journeys span time and need durable state, timers, retries, and visibility. Temporal provides these primitives so you don’t rebuild them with ad-hoc cron jobs and state tables.
</details>

**Q6: What’s the tradeoff of moving off a managed provider to direct channels?**

<details><summary>Answer</summary>
Lower cost and more control, but more integration complexity, deliverability tuning, and operational ownership.
</details>

### Common mistakes

- Ignoring preferences/rate limits/approvals and treating notifications as “just a send.”
- Not isolating capacity for critical notifications.
- Mixing up push vs pull semantics.

## 11. Key insights & reusable patterns

- **Composable, API-first primitives** enable many products to share notification capabilities.
- **Governance (consensus + RBAC)** is what makes non-engineer iteration safe at scale.
- **Priority isolation** is mandatory when you mix critical alerts with marketing traffic.
- **Workflow orchestration** is the right tool for omnichannel, time-based journeys.

## 12. Common misconceptions

- **“In-app notifications are just push notifications.”** Many in-app surfaces are pull-based and need durable storage and read optimization.
- **“A/B testing belongs only in UI.”** Notification content and timing are user-facing product surfaces too.
- **“Approvals always slow you down.”** For high-blast-radius systems, approvals can speed iteration by preventing incidents and rollbacks.

## 13. Revision cheat sheet

- **Components**: notification service, preferences service, communication storage (pull), targeting (continuous), workflow engine (DAGs on Temporal), content platform (headless CMS), consensus approvals, Iris UI.
- **Key axes**: urgency (critical vs low) and delivery semantics (push vs pull).
- **Controls**: preferences, rate limits, consensus approvals.
- **Outcome**: **>50%** cost reduction, **10×** workload after switching off a managed provider.

## 14. Self-test questions

1) What problem does separating push vs pull solve?
<details><summary>Answer</summary>
It lets you optimize separately for immediate delivery (providers, latency, retries) and in-app retrieval (storage fanout, read-heavy patterns). It clarifies semantics and reliability expectations.
</details>

2) Why are priority queues a core mechanism in this platform?
<details><summary>Answer</summary>
They prevent low-priority load (announcements/digests) from delaying critical alerts (security/transactions) and let you allocate capacity and SLOs per urgency class.
</details>

3) What checks must happen before sending?
<details><summary>Answer</summary>
Eligibility/targeting, preference check, rate limit enforcement, template rendering, then deliver (push) or store (pull), while recording feedback.
</details>

4) What does “continuous targeting” enable?
<details><summary>Answer</summary>
Newly eligible users get notified automatically as their attributes/events change, without teams writing custom cron jobs.
</details>

5) Why is a consensus workflow valuable here?
<details><summary>Answer</summary>
Because notification mistakes have high blast radius (privacy, spam, compliance). Requiring at least one reviewer with RBAC reduces accidental unsafe launches.
</details>

6) Why Temporal for notification workflows?
<details><summary>Answer</summary>
Workflows need durable state, timers, retries, and visibility across long durations; Temporal provides these reliability primitives.
</details>

7) What’s the key tradeoff of direct channels vs a managed provider?
<details><summary>Answer</summary>
Direct channels reduce per-message cost and increase control, but add engineering and operational burden.
</details>

## ✅ Source coverage map

| Source section / point | What it says (1 line) | Where covered in this note |
|---|---|---|
| TL;DR | Reliable/timely delivery; personalize communications; deliver at scale; learnings | 📰 plain English; TL;DR |
| Mission + need | Personalize comms beyond email/push; in-app/web/mobile | 📰 plain English; §2 |
| Platform scope | Ecosystem built on core notification service | 📰 plain English; §3 |
| Use cases | Buys/sells, announcements, incentive offers | 📰 plain English; running example §4 |
| Principles | Easy to integrate, product agnostic, experimentative, reliable/scalable | 📰 plain English; §2 |
| Architecture overview | Multiple building blocks with clear APIs | §3 diagram; §5 |
| Notification service | Workhorse; scale to millions/min; personalization + enforcement + delivery + feedback | 📰 plain English; §5.1; §6 |
| Priority queues | Separate queues for critical → low | §1.3; §5.1 |
| Preferences service | Store/retrieve preferences; multiple models; worker checks | §5.2; §1.4 |
| Communication storage service | Store/serve pull-based hub/banners/drawers; reliable; write-heavy and read-heavy | §1.1; §5.3 |
| Targeting | No-code targeting; criteria + templates + experiments + launch | §5.4; §4 |
| Continuous criteria | Continuously identify newly eligible users | §5.4 |
| Workflow engine | Custom workflows, DAG configs, branching conditions | §1.6; §5.5 |
| Temporal | Workflows executed on Temporal per user | §1.7; §5.5 |
| Content platform | Channel-specific content; variants; headless CMS + UI editor + preview | §5.6 |
| Consensus | Blocks unvetted content; >=1 reviewer; RBAC; extensible | §5.7 |
| Iris UI | Ties together services; CMS publishes template; SQL selects customers; consensus review | §5.8; §4 |
| Learnings: API-first | Clear APIs; CLI tools; APIs power UI/integrations | 📰 plain English; Keywords |
| Learnings: iterative delivery | Started with config-in-code; later UI + datastore | §7.3 |
| Learnings: reliability | Choose SLOs; meet SLAs; scale; cost analysis | §6; §8 |
| Cost savings result | >50% cost reduction and 10× workload after provider change | TL;DR; §6.4 |
| Future work | Improve experience/analytics; efficiency; reliability; cost | 📰 plain English; §9 |
| Acknowledgements | Thanks Growth Foundations, leadership, teams | 📰 plain English (implicitly covered as non-technical) |

## References

- [Building a notification platform at Coinbase](https://www.coinbase.com/blog/building-a-notification-platform-at-coinbase)
- [Temporal](https://temporal.io/) (background on workflow orchestration)
