# Hashnode’s Event-Driven Architecture (EDA) on AWS — Explained

> **Source:** [Building an Event-Driven Architecture at Hashnode (Part 1)](https://engineering.hashnode.com/building-an-event-driven-architecture-at-hashnode) · [How to Build Event-Driven Architecture on AWS? (Part 2)](https://engineering.hashnode.com/how-to-build-event-driven-architecture-on-aws) · [Introducing Amazon EventBridge (Part 3)](https://engineering.hashnode.com/aws-eventbridge-intro) · Hashnode · Aug 15, 2022 → Dec 14, 2022
> **Concept:** 04-streaming-cdc-and-queues
> **Related sources used:** none
> **Access notes:** `engineering.hashnode.com` was returning HTTP 500s when collected, so the full texts were read from locally saved Internet Archive snapshots (`sources/cache/hashnode-eda-part-{1,2,3}.md`). Images from the posts were not captured, so diagrams below are recreated from the text. The series index page `https://engineering.hashnode.com/series/eda` was not fetched in this workflow (no web tools). Part 3 lists planned follow-ups not included in the 3-part series: failures & retries, Middy+ZOD validation, integration tests (not covered here).
> **Reading time:** ~55 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

Hashnode’s engineering blog series is about migrating from a tightly coupled “do everything in the API endpoint” approach to a **serverless event-driven architecture** on AWS.

The running story is: **a user publishes a post**. That one action can trigger many optional “side effects”, like generating an audio version, backing up to GitHub, sending newsletters, recording activity, or updating recommendation-like features (“article circles”).

### 📰 Part 1 — What EDA is, and why Hashnode wants it

📄 From the source: Hashnode introduces **Event-Driven Architecture (EDA)** as a way to **decouple services** by introducing an **event** (a JSON-like object) that gets sent to an **orchestrator** (an event bus), which then routes the event to multiple consumers.

📄 From the source: They show a simplified example event for “post publishing” (fields like `uuid`, `publication`, `postId`, flags like `hasScheduledDate`, and whether it’s a team publication).

📄 From the source: They define four “main components” for the *event bus model*:
- **Event producer**: the system that emits the event (example: a REST API)
- **Event routers**: the orchestration layer (event bus + routing)
- **Event consumers**: services that do the work
- **Event**: the payload consumers react to

📄 From the source: They argue Hashnode needs EDA for three main reasons:

- **Performance & background tasks**: Keep the user-facing endpoint fast. Publishing a post should not block on optional tasks like GitHub backup, badge assignment, or newsletters. EDA allows those tasks to run **asynchronously** (in the background) while the “publish post” action completes.

- **Decoupling**: In Hashnode’s current state, the API needs to know *which* services to call and *when*, which becomes hard as features grow and error handling/retries become complex. With EDA, the API emits a generic event like `postPublished`, and each consumer decides if it cares based on event attributes (for example, whether GitHub backup is enabled).

- **Scalability of engineering**: Their “scalability” focus is not only users, but the internal platform: enable more developers/teams to ship independently. They summarize it as: **Low coupling → more devs → better developer experience → more shipped**. They also note tradeoffs: you need to be able to trace what happens across many systems.

📄 From the source: Hashnode’s “current architecture” is a JavaScript **Express** server running on a VM. They already do something event-ish, but it’s **coupled**: the API emits an Express event (Node.js event emitter), and a global listener runs business logic and checks flags inside the consumer handler.

📄 From the source: Their desired end state is: the API emits a predefined event type like `PostPublishedEvent` and tells an event bus “a post with ID 123 was published”, and then everything else happens via the bus and independent consumers.

📄 From the source: They preview the stack for the next posts: **Amazon EventBridge**, **AWS Lambda**, **Amazon SQS**.

### 📰 Part 2 — Three AWS patterns: SQS, SNS fanout, EventBridge

📄 From the source: Part 2 compares three common ways to build EDA-like systems on AWS:
- **SQS message queues** (point-to-point, async)
- **SNS topics** (fanout publish/subscribe)
- **EventBridge** (event bus model with rules and targets)

📄 From the source: They start by restating the goal: **decouple producer and consumers**. Without EDA, the `createPost` endpoint must contain routing logic (“call GitHub backup only if enabled”) and complicated retry/error-handling logic as the number of integrations grows.

📄 From the source: **SQS (point-to-point)**:
- Producer sends a message to a queue.
- A consumer (often a Lambda) polls and processes messages.
- They recommend “one queue per service” (GitHub backup, audio generation, newsletter) to make retries and error handling manageable.
  - **Pros**: reduces temporal coupling, and if the consumer fails the message remains and can be retried.
  - **Cons**: producer is coupled again because it must know which queue to send to (and when), and “one queue per service” becomes unscalable as you add features.

📄 From the source: **SNS (fanout publish/subscribe)**:
- Producer publishes once to a topic.
- SNS pushes the message to many subscribers (Lambda, SQS, Firehose, etc).
  - **Pros**: producer doesn’t need to know consumers, and subscribers can be diverse, and consumers can easily subscribe/unsubscribe.
  - **Cons**: for Hashnode, missing key features:
    - **Filtering/routing based on message body**: they want configuration-based routing, not “invoke every consumer and have each parse-and-check the payload”.
    - **Archive & replay**: SNS doesn’t provide an in-built archive/replay feature comparable to EventBridge.

📄 From the source: **EventBridge (event bus model)**:
- Producer publishes events to an event bus.
- **Rules** match events (by event pattern) and route to **targets**.
  - **Pros**: body-based routing via patterns, in-built archive & replay, flexibility (Lambda for simple tasks, SQS in between when retry/error handling is harder), and many SaaS integrations (MongoDB, Auth0, Zendesk).
  - **Cons**:
    - **5 targets per rule** limit. They argue this is usually not an issue because you typically model “one rule per consumer”, often yielding one target per rule.
    - **Latency**: EventBridge is typically higher latency than SNS. They state EventBridge latency is “about half a second” while SNS is often “below 30 ms”.

📄 From the source: Hashnode’s decision: they iterated:
- started with no EDA
- then message queues helped performance/background tasks but coupling remained
- then moved to EventBridge to reduce routing code, moving routing logic into configuration and avoiding database lookups when event data already contains what you need for routing.

📄 From the source: They say Part 3 will be an introduction to EventBridge.

### 📰 Part 3 — EventBridge basics: bus, rules, targets, patterns, archive/replay

📄 From the source: EventBridge is AWS’s serverless event routing service (launched 2019), formerly CloudWatch Events. Each AWS account has a **default event bus** which receives AWS service events (ECS/EC2/Lambda examples). You can also create **custom buses** for your own events. Partner integrations can create their own custom buses.

📄 From the source: Core components:
- **Event bus**: where producers send events.
- **Rule**: belongs to a bus; defines an **event pattern**; matches JSON fields across the message body; forwards matches to targets.
- **Target**: subscriber of a rule. Common targets include Lambda, SNS, SQS, Step Functions, API Destinations.

📄 From the source: They give examples of event pattern matching capabilities (match `null`, match empty, match equals). They show a concrete rule for their `postPublished` example: match `detail-type`, `source`, and a nested boolean flag like `detail.data.publication.audioBlogEnabled: [true]`.

📄 From the source: They introduce:
- **Cron jobs**: EventBridge can trigger targets on a schedule (rate or cron expression). They say cron jobs “live on the default event bus”.
- **Archive & replay**: archive all events sent to a bus; replay a time window onto a bus. Useful after fixing a bug and for “prod workloads in dev”.
- **Schema bindings**: schema discovery can generate TypeScript type bindings, but they say they can’t use it right now because optional fields don’t work well for them.

📄 From the source: Their target choice: **Lambda** directly. They considered putting SQS between EventBridge and Lambda for complicated retry logic. For their case they say “Lambda with Destinations is much easier”.

📄 From the source: They state: Lambda async invocations have “an SQS in the background” managed by AWS, and failed messages can be sent to a custom **DLQ**. They say a future post will cover retries/failures in detail.

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| Event-Driven Architecture (EDA) | A style where producers emit “facts that happened” (events) and other services react asynchronously, instead of being invoked directly by the producer. |
| Event | A JSON payload describing something that happened (here: `postPublished`), used as the contract between producer and consumers. |
| Event producer | The service that emits an event (here: the create/publish post API). |
| Event consumer | A service that receives an event and performs business logic (GitHub backup, audio generation, newsletters). |
| Event router | The routing layer that decides which consumers receive which events; in AWS EventBridge this is rules + targets. |
| Event bus | A central ingestion point for events; producers publish to it, rules match, and targets receive events. |
| Amazon EventBridge | AWS service for event routing via pattern-matching rules and targets (formerly CloudWatch Events). |
| EventBridge rule | A configuration object on a bus that matches events by an “event pattern” and forwards matches to targets. |
| Event pattern | A declarative JSON “filter” that matches keys/values (including nested fields) in the incoming event. |
| Target | A destination invoked when a rule matches (Lambda, SQS, SNS, Step Functions, API Destinations). |
| `detail-type` | EventBridge field commonly used as an event name/category (here: `postPublished`). |
| `source` | EventBridge field identifying where the event came from (here: `hashnode.api`). |
| Archive & replay | EventBridge feature to store events (archive) and re-inject a past time window (replay) onto a bus. |
| Amazon SQS | AWS managed queue (poll-based) often used for asynchronous point-to-point message delivery. |
| Point-to-point | Producer sends to one queue; consumers compete for messages; each message is processed by one consumer. |
| Retention period | The time a queue keeps messages available before deletion/expiry. |
| Amazon SNS | AWS pub/sub topic service (push-based) that fans out messages to many subscribers. |
| Fanout | One published message gets delivered to multiple subscribers. |
| Push-based vs poll-based | Push: service delivers to subscribers (SNS). Poll: consumer asks for messages (SQS). |
| Temporal coupling | When a producer and consumer must be “up” at the same time; async queues reduce this. |
| Coupling (producer/consumer) | When the producer must know consumer identities/routing rules and change code when consumers change. |
| Express event emitter | In-process Node.js eventing used in Hashnode’s “current state”; couples API and handlers. |
| AWS Lambda | Serverless compute used as EventBridge rule targets to run consumers. |
| Async invocation (Lambda) | Lambda invoked in a fire-and-forget way; AWS retries internally and can route failures to DLQ/destinations. |
| DLQ (dead-letter queue) | A queue where failed async events are stored for later inspection/retry. |
| Lambda destinations | A feature for async invokes to route success/failure results to a destination (e.g., SQS/SNS/EventBridge). |
| Idempotency | Property where processing the same event multiple times has the same end result, enabling safe retries and replay. |
| 5 targets per rule limit | EventBridge limit where each rule can have up to 5 targets; mitigated by “one rule per consumer”. |
| Latency (EventBridge vs SNS) | The blog states EventBridge routing is ~0.5s while SNS is often <30ms (workload dependent). |
| Cron expression | A schedule syntax (e.g. `0 10 * * ? *`) used for timed triggers in EventBridge. |
| Schema discovery / bindings | EventBridge feature that can infer schemas and generate typed bindings (e.g., TypeScript types). |
| Optional fields | Fields that may be missing in an event; the blog says this complicates their use of schema bindings. |
| SaaS partner events | Third-party providers (MongoDB/Auth0/Zendesk/Shopify) that can publish into EventBridge via integrations. |

## TL;DR (5 bullets max)

- **Hashnode wants EDA** to keep user-facing endpoints fast, decouple services, and scale engineering output as features and teams grow.
- **SQS point-to-point** helps async and durability, but the producer becomes tightly coupled because it must know which queue to publish to.
- **SNS fanout** removes producer↔consumer coupling, but lacks payload-based routing (configurable filtering) and built-in archive/replay for Hashnode’s needs.
- **EventBridge** provides **event-pattern routing**, **archive & replay**, and flexible targets, at the cost of higher latency and some limits (like 5 targets per rule).
- Hashnode chose **EventBridge → Lambda** as the default path, using **DLQs/destinations** for failure handling and considering SQS in-between only for harder retry logic.

## 1. Prerequisites — concepts you need first

### Synchronous vs asynchronous work (and why users care)

**What it is**: Synchronous work happens “in the request”. Asynchronous work happens “after the request” (background), often via events/queues.

**Why it matters here**: Hashnode wants “Publish post” to feel fast, even if optional side effects (newsletter, GitHub backup) are slow or fail.

**How it works (tiny example)**: Suppose publishing a post takes 200 ms. GitHub backup takes 2 s and newsletter takes 5 s.
- Sync approach: user waits \(200 + 2000 + 5000 = 7200\) ms.
- Async approach: user waits ~200 ms, while background consumers independently do backup/newsletter later.

### Point-to-point queues vs pub/sub topics vs event buses

**What it is**: These are three ways to connect producers to consumers:
- Queue (SQS): messages sit until a consumer pulls them.
- Topic (SNS): messages are pushed to all subscribers.
- Bus (EventBridge): events go to a bus, rules match, targets receive.

**Why it matters here**: The series is specifically comparing these three approaches for `postPublished`.

**How it works (tiny example)**: One `postPublished` event needs to trigger 3 consumers:
- Queue model: 3 queues, producer sends to 3 destinations (coupling).
- Topic model: 1 topic, all 3 consumers get every event (unless you add extra filtering somewhere else).
- Bus model: 1 bus, 3 rules, each rule selects only relevant events and invokes its own target.

### At-least-once delivery and idempotency (retries and replay)

**What it is**: Many async systems deliver messages **at least once** (a message can be processed more than once). Idempotency makes reprocessing safe.

**Why it matters here**: The series highlights retries, consumer failures, and EventBridge replay. Those can all cause duplicates.

**How it works (tiny example)**: Use `uuid` as an idempotency key.
- Store `processed_events(uuid)` in a DB.
- If you see the same `uuid` again (due to retry/replay), skip work or make updates conditional.

### EventBridge event shape and rule matching

**What it is**: EventBridge routes events by matching JSON fields using an event pattern.

**Why it matters here**: Hashnode’s key reason to choose EventBridge is “less routing code” and more declarative routing.

**How it works (tiny example)**: If you only want to trigger audio generation when `audioBlogEnabled=true`, configure a rule that matches that nested field; events with `false` won’t invoke the target at all.

### Lambda async invocation + DLQ/destinations (failure plumbing)

**What it is**: Lambda can be invoked asynchronously; AWS retries on your behalf and can route failures to a DLQ or destinations.

**Why it matters here**: Part 3 says Hashnode uses “Lambda as the main target” and that async Lambda uses an internal queue and can send failed messages to a DLQ.

**How it works (tiny example)**:
- EventBridge invokes Lambda asynchronously.
- If the Lambda errors, AWS retries (policy is AWS-managed, details vary by service integration).
- After retries are exhausted, the event can be sent to a DLQ for inspection and manual replay.

## 2. The problem

📄 From the source: Hashnode’s post publishing triggers multiple optional services (audio post, GitHub backup, newsletter, user activity, “article circles”).

📄 From the source: In a coupled architecture, the **API endpoint** must know which services to call, which flags to check, and how to handle error cases and retries as integrations multiply. This becomes hard to extend and hard to own across teams.

📄 From the source: Hashnode wants:
- **Fast endpoints** (good user experience).
- **Asynchronous side effects** (background work).
- **Lower coupling** (teams can own consumers independently).
- **Scalability for developers** (add consumers without changing the core API in many places).

🧠 Engineering knowledge: If the producer calls N services directly, you usually end up with:
- request latency increasing with N
- error-handling complexity (timeouts, partial failures)
- deployment coupling (a consumer change forces producer changes)

## 3. The solution at a glance

📄 From the source: Hashnode’s target architecture uses **EventBridge** as the routing plane, **Lambda** for consumer compute, and **SQS** where needed for queueing/failure handling (DLQ, optional buffering).

```mermaid
flowchart TD
  UI["User clicks Publish Post"] --> API["Hashnode API (producer)"]

  API -->|"PutEvents: postPublished"| BUS["EventBridge custom event bus"]

  BUS --> RULE_A["Rule: audioBlogEnabled=true"]
  BUS --> RULE_B["Rule: gitHubBackup=true"]
  BUS --> RULE_C["Rule: always newsletter"]

  RULE_A --> L_A["Lambda: Audio blog generator"]
  RULE_B --> L_B["Lambda: GitHub backup"]
  RULE_C --> L_C["Lambda: Newsletter sender"]

  L_A -->|"on failure"| DLQ_A["DLQ (SQS): audio failures"]
  L_B -->|"on failure"| DLQ_B["DLQ (SQS): backup failures"]
  L_C -->|"on failure"| DLQ_C["DLQ (SQS): newsletter failures"]

  subgraph AR["Optional: EventBridge archive"]
    ARCH["Archive all events"]
  end
  BUS -.-> ARCH
```

In one sentence: **the API emits one `postPublished` event**, then EventBridge uses **configuration (rules)** to route that event to **the right consumers** (targets), with **archive/replay** for recovery and **DLQs/destinations** for failure handling.

## 4. How it works — step by step

Running example: a user publishes a post in a publication where **audio is enabled**, **GitHub backup is disabled**, and the post **is scheduled**.

### Example event payload (what we publish)

📄 From the source: The series treats events as JSON documents. Part 3’s rule examples match `detail-type`, `source`, and nested fields in `detail`.

💭 Assumption / hypothetical: A realistic EventBridge “custom event” includes an envelope. Hashnode’s producer controls `detail-type`, `source`, and `detail`.

```json
{
  "detail-type": "postPublished",
  "source": "hashnode.api",
  "detail": {
    "metadata": { "uuid": "d069fbf8-3d7a-4957-b547-5090c3baa187", "userId": "user_1" },
    "data": {
      "publication": { "id": "pub_1", "audioBlogEnabled": true, "gitHubBackup": false },
      "post": { "id": "post_1", "hasScheduledDate": true }
    }
  }
}
```

### Step-by-step flow (numbered)

1. User clicks **Publish**.
2. The API does the minimum synchronous work to make the post “published” (DB writes, rendering, etc.).
3. The API emits one event: `detail-type=postPublished`, `source=hashnode.api`, with `detail` containing the routing flags.
4. EventBridge receives the event on the custom bus.
5. Rule evaluation happens (pattern matching):
   - `RuleAudio` matches because `audioBlogEnabled=true`.
   - `RuleBackup` does **not** match because `gitHubBackup=false`.
   - `RuleSchedule` matches because `hasScheduledDate=true` (if configured).
6. Targets are invoked:
   - Audio Lambda runs.
   - Schedule Lambda runs.
   - Backup Lambda is never invoked for this event (no wasted compute for “check and exit”).
7. If a target fails after retries, the failed event is captured in a DLQ/destination for later handling.
8. If a bug is found and fixed later, you can replay a time window of archived events to re-run consumers (with idempotency).

### Sequence diagram (showing routing and failure capture)

```mermaid
sequenceDiagram
  participant User as User
  participant API as Hashnode API
  participant EB as EventBridge bus
  participant RuleA as Rule audio enabled
  participant RuleB as Rule backup enabled
  participant LA as Lambda audio
  participant LB as Lambda backup
  participant DLQA as DLQ audio

  User->>API: Publish post
  API->>EB: PutEvents postPublished
  EB->>RuleA: Evaluate event pattern
  EB->>RuleB: Evaluate event pattern
  RuleA->>LA: Invoke async
  Note over RuleB,LB: backup rule does not match, no invoke
  LA->>LA: Process audio generation
  LA-->>DLQA: On failure send to DLQ
```

## 5. Deep dive — internals

### Current state: in-process events in Express (why it’s still coupled)

In simple terms: Hashnode used an Express app that emits an in-process event, and a global listener runs business logic, so the API and consumers still evolve together.

📄 From the source: They show code emitting `publication.post.published` inside the controller and a listener `ee.on(...)` that checks flags like `audioBlogEnabled` and then calls functions.

🧠 Engineering knowledge: This creates coupling because:
- producers and consumers are compiled/deployed together (same codebase/process)
- there’s no durable buffer if the process crashes
- cross-service ownership is hard (teams collide in the same runtime)

Recreated diagram from the text:

```mermaid
flowchart LR
  API["Express API endpoint createPost"] -->|"ee.emit(publication.post.published)"| EE["In-process EventEmitter"]
  EE --> GL["globalEventListener (same process)"]
  GL -->|"if audioBlogEnabled"| Audio["audio generator code"]
  GL -->|"if gitHubBackup"| Backup["github backup code"]
  GL -->|"if newsletter"| News["newsletter code"]
```

### SQS point-to-point model (why coupling returns)

In simple terms: With SQS, the producer chooses a specific queue, so adding a new consumer often forces a producer code change.

📄 From the source: They describe one queue per task (GitHub backup, audio generation, newsletter) to enable proper retries and error handling.

Worked example (routing decision in code vs config):

| Adding a new consumer | Producer change needed? | Why |
|---|---:|---|
| Add `BadgeAssignmentQueue` | Yes | Producer must decide when to send to that queue |
| Change `GitHubBackupQueue` name/ARN | Often yes | Producer likely references it in config or code |

Recreated diagram:

```mermaid
flowchart TD
  API["API (producer)"] -->|"sendMessage"| Q1["SQS: GitHubBackupQueue"]
  API -->|"sendMessage"| Q2["SQS: AudioGenerationQueue"]
  API -->|"sendMessage"| Q3["SQS: NewsletterQueue"]

  Q1 --> C1["Consumer (Lambda/worker): GitHub backup"]
  Q2 --> C2["Consumer (Lambda/worker): Audio generation"]
  Q3 --> C3["Consumer (Lambda/worker): Newsletter"]
```

### SNS fanout model (why “everyone gets everything” hurts)

In simple terms: SNS removes producer-to-consumer coupling, but without body-based routing you often invoke consumers unnecessarily and push filtering into code.

📄 From the source: SNS is push-based pub/sub and can deliver to Lambda/SQS/Firehose; good for fanout.

📄 From the source: Hashnode’s downside: they want routing by message body (e.g., `gitHubBackup=false` should not go to backup consumer), but SNS can’t do this in the way they want, so consumers must inspect payloads and exit.

Recreated diagram:

```mermaid
flowchart TD
  API["API (producer)"] -->|"publish"| Topic["SNS topic: createPostTopic"]
  Topic --> L1["Lambda: GitHub backup"]
  Topic --> L2["Lambda: Schedule service"]
  Topic --> L3["Lambda: Audio generator"]
  Topic --> L4["Lambda: Newsletter"]
  Note1["Each consumer parses body and decides"] -.-> L1
  Note1 -.-> L2
  Note1 -.-> L3
  Note1 -.-> L4
```

### EventBridge event bus + rules + targets (the “routing in config” model)

In simple terms: EventBridge centralizes routing: events go to a bus, rules match on JSON patterns, and targets are invoked only when a match occurs.

📄 From the source: Part 2 defines the model (bus, rules, targets). Part 3 explains that rules match the whole message body via event patterns, and targets can be Lambda/SQS/SNS/Step Functions/API Destinations.

#### Worked example: event-pattern matching for `postPublished`

📄 From the source: They show this rule for audio generation:

```json
{
  "detail-type": ["postPublished"],
  "source": ["hashnode.api"],
  "detail": {
    "data": {
      "publication": {
        "audioBlogEnabled": [true]
      }
    }
  }
}
```

What that buys you:
- If `audioBlogEnabled` is `false`, **the Lambda is never invoked**.
- If the field is missing, **the rule does not match** (so no accidental invocation).

🧠 Engineering knowledge: You can treat this as “routing at the edge”, similar to a firewall rule: “only forward events that match this shape”.

#### About the “5 targets per rule” limit

In simple terms: EventBridge limits each rule to 5 targets, but you can usually model “one rule per consumer” so you rarely hit the limit.

📄 From the source: They acknowledge the limit and say it’s usually fine because you’ll create one rule per consumer, often with one target per rule.

💭 Assumption / hypothetical: If you truly need 12 consumers for the same pattern, you create 12 rules with the same event pattern, each with one target. This scales configuration size, not runtime coupling.

### Archive & replay (recovery and “prod-to-dev” workflows)

In simple terms: EventBridge can keep a history of events (archive) and later re-inject a time window (replay) to re-run consumers after a bug fix.

📄 From the source: Part 2 and 3 describe archive & replay. Part 2 notes replay is useful after fixing a bug “two hours later” (assuming idempotency). Part 3 notes it can also help run production workloads in development.

Worked example (two-hour bug window):

- 📄 From the source: “fixed it two hours later” scenario.
- 💭 Assumption / hypothetical:
  - Bug introduced at 10:00.
  - Fixed at 12:00.
  - Replay 10:00–12:00 to a dev bus or back onto the prod bus.
  - Consumers must be idempotent to avoid double emails/backups.

```mermaid
flowchart LR
  BUS["EventBridge bus"] --> ARCH["Archive (stores events)"]
  ARCH -->|"Replay time window"| BUS2["Replay onto bus"]
  BUS2 --> RULES["Rules re-evaluate"]
  RULES --> TARGETS["Targets invoked again"]
```

### Lambda as a target (async execution, retries, and DLQs)

In simple terms: Hashnode routes matching events to Lambda functions; async invocation gives you built-in buffering/retries and a place to send failures.

📄 From the source: Hashnode chose Lambda as the main target. They mention SQS between EventBridge and Lambda for more complex retry logic, but say Lambda + destinations is easier for them. They also state async Lambda “has an SQS in the background” managed by AWS, and failures can go to a custom DLQ.

🧠 Engineering knowledge: You can conceptualize async Lambda as:
- Event arrives (from EventBridge).
- AWS enqueues it into an internal system that retries delivery.
- If the function keeps failing, the event can be routed to a DLQ/destination for inspection and manual recovery.

Recreated “async invoke + DLQ” sketch:

```mermaid
flowchart TD
  EB["EventBridge rule match"] -->|"Invoke async"| L["Lambda function"]
  L -->|"success"| Done["Completed"]
  L -->|"error"| Retry["AWS-managed retries (conceptual)"]
  Retry -->|"exhausted"| DLQ["DLQ (SQS) or destination"]
```

### Cron jobs on EventBridge (scheduled triggers)

In simple terms: EventBridge can run your target on a schedule, not just when events arrive.

📄 From the source: Part 3 says you can define schedules by “run every minute” or a cron expression like `0 10 * * ? *`, and says cron jobs live on the default event bus.

Worked example (daily digest):
- Schedule rule: “every day at 10:00”.
- Target: Lambda that compiles newsletter analytics and stores them.

### Schema bindings (why it sounds great, why it can fail)

In simple terms: EventBridge can discover event schemas and generate TypeScript types, but Hashnode can’t use it because optional fields don’t work well for them.

📄 From the source: They describe schema discovery and generating TypeScript types, then say they can’t use it right now and won’t dive deeper, citing optional fields as a problem.

🧠 Engineering knowledge: In real systems, event schemas evolve. Optional fields are common, and type generators often struggle with:
- “field may be missing” vs “field present but null”
- unions of different event shapes over time
- backwards/forwards compatibility across services

Worked example (why optional fields are hard for generated types):

💭 Assumption / hypothetical: In v1 of `postPublished`, the producer does not include `publication.teamId`. In v2, it adds it for team publications only.

```ts
// v1
type PostPublishedV1 = {
  detailType: "postPublished"
  detail: {
    data: {
      publication: { id: string; audioBlogEnabled: boolean; gitHubBackup: boolean }
      post: { id: string; hasScheduledDate: boolean }
    }
  }
}

// v2 (new field is optional)
type PostPublishedV2 = PostPublishedV1 & {
  detail: {
    data: {
      publication: PostPublishedV1["detail"]["data"]["publication"] & { teamId?: string }
    }
  }
}
```

If schema discovery only ever “sees” v2 events, it might generate `teamId: string` (required) and then v1 events fail validation. If it only “sees” v1, consumers never learn about `teamId`. This is why many teams prefer manually versioned event contracts and explicit optionality rules.

## 6. Scaling & performance math

📄 From the source: Motivation is endpoint performance and background work. Part 2 states typical latencies:
- EventBridge latency: “about half a second”
- SNS latency: often “below 30 ms”

💭 Assumption / hypothetical: Suppose Hashnode has a peak of 50 publishes/sec (bursty), and each publish fans out to 6 consumers.

### Producer-side latency budget

If the API is synchronous (bad case), and each consumer adds 200 ms average work:
- Additional latency \(= 6 \times 200 = 1200\) ms.
- User-visible time becomes “publish + 1.2 s” even before tail latency.

With EDA, publish stays near the base publish latency, and consumers run independently.

### EventBridge “one rule per consumer” scaling

If you have:
- \(E\) event types (e.g., `postPublished`, `postUpdated`, `publicationCreated`)
- \(C\) consumers per event type

Then rules scale as roughly \(E \times C\).

💭 Assumption / hypothetical: If \(E=10\) and \(C=15\), you need ~150 rules. This is “configuration scale”, not “producer code scale”.

### The real bottleneck (usually)

🧠 Engineering knowledge: In event-driven systems, the bottleneck typically moves from “API latency” to:
- consumer concurrency limits (Lambda concurrency, downstream rate limits)
- hot partitions / hot keys (if you queue by key)
- retries and poison messages (failures causing backlog)
- observability and debugging across services

📄 From the source: Hashnode explicitly calls out tracing across many systems as the tradeoff you must manage.

### At 10× and 100×

At 10× publishes/sec, you usually scale Lambda concurrency, but you may hit:
- downstream API limits (GitHub API, email provider)
- cost spikes due to bursts and retries

At 100×, you often need:
- per-consumer throttling/backpressure
- buffering (SQS in front of a worker) for spiky workloads
- stricter idempotency and dedup strategies for replay and retries

## 7. Design decisions & alternatives

📄 From the source: Hashnode compared SQS, SNS, and EventBridge, and chose EventBridge to reduce routing code and gain archive/replay and pattern-based routing.

Comparison (focused on Hashnode’s requirements):

| Option | What you gain | What you lose | When it’s a good fit |
|---|---|---|---|
| **SQS queues (point-to-point)** | Durable buffering, simple mental model, easy per-consumer retries | Producer must know destinations (coupling), “one queue per service” grows fast | Few consumers, strong buffering needs, strict per-consumer retry control |
| **SNS topic (fanout)** | Producer publishes once, many subscribers | Weak body-based routing (often filter-in-code), no EventBridge-like archive/replay | Broadcast-style events where every subscriber should see everything |
| **EventBridge bus (rules/targets)** | Routing by event pattern, archive/replay, many target types, low producer coupling | Higher latency vs SNS, configuration sprawl, limits like 5 targets per rule | Many consumers with different routing needs, desire for config-driven routing |

🧠 Engineering knowledge: A common hybrid is:
- EventBridge for routing + schema governance
- SQS in front of “heavy” consumers to buffer bursts and implement custom retry/backoff

📄 From the source: Hashnode considered SQS between EventBridge and Lambda for more complex retry logic, but chose Lambda + destinations as simpler for their case.

## 8. Failure scenarios & operations

📄 From the source: They mention consumer failure handling (SQS keeps messages, async Lambda failures can go to DLQ) and highlight tracing as an important operational need.

🧠 Engineering knowledge: The table below fills in operational detail that the series does not fully specify (their follow-up post was planned but not included).

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| Producer publishes malformed event | Rule match drops unexpectedly, consumer errors, metrics spike | Some side effects never run | Fix producer, replay archived window | Contract tests, schema validation at producer, versioned event schemas |
| Consumer Lambda errors (transient) | Error metrics, DLQ growth | Delayed side effects | Automatic retries, then DLQ inspection, replay | Timeouts, dependency circuit breakers, idempotency |
| Poison message (always fails) | Repeated failures for same `uuid` | DLQ fills, backlog | Quarantine in DLQ, fix code, replay with patch | Defensive parsing, feature flags, gradual rollout |
| Downstream provider rate-limits (GitHub/email) | 429s, increased duration, throttling alarms | Backlog or dropped work | Add buffering with SQS, retry with backoff | Token buckets, concurrency caps, bulk APIs |
| EventBridge rule misconfigured | No invocations, missing consumer activity | Silent loss of side effects | Fix rule, replay archived window | IaC + code review, canary rules, automated rule tests |
| Replay causes duplicates | Double emails/backups | Customer impact | Idempotent consumers, dedup by `uuid` | Idempotency keys, outbox tables, exactly-once illusions avoided |

## 9. Critical evaluation

- **Strength**: The series frames the key win correctly: move from “producer decides and invokes” to “producer emits facts, and routing happens in configuration”. That reduces coupling and makes “add consumer” a config + new service change.
- **Strength**: Archive/replay is highlighted as a practical recovery tool, not just a theoretical feature.
- **Weakness**: The series doesn’t fully cover operational reality: event versioning, observability standards (correlation IDs), and strict idempotency patterns are critical once you introduce replay.
- **Weakness**: Latency discussion is only directional. “Half a second” may be fine for background tasks, but you still need to be explicit about which consumers are user-visible and which are not.
- **Hidden assumption**: Routing flags must be present in the event. That implies the producer has already computed them (or included enough context to compute them) without doing expensive DB reads for each event.

## 10. Interview angle (Staff / Principal)

How to present this design in an interview:
- Start from the user latency problem and engineering scalability problem.
- Show the evolution: monolith sync → in-process events → queues → event bus.
- Emphasize contract design (events), ownership boundaries, and operational maturity (replay + idempotency + DLQs).

Follow-up questions (with model answers):

1) **Why not just use SQS everywhere?**
<details><summary>Answer</summary>
SQS is great for buffering and per-consumer retry control, but it pushes routing decisions back to the producer (which queue do I send to?) and grows “one queue per consumer” infrastructure. EventBridge centralizes routing and lets consumers subscribe via patterns, reducing producer coupling.
</details>

