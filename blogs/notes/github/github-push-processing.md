# How we improved push processing on GitHub — Explained

> **Source:** [How we improved push processing on GitHub](https://github.blog/engineering/architecture-optimization/how-we-improved-push-processing-on-github/) · GitHub · June 11, 2024 (updated July 23, 2024)
> **Concept:** 04-streaming-cdc-and-queues
> **Related sources used:** none
> **Access notes:** The full source text was provided locally (`sources/cache/github-push-processing.md`). The post’s images (including at least one latency chart) were not captured in the saved text, so diagrams are recreated from the written description and the chart is discussed qualitatively (no exact y-axis numbers available).
> **Reading time:** ~55 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

📄 From the source: GitHub starts by reminding you that a `git push` does more than “update refs on the remote.” After a push lands, GitHub runs lots of follow-up work: pull requests get synchronized (their diffs/commits reflect what you pushed), push webhooks fire, workflows run, app configs can auto-install apps (like Dependabot or Actions), Pages can publish, Codespaces config updates, and more.

📄 From the source: In GitHub’s Rails monolith, **60+ different pieces of logic**, owned by **~20 different services**, run in direct response to a push. That breadth is intentional: “push code, then cool stuff happens” is a big part of GitHub’s product.

📄 From the source: The problem was not the breadth of work—it was *how* it was executed. Until recently, all of these tasks lived inside one massive background job in the monolith called `RepositoryPushJob`. When the monolith learned about a push, it enqueued `RepositoryPushJob`, and that job ran a long, mostly sequential set of steps: one thing after another.

📄 From the source: That structure created multiple pain points:

- 📄 From the source: **The job was huge and hard to retry correctly.** Retrying a job in many queue systems means rerunning the whole job from the start. But push tasks have conflicting retry requirements:
  - 📄 From the source: Writing `Push` records to a database can be retried liberally (it tolerates duplicates).
  - 📄 From the source: Dispatching push webhooks is time-sensitive and should not be attempted “too long” after the push. Also, sending duplicates is undesirable.
  - 📄 From the source: Because these retry requirements conflicted inside one job, retries of `RepositoryPushJob` were mostly avoided. Instead, lots of the job was wrapped in “rescue all errors” logic so one failure wouldn’t kill the whole job.
  - 📄 From the source: A major downside: **many steps were never retried at all**, leading to cases where “crucial pieces of push processing never occurred.”

- 📄 From the source: **Tight coupling created a big blast radius.** Even though many steps rescued errors, a few early parts historically did not. That meant later steps had an *implicit dependency* on those early steps succeeding.
  - 📄 From the source: Example: writing to GitHub’s `Pushes` MySQL cluster happened early. Everything after implicitly depended on that cluster—even tasks like pull request synchronization that don’t “need” that database.
  - 📄 From the source: This caused incidents where errors in the `Pushes` cluster stopped pull requests from syncing.

- 📄 From the source: **A long sequential chain is bad for latency.** Later tasks had to wait behind earlier tasks even when they were unrelated. This sometimes added “a second or more” of unnecessary latency for user-facing push work, including pull request synchronization.

📄 From the source: GitHub’s fix was to take a long sequential job and **decouple it into many isolated, parallel processes**:

- 📄 From the source: Add a new **Kafka topic** and publish an event for each push.
- 📄 From the source: Group push-processing tasks into coherent sets (by owning service and/or logical relationships like ordering dependencies and retry-ability).
- 📄 From the source: Move each group into a **new background job** with a clear owner and retry configuration that matches that group’s concerns.
- 📄 From the source: Configure these jobs to be enqueued on each Kafka event using an internal system that lets independent Kafka consumers enqueue background jobs.

📄 From the source: They also made “platform level” investments to support this fan-out architecture:

- 📄 From the source: Build a **reliable Kafka publisher** that retries until broker acknowledgement.
- 📄 From the source: Create a **dedicated pool of job workers** to handle the new job queues created by the fan-out.
- 📄 From the source: Improve **observability** to monitor the push-event flow and detect bottlenecks/issues.
- 📄 From the source: Devise **consistent per-event feature flagging** so they can gradually roll out (and roll back) without data loss or double-processing between the old and new pipelines.

📄 From the source: The resulting shape is: a push triggers a Kafka event; independent consumers fan that out into many isolated jobs; each job processes the event without worrying about the other jobs.

📄 From the source: Reported results:

- 📄 From the source: **Smaller blast radius.** A problem in one processing step no longer knocks out everything downstream by default.
- 📄 From the source: Reduced risk from implicit dependencies. GitHub calls out that **~300 million push processing operations per day** in the new pipeline *previously* implicitly depended on the `Pushes` MySQL cluster, and now do not—because they run in isolated processes.
- 📄 From the source: Better ownership. Splitting the job distributed ownership from a single team to **15+ service owners**, making changes safer and clearer.
- 📄 From the source: **Lower latency** for push processing in general because tasks run in parallel; they highlight a “notable decrease” in pull request sync time (the chart is not in the saved text).
- 📄 From the source: **Improved observability** because smaller jobs are easier to instrument and monitor.
- 📄 From the source: **More reliable processing** because smaller jobs can be retried with appropriate settings.
  - 📄 From the source: Old system “fully processed” about **99.897%** of pushes.
  - 📄 From the source: New pipeline “fully processes” **99.999%** of pushes (worst-case estimate).

📄 From the source: In a footnote, they add scale context: in the last 30 days, GitHub received around **500 million pushes** from **8.5 million users**.

📄 From the source: Their conclusion is basically: push processing is fundamental; it must be reliable and efficient; this refactor improved the monolith’s ability to correctly and fully process pushes; and GitHub expects to keep investing to support “many pushes” for the long run.

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| Git push | Sending local commits/refs to a remote; in GitHub’s case, also the trigger for lots of follow-up automation. |
| Remote refs | Names like `refs/heads/main` that point to commit IDs; the push updates these pointers on GitHub. |
| Pull request (PR) synchronization | Updating PR metadata/diffs/commit lists after new commits land on the branch the PR references. |
| Push webhook | An HTTP callback GitHub sends to user-configured endpoints when a push occurs; can be time-sensitive and should avoid duplicates. |
| Workflow | Automation triggered on events like `push` (e.g., GitHub Actions). |
| Dependabot config | Repo file(s) that configure Dependabot; GitHub may auto-enable/install behavior when this changes. |
| GitHub Pages publishing | Building/deploying a static site after pushes to certain branches/folders. |
| Codespaces configuration | Repo files/settings that affect dev container environments; updated on push. |
| Monolith | A single large application (here, GitHub’s Ruby on Rails app) containing many features and background workers. |
| Ruby on Rails | The web framework GitHub’s monolith uses. |
| Background job | Asynchronous work run outside the request/response path (e.g., via job queues + worker processes). |
| `RepositoryPushJob` | GitHub’s former “giant job” that performed most push processing steps sequentially. |
| Sequential pipeline | Doing steps one after another in a single job, making later steps wait and tying their fate together. |
| Retry | Rerunning failed work; tricky when one “job” contains many distinct sub-tasks with different retry needs. |
| Retry configuration | Per-job settings like retry count, delay/backoff, time window, and what failures are retryable. |
| Time-sensitive retry | Retrying only within a short window because the action loses value or becomes harmful when late (e.g., some webhooks). |
| Idempotent write | A write that can be safely repeated and yields the same final state (often via unique keys or upserts). |
| Duplicate dispatch | Accidentally sending the same notification/webhook multiple times due to retries or lack of deduplication. |
| “Rescue all errors” | Catching exceptions broadly so the overall job continues; can hide failures and prevent proper retry. |
| “Never retried” work | A failure mode where errors are swallowed or retries are disabled, leaving some operations incomplete. |
| Blast radius | How much of the system is impacted when a component fails; tight coupling increases it. |
| Implicit dependency | A hidden dependency created by execution structure (e.g., “everything after step X depends on X”). |
| `Pushes` MySQL cluster | A database cluster used for push-related records; early failures used to block unrelated downstream tasks. |
| Kafka | A distributed log used here as the event backbone for push events and fan-out to independent consumers. |
| Kafka topic | A named stream/log of events; GitHub added one topic for push events. |
| Push event | The message GitHub publishes per push to Kafka, which downstream consumers use to enqueue jobs. |
| Producer | The component that publishes events to Kafka (GitHub invested in making this reliable). |
| Broker acknowledgement | Kafka confirming the broker received the produced message; GitHub’s publisher retries until it gets this. |
| Consumer | A process that reads events from Kafka; GitHub uses multiple independent consumers to drive fan-out. |
| Fan-out | Taking one input event and triggering many independent downstream tasks (jobs) from it. |
| Job queue | A queue holding background jobs; different jobs can have different queues and worker pools. |
| Worker pool | A set of worker processes/threads dedicated to running certain job queues; GitHub created dedicated workers for the new pipeline. |
| Feature flag | A runtime switch to control behavior rollout/rollback; here, used consistently per push event. |
| Consistent per-event flagging | A rollout technique where the same push event deterministically routes to old vs new pipeline, preventing double-processing. |
| Observability | Instrumentation (metrics/logs/traces) that lets you see job flow, failures, bottlenecks, and latency. |
| Pull request sync latency | Time from push arrival to PR state reflecting it; GitHub reports a notable decrease. |
| “Fully processed” push | GitHub’s definition: all desired operations for a push completed with no failures. |

## TL;DR (5 bullets max)

- **GitHub used to process pushes with one giant job (`RepositoryPushJob`)** that ran dozens of steps sequentially, making retries, ownership, and latency painful.
- **Retry needs differed wildly** (idempotent DB writes vs time-sensitive webhooks), so retries were mostly avoided and some work simply never happened after failures.
- **They replaced the monolith’s “one job” with an event + fan-out design**: publish one Kafka push event, then independent consumers enqueue many smaller, owned jobs in parallel.
- **This reduced blast radius and implicit dependencies** (e.g., hundreds of millions of daily operations no longer implicitly depended on the `Pushes` MySQL cluster).
- **Reported reliability improved** from **99.897%** fully processed pushes to **99.999%** (worst-case estimate), with better latency and observability.

## 1. Prerequisites — concepts you need first

### 1.1 Event-driven fan-out (from one trigger to many tasks)

**What it is:** A pattern where you emit one “fact” event (e.g., “push happened”) and let many independent consumers react, rather than calling all tasks inline from one place.

**Why it matters here:** GitHub’s core change is replacing one sequential job with “Kafka event → many jobs in parallel,” which is event-driven fan-out.

**How it works (tiny example):** Suppose a push event has ID `E123`. Consumers A/B/C all read `E123` and each enqueues a different job:

- Consumer A → `SyncPullRequestsJob(E123)`
- Consumer B → `DispatchWebhooksJob(E123)`
- Consumer C → `TriggerWorkflowsJob(E123)`

If B is broken, A and C still run. That’s the blast-radius reduction.

### 1.2 Kafka topic, producer acks, and why “retry until ack” matters

**What it is:** Kafka stores events in topics. A producer sends a record; a broker responds with an acknowledgement when it has accepted it (details depend on configuration).

**Why it matters here:** GitHub explicitly invested in a reliable publisher that **retries until broker acknowledgement** so that a push reliably becomes an event that downstream systems can see.

**How it works (tiny example):** If producing `push_event(E123)` fails due to a transient network error, the producer retries:

1. Send record
2. Timeout / error
3. Retry send
4. Receive ack → only then consider the event published

That prevents “push happened but downstream never heard about it.”

### 1.3 Background jobs and per-job retry policies

**What it is:** A background job system runs tasks asynchronously. Each job type typically has its own retry/backoff policy.

**Why it matters here:** GitHub’s old “one job does everything” forced one retry policy across unrelated tasks. Splitting into many jobs lets each job have retry rules that match its task.

**How it works (tiny example):** Two jobs for the same event:

- `WritePushRecordJob(E123)`: retry 10 times over hours (idempotent write).
- `DispatchWebhookJob(E123)`: retry 3 times over minutes, with dedupe to avoid duplicate sends.

These policies conflict if they’re glued into one job.

### 1.4 Idempotency and deduplication as the foundation for safe retries

**What it is:** If you might retry, you need each action to be safe to repeat (idempotent) or you need deduplication.

**Why it matters here:** GitHub’s example contrasts “writing `Push` records can tolerate duplicates” with “webhook dispatch shouldn’t duplicate.” That’s idempotency vs dedupe requirements.

**How it works (tiny example):**

- Idempotent DB write: `INSERT ... ON DUPLICATE KEY UPDATE ...` keyed by `(repo_id, push_sha)`.
- Deduped webhook send: store `(webhook_id, delivery_id)` and don’t send again if it exists.

### 1.5 Consistent per-event feature flagging (deterministic rollout)

**What it is:** A rollout method where the decision “old vs new path” is stable for the same event, so retries or parallel processing don’t accidentally do both.

**Why it matters here:** GitHub says they needed per-event consistency to roll out/roll back without **data loss** or **double processing** between old and new pipelines.

**How it works (tiny example):** Let \(H\) be a hash function. For event `E123`, compute:

- \(bucket = H(E123) \bmod 100\)
- If `bucket < 10`, route to new pipeline (10% rollout), else old

Every time `E123` is seen, the routing stays the same, preventing “half old, half new” on retries.

### 1.6 Observability for pipelines (knowing where work is stuck)

**What it is:** Using metrics/logs/traces to measure throughput, failure rates, and latency at each stage in a pipeline.

**Why it matters here:** GitHub says they invested in observability to monitor the flow of push events across many jobs and detect bottlenecks.

**How it works (tiny example):** Emit metrics per job type:

- `push_jobs_enqueued_total{job="SyncPullRequests"}`
- `push_jobs_failed_total{job="DispatchWebhooks"}`
- `push_job_latency_seconds_bucket{job="TriggerWorkflows"}`

If failures spike for one job type, you isolate the issue quickly (small blast radius + clear dashboard).

## 2. The problem

### Context and requirements

📄 From the source: A GitHub push must update the repo state and also trigger lots of follow-up behaviors (PR sync, webhooks, workflows, config-driven installs, Pages publish, Codespaces config updates, etc.).

🧠 Engineering knowledge: From a product perspective, these follow-ups must be:

- **Correct**: do the right work for the push’s commits/refs.
- **Timely**: user-facing features like PR sync shouldn’t lag by seconds.
- **Reliable**: the platform should not silently skip steps after transient failures.
- **Safe to evolve**: owners should be able to add new push-triggered functionality without surprising side effects.

### Previous architecture

📄 From the source: The Rails monolith enqueued one huge background job: `RepositoryPushJob`. It ran a long sequence of push processing steps in one place.

Here’s the “shape” implied by the source (recreated diagram):

```mermaid
flowchart TD
  P["Push received by GitHub"] --> J["Enqueue `RepositoryPushJob` (monolith)"]
  J --> S1["Step A: Write `Push` records (Pushes MySQL cluster)"]
  S1 --> S2["Step B: Synchronize pull requests"]
  S2 --> S3["Step C: Dispatch push webhooks"]
  S3 --> S4["Step D: Trigger workflows"]
  S4 --> S5["Step E: Update app/config-driven behavior (Dependabot, Pages, Codespaces, ...)"]
  S5 --> S6["... 60+ total operations ..."]
```

### Why it broke

📄 From the source: **Retry was broken by design.** Retrying `RepositoryPushJob` meant rerunning from the beginning, which is inappropriate for a mixed bag of tasks:

- Some tasks should retry a lot (idempotent database writes).
- Some tasks should retry briefly or not at all (time-sensitive webhooks; avoid duplicates).

📄 From the source: Because a single job couldn’t satisfy all retry needs, GitHub avoided retries and instead caught errors so the job could limp along. But then many steps weren’t retried and sometimes never happened, which is worse than “slow but consistent.”

📄 From the source: **Coupling increased blast radius.** Early steps that weren’t fully error-rescued became prerequisites for everything after them. The source’s concrete example is the `Pushes` MySQL cluster: if it errored, PR sync could fail even though PR sync doesn’t need that cluster intrinsically.

📄 From the source: **Latency got worse.** The sequential chain forced unrelated tasks to wait behind each other, adding “a second or more” of unnecessary latency for user-facing tasks like PR synchronization.

## 3. The solution at a glance

📄 From the source: The new architecture is: **one Kafka push event → many independent consumers → many isolated background jobs in parallel**.

Recreated high-level architecture:

```mermaid
flowchart LR
  G["GitHub receives push"] --> M["Rails monolith (push handler)"]
  M --> K["Kafka topic: `push_events` (new)"]

  K --> C1["Consumer: PR sync enqueuer"]
  K --> C2["Consumer: Webhook enqueuer"]
  K --> C3["Consumer: Workflow enqueuer"]
  K --> C4["Consumer: Config/app enqueuer"]
  K --> Cn["... many more consumers ..."]

  C1 --> Q1["Job queue: PR sync jobs"]
  C2 --> Q2["Job queue: Webhook jobs"]
  C3 --> Q3["Job queue: Workflow jobs"]
  C4 --> Q4["Job queue: Config/app jobs"]

  Q1 --> W["Dedicated worker pool(s)"]
  Q2 --> W
  Q3 --> W
  Q4 --> W
```

One-paragraph explanation: instead of encoding “everything to do after a push” into one giant job, GitHub publishes a single event per push to Kafka, then uses multiple independent consumers to enqueue smaller jobs. Each smaller job has a clear owner and retry policy tailored to its task, and jobs run in parallel on dedicated workers—reducing coupling, improving latency, and making failures isolated and observable.

## 4. How it works — step by step

We’ll trace one concrete running example end-to-end:

💭 Assumption / hypothetical: A developer pushes two commits to `octo-org/widgets` on branch `main`, moving `refs/heads/main` from `a1b2c3` to `d4e5f6`. There is an open PR from `feature-x` into `main` that must be re-synced, and the repo has one push webhook and one Actions workflow configured on `push`.

### 4.1 Numbered flow

1. 📄 From the source: GitHub receives the push and the monolith is notified.
2. 📄 From the source: The monolith publishes one event to a Kafka topic for that push.
3. 📄 From the source: An internal system runs **independent consumers** that read the push event and enqueue background jobs.
4. 📄 From the source: Each coherent group of push processing logic runs in its own job/queue with an owner and retry policy that matches its needs.
5. 📄 From the source: Jobs run in parallel in worker pools dedicated to these new push-processing queues.
6. 📄 From the source: Observability tracks event flow and job health, helping detect bottlenecks or failures quickly.

### 4.2 Sequence diagram (conceptual)

```mermaid
sequenceDiagram
  participant Dev as Developer
  participant Git as GitHub Git endpoint
  participant Monolith as Rails monolith
  participant Kafka as Kafka: push_events
  participant EnqPR as Consumer: PR sync
  participant EnqWH as Consumer: Webhooks
  participant EnqWF as Consumer: Workflows
  participant QPR as Queue: PR sync
  participant QWH as Queue: Webhooks
  participant QWF as Queue: Workflows
  participant Wkr as Workers

  Dev->>Git: git push main (a1b2c3 -> d4e5f6)
  Git->>Monolith: notify push received
  Monolith->>Kafka: produce push_event(repo, ref, before, after)
  Kafka-->>Monolith: broker ack

  Kafka-->>EnqPR: deliver push_event
  EnqPR->>QPR: enqueue SyncPullRequestsJob

  Kafka-->>EnqWH: deliver push_event
  EnqWH->>QWH: enqueue DispatchWebhooksJob

  Kafka-->>EnqWF: deliver push_event
  EnqWF->>QWF: enqueue TriggerWorkflowsJob

  Wkr->>QPR: pull SyncPullRequestsJob
  Wkr->>QWH: pull DispatchWebhooksJob
  Wkr->>QWF: pull TriggerWorkflowsJob
```

🧠 Engineering knowledge: The crucial behavioral change is that the PR sync, webhook dispatch, and workflow trigger no longer sit behind each other in one sequential job. They can start as soon as their own job is enqueued and a worker is available.

## 5. Deep dive — internals

### 5.1 Why one giant job makes retries “mutually incompatible”

In simple terms: **when unrelated tasks share one retry boundary, you either retry too much (causing duplicates) or not enough (causing missed work).**

📄 From the source: GitHub explicitly contrasts two tasks:

- Writing `Push` records (tolerates duplicates, can be retried later).
- Sending push webhooks (time-sensitive, duplicates undesirable).

Here’s a concrete worked example of why “retry the whole job” is wrong:

| Sub-task inside a big job | If it fails once… | What you want | What “retry whole job” does |
|---|---|---|---|
| Write `Push` record | transient DB error | retry many times; safe if duplicated | redoes everything before/after too |
| Dispatch webhook | downstream endpoint timeout | retry briefly; avoid duplicate delivery | redoes webhook step again if earlier step fails later |

🧠 Engineering knowledge: When a single job contains both types of tasks, the system usually ends up doing one of these anti-patterns:

- **Disable retries** (then some pushes are not fully processed).
- **Catch exceptions broadly** (“rescue all errors”), so the job “succeeds” while silently skipping broken steps.

Both reduce correctness.

### 5.2 Old pipeline coupling and implicit dependencies (“blast radius”)

In simple terms: **sequential execution creates “dependency edges” that don’t exist in the business logic.**

📄 From the source: The `Pushes` MySQL write happened early in `RepositoryPushJob`. Later steps (including PR sync) implicitly depended on that write and/or the cluster being healthy.

We can visualize the *accidental dependency*:

```mermaid
flowchart TD
  A["PR sync logic (should not need Pushes DB)"] -->|"implicit dependency due to sequential job"| B["Pushes MySQL cluster health"]
```

🧠 Engineering knowledge: This is one of the main reasons teams move from “one orchestrator job” to “event + independent consumers.” The dependency graph becomes explicit: only tasks that genuinely require the `Pushes` DB talk to it.

### 5.3 The new Kafka push event: what must be in it (conceptually)

In simple terms: **the event needs enough identity to let downstream jobs find the push and do idempotent/deduped work.**

📄 From the source: The post does not list an exact schema. We can still reason about the minimum fields needed.

💭 Assumption / hypothetical: A push event schema might look like:

```json
{
  "event_id": "E123",
  "repo_id": 42,
  "ref": "refs/heads/main",
  "before": "a1b2c3",
  "after": "d4e5f6",
  "pushed_at": "2026-11-29T12:00:00Z"
}
```

🧠 Engineering knowledge: Why these fields matter:

- `event_id` enables dedupe (e.g., store “webhook delivered for E123”).
- `repo_id + ref + before + after` lets consumers compute diffs / decide what PRs or workflows are relevant.
- `pushed_at` helps enforce “don’t retry this after a certain time window.”

### 5.4 Reliable publishing: “retry until broker acknowledgement”

In simple terms: **the fan-out pipeline only works if every push reliably becomes an event; otherwise, downstream jobs never run.**

📄 From the source: GitHub built a reliable publisher that would “retry until broker acknowledgement.”

🧠 Engineering knowledge: A common failure mode in event-driven systems is “accepted upstream, lost between services.” For example:

- The push is accepted.
- The app tries to publish the push event.
- The network flakes; the app crashes; the publish never succeeds.

If there’s no durable handoff, the push’s downstream processing is skipped.

🧠 Engineering knowledge: Typical implementation strategies (not stated by GitHub, so treat as patterns) include:

- Retrying the Kafka produce call until ack (as GitHub states).
- Using a durable outbox table (transactionally writing “event to publish” alongside state changes) and a publisher that drains it.

We won’t assume GitHub uses an outbox; the blog only states the “retry until ack” property.

### 5.5 Consumers that enqueue jobs: why “independent” matters

In simple terms: **independent consumers let each task fail, scale, and deploy separately without blocking other tasks.**

📄 From the source: GitHub uses an internal system that “facilitates enqueueing background jobs in response to Kafka events via independent consumers.”

🧠 Engineering knowledge: “Independent” has three practical effects:

1. **Failure isolation:** If the webhook consumer is broken, the PR sync consumer still reads and enqueues.
2. **Independent throughput tuning:** You can increase concurrency only for heavy job types.
3. **Deployment safety:** You can ship changes for one consumer/job without redeploying a mega-job containing everyone’s code.

### 5.6 Job decomposition: grouping by owner and by “retry-ability”

In simple terms: **break work into units where one team owns it and where one retry policy makes sense.**

📄 From the source: GitHub grouped tasks “by owning service and/or logical relationships,” including order dependency and retry-ability, then moved each group into a new background job with clear owner and appropriate retry config.

Here’s a conceptual grouping table (illustrative, not claiming GitHub’s exact job names):

| Group | Examples of tasks | Retry shape (why) |
|---|---|---|
| PR synchronization | Update PR diffs/commit lists | retry more, but with idempotent updates |
| Webhook dispatch | push webhooks | retry briefly; strict dedupe; stop after time window |
| Workflow triggers | Actions/workflow runs | retry a bit; ensure “exactly-once” semantics where possible via IDs |
| Config-driven app behavior | Dependabot, Pages, Codespaces config updates | retry moderate; may be safe to re-run if idempotent |

🧠 Engineering knowledge: This decomposition is as much about *organizational scaling* as technical scaling. If 20+ services own push-triggered logic, forcing them all into one `RepositoryPushJob` makes every change risky and cross-team.

### 5.7 Dedicated worker pools and queue isolation

In simple terms: **fan-out creates many more jobs, so you need capacity planning and isolation so these jobs don’t starve or get starved.**

📄 From the source: GitHub “set up a dedicated pool of job workers to handle the new job queues” needed for fan-out.

🧠 Engineering knowledge: In a shared worker system, a new flood of push-triggered jobs could:

- consume worker slots and slow other unrelated background work, or
- be throttled behind other work and negate latency wins.

Dedicated pools/queues let you enforce a budget for push processing.

Here’s the operational difference, visualized:

```mermaid
flowchart LR
  subgraph Shared["Shared workers (no isolation)"]
    Qpush1["Queue: push jobs"] --> Wshared["Worker pool (shared)"]
    Qother1["Queue: other background jobs"] --> Wshared
    Storm["Push storm"] --> Qpush1
    Wshared --> SlowOther["Other jobs slow down"]
  end

  subgraph Dedicated["Dedicated push workers (isolation)"]
    Qpush2["Queue: push jobs"] --> Wpush["Worker pool (push-only)"]
    Qother2["Queue: other background jobs"] --> Wother["Worker pool (other)"]
    Storm --> Qpush2
    Wother --> StableOther["Other jobs stay stable"]
  end
```

💭 Assumption / hypothetical (tiny numbers): If you have 100 worker slots total and a push burst enqueues 10,000 push jobs, a shared pool can effectively allocate “almost all slots” to push jobs until the backlog drains. With dedicated pools (e.g., 60 push-only + 40 other-only), you cap the impact: push backlog grows, but other queues still make progress.

### 5.8 Consistent per-event feature flags: avoiding double-processing during rollout

In simple terms: **rollouts are dangerous when both “old” and “new” pipelines exist; you must avoid running both for the same push.**

📄 From the source: GitHub built consistent per-event feature flagging so they could gradually roll out/roll back without data loss or double processing “between the old and new pipelines.”

🧠 Engineering knowledge: The danger looks like this:

```mermaid
flowchart TD
  E["Push event E123"] --> O["Old pipeline runs"]
  E --> N["New pipeline runs"]
  O --> D["Duplicate side effects (double webhook, double PR updates, etc.)"]
  N --> D
```

🧠 Engineering knowledge: Deterministic routing (hashing event ID) prevents this by making “old vs new” a stable property of the event.

### 5.9 Observability: making parallel pipelines debuggable

In simple terms: **parallelism improves latency, but without observability it becomes “too many moving parts” to debug.**

📄 From the source: GitHub says smaller jobs provide a clearer picture and allowed “much more finely scoped” monitoring.

🧠 Engineering knowledge: A practical observability model for this design is:

- A “push event” trace/span that links to child spans per job.
- Per-job dashboards: enqueue rate, run rate, success %, retry count, latency percentiles.
- Lag monitoring: if consumers fall behind, you see it as Kafka lag and/or queue backlog.

Worked example: what you’d want to see for one push event `E123`:

```mermaid
flowchart TD
  E["Trace root span: push_event E123"] --> PR["Span: SyncPullRequestsJob (ok, 120ms)"]
  E --> WH["Span: DispatchWebhooksJob (retrying, 2/3)"]
  E --> WF["Span: TriggerWorkflowsJob (ok, 400ms)"]
  E --> CFG["Span: ConfigAppJob (skipped or ok)"]
```

And a minimal “job health” table (illustrative numbers):

| Job type | Success rate (5m) | p95 runtime | Retries/job | Queue depth |
|---|---:|---:|---:|---:|
| SyncPullRequests | 99.99% | 800ms | 0.02 | 120 |
| DispatchWebhooks | 99.5% | 2.5s | 0.8 | 9,000 |
| TriggerWorkflows | 99.9% | 3.0s | 0.1 | 600 |

If `DispatchWebhooks` suddenly shows high retries + rising depth while others are healthy, you’ve isolated the bottleneck to one concern (exactly the “smaller blast radius + clearer picture” outcome the blog describes).

## 6. Scaling & performance math

📄 From the source: Scale numbers:

- **500 million pushes** in the last **30 days**.
- **8.5 million users** in that period.
- **~300 million push processing operations per day** in the new pipeline.

Let’s translate this into daily rates.

### 6.1 Push volume per day

📄 From the source: 500M pushes / 30 days.

💭 Assumption / hypothetical: Treat “30 days” as exactly 30.

\[
\text{pushes/day} \approx 500{,}000{,}000 / 30 \approx 16{,}666{,}667
\]

So roughly **16.7M pushes/day**.

### 6.2 How many downstream operations per push?

📄 From the source: ~300M push processing operations/day in the new pipeline.

\[
\text{ops per push} \approx 300{,}000{,}000 / 16{,}666{,}667 \approx 18
\]

So on average, **~18 operations per push** (very rough; it’s an average across many repos and configs).

🧠 Engineering knowledge: This is exactly why sequential execution hurts. If you have ~18 downstream tasks, even small per-task latency adds up, and any shared dependency inflates blast radius.

### 6.3 Reliability improvement: what the percentages mean in “missed pushes/day”

📄 From the source:

- Old: **99.897%** fully processed pushes.
- New: **99.999%** fully processed pushes (worst-case estimate).

Compute “not fully processed” pushes/day using the ~16.7M pushes/day estimate.

Old failure rate:
\[
1 - 0.99897 = 0.00103
\]
\[
16.7M \times 0.00103 \approx 17{,}200 \text{ pushes/day not fully processed}
\]

New failure rate:
\[
1 - 0.99999 = 0.00001
\]
\[
16.7M \times 0.00001 \approx 167 \text{ pushes/day not fully processed}
\]

🧠 Engineering knowledge: Even if the exact pushes/day varies, the order-of-magnitude change is the key: moving from ~\(10^{-3}\) to ~\(10^{-5}\) failure fraction is a **~100× reduction** in incomplete pushes.

### 6.4 The real bottleneck this design attacks

📄 From the source: The bottlenecks were:

- sequential latency (“a second or more” extra for user-facing tasks),
- coupled failures via implicit dependencies (like `Pushes` MySQL),
- inability to retry safely.

🧠 Engineering knowledge: The new design targets the bottleneck of “one shared critical path” by turning it into many smaller critical paths, each with:

- its own retry policy,
- its own dependency set,
- its own capacity allocation (dedicated workers),
- its own monitoring.

### 6.5 What changes at 10× / 100× scale?

🧠 Engineering knowledge:

- At **10× pushes**, a sequential mega-job becomes catastrophically backlogged because every push must traverse the same long chain. Parallel fan-out can scale by adding consumers/workers per hot job type.
- At **100× pushes**, the primary challenge becomes *hot spots* (e.g., high-traffic repos) and downstream dependency limits. Independent jobs make it possible to throttle or shed non-critical work without blocking critical work like PR sync.

💭 Assumption / hypothetical: A common next step at very high scale is to introduce priority classes (critical vs best-effort push tasks) so “user-facing correctness” stays fast even during bursts.

## 7. Design decisions & alternatives

### 7.1 Why “Kafka event + fan-out jobs” vs “one orchestrator job”

📄 From the source: GitHub wanted isolation, parallelism, correct retries, better ownership, and observability.

Comparison table:

| Approach | Pros | Cons | When to choose |
|---|---|---|---|
| One giant job (`RepositoryPushJob`) | Simple mental model; one place to look | Coupled failures; incompatible retries; long latency tail; poor ownership boundaries | Only when downstream work is tiny, uniform, and owned by one team |
| Kafka event + independent consumers + many jobs (GitHub’s approach) | Isolation; parallelism; per-task retries; clearer ownership; better observability | More moving parts; needs capacity planning; needs rollout controls to avoid duplicates | When many teams own work; tasks have different retry/latency needs; reliability matters |
| Direct synchronous fan-out from push handler | Lowest latency for some tasks | Push path becomes slow/fragile; timeouts; retries duplicate side effects | Only for strictly necessary, fast, idempotent tasks |
| “Single orchestrator + sub-jobs” (parent job enqueues children) | Easier tracing and ordering | Still couples initial enqueue to orchestrator; orchestrator failures can block fan-out | Works when you want one coordinator but still parallelize work |

🧠 Engineering knowledge: GitHub’s choice makes sense because the work is large (60+ tasks), multi-owned (20 services), and has conflicting retry semantics. An event backbone decouples producers and consumers cleanly.

### 7.2 Ordering and dependency management

📄 From the source: GitHub grouped tasks partly by “order dependency.”

🧠 Engineering knowledge: A subtle design decision in fan-out systems is deciding what *must* be ordered vs what can run independently. Options include:

- encode dependencies by having one job enqueue another (explicit edge),
- have consumers wait for a prerequisite signal (more complex),
- or accept eventual consistency if tasks are truly independent.

Because the blog doesn’t specify, we won’t assume GitHub’s exact method—only that they considered ordering in their groupings.

## 8. Failure scenarios & operations

Failure-mode table (mixing what the source implies + standard operational responses):

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| Kafka publish fails before ack | Producer error logs, publish failure metric | Downstream jobs never run for that push | Retry until broker ack (📄 from source); alert on sustained failures | Reliable publisher; redundancy; backpressure handling |
| Kafka consumer lag/backlog | Kafka lag metrics; enqueue rate drops | Push processing latency increases | Scale consumers/workers; investigate hot partitions | Capacity planning; per-consumer autoscaling |
| One job type is buggy (e.g., webhook job) | Per-job error rate spikes | Only that concern fails (reduced blast radius) | Roll back that job; retry within policy | Isolated ownership; canary deploys |
| `Pushes` MySQL cluster degraded | DB health metrics, error logs | Only jobs needing that DB should fail (📄 goal from source) | Fail fast + retry later for idempotent writes | Remove implicit dependency; isolate jobs |
| Duplicate side effects during rollout | Increased duplicate webhook deliveries or double updates | User-visible duplicates | Use consistent per-event flagging (📄 from source); add dedupe keys | Deterministic routing + idempotency |
| Worker pool exhaustion | Queue depth grows; job latency p95 rises | Some tasks delayed | Add workers; prioritize critical queues | Dedicated worker pools (📄 from source); queue prioritization |
| “Rescued” errors hide failures | Low error rate but missing downstream effects | Silent data correctness issues | Stop rescuing-all; surface failures + retry appropriately | Smaller jobs with clear semantics (📄 from source) |

## 9. Critical evaluation

### Strengths

- **Correct retry boundaries:** Each job gets retry rules that fit its side effects (📄 from source).
- **Reduced coupling:** Removes accidental dependency edges like “PR sync depends on Pushes DB” (📄 from source).
- **Parallelism improves latency:** Independent jobs can start immediately (📄 from source).
- **Operational clarity:** Smaller components are easier to monitor and own (📄 from source).

### Weaknesses / hidden assumptions

- 🧠 Engineering knowledge: **At-least-once delivery is the default reality.** Kafka + job queues typically mean duplicates can happen, so dedupe/idempotency must be engineered carefully per task.
- 🧠 Engineering knowledge: **Event schema stability becomes critical.** Once many consumers depend on the push event, versioning and backwards compatibility matter.
- 🧠 Engineering knowledge: **Fan-out can amplify load.** A single push can enqueue many jobs; a burst of pushes becomes a burst of jobs. That’s why dedicated worker pools matter (and might still need admission control).

### Potential improvements (generic patterns)

💭 Assumption / hypothetical:

- Add explicit “critical vs best-effort” classes so PR sync remains fast during incident mitigation.
- Use systematic dedupe keys for every external side effect (webhooks, workflow triggers).
- Provide a unified per-push trace view (“push processing DAG”) for debugging complex cases.

## 10. Interview angle (Staff / Principal)

### How to present this design in an interview

Frame it as: “We refactored a monolithic sequential background job into an event-driven fan-out pipeline to fix reliability, latency, and ownership at scale.”

Hit these points in order:

- **Problem:** One job doing 60+ concerns across 20 services caused retry conflicts, big blast radius, and latency.
- **Constraints:** Must not lose push processing; must avoid double-processing during rollout; must improve observability.
- **Solution:** Kafka push event + independent consumers + many smaller jobs with tuned retries + dedicated worker pools + consistent per-event feature flags.
- **Outcomes:** Less coupling; fewer implicit dependencies; better reliability and latency; clearer ownership.

### Follow-up questions (with model answers)

1) **Q: Why not just split `RepositoryPushJob` into smaller sequential steps inside one job?**  
<details><summary>Answer</summary>
Because you’d still share a single retry boundary and a single failure domain. The core issue is that tasks have incompatible retry/latency semantics and shouldn’t be forced to succeed/fail together. Independent jobs let you retry the right thing without redoing unrelated side effects.
</details>

