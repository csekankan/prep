# How Hashnode Sends Mass Personalised Emails with AWS Serverless — Explained

> **Source:** [How We Send Mass Personalised Emails using AWS Serverless Technologies?](https://engineering.hashnode.com/mass-personalised-emails-using-aws-serverless) · Hashnode · Jul 20, 2022
> **Concept:** 13-notifications
> **Related sources used:** [Internet Archive snapshot (Oct 10 2024)](https://web.archive.org/web/20241010082810/https://engineering.hashnode.com/mass-personalised-emails-using-aws-serverless)
> **Access notes:** The live `engineering.hashnode.com` was down (HTTP 500/504), so the text was read from the Internet Archive snapshot of Oct 10 2024; images not captured, architecture diagrams recreated from text.
> **Reading time:** ~35 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

📄 From the source: Hashnode sends a lot of emails every week, and most of them are **personalized** (each user receives a different email). The post explains how they send “hundreds of thousands” of these emails weekly using **AWS serverless** building blocks, and what problems they hit along the way.

📄 From the source: The concrete running example is a weekly email called **“New Followers Weekly”**. It tells a user about new followers they gained in the last week (if they didn’t disable the notification). The post assumes sending **100,000** of these emails every Wednesday at **13:00 UTC**.

📄 From the source: The “basic architecture” is a short pipeline:

- A scheduled **EventBridge rule (CRON)** starts the workflow.
- A **GetUsers** Lambda finds users that need the email and enqueues one message per user (in batches) into an SQS queue called **FollowedUsersQueue** (with a dead-letter queue).
- A **CreateEmails** Lambda consumes those messages, fetches extra data from **MongoDB Atlas**, builds the email payload, and enqueues it into another SQS queue called **EmailsQueue** (also with a DLQ).
- A **SendEmail** Lambda consumes from EmailsQueue and sends via **SparkPost** (Hashnode also uses **SES** in other paths, but the post doesn’t go into it).

📄 From the source: Hashnode intentionally uses **SQS queues between Lambdas** (plus DLQs) for two reasons:

- To **adjust throughput** (slow down / speed up by changing how the Lambda event source mapping pulls from SQS).
- To **retry** work cleanly if processing fails.

📄 From the source: The post then walks through challenges and solutions.

📄 From the source: **Challenge 1 — exhausting MongoDB connections.** Lambda scales out quickly, which can overwhelm a database connection pool. Hashnode wants to avoid consuming all MongoDB connections because it would affect other parts of their app that share the same database.

- 📄 From the source: **Solution 1** is to use a database “proxy” / HTTP endpoint that manages connections, like the **MongoDB Atlas Data API** (GA on **June 7**, per the post). It reduces the risk of connection exhaustion but can increase latency (one more hop).
- 📄 From the source: Hashnode is not using that yet. Instead they use **Solution 2**: (a) reuse connections by creating them **outside** the Lambda handler so a warm execution environment can reuse them, (b) cap Lambda concurrency via **ReservedConcurrentExecutions: 5**, and (c) cap per-process connections via MongoDB driver **`maxPoolSize`** (default **100**).
- 📄 From the source: The post gives the rule of thumb math:  
  \( \text{ReservedConcurrentExecutions} \times \text{maxPoolSize} \le \text{total DB connections} \)
- 📄 From the source: It also warns about an AWS behavior: SQS→Lambda starts with **five parallel polling connections**, so using reserved concurrency < 5 can cause throttling. The post quotes AWS docs advising: if you use reserved concurrency, set a minimum of **5** concurrent executions to reduce throttling errors.

📄 From the source: **Challenge 2 — exhausting MongoDB CPU.** Even if you cap connections, you can still burn CPU with expensive queries. Their key mitigation is straightforward: ensure queries are covered by **indexes**.

📄 From the source: **Challenge 3 — too many emails in a short period.** Even if SparkPost doesn’t throttle their API, sending a huge burst makes you look spammy. They want to **stretch the send window**.

- 📄 From the source: Their solution is to use SQS→Lambda throughput knobs on the **SendEmail** Lambda: reduce **BatchSize** (how many messages per invocation) and/or cap **ReservedConcurrentExecutions** (how many invocations in parallel).
- 📄 From the source: The blog provides a back-of-the-envelope throughput calculation for sending 100k emails with:
  - `total emails = 100000`
  - `ReservedConcurrentExecutions = 5`
  - `BatchSize = 3`
  - `time between Lambda invocations = 0.1s` (varies, they’ve seen 0.02s to 0.7s)
  - `avg. Lambda execution time = 0.5s` (varies)
  And it concludes: about **4000 seconds ≈ 67 minutes** (very rough).

📄 From the source: **Challenge 4 — sending each email exactly once.** Hashnode uses SQS, but SQS is **at-least-once** delivery: you may receive duplicates. That’s dangerous when the side effect is “send an email through an external provider”.

- 📄 From the source: Their solution is to add a DynamoDB-based **idempotency** table for the SendEmail step. They store one item per “email that should be sent”, keyed by a stable ID.
- 📄 From the source: They explicitly warn: **do not use `messageId`** as the idempotency key, because if you re-run the whole flow (GetUsers again), the same logical email would have different SQS message IDs and could be sent again. Hashnode uses the recipient’s **`userId`** as the stable identifier for that email.
- 📄 From the source: They create an idempotency record at the start via a single DynamoDB write with a **`ConditionExpression`** (no separate read-then-write, to avoid races). They set:
  - `startedAt` when processing begins
  - `completedAt` when processing finishes successfully
  - `ttl` to delete old idempotency items (their example uses **72 hours**)
- 📄 From the source: To allow retries after failures/timeouts, their condition allows a retry if the existing `startedAt` is “old enough” (older than the SQS visibility timeout window), and still blocks if it looks like another Lambda may still be working.
- 📄 From the source: They also mention a practical optimization: using **ReportBatchItemFailures** so that only failed records in a batch return to the queue (instead of re-driving the whole batch).

📄 From the source: **Challenge 5 — SQS message size limit.** SQS messages are limited to **256 KB**, so an email payload might be too large if it contains lots of data.

- 📄 From the source: Their suggested mitigation is a “store the payload elsewhere, enqueue only a reference” approach: store the email payload in **S3** or **DynamoDB** and pass a pointer in the SQS message. Then SendEmail fetches the payload before sending.

📄 From the source: The conclusion: email sending looks simple but involves a lot of edge cases (databases, retries, idempotency, failures). The post aims to show how to identify challenges and find solutions.

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| Hashnode | The product/company sending large volumes of personalized emails weekly. |
| Serverless | Operational style where you rely on managed services (here: Lambda/SQS/EventBridge) and scale automatically, with fewer servers to manage. |
| AWS Lambda | Event-driven compute that runs code per invocation and scales horizontally, but concurrency must be controlled to protect downstream systems. |
| Amazon SQS | Managed queue used as the buffer between pipeline stages, providing at-least-once delivery and retries. |
| At-least-once delivery | A delivery guarantee where a message can be delivered more than once; consumers must handle duplicates safely. |
| Visibility timeout | SQS mechanism that hides a message after receipt for a duration; if not deleted, it becomes visible again and may be reprocessed. |
| Event source mapping (SQS→Lambda) | AWS integration where Lambda polls SQS and invokes a function with a batch of messages. |
| BatchSize | For SQS→Lambda, how many SQS messages are delivered to a single Lambda invocation. |
| ReservedConcurrentExecutions | A per-Lambda cap: the maximum number of concurrent Lambda executions allowed for that function. |
| Throttling | When Lambda invocations are rejected/delayed due to concurrency limits or service-side constraints. |
| Polling connections (SQS→Lambda) | Lambda uses multiple pollers (the post says five initially) to fetch messages from SQS. |
| Dead-letter queue (DLQ) | An SQS queue that receives messages that repeatedly fail processing beyond a configured retry threshold. |
| MongoDB Atlas | Managed MongoDB used as Hashnode’s main data store in this workflow. |
| MongoClient | The MongoDB driver client used by Lambda code to talk to MongoDB. |
| Connection pool | A set of reusable DB connections held open by a client to avoid reconnect overhead and cap total concurrent connections. |
| `maxPoolSize` | MongoDB driver setting that caps the max number of connections in a single client’s pool (default 100 per the post). |
| MongoDB Atlas Data API | An HTTP(S) API that can sit between clients and MongoDB, managing connections for you (not used yet in the post). |
| TCP | Network transport used by database drivers; opening new TCP connections repeatedly is slow. |
| Index | Data structure that makes queries fast (and reduces CPU) by avoiding full scans. |
| SparkPost | External email delivery service used to send the emails in this flow. |
| Amazon SES | Another email service Hashnode uses, but not detailed in this post’s architecture. |
| Idempotency | Processing strategy where reprocessing the same logical input produces the same final outcome (no duplicate side effects). |
| Amazon DynamoDB | NoSQL key-value store used here as an idempotency/lock table for “send exactly once” behavior. |
| ConditionExpression | DynamoDB conditional write expression used to atomically “check and set” without a race-prone read-then-write. |
| `attribute_not_exists` | DynamoDB condition function used to ensure a field/key doesn’t exist before writing. |
| `ConditionalCheckFailedException` | DynamoDB error when a conditional write’s condition is false (used as control flow to skip processing). |
| TTL (time to live) | DynamoDB feature to auto-delete items after a timestamp (used to expire idempotency records). |
| `startedAt` / `completedAt` | Timestamps stored in DynamoDB to track whether processing began and finished successfully. |
| ReportBatchItemFailures | Lambda SQS partial batch response feature to re-drive only failed messages in a batch. |
| 256 KB SQS limit | Maximum SQS message size; large payloads must be stored elsewhere. |
| Claim-check pattern | Messaging pattern where the message contains a pointer to payload stored in external storage (S3/DynamoDB) instead of the payload itself. |
| S3 | Object storage suggested by the post as a place to store large email payloads referenced by SQS messages. |
| “New Followers Weekly” | The post’s example email type, used as this note’s running example. |

## TL;DR (5 bullets max)

- **SQS between Lambdas** lets Hashnode buffer, retry, and throttle each stage of sending 100k weekly personalized emails.
- **Lambda can overwhelm MongoDB** unless you cap concurrency and connection pools: \( \text{ReservedConcurrentExecutions} \times \text{maxPoolSize} \) bounds total connections.
- **Throughput is mostly a knobs problem**: `BatchSize` and reserved concurrency for SendEmail determine whether the send takes minutes or hours.
- **SQS is at-least-once**, so SendEmail must be **idempotent**; Hashnode uses DynamoDB conditional writes keyed by a stable id (userId), not SQS `messageId`.
- **SQS messages are ≤ 256 KB**, so large email payloads need a **claim-check** (store in S3/DDB, send a reference).

## 1. Prerequisites — concepts you need first

### SQS at-least-once delivery + visibility timeout (and why duplicates happen)

**What it is:** SQS delivers messages **at least once**. After a consumer receives a message, SQS hides it for a **visibility timeout**; if the consumer doesn’t delete it in time, the message becomes visible again and can be received again.

**Why it matters here:** If SendEmail processes the same message twice, you can send the same “New Followers Weekly” email twice (bad user experience, spam risk).

**How it works (worked example):**

- 💭 Assumption / hypothetical: `VisibilityTimeout = 60s`, Lambda timeout is `30s`.
- At `t=0`, SendEmail receives message for `userId=42` and starts calling SparkPost.
- At `t=25s`, SparkPost call succeeds, but Lambda crashes before deleting the SQS message.
- At `t=60s`, SQS makes the message visible again.
- A second Lambda receives it and would send another email unless SendEmail is **idempotent** (see the DynamoDB prerequisite below).

### Lambda concurrency vs DB connection pools (ReservedConcurrentExecutions × maxPoolSize)

**What it is:** Lambda scales by running many concurrent executions. A DB client often maintains a **connection pool** with an upper bound (`maxPoolSize`). With multiple concurrent Lambda executions, your worst-case DB connections can be approximated by:

📄 From the source: \( \text{ReservedConcurrentExecutions} \times \text{maxPoolSize} \le \text{total DB connections} \)

**Why it matters here:** Hashnode’s CreateEmails queries MongoDB. If too many Lambda executions spin up too many DB connections, they can exhaust MongoDB’s connection limit and impact the rest of the app.

**How it works (worked example):**

- 📄 From the source: Hashnode sets `ReservedConcurrentExecutions = 5` on CreateEmails.
- 📄 From the source: MongoDB driver default `maxPoolSize = 100` if you don’t set it.
- Worst-case pooled connections from CreateEmails alone: \(5 \times 100 = 500\) connections.
- 🧠 Engineering knowledge: In practice, a single Lambda execution might not fully utilize its pool, but sizing by the worst case keeps you safe under bursts.

### Idempotency with DynamoDB conditional writes (the exact ConditionExpression)

**What it is:** A DynamoDB conditional write lets you atomically “create a lock / idempotency record if allowed” without a separate read. If the condition fails, DynamoDB rejects the write with `ConditionalCheckFailedException`.

**Why it matters here:** SQS can deliver duplicates. SendEmail needs an atomic “only one Lambda gets to send” gate keyed by a stable id (`userId` in the blog).

**How it works (worked example with two concurrent Lambdas):**

📄 From the source: Hashnode’s initial put uses this condition:

```ts
(attribute_not_exists(#startedAt) OR #startedAt <= :startedAt)
AND attribute_not_exists(#completedAt)
```

📄 From the source: It binds:

- `#startedAt` → `"startedAt"`
- `#completedAt` → `"completedAt"`
- `:startedAt` → `now - visibilityTimeoutInSeconds`

Now the race:

1. **Lambda A** starts processing `userId=42` at time `t=1000` (epoch seconds). It tries `PutItem` with `startedAt=1000`.
2. **Lambda B** (duplicate delivery) starts at `t=1002` and also tries `PutItem` with `startedAt=1002`.
3. DynamoDB processes one write first (say A). For A, `attribute_not_exists(startedAt)` is true, and `attribute_not_exists(completedAt)` is also true, so A’s put succeeds.
4. For B, there is now an item with `startedAt=1000` and `completedAt` not set.
5. B evaluates the condition:
   - `attribute_not_exists(startedAt)` is false
   - Check retry clause: `startedAt <= (now - visibilityTimeout)`  
     If B’s `now` is 1002 and visibility timeout is, say, 60 seconds, then `(now - vt) = 942`. `1000 <= 942` is false.
   - `attribute_not_exists(completedAt)` is true (still in progress).
   - Overall condition is false, so B gets `ConditionalCheckFailedException` and **must skip sending**.
6. When A finishes sending, it updates the item to set `completedAt`, so future duplicates are blocked by `attribute_not_exists(completedAt)` being false.

📄 From the source: The key insight is **no separate read+write**; the conditional write is the race-free “check-and-set”.

### BatchSize throttling math (redoing the blog’s 100k calculation step by step)

**What it is:** For SQS→Lambda, `BatchSize` and `ReservedConcurrentExecutions` determine how many messages can be processed “in flight” per wave.

**Why it matters here:** Hashnode wants to avoid sending 100k emails as a burst, so they intentionally tune these knobs to stretch the send window.

**How it works (the blog’s numbers, step by step):**

📄 From the source inputs:

- Total emails \(N = 100000\)
- Reserved concurrency \(C = 5\)
- Batch size \(B = 3\)
- Avg execution time per invocation \(t_\text{exec} = 0.5s\)
- Time between invocations \(t_\text{gap} = 0.1s\) (highly variable)

📄 From the source: Compute “how many invocations” you need if each invocation handles \(B\) emails and you run \(C\) invocations at once (worked example with the actual numbers):

- Emails per “wave” \(= C \times B = 5 \times 3 = 15\) emails at a time.
- Number of waves \(W = N / (C \times B) = 100000 / 15 = 6666.66\) waves.

\[
\text{total parallel Lambda invocations} \approx \frac{N}{C \times B}
= \frac{100000}{5 \times 3}
= 6666.66
\]

📄 From the source: Each wave “costs” about \(t_\text{exec} + t_\text{gap} = 0.5s + 0.1s = 0.6s\), so:

\[
\text{total time} \approx 6666.66 \times 0.6s
= 3999.996s
\approx 4000s
\approx 67 \text{ min}
\]

📄 From the source: The post emphasizes the result is **rough** because both \(t_\text{gap}\) and \(t_\text{exec}\) can vary widely (they’ve seen \(t_\text{gap}\) between 0.02s and 0.7s).

Worked sensitivity example (only changing \(t_\text{gap}\), keeping everything else the same):

| \(t_\text{gap}\) | Per-wave time \(t_\text{exec}+t_\text{gap}\) | Total time \(W \times (t_\text{exec}+t_\text{gap})\) |
|---:|---:|---:|
| 0.02s | 0.52s | \(6666.66 \times 0.52s \approx 3466.66s \approx 57.8\) min |
| 0.10s | 0.60s | \(6666.66 \times 0.60s \approx 4000.00s \approx 66.7\) min |
| 0.70s | 1.20s | \(6666.66 \times 1.20s \approx 8000.00s \approx 133.3\) min |

### ReportBatchItemFailures (partial batch retry for SQS→Lambda)

**What it is:** With SQS→Lambda, a single Lambda invocation receives a batch of records. Without partial batch response, failing one record can cause **the whole batch** to be retried (and potentially reprocessed).

**Why it matters here:** Hashnode mentions using ReportBatchItemFailures to return only failed messages to the queue, which reduces duplicate work and speeds recovery.

**How it works (worked example):**

- 💭 Assumption / hypothetical: BatchSize=3, records are for `userId` 1, 2, 3.
- Lambda sends emails for 1 and 2 successfully but SparkPost fails for 3.
- With partial batch response, Lambda returns “only record 3 failed”, so SQS re-drives only that record, while 1 and 2 are deleted.
- 🧠 Engineering knowledge: In AWS Lambda this is exposed as “partial batch response” where the handler returns an object containing `batchItemFailures` with the failed `itemIdentifier`s. (Exact shape depends on runtime.)

### The 256 KB SQS limit + claim-check pattern

**What it is:** SQS message bodies are limited to **256 KB**. If your payload exceeds that, the send fails.

**Why it matters here:** “New Followers Weekly” is usually small, but some notification types might embed enough personalized content to exceed 256 KB.

**How it works (worked example):**

- Suppose you build a single message containing `userId`, follower list, recommended posts, and HTML fragments, and it serializes to 400 KB.
- Publishing to SQS fails due to the 256 KB limit.
- The claim-check pattern fixes this:
  - Store the full payload in S3 (object key like `emails/new-followers-weekly/42/2026-11-29.json`).
  - Put an SQS message containing only `{ userId: "42", payloadRef: "s3://.../42/..." }`.
  - SendEmail loads the payload from S3, then calls SparkPost.

## 2. The problem

📄 From the source: Hashnode needs to send **hundreds of thousands** of personalized emails weekly. In the example, they send **100k “New Followers Weekly”** emails at a fixed time.

📄 From the source: Key requirements implied by the post:

- **Personalization**: each message depends on user-specific data (followers gained in the last week).
- **Safety for shared dependencies**: MongoDB is used by other parts of Hashnode, so the email pipeline must not exhaust DB connections/CPU.
- **Delivery shaping**: avoid sending 100k emails as a burst to reduce spamminess (and handle email provider throttling in general).
- **Correctness under retries**: queues retry; SQS is at-least-once; sending must be **exactly-once in effect** (no duplicates).
- **Payload constraints**: SQS message size limit is 256 KB.

📄 From the source: The “previous/basic architecture” (Lambda + SQS pipeline) is good for serverless scaling, but it introduces the core problems:

- Lambda’s fast horizontal scaling can overwhelm MongoDB (connections and CPU).
- A queue-driven pipeline needs explicit throughput shaping to avoid bursts.
- At-least-once delivery requires idempotency at the edge where side effects happen (sending email).

## 3. The solution at a glance

```mermaid
flowchart LR
  EB["EventBridge Rule (CRON)"] --> GU["Lambda: GetUsers"]
  GU -->|"batch publish"| FQ["SQS: FollowedUsersQueue"]
  FQ --> CE["Lambda: CreateEmails"]
  CE --> MDB["MongoDB Atlas"]
  CE -->|"publish email payload"| EQ["SQS: EmailsQueue"]
  EQ --> SE["Lambda: SendEmail"]
  SE --> SP["SparkPost API"]

  FQ --> FDLQ["SQS DLQ: FollowedUsersDLQ"]
  EQ --> EDLQ["SQS DLQ: EmailsDLQ"]
```

📄 From the source: Hashnode’s baseline is an SQS-buffered Lambda pipeline. Their key additions are **guardrails** (limit Lambda concurrency and connection pools), **throughput tuning** (BatchSize and reserved concurrency), and **idempotency** (DynamoDB conditions) so that retries never send duplicate emails.

## 4. How it works — step by step

Running example: a single “New Followers Weekly” email for `userId=42`, scheduled for Wednesday 13:00 UTC, containing followers gained in the last 7 days.

### End-to-end flow (numbered)

1. 📄 From the source: **EventBridge CRON** fires at the scheduled time.
2. 📄 From the source: **GetUsers Lambda** queries for users who had new followers in the last week.
3. 📄 From the source: GetUsers publishes one SQS message per user to **FollowedUsersQueue** (in batches).
4. 📄 From the source: **CreateEmails Lambda** consumes FollowedUsersQueue messages.
5. 📄 From the source: CreateEmails fetches additional personalization data from **MongoDB Atlas** (e.g., followers).
6. 📄 From the source: CreateEmails publishes “email data” messages to **EmailsQueue**.
7. 📄 From the source: **SendEmail Lambda** consumes EmailsQueue messages and sends via **SparkPost**.
8. 📄 From the source: If SendEmail fails, SQS will retry; **idempotency** ensures duplicates don’t resend emails.

### Sequence diagram (including idempotency gate)

```mermaid
sequenceDiagram
  participant EB as EventBridge
  participant GU as GetUsers Lambda
  participant FQ as FollowedUsersQueue (SQS)
  participant CE as CreateEmails Lambda
  participant MDB as MongoDB Atlas
  participant EQ as EmailsQueue (SQS)
  participant SE as SendEmail Lambda
  participant DDB as DynamoDB idempotency table
  participant SP as SparkPost

  EB->>GU: Trigger weekly New Followers run
  GU->>FQ: Enqueue userId messages (batched)
  FQ->>CE: Deliver batch of userId messages
  CE->>MDB: Fetch followers gained last 7 days
  CE->>EQ: Enqueue email payload for each userId
  EQ->>SE: Deliver batch of email payloads
  SE->>DDB: PutItem with ConditionExpression (startedAt gate)
  alt Condition passed
    SE->>SP: Send email for userId 42
    SE->>DDB: UpdateItem set completedAt
    SE->>EQ: Delete SQS message
  else Condition failed
    SE->>EQ: Skip and delete, or report success for this item
  end
```

## 5. Deep dive — internals

### Why SQS between Lambdas is the “control plane” for retries and throughput

In simple terms: **SQS queues make each stage independently scalable and retryable**, and they give you knobs (batch size, concurrency, DLQs) to shape load.

📄 From the source: Hashnode uses SQS + DLQs “between Lambdas” so they can adjust throughput and retry failed processing.

Concrete view of what’s stored where:

- **In SQS (durable)**: “work items” (user IDs to process, then email payloads or pointers to payloads).
- **In Lambda memory (ephemeral)**: current batch being processed.
- **In MongoDB (durable)**: follower/user data used to build the email.
- **In DynamoDB (durable)**: idempotency records preventing duplicate sends.

Failure handling sketch (DLQ):

```text
FollowedUsersQueue -> CreateEmails fails repeatedly -> message moved to FollowedUsersDLQ
EmailsQueue        -> SendEmail fails repeatedly   -> message moved to EmailsDLQ
```

🧠 Engineering knowledge: DLQs are a safety valve so poisoned messages don’t retry forever and block progress. They also create an operational workflow: inspect DLQ, fix bug/data, replay.

### Exhausting MongoDB connections: why Lambda scaling is dangerous by default

In simple terms: **Lambda can create DB connection spikes faster than the database can handle**, unless you cap concurrency and pool sizes.

📄 From the source: Hashnode applies three measures:

1. **Reuse connections within a warm Lambda execution environment** by creating the MongoDB client outside the handler.
2. **Cap concurrency** for CreateEmails via `ReservedConcurrentExecutions: 5`.
3. **Cap per-client pool size** via `maxPoolSize` (default 100 if not set).

Worked example: “what happens if you forget to set `maxPoolSize`?”

- 📄 From the source: default `maxPoolSize = 100`.
- 📄 From the source: reserved concurrency = 5.
- So CreateEmails alone might open up to **500** pooled connections worst-case.

🧠 Engineering knowledge: This is why “connection reuse outside handler” matters:

- If you create a new MongoClient inside the handler, you can create a new pool per invocation.
- If the Lambda runs hot with many invocations, you create many pools quickly.
- Putting the client in module scope lets multiple invocations in the same warm environment reuse the same pool.

📄 From the source: There is also an AWS nuance: SQS→Lambda starts with **five pollers**; reserved concurrency less than 5 can lead to throttling because pollers try to invoke more than allowed.

### Exhausting MongoDB CPU: indexing as the “per-query” throttle

In simple terms: **Concurrency caps limit how many queries happen at once, but indexes limit how expensive each query is**.

📄 From the source: The suggested mitigation is to ensure MongoDB queries are covered by indexes, and MongoDB docs recommend indexes when you see high CPU from slow queries.

Tiny worked example (why an index matters):

- Without an index, “followers gained in last 7 days” may scan many records and filter.
- With an index on `(followedUserId, followedAt)`, MongoDB can jump directly to the relevant subset and avoid scanning unrelated rows.

🧠 Engineering knowledge: In production, you’d validate this with `explain()` plans and by watching metrics like scanned documents vs returned documents, and CPU per query.

### Too many emails too fast: using BatchSize + concurrency as a rate limiter

In simple terms: **SQS→Lambda batch size and reserved concurrency act like a coarse rate limiter** for outgoing email.

📄 From the source: Hashnode uses EmailsQueue plus SQS event source mapping settings to “stretch” the send window.

The knobs and their effect:

| Knob | What it changes | Typical impact |
|---|---|---|
| `BatchSize` | messages per invocation | lower batch = fewer emails per invocation, more invocations |
| `ReservedConcurrentExecutions` | invocations in parallel | lower concurrency = fewer parallel sends |
| Lambda execution time | how fast one invocation can send | depends on provider API latency/retries |
| “time between invocations” | scheduling/polling gap | can dominate at scale, per the source |

📄 From the source: With \(N=100000, C=5, B=3\), estimated time is ~67 minutes given their assumed timings.

🧠 Engineering knowledge: This is intentionally approximate because SQS polling, Lambda cold starts, network variance, and provider latency all contribute.

### Exactly-once sending: DynamoDB as an idempotency gate (and why `userId`, not messageId)

In simple terms: **before sending, SendEmail “claims” the right to send by conditionally writing an idempotency item**; if it can’t claim it, it must not send.

📄 From the source: Hashnode uses **`userId`** as the idempotency key because it’s stable across re-runs of the whole workflow; SQS `messageId` is not stable.

Final architecture (with idempotency table):

```mermaid
flowchart LR
  EB["EventBridge Rule (CRON)"] --> GU["Lambda: GetUsers"]
  GU --> FQ["SQS: FollowedUsersQueue"]
  FQ --> CE["Lambda: CreateEmails (ReservedConcurrentExecutions=5)"]
  CE --> MDB["MongoDB Atlas"]
  CE --> EQ["SQS: EmailsQueue"]
  EQ --> SE["Lambda: SendEmail"]
  SE --> DDB["DynamoDB: Idempotency table"]
  SE --> SP["SparkPost API"]
```

📄 From the source: The idempotency record includes:

```ts
interface IdempotencyItem extends IdempotencyItemKey {
  idempotencyId: string;
  startedAt: number;
  completedAt?: number;
  updatedAt: string;
  ttl: number;
}
```

📄 From the source: The conditional put is (repeated from prerequisites because it’s the core mechanism):

```ts
ConditionExpression:
  (attribute_not_exists(#startedAt) OR #startedAt <= :startedAt)
  AND attribute_not_exists(#completedAt)
```

Interpretation table (what each field means operationally):

| State in DynamoDB | What it means | What SendEmail should do |
|---|---|---|
| No item for `idempotencyId` | never attempted | claim it (PutItem), then send |
| Item exists, `completedAt` missing, `startedAt` recent | currently in progress (likely another Lambda) | skip (don’t send) |
| Item exists, `completedAt` missing, `startedAt` old | previous attempt likely failed/timed out | retry is allowed |
| Item exists, `completedAt` present | already sent successfully | skip forever (until TTL expires) |

📄 From the source: This logic relies on configuring SQS `VisibilityTimeout` **higher than Lambda timeout**, otherwise you “often process the same message” concurrently.

### ReportBatchItemFailures: reducing duplicate work during retries

In simple terms: **when processing batches, you want retries to be as small as possible** so success doesn’t get replayed.

📄 From the source: Hashnode uses ReportBatchItemFailures so only failed messages of a batch return to SQS. The post calls it a “nice optimization” and doesn’t explain details.

🧠 Engineering knowledge: Operationally, this works best when each record is independent and your handler:

- attempts to process every record,
- tracks which ones failed,
- returns a partial failure response listing only those records,
- relies on idempotency for safety anyway (because duplicates can still occur).

Concrete worked example (one batch, one failure):

```text
Batch received (BatchSize=3): [msgA(userId=1), msgB(userId=2), msgC(userId=3)]
Processing result:             [ok,            ok,            fail]
Return to Lambda/SQS:          only msgC is marked failed
SQS retry behavior:            only msgC is retried, msgA and msgB are deleted
```

🧠 Engineering knowledge: The partial batch response is typically returned as something like:

```json
{
  "batchItemFailures": [
    { "itemIdentifier": "msgC-messageId" }
  ]
}
```

🧠 Engineering knowledge: Note that `itemIdentifier` is usually the **SQS record’s identifier for that batch** (often the SQS message ID). This is separate from the idempotency key you choose for “exactly-once effect” (Hashnode warns not to use `messageId` as the idempotency ID for re-runs).

### Large email payloads: claim-check pattern for the 256 KB limit

In simple terms: **if the email payload could exceed SQS limits, store it elsewhere and pass only a pointer**.

📄 From the source: Hashnode suggests storing the payload in S3 or DynamoDB and passing the reference in SQS.

Concrete message shapes (example):

```json
// Option A: inline payload (works only if <= 256 KB)
{
  "emailType": "new-followers-weekly",
  "userId": "42",
  "followers": [{"id":"u9","name":"Sam"}, {"id":"u10","name":"Priya"}],
  "weekStart": "2026-11-22",
  "weekEnd": "2026-11-29"
}
```

```json
// Option B: claim-check pointer (safe for large payloads)
{
  "emailType": "new-followers-weekly",
  "userId": "42",
  "payloadRef": {
    "store": "s3",
    "bucket": "hashnode-email-payloads",
    "key": "new-followers-weekly/42/2026-11-29.json"
  }
}
```

🧠 Engineering knowledge: Using S3 also gives you debuggability (you can inspect the payload later) and can reduce queue costs (smaller messages), but you must manage data lifecycle, access control, and cleanup.

## 6. Scaling & performance math

📄 From the source: The post provides a rough estimate of sending **100k** emails by tuning `ReservedConcurrentExecutions` and `BatchSize`.

### Re-deriving the blog’s estimate (carefully)

Define:

- \(N\): total emails
- \(C\): reserved concurrency
- \(B\): batch size
- \(t_\text{exec}\): average Lambda execution time per invocation
- \(t_\text{gap}\): “time between Lambda invocations” (poll/scheduling gaps)

📄 From the source: They estimate the number of “waves” of invocations as:

\[
W = \frac{N}{C \times B}
\]

📄 From the source: With \(N=100000, C=5, B=3\):

\[
W = \frac{100000}{15} = 6666.66
\]

📄 From the source: Total time is approximated as:

\[
T \approx W \times (t_\text{exec} + t_\text{gap})
\]

📄 From the source: With \(t_\text{exec}=0.5s\) and \(t_\text{gap}=0.1s\):

\[
T \approx 6666.66 \times 0.6s \approx 4000s \approx 67 \text{ minutes}
\]

📄 From the source: This is “highly dependent on varying inputs”; the blog reports observing \(t_\text{gap}\) in \([0.02s, 0.7s]\).

### What the real bottleneck is (and how the design addresses it)

🧠 Engineering knowledge: The bottleneck in systems like this is usually **the slowest constrained resource**, which can change depending on settings:

- If MongoDB connections are tight, **CreateEmails** is bottlenecked by DB connection pool and query time.
- If MongoDB CPU is high, **CreateEmails** is bottlenecked by query efficiency (indexes).
- If SparkPost/API latency dominates, **SendEmail** is bottlenecked by provider RTT + retries.
- If you cap concurrency too low, **Lambda concurrency** becomes the bottleneck (you are intentionally rate limiting).

📄 From the source: Hashnode’s architecture addresses this by:

- inserting queues to buffer and decouple stages,
- limiting concurrency where downstream systems are fragile (MongoDB),
- tuning batch size and concurrency where you want “gentle throughput” (email sending),
- using idempotency to survive retries safely.

### What changes at 10x / 100x scale

💭 Assumption / hypothetical: If “100k weekly” became “1M weekly” (10×) or “10M weekly” (100×), you’d likely need to:

- Increase parallelism carefully while maintaining DB limits (or move personalization computation away from MongoDB at send time).
- Add stronger rate limiting aligned to provider quotas and reputation management (per-domain/per-ISP pacing).
- Improve payload handling (claim-check becomes mandatory).
- Add richer observability: per-stage lag, DLQ alarms, duplicate-suppression metrics, provider response codes.

## 7. Design decisions & alternatives

📄 From the source: Hashnode chose a Lambda + SQS pipeline and added targeted mechanisms (connection controls, idempotency, throughput tuning) rather than moving to heavier orchestration.

Comparison of pacing / orchestration approaches:

| Approach | Pros | Cons | When to choose |
|---|---|---|---|
| SQS + Lambda knobs (BatchSize, reserved concurrency) | Simple, cheap, leverages managed retries | Coarse pacing, timing variance | When “roughly N/min” is acceptable |
| Step Functions + Wait (batching) | Precise pacing, explicit workflow state | More complexity/cost | When timing guarantees matter |
| Dedicated worker service (ECS/K8s) | Full control over concurrency, connection pools, pacing | More ops burden | When you need tight control and stable load |
| Provider-native bulk sending features | Offloads deliverability & pacing | Vendor lock-in, less customization | When personalization is limited and bulk APIs fit |

Alternative for DB connection risk:

| Option | Idea | Tradeoff |
|---|---|---|
| MongoDB Atlas Data API | HTTP endpoint manages DB connections | Added latency and potential cost, different query interface |
| Caching / precompute | Precompute follower counts/lists earlier | More storage and pipeline complexity |
| Stream follower events | Build a weekly summary table via streaming | More infra, but lower read amplification at send time |

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| MongoDB connection pool exhausted | MongoDB metrics, elevated connection count, timeouts | CreateEmails fails, backlog grows in FollowedUsersQueue | Reduce reserved concurrency, reduce `maxPoolSize`, drain queue slowly | Size pools via \(C \times \text{maxPoolSize}\), reuse clients outside handler |
| MongoDB CPU saturated | Atlas CPU metrics, slow queries | Higher latency, timeouts, retries | Add/adjust indexes, reduce query cost | Ensure queries are indexed (per source) |
| SendEmail burst looks spammy | Provider feedback, bounce/complaint rates | Deliverability damage | Lower BatchSize/concurrency, adjust schedule | Pacing via queue knobs; monitor deliverability |
| SparkPost transient failure | HTTP 5xx/timeout metrics | Retries, queue backlog | Retry with backoff, rely on SQS redrive | Idempotency + DLQ for repeated failures |
| SQS duplicate delivery | Same user processed twice, observed via logs | Duplicate send risk | Idempotency gate blocks duplicates | DynamoDB conditional writes keyed by stable id |
| Visibility timeout too low | Same message processed concurrently | Duplicate sends, wasted work | Increase visibility timeout > Lambda timeout | Set VisibilityTimeout higher than Lambda timeout (per source) |
| DynamoDB conditional failures spike | Increased `ConditionalCheckFailedException` | Work skipped; if misconfigured could drop sends | Inspect condition logic/clock drift | Correct condition, ensure retries allowed only when safe |
| Partial batch response not used | Batch retries even if one item failed | More duplicates, more load | Enable partial batch response | Use ReportBatchItemFailures (mentioned in source) |
| Payload exceeds 256 KB | SQS send fails | Emails not enqueued | Switch to claim-check | Store payload in S3/DDB and pass reference |
| Poisoned message loops | DLQ grows | Stuck notifications for subset | Inspect DLQ, fix data/bug, replay | DLQ alarms, validation, schema/versioning |

Operational checklist (what you’d monitor):

- Queue depth and age for FollowedUsersQueue and EmailsQueue
- DLQ message count
- Lambda concurrency and throttles
- MongoDB connections + CPU
- DynamoDB conditional failures and write latency
- Provider API success/failure rate and latency

## 9. Critical evaluation

Strengths:

- 📄 From the source: Clear decomposition into stages with SQS buffers makes retries and throughput tuning straightforward.
- 📄 From the source: Practical idempotency design avoids duplicate emails even with at-least-once delivery.

Weaknesses / hidden assumptions:

- 🧠 Engineering knowledge: The pacing math relies on averages; tail latency and bursts can still happen.
- 🧠 Engineering knowledge: Using `userId` as idempotency key assumes one email per user per run; if you later send multiple variants to the same user in one period, you need a compound key (e.g., `userId#emailType#weekStart`).
- 🧠 Engineering knowledge: Claim-check introduces new failure modes (missing payload objects, permissions, lifecycle).

Improvements you might consider:

- Add explicit per-email-type idempotency IDs (to support multiple campaigns)
- Store provider response IDs for auditability
- Add replay tooling for DLQs with safeguards (idempotency-aware replay)

## 10. Interview angle (Staff / Principal)

How to present this design:

- Start with the real constraint: **SQS is at-least-once**, so you must make the side-effecting stage idempotent.
- Then explain safety for shared dependencies: bound MongoDB connections via **concurrency × pool size**.
- Finally discuss deliverability and pacing: **batch size + concurrency** as a coarse rate limiter.

Follow-up questions (with answers):

1. **Why not rely on SQS exactly-once?**  
   <details><summary>Answer</summary>📄 From the source: SQS is at-least-once, so duplicates can happen. You design consumers to be idempotent and add a durable “already processed” gate, like DynamoDB conditional writes.</details>

2. **Why is “read then write” for idempotency unsafe?**  
   <details><summary>Answer</summary>📄 From the source: two Lambdas can read “no item” concurrently and both write, causing a race and duplicate sends. A single conditional write is atomic and race-free.</details>

3. **Why must visibility timeout be greater than Lambda timeout?**  
   <details><summary>Answer</summary>📄 From the source: if the message becomes visible while the first Lambda might still be running, another Lambda can pick it up and run concurrently. Setting visibility timeout > Lambda timeout reduces concurrent duplicate processing.</details>

4. **How do you choose reserved concurrency for CreateEmails?**  
   <details><summary>Answer</summary>Use the bound \(C \times \text{maxPoolSize}\) to stay below MongoDB connection limits, then validate with observed connection usage and MongoDB CPU. Hashnode uses `ReservedConcurrentExecutions=5` in the post.</details>

5. **What breaks if your email payload exceeds 256 KB?**  
   <details><summary>Answer</summary>📄 From the source: SQS rejects the message. Use a claim-check pattern: store payload in S3/DDB and send a reference in SQS.</details>

6. **What’s the benefit of ReportBatchItemFailures?**  
   <details><summary>Answer</summary>📄 From the source: only failed records are retried, reducing duplicate work and speeding recovery. It complements idempotency.</details>

Common mistakes to call out:

- Using SQS `messageId` as the idempotency key (breaks re-runs)
- Setting visibility timeout lower than Lambda timeout
- Forgetting to bound MongoDB connections (pool defaults can be large)

## 11. Key insights & reusable patterns

- **Queues between stages** create explicit backpressure points and decouple failure domains.
- **Idempotency belongs at the side effect boundary** (sending email), not just upstream.
- **Conditional writes** are a clean “distributed lock” primitive when scoped to one key.
- **Pacing via concurrency and batch size** is simple and often “good enough”.
- **Claim-check pattern** is the standard fix for message size limits.

## 12. Common misconceptions

- “If I use SQS, I won’t get duplicates.”  
  📄 From the source: SQS is at-least-once, so you must design for duplicates.

- “I can read DynamoDB to check, then write to claim.”  
  📄 From the source: that creates race conditions; use a single conditional write.

- “Reserved concurrency is the same as SQS polling concurrency.”  
  📄 From the source: Lambda starts with five SQS polling connections regardless; reserved concurrency caps actual executions and can cause throttles if set too low.

## 13. Revision cheat sheet

- **Bound MongoDB connections**: \( \text{ReservedConcurrentExecutions} \times \text{maxPoolSize} \le \text{DB connection limit} \)
- **SQS duplicates are normal**: design for at-least-once.
- **VisibilityTimeout > Lambda timeout** to avoid concurrent duplicates.
- **Idempotency key must be stable** across re-runs (e.g., `userId`, not `messageId`).
- **Throttle sending** with `BatchSize` and reserved concurrency.
- **Payload too big**: use claim-check (S3/DDB + pointer).

## 14. Self-test questions

1. Why can SQS deliver a message twice, and what does visibility timeout do?
   <details><summary>Answer</summary>SQS is at-least-once. Visibility timeout hides a received message temporarily; if not deleted, it reappears and can be received again.</details>

2. If CreateEmails has `ReservedConcurrentExecutions=5` and MongoDB `maxPoolSize=100`, what’s the worst-case pooled connections created by that Lambda?
   <details><summary>Answer</summary>\(5 \times 100 = 500\) connections.</details>

3. Why does Hashnode avoid using `messageId` as the idempotency key?
   <details><summary>Answer</summary>Because message IDs change when re-running the pipeline; you could resend the same logical email. A stable key like `userId` prevents that.</details>

4. In the blog’s condition, why does `startedAt <= :startedAt` enable retries?
   <details><summary>Answer</summary>Because `:startedAt` is “now minus visibility timeout”. If the existing `startedAt` is older than that, the prior attempt likely timed out and it’s safe to retry.</details>

5. Recompute the blog’s invocation count for 100k emails with `C=5` and `B=3`.
   <details><summary>Answer</summary>\(100000 / (5 \times 3) = 6666.66\) invocations (approx).</details>

6. What problem does ReportBatchItemFailures solve?
   <details><summary>Answer</summary>It allows only failed records in a batch to be retried, rather than reprocessing the entire batch.</details>

7. What’s the standard fix if an SQS payload might exceed 256 KB?
   <details><summary>Answer</summary>Use a claim-check: store the payload in S3/DDB and pass a reference in the message.</details>

## ✅ Source coverage map

| Source section / point | What it says (1 line) | Where covered in this note |
|---|---|---|
| Title + premise | Sending hundreds of thousands of personalized emails weekly with AWS serverless | 📰 plain English; §2 |
| Context | AWS serverless backend, MongoDB Atlas storage, SparkPost, SES also used | 📰 plain English; Keywords; §2 |
| “I won’t write all code” | Focus on concepts and architecture, not full implementation | 📰 plain English |
| Example Email | “New Followers Weekly” email example | 📰 plain English; running example in §4 |
| 100k at 13:00 UTC | Assume 100k sent weekly Wednesday 13:00 UTC | 📰 plain English; §2; §6 math |
| Basic Architecture overview | EventBridge CRON → GetUsers → FollowedUsersQueue → CreateEmails → EmailsQueue → SendEmail → SparkPost | §3 diagram; §4 steps; §4 sequence |
| Reason for queues + DLQs | Adjust throughput and retry messages easily | 📰 plain English; §5 “SQS control plane”; §8 ops |
| Challenge: MongoDB connections | Lambda scale can exhaust DB connections | 📰 plain English; §5 connections deep dive; §8 |
| Solution 1 (Data API) | Atlas Data API manages connections; GA June 7; adds latency | 📰 plain English; Keywords; §7 alternatives |
| Solution 2 (connection reuse) | Create DB connection outside handler to reuse in warm Lambda | 📰 plain English; §5 connections deep dive |
| Solution 2 (reserved concurrency) | Set `ReservedConcurrentExecutions: 5` | 📰 plain English; §5; §10 Q4 |
| AWS note on pollers | SQS→Lambda starts with 5 polling connections; reserved concurrency <5 can throttle; docs recommend min 5 | 📰 plain English; §5 connections deep dive; §12 misconceptions |
| Solution 2 (maxPoolSize) | MongoClient `maxPoolSize` default 100 | 📰 plain English; Keywords; §1 prerequisite; §14 Q2 |
| Connection math | ReservedConcurrentExecutions × maxPoolSize <= total connections | 📰 plain English; §1 prerequisite; §13 cheat sheet |
| Note: Atlas Serverless | Mentioned as an option but they won’t switch yet | 📰 plain English; §7 alternatives |
| Challenge: MongoDB CPU | Risk of CPU exhaustion | 📰 plain English; §5 CPU deep dive; §8 |
| CPU solution | Ensure queries use indexes | 📰 plain English; §5 CPU deep dive |
| Challenge: burst sending | Too many emails quickly can be spammy; provider throttling may exist | 📰 plain English; §2; §5 pacing |
| Throughput solution | Use EmailsQueue + BatchSize + reserved concurrency to restrict throughput | 📰 plain English; §5 pacing; §6 math |
| Throughput code inputs | 100000, C=5, B=3, gap=0.1s, exec=0.5s | 📰 plain English; §1 prerequisite; §6 math |
| Invocation count | 100000/(5*3)=6666.66 | 📰 plain English; §1 prerequisite; §14 Q5 |
| Time estimate | 4000s ≈ 67 min; rough due to variance | 📰 plain English; §1 prerequisite; §6 |
| Note on gap variability | gap seen between 0.02s and 0.7s | 📰 plain English; §6 |
| Challenge: exactly-once | Don’t want to send same email twice; need retries | 📰 plain English; §2; §5 idempotency |
| SQS at-least-once quote | SQS may deliver message copies; design idempotent consumers | 📰 plain English; §1 SQS prerequisite |
| Add DynamoDB table | Use DDB to track processed messages | 📰 plain English; §5 idempotency diagram |
| Don’t use messageId | messageId changes on re-run; use stable id like userId | 📰 plain English; §5 idempotency; §10 Q5 |
| Idempotency item schema | `idempotencyId`, `startedAt`, `completedAt`, `updatedAt`, `ttl` | §5 idempotency; Keywords |
| ConditionExpression base | Use `attribute_not_exists(idempotencyId)` idea; then improve for retries | 📰 plain English; §1 DDB prerequisite |
| “No read+write” warning | Separate read/write causes races with parallel Lambdas | 📰 plain English; §1 DDB prerequisite; §10 Q2 |
| Retry condition explanation | Allow retry if startedAt older than visibility timeout; require visibility timeout > Lambda timeout | 📰 plain English; §1 DDB prerequisite; §5 idempotency; §8 |
| PutItemInput code excerpt | Exact ConditionExpression with `startedAt` and `completedAt` plus `:startedAt` value | §1 DDB prerequisite (exact expression); §5 repeats |
| TTL value | ttl created with `createTtlInMin(60*72)` (72 hours) | 📰 plain English; Keywords; §5 idempotency |
| ReportBatchItemFailures mention | Only return failed messages of batch to SQS, optimization | §1 prerequisite; §5 deep dive; §8 failure table |
| Challenge: 256KB limit | SQS message size limit 256 KB | 📰 plain English; §1 prerequisite; §5 claim-check; §10 Q5 |
| Large payload solution | Store payload in S3/DDB and pass reference | 📰 plain English; §5 claim-check; §7 alternatives |
| Conclusion | Email sending has many considerations, handle edge cases; post aims to show thought process | 📰 plain English; §11 insights |

## References

- 📄 From the source: Jannik Wempe, Hashnode — “How We Send Mass Personalised Emails using AWS Serverless Technologies?” (Jul 20, 2022). Primary text read from the Internet Archive snapshot linked above.
- 🧠 Engineering knowledge: AWS Lambda SQS partial batch response (“ReportBatchItemFailures”) behavior and general claim-check pattern description (industry-standard messaging pattern).