2) **How do you prevent double processing with retries and replay?**
<details><summary>Answer</summary>
Assume at-least-once delivery. Make consumers idempotent using an idempotency key like `uuid`. Store a processed marker (or a state machine) and ensure side effects (emails, backups) are only executed once for that key.
</details>

3) **How do you handle the 5-targets-per-rule limit?**
<details><summary>Answer</summary>
Model one rule per consumer (even if patterns are identical). That yields one target per rule and avoids the target-per-rule limit. You pay with more rules (config), but avoid coupling in producer code.
</details>

4) **When would you put SQS between EventBridge and Lambda?**
<details><summary>Answer</summary>
When you need explicit buffering, custom retry/backoff, or to smooth bursts and protect downstream systems. SQS gives you control over concurrency and visibility timeouts, and helps isolate expensive consumers from routing spikes.
</details>

5) **What’s the biggest risk in adopting EventBridge at scale?**
<details><summary>Answer</summary>
Operational complexity: tracing across many consumers, schema evolution/versioning, and silent misconfigurations. You need standardized logging/correlation IDs, metrics on rule matches and target failures, and processes for schema compatibility.
</details>

Common mistakes:
- Treating events like RPC requests (tight coupling by embedding consumer-specific fields).
- Forgetting idempotency, then using replay and causing double side effects.
- No observability standard, making debugging “where did my event go?” painful.