2) **Q: How do you prevent duplicates when you have Kafka + retries + job queues?**  
<details><summary>Answer</summary>
Assume at-least-once delivery. For each side effect, implement idempotency or deduplication keyed by a stable event/job identifier (e.g., push event ID). Also use deterministic routing during rollout so a given event only uses one pipeline path.
</details>

3) **Q: What makes “consistent per-event feature flagging” important?**  
<details><summary>Answer</summary>
During migration you may have both old and new pipelines live. If an event sometimes goes old and sometimes new (due to retries, race conditions, or partial rollout), you risk double-processing or missing work. Deterministic per-event routing guarantees stability and makes rollback safe.
</details>

4) **Q: Where does latency improvement come from if everything is still async?**  
<details><summary>Answer</summary>
In the old system, tasks were serialized: PR sync might wait behind unrelated steps. In the fan-out system, PR sync starts as soon as its own job is enqueued and a worker is available, independent of webhooks/workflows/config tasks.
</details>

5) **Q: What are the new operational risks introduced by fan-out?**  
<details><summary>Answer</summary>
More components to monitor, potential job storms during bursts, consumer lag/backpressure, and the need for event schema compatibility. Dedicated worker pools, observability, and clear ownership help manage this.
</details>

### Common mistakes

- Treating Kafka as “exactly once” by default and skipping dedupe.
- Not isolating worker capacity, causing push jobs to starve or to starve other jobs.
- Rolling out without deterministic routing, causing double-processing.
- Splitting jobs without considering ordering dependencies, creating subtle consistency bugs.