## 11. Key insights & reusable patterns

- Emit **facts** (events), not “commands to specific services”.
- Prefer **configurable routing** (EventBridge patterns) over “filter in code” when routing rules are stable and simple.
- Treat replay as a first-class feature, which forces **idempotency** and **schema discipline**.
- Scale engineering by scaling **ownership boundaries**: producer owns event contract; consumers own their rules and processing.

## 12. Common misconceptions

- “EDA means no coupling”: you still have **contract coupling** (schemas) and **operational coupling** (shared observability).
- “EventBridge is slow so it’s bad”: for background tasks, 0.5s routing latency can be acceptable; the key is separating user-visible vs non-user-visible work.
- “Archive/replay solves bugs automatically”: replay without idempotency can amplify incidents (duplicate emails, repeated writes).

## 13. Revision cheat sheet

- **SQS**: queue, poll, point-to-point, strong buffering, producer chooses destination.
- **SNS**: topic, push, fanout, everyone gets it, filtering often moves into code.
- **EventBridge**: bus + rules + targets, pattern-based routing, archive/replay.
- **Design rule**: one rule per consumer keeps the 5-targets-per-rule limit irrelevant.
- **Operational rule**: assume at-least-once, build idempotent consumers, monitor DLQs.

## 14. Self-test questions

1) What problem does Hashnode’s EDA migration solve besides raw user scaling?
<details><summary>Answer</summary>
Scaling the engineering organization: letting teams add/own consumers without changing the producer endpoint logic in many places, and improving developer experience while keeping the publish endpoint fast.
</details>

2) In the SQS point-to-point model, why does coupling return?
<details><summary>Answer</summary>
The producer must decide which queue(s) to publish to based on business flags, so adding/removing consumers requires producer changes and increases routing logic in the producer.
</details>

3) Why did Hashnode consider SNS insufficient?
<details><summary>Answer</summary>
They wanted body-based routing via configuration and an in-built archive/replay capability. With SNS, consumers would be invoked and then have to filter in code, and SNS lacks EventBridge-like archive/replay.
</details>

4) How does EventBridge avoid invoking consumers that don’t apply?
<details><summary>Answer</summary>
Rules match events with declarative event patterns (e.g., `audioBlogEnabled=true`). If the pattern doesn’t match, the target is not invoked at all.
</details>

5) How can replay cause incidents, and what prevents it?
<details><summary>Answer</summary>
Replay can redeliver past events, causing duplicated side effects. Idempotent consumers (dedup keys like `uuid`) prevent double processing.
</details>

6) What’s the intended way to handle the “5 targets per rule” limitation?
<details><summary>Answer</summary>
Create one rule per consumer (often with one target per rule), even if patterns are the same. This avoids needing many targets on one rule.
</details>