## 11. Key insights & reusable patterns

- **Right-size retry boundaries:** One job should contain tasks that share a retry policy; otherwise split them.
- **Use events to decouple ownership:** A stable event backbone lets many teams attach behavior safely.
- **Design for isolation:** Independent consumers + separate queues reduce blast radius.
- **Rollouts must be deterministic:** Per-event routing avoids migration-time correctness hazards.
- **Observability is not optional:** Fan-out needs per-stage metrics to be operable.

## 12. Common misconceptions

- **“Parallel jobs always reduce total compute.”** Parallelism reduces *critical-path latency* but often increases total scheduling overhead; you still need capacity planning.
- **“If we catch all errors, we’ll be more reliable.”** Broad error rescue can hide failure and prevent retry, reducing correctness.
- **“Moving to Kafka automatically fixes reliability.”** It helps decouple, but you still need reliable publishing and per-task idempotency/dedupe.

## 13. Revision cheat sheet

- **Old design:** push → enqueue one `RepositoryPushJob` → 60+ tasks sequentially → shared failure domain, shared retry boundary.
- **Key problems:** incompatible retries, swallowed errors, implicit dependencies (e.g., `Pushes` DB), latency tail.
- **New design:** push → publish Kafka push event → independent consumers → many owned jobs in parallel.
- **Key investments:** reliable publish with broker ack retries, dedicated workers/queues, observability, deterministic per-event feature flags.
- **Results:** smaller blast radius, fewer implicit deps, better latency, better ownership, 99.897% → 99.999% fully processed pushes.

## 14. Self-test questions

1) Why is “retry the whole job” inappropriate when one job contains both DB writes and webhook dispatch?  
<details><summary>Answer</summary>
Because DB writes may be safe and useful to retry much later, while webhook dispatch is time-sensitive and duplicates are harmful. A single retry policy can’t satisfy both, so you either over-retry (duplicates) or under-retry (missed work).
</details>

2) In the old design, how can an early DB failure break unrelated downstream tasks?  
<details><summary>Answer</summary>
Because sequential execution creates implicit dependencies: if step 1 fails and aborts the job (or is not fully error-rescued), steps 2..N never run even if they don’t require that DB.
</details>

3) What does “reliable publisher retries until broker acknowledgement” protect against?  
<details><summary>Answer</summary>
It prevents losing the event due to transient failures between the monolith and Kafka. Without this, a push could be accepted but the downstream fan-out never occurs.
</details>

4) How does fan-out reduce blast radius?  
<details><summary>Answer</summary>
Each concern runs in its own consumer/job. Failures in one job type don’t prevent other jobs from being enqueued and executed.
</details>

5) Why is consistent per-event feature flagging important for migrations?  
<details><summary>Answer</summary>
It ensures the same push event deterministically routes to either old or new pipeline, preventing double-processing (both paths run) or missed work (neither path runs reliably).
</details>