7) When is it reasonable to accept EventBridge’s higher latency vs SNS?
<details><summary>Answer</summary>
When the work is background and not on the user’s critical path, and the benefits of routing flexibility and replay outweigh low-latency fanout requirements.
</details>

## ✅ Source coverage map

| Source section / point | What it says (1 line) | Where covered in this note |
|---|---|---|
| **Part 1 — Intro** | “What happens when you publish a post on Hashnode?” | 📰 Part 1 intro; running example throughout |
| Part 1 — Use cases list | Audio post, GitHub backup, newsletter, user activity, article circles | 📰 Part 1; §2; diagrams in §3/§4 |
| Part 1 — Stack preview | EventBridge, Lambda, SQS | 📰 Part 1; §3 diagram |
| Part 1 — What is EDA | EDA introduces events to decouple services | 📰 Part 1; Keywords; §1 |
| Part 1 — Sample event JSON | Example fields like uuid, publication, postId, flags | 📰 Part 1; §4 sample payload (adapted) |
| Part 1 — Components list | Producer, routers, consumers, event | 📰 Part 1; Keywords; §5 EventBridge model |
| Part 1 — Performance/background tasks | Keep endpoint fast by pushing optional tasks async | 📰 Part 1; §1 sync vs async; §2 |
| Part 1 — Sync vs async explanation | Sync blocks UI; async runs in background | §1 prerequisite; §2 problem |
| Part 1 — Optional services examples | GitHub backup, badge assignment, newsletters | 📰 Part 1; §2; §6 math |
| Part 1 — Decoupling definition | Coupling as closeness of modules | 📰 Part 1; Keywords; §2 |
| Part 1 — Types of coupling table | Technology, temporal, location | 📰 Part 1; Keywords (temporal); §1 |
| Part 1 — “Bad coupling” example | Producer needs to know services/conditions | §2; §5 current state diagrams |
| Part 1 — Consumer checks flags | Consumers decide based on event attributes | §4 flow; §5 EventBridge matching |
| Part 1 — Goal statement | Producer emits event and knows nothing else | 📰 Part 1; §3/§4 |
| Part 1 — Current state | Express server on VM, “EDA” is coupled | 📰 Part 1; §5 current state |
| Part 1 — Code emit example | `ee.emit("publication.post.published", ...)` | §5 current state |
| Part 1 — Code listener example | `ee.on(...){ if audioBlogEnabled ... }` | §5 current state |
| Part 1 — “Trade-offs” note | Need tracing across many systems | §6 bottleneck; §8 ops; §9 |
| Part 1 — “Migration already done” | Series lags actual migration | 📰 Part 1 context; §9 hidden assumptions |
| **Part 2 — Differentiating factors** | Producer should not know consumers; EDA reduces complexity | 📰 Part 2 intro; §2; §7 table |
| Part 2 — No-EDA diagram idea | createPost endpoint calls services directly | 📰 Part 2; recreated coupled diagrams in §5 |
| Part 2 — SQS model description | Producer sends to SQS; one queue per task | 📰 Part 2; §5 SQS deep dive |
| Part 2 — SQS pros | Reduced temporal coupling; consumer can fail safely | 📰 Part 2; §1; §8 |
| Part 2 — SQS cons | Producer coupling; one queue per service not scalable | 📰 Part 2; §5 SQS; §7 |
| Part 2 — SNS description | Push-based pub/sub topic; many service integrations | 📰 Part 2; §5 SNS |
| Part 2 — SNS pros | Producer doesn’t know consumers; easy subscription | 📰 Part 2; §7 table |
| Part 2 — SNS cons: filtering | Can’t route by body as desired; filtering moves to code | 📰 Part 2; §5 SNS |
| Part 2 — SNS cons: archive | No built-in archive/replay like EventBridge | 📰 Part 2; Keywords; §5 archive/replay |
| Part 2 — EventBridge model components | Bus, rules, targets | 📰 Part 2; Keywords; §5 EventBridge |
| Part 2 — EventBridge pros: routing | Consumers can match flags like githubBackup=true | 📰 Part 2; §4 pattern example; §5 |
| Part 2 — EventBridge pros: archive/replay | Replay a window after bug fix, assuming idempotency | 📰 Part 2; §1 idempotency; §5 archive/replay |
| Part 2 — EventBridge pros: flexibility | Lambda for simple, SQS in-between for harder retries | 📰 Part 2; §7 hybrid; §10 Q4 |
| Part 2 — SaaS integrations | MongoDB/Auth0/Zendesk integrations | 📰 Part 2; Keywords |
| Part 2 — EventBridge cons: 5 targets | Limit exists; mitigate with one rule per consumer | 📰 Part 2; §5 5-targets section |
| Part 2 — EventBridge cons: latency | EventBridge ~0.5s, SNS <30ms | 📰 Part 2; Keywords; §6 math |
| Part 2 — Hashnode decision evolution | no EDA → queues → EventBridge | 📰 Part 2; §7; §3 |
| Part 2 — “Routing in config” | Less code, avoid DB lookups if data in event | 📰 Part 2; §2; §9 |
| **Part 3 — What is EventBridge** | Launched 2019, formerly CloudWatch Events | 📰 Part 3; Keywords |
| Part 3 — Default bus | Account has default bus receiving AWS service events | 📰 Part 3; §5 EventBridge model |
| Part 3 — Custom bus | You can create custom buses for your events | 📰 Part 3; §3 diagram uses custom bus |
| Part 3 — Partner buses | Partners create their own custom buses | 📰 Part 3; Keywords |
| Part 3 — Rule concept | Rules belong to a bus; pattern matches JSON body | 📰 Part 3; §5 pattern matching |
| Part 3 — Pattern examples | Match null, empty, equals | 📰 Part 3; Keywords; §5 pattern intro |
| Part 3 — Audio rule JSON | Match `detail-type`, `source`, nested `audioBlogEnabled=true` | §5 worked example (exact JSON) |
| Part 3 — Target types list | Lambda, SNS, SQS, Step Functions, API Destinations | 📰 Part 3; Keywords; §5 |
| Part 3 — Cron jobs | EventBridge schedules jobs; cron syntax example | 📰 Part 3; §5 cron jobs |
| Part 3 — Archive & replay | Archive all bus events; replay time window to bus | 📰 Part 3; §5 archive/replay |
| Part 3 — Schema bindings | Schema discovery can generate TypeScript types | 📰 Part 3; §5 schema bindings |
| Part 3 — Drawback: optional fields | Optional fields make schema bindings hard for Hashnode | 📰 Part 3; §5 schema bindings |
| Part 3 — Target choice | Hashnode chose Lambda targets; SQS in-between optional | 📰 Part 3; §5 Lambda target; §7 |
| Part 3 — Async Lambda has internal queue | Async invocation has “SQS in the background” | 📰 Part 3; §5 Lambda async |
| Part 3 — Custom DLQ | Failed messages can be sent to a DLQ | 📰 Part 3; §1 Lambda prerequisite; §5 diagram; §8 |
| Part 3 — Planned follow-ups | Failures & retries, Middy+ZOD validation, integration tests | Access notes; §8 acknowledges missing follow-up |

## References

- Hashnode engineering series (local Internet Archive snapshots): `sources/cache/hashnode-eda-part-1.md`, `sources/cache/hashnode-eda-part-2.md`, `sources/cache/hashnode-eda-part-3.md`
- ISO/IEC/IEEE 24765:2010 Systems and software engineering — Vocabulary (cited by the blog)
- Martin Fowler talk: “The Many Meanings of Event-Driven Architecture” (cited by the blog)