6) Using the source’s numbers, roughly how many pushes/day might not be fully processed in the old system vs the new system?  
<details><summary>Answer</summary>
Using ~16.7M pushes/day: old at 99.897% fully processed means ~17k/day not fully processed; new at 99.999% means ~167/day not fully processed (worst-case estimate).
</details>

## ✅ Source coverage map

| Source section / point | What it says (1 line) | Where covered in this note |
|---|---|---|
| Title | GitHub improved push processing | 📰 intro; throughout |
| Intro | Push triggers many more things than updating refs | 📰 opening paragraphs |
| Examples list | PR sync, webhooks, workflows, app installs, Pages, Codespaces, etc. | 📰 first section; Keywords rows |
| Fact: breadth | 60+ pieces of logic owned by ~20 services respond to push | 📰 plain-English; Problem context |
| Problem heading | Old push processing was one enormous background job | §2 Previous architecture |
| Job name | `RepositoryPushJob` housed all push processing logic | 📰; Keywords; §2 diagram |
| Old shape diagram (described) | One thing after another in long sequential series | §2 diagram + explanation |
| Issue 1 | Job was huge and hard to retry | 📰; §5.1 |
| Example: Push records | Writing `Push` records is retryable and duplicate-tolerant | 📰; §5.1; Prereq idempotency |
| Example: webhooks | Webhook dispatch time-sensitive, duplicates undesirable | 📰; §5.1; Prereq idempotency |
| Retry reality | Most steps never retried; retries of job avoided | 📰; §5.1 |
| Error handling | Many steps rescued all errors to avoid killing whole job | 📰; §5.1; Failure table |
| Coupling issue | Tight coupling created huge blast radius | 📰; §2 Why it broke |
| Early-step fragility | Some early work didn’t rescue errors historically | 📰; §2 Why it broke |
| Implicit dependency example | Pushes MySQL write early made later steps depend on Pushes cluster | 📰; §2; §5.2 |
| Incident example | Pushes DB errors prevented PR sync even though PR sync doesn’t need it | 📰; §5.2 |
| Latency issue | Long sequential chain added a second+ latency for user-facing tasks including PR sync | 📰; §2; §6 bottleneck |
| Solution approach bullet 1 | Add Kafka topic + publish event per push | 📰; §3 diagram; §4 flow |
| Solution approach bullet 2 | Group tasks by service/logical relations (ordering, retry-ability) | 📰; §5.6; §7.2 |
| Solution approach bullet 3 | New background jobs with clear owner + retry config | 📰; §5.6; Prereq retries |
| Solution approach bullet 4 | Enqueue jobs per Kafka event via independent consumers | 📰; §3; §5.5 |
| Investment: publisher | Reliable publisher retries until broker ack | 📰; §5.4; Prereq Kafka acks |
| Investment: workers | Dedicated worker pool for new queues | 📰; §5.7 |
| Investment: observability | Monitor flow and detect bottlenecks | 📰; §5.9; Failure table |
| Investment: feature flags | Consistent per-event feature flags for safe rollout/rollback | 📰; §5.8; Prereq feature flags |
| New shape diagram (described) | Push → Kafka event → fan-out to isolated jobs | §3 architecture diagram |
| Result: blast radius | Issues in one logic chunk don’t take down others | 📰 Results; §9 strengths |
| Result: fewer implicit deps | ~300M ops/day no longer implicitly depend on Pushes MySQL | 📰 Results; §6 math |
| Result: better ownership | Ownership distributed from one team to 15+ service owners | 📰 Results; §5.6 |
| Result: lower latency | Parallel jobs improve latency; PR sync notably decreased | 📰 Results; §6 bottleneck |
| Result: observability | Smaller jobs allow more finely scoped monitoring | 📰 Results; §5.9 |
| Result: reliability | More retryable; 99.897% → 99.999% fully processed pushes | 📰 Results; §6.3 |
| Conclusion | Push is fundamental; improvements support reliability/efficiency long-term | 📰 Conclusion; §11 |
| Footnote scale | 500M pushes/30 days from 8.5M users | 📰; §6.1 |

## References

- GitHub Engineering Blog — “How we improved push processing on GitHub” (Will Haltom, June 11 2024, updated July 23 2024): `https://github.blog/engineering/architecture-optimization/how-we-improved-push-processing-on-github/`
