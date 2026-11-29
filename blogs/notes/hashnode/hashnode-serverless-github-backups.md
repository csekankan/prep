# How We Leverage Serverless for Backing up Your Posts — Explained
> **Source:** [How We Leverage Serverless for Backing up Your Posts](https://engineering.hashnode.com/serverless-github-backups) · Hashnode · Sandro Volpicella · Mar 30, 2022
> **Concept:** 08-cloud-kubernetes-and-cost
> **Related sources used:** none
> **Access notes:** `engineering.hashnode.com` was returning HTTP 500/504 at the time of writing, so the source text was read from an Internet Archive snapshot (Oct 2024). Images/screenshots were not captured there, so diagrams are recreated from the article text and any “see screenshot” references are explained in words.
> **Reading time:** ~45 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

📄 From the source: Hashnode’s product promise includes **data ownership**. If a user wants to leave Hashnode for another platform (or host their own blog), Hashnode wants that export to be easy. One concrete feature is: **backup your posts to GitHub**.

📄 From the source: Hashnode already supported backing up **newly created or updated posts** to GitHub for some time. But after Hashnode “opened up team publications to everybody”, they wanted to let users also backup **all older posts**, via a “**Backup All My Posts**” button.

📄 From the source: A “simple server” running a **long-running blocking process** was not a good fit for this workflow, so they chose a **serverless** approach on AWS.

📄 From the source: The key constraints they had to meet were:

- **Outsource it from the main API** (don’t load the core request path).
- **GitHub commits cannot be happening at the same time** (they learned this “the hard way”).
- **Users should see progress** (“loading state”, e.g. “5/6 backups succeeded”).

📄 From the source: Their architecture uses multiple AWS services plus MongoDB:

- **Hashnode API** runs as a serverless function on **Vercel**. When the user clicks “Backup All My Posts”, that API enqueues a job containing `publicationId` and `userId`.
- **SQS** is the queue that stores that job and triggers workers by having them poll. In AWS, the “worker” is an **AWS Lambda** function triggered by SQS events.
- A **Lambda** function is the main worker: it fetches all posts for the publication and then backs them up to GitHub, one by one.
- **API Gateway WebSocket** provides a persistent connection to the user’s browser so Hashnode can stream progress updates while the asynchronous job runs.
- Because AWS components are stateless, they persist a mapping from **WebSocket `connectionId` → `userId`** in **DynamoDB**, and add a secondary index to look up `connectionId` by `userId`.
- **MongoDB** stores the per-post result state (success/failure) so the dashboard can show a stable list after the job completes.

📄 From the source: To backup to GitHub, users must install a **GitHub App**. Hashnode receives and securely stores an access token for that user.

📄 From the source: Infrastructure is provisioned with **AWS CDK** in TypeScript. WebSockets in CDK were “not super straightforward” because the CDK L2 WebSocket constructs are in “alpha” and shipped as separate packages:

- `@aws-cdk/aws-apigatewayv2-alpha`
- `@aws-cdk/aws-apigatewayv2-integrations-alpha`

📄 From the source: Their WebSocket API has 3 routes:

- `connect`: save `connectionId` and `userId` to DynamoDB
- `disconnect`: delete the connection record
- `default`: send a message to a `connectionId`

📄 From the source: They show CDK code that wires those routes to a single Lambda integration (`websocketHandler`) and separately show the DynamoDB table + GSI (`byUserId`) for the connection map.

📄 From the source: Their WebSocket handler Lambda bundles TypeScript with CDK’s `NodejsFunction`. They use:

- `memorySize: 1024`
- `timeout: 30 seconds`
- `runtime: NODEJS_14_X`
- `handler: main`
- `entry: ./functions/githubBackup/websocketHandler/index.ts`
- environment variables including `topicArn` and `TABLE_NAME`

📄 From the source: To send data to the browser, they use `AWS.ApiGatewayManagementApi` and `postToConnection` with a JSON payload.

📄 From the source: On the client side, the backup dashboard opens a WebSocket connection with `?userId=...` (in a legacy Next.js class component), listens for messages, and updates React state so the UI can tick posts as “finished”.

📄 From the source: For the actual GitHub backup logic, the worker does:

1. Get all posts for a `publicationId`
2. Get the user’s GitHub access
3. Loop through posts
4. For each post, backup it to GitHub

📄 From the source: They use **Octokit** (GitHub’s official SDK). They originally wanted to backup all posts concurrently for speed, but they cannot do “two commits at the same time” because commits must have an order, so they switched to a sequential loop.

📄 From the source: In “Future Work”, they note their WebSocket solution feels complex (especially the DynamoDB mapping) and propose avoiding Lambda entirely by using **API Gateway Request/Response Templates**. They warn that doing this in CDK requires dropping down to low-level **CloudFormation (CFN) constructs**, which is hard to tweak.

📄 From the source: They conclude this is a “typical example” of how Hashnode leverages AWS serverless, and encourage readers to look at careers / DM on Twitter.

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| Hashnode | The blogging platform whose engineering team built “backup posts to GitHub”. |
| Data ownership | A product promise: users can take their content with them, which motivates GitHub backups. |
| Publication | A Hashnode container of posts; the job is keyed by `publicationId`. |
| Backup All My Posts | The UI button that triggers the asynchronous “backup older posts” workflow. |
| Serverless | A deployment model where code runs in managed services (like Lambda) without owning servers; you pay per use. |
| Vercel | Hosting/runtime where Hashnode’s main API runs as a serverless function (per the source). |
| AWS | Hashnode’s cloud provider for this workflow (per the source). |
| SQS (Simple Queue Service) | AWS message queue used to decouple the request from the long-running backup work. |
| Message queue | A buffer that stores jobs/events until workers process them, enabling async workflows and backpressure. |
| Worker | Code that consumes jobs from a queue and performs the real work; here, an SQS-triggered Lambda. |
| AWS Lambda | Function-as-a-service compute used for the backup worker and the WebSocket handler. |
| API Gateway (WebSocket API) | AWS-managed WebSocket server that can route connect/disconnect/messages to Lambda integrations. |
| WebSocket | A persistent, bidirectional connection between browser and server, used for progress updates. |
| Stateless | Having no durable memory between invocations; many serverless components behave like this. |
| `connectionId` | API Gateway’s identifier for a live WebSocket connection. |
| DynamoDB | AWS NoSQL key-value/document DB used to store the `connectionId`↔`userId` mapping. |
| Partition key | The primary key in DynamoDB that determines item identity and (physically) its distribution. |
| GSI (Global Secondary Index) | A DynamoDB index that enables querying by an alternate key; used to query by `userId`. |
| `byUserId` index | The specific GSI name in the source that maps `userId` → `connectionId`. |
| MongoDB | Hashnode’s main datastore (per the source), used here to persist per-post backup results. |
| Backup status | The stored result per post (success/failure) so the dashboard can show an overview. |
| GitHub App | A GitHub integration installed by the user, used to obtain an access token for API calls. |
| Access token | A credential that authorizes GitHub API calls on behalf of the user/repo. |
| Octokit | GitHub’s official SDK, used to create commits/files for backups. |
| GitHub API rate limit | A cap on how many API calls a token can make per time window; relevant when backing up many posts. |
| Idempotency | Designing operations so retries don’t create duplicates or corrupt state (crucial with SQS/Lambda retries). |
| Retry with backoff | A strategy for handling transient failures by retrying after increasing delays. |
| Exactly-once (myth) | 💭 Assumption / hypothetical: a property many systems want; SQS+Lambda typically gives at-least-once delivery, so you must design for duplicates. |
| At-least-once delivery | The queue/worker may deliver the same message more than once; your code must handle duplicates safely. |
| CDK (Cloud Development Kit) | AWS infrastructure-as-code toolkit; lets you define resources in TypeScript (per the source). |
| CloudFormation (CFN) | AWS’s lower-level IaC system; CDK synthesizes to CFN templates. |
| L2 construct | Higher-level CDK abstraction; WebSocket L2 constructs were alpha/separate packages in the source. |
| `NodejsFunction` | CDK construct that bundles TypeScript/JS for Lambda deployment (per the source). |
| `ApiGatewayManagementApi` | AWS SDK client used by backend code to call `postToConnection` and push data to WebSockets. |
| `postToConnection` | API call that sends a message to a specific WebSocket `connectionId`. |
| Next.js (legacy repo) | The frontend framework used for the dashboard page (per the source), using class components. |
| `componentDidMount` | React class lifecycle method where the client opens the WebSocket connection. |

## TL;DR (5 bullets max)

- **Hashnode moved “backup all posts to GitHub” to an async, serverless workflow** so their main API stays fast and the job can run independently.
- **SQS + Lambda** handles the long-running “loop through posts and commit to GitHub” work, while a **WebSocket** streams progress back to the browser.
- **DynamoDB stores a `userId` ↔ `connectionId` mapping** (via a GSI) so backend workers can target progress messages to the right user connection.
- **GitHub commits must be serialized** (no concurrent commits to the same repo), so the worker backs up posts sequentially, even if it’s slower.
- **To be production-safe, you must design for rate limits and retries** (GitHub API limits, SQS/Lambda duplicates) with idempotency and backoff. 🧠

## 1. Prerequisites — concepts you need first

### 1.1 Asynchronous jobs with a queue (SQS mental model)

**What it is:** A queue is a durable buffer for work items. Producers enqueue jobs quickly; workers dequeue and process them later.

**Why it matters here:** Clicking “Backup All My Posts” must return fast, but the backup itself can take a long time and can fail/retry.

**How it works (tiny example):** The API enqueues `{"publicationId":"pub_7","userId":"u_123"}`. A worker polls, receives it, and starts processing. If the worker crashes mid-way, the job can become visible again and be retried (so you must handle duplicates).

### 1.2 Lambda execution model (timeouts, retries, statelessness)

**What it is:** AWS Lambda runs your function in short-lived execution environments, with configured timeouts and event-driven triggers.

**Why it matters here:** The backup worker is triggered by SQS. Failures can cause retries, and long loops must fit within Lambda’s timeout limits.

**How it works (tiny example):** If the Lambda timeout is 5 minutes but backing up 2,000 posts takes longer, the invocation will be killed. The SQS message will later be retried, so your system needs checkpointing/idempotency to avoid re-committing the same posts.

### 1.3 WebSockets for progress updates (why HTTP polling isn’t enough)

**What it is:** A WebSocket is a persistent TCP-based connection that lets the server push messages to the browser at any time.

**Why it matters here:** The backup runs asynchronously, so the initial API call can’t “hold the request open” to stream progress.

**How it works (tiny example):** Browser opens `wss://.../backup?userId=u_123`. Backend sends `{postId:"p9", status:"success"}` after each post. The UI updates “1/6 complete” without refreshing.

### 1.4 DynamoDB keys + a GSI (how the mapping lookup works)

**What it is:** DynamoDB stores items by a primary key. A GSI lets you query the same table by a different key.

**Why it matters here:** API Gateway gives you `connectionId`, but backend workers naturally know `userId`. You need both directions.

**How it works (tiny example):** Table primary key: `connectionId="abc"`. Item: `{connectionId:"abc", userId:"u_123"}`. GSI `byUserId` lets you query with `userId="u_123"` and get the `connectionId` to message.

### 1.5 GitHub API rate limits (why “loop through posts” can fail)

**What it is:** GitHub limits the number of API requests per token in a time window. When you exceed it, you get `403` responses with rate-limit headers.

**Why it matters here:** Backing up many posts can require many GitHub API calls (create/update file content, create commit/tree, etc.). The worker must throttle or retry later.

**How it works (tiny example):** 💭 Assumption / hypothetical: If one post requires ~3 GitHub API calls and you have 2,000 posts, that’s ~6,000 calls. If the token budget is lower than that per hour, you must pace requests (sleep) or split work across time windows, otherwise you’ll get hard failures.

### 1.6 Idempotent retries (how to survive duplicates and transient failures)

**What it is:** Idempotency means doing the “same” operation twice has the same effect as doing it once.

**Why it matters here:** SQS/Lambda can deliver duplicate messages. Also, network calls to GitHub/MongoDB can time out after the remote side already performed the action.

**How it works (tiny example):** When backing up `postId="p9"`, write a MongoDB record with a unique key `(publicationId, postId)` and a state machine: `pending → success|failed`. Only attempt a GitHub commit if the state is `pending`. If the job retries, it sees `success` and skips.

### 1.7 Why “two commits at the same time” breaks (ordering in Git)

**What it is:** Git history is a chain. Two commits racing to update the same branch both reference a base commit; the “second writer” may conflict or be rejected.

**Why it matters here:** The source explicitly says GitHub doesn’t allow two commits at nearly the same time in their approach, so they serialize post backups.

**How it works (tiny example):** Both workers read `main` at commit `A`. Worker1 creates `B` on top of `A` and pushes. Worker2 tries to create `C` on top of `A`, but `main` is now at `B`. Without a rebase/merge step, `C` can’t be applied cleanly, so you avoid concurrency.

## 2. The problem

📄 From the source: Hashnode’s original GitHub backup behavior only covered **newly created or updated posts**. After enabling more users to create “team publications”, Hashnode wanted users to backup older historical posts too.

📄 From the source: Requirements and constraints:

- **Functional**:
  - User can click “Backup All My Posts” for a publication.
  - System backs up every post to GitHub (via the user’s GitHub App installation).
  - User sees real-time progress (“5/6 succeeded”) and a final per-post status list.
- **Non-functional**:
  - Must be **decoupled from the main API** (so API latency and availability aren’t tied to backups).
  - Must ensure **commit ordering** (no concurrent commits for the same repo/branch).
  - Must work **asynchronously** and tolerate retries/failures in serverless infrastructure.

🧠 Engineering knowledge: A “backup everything” button is deceptively tricky because it turns one user click into **N network writes** (one per post) against an external API (GitHub) with strict rate limits and consistency constraints.

## 3. The solution at a glance

```mermaid
flowchart TD
  B["Browser: /PUBLICATION/dashboard/backup"] -->|"1) Click Backup All My Posts"| HV["Hashnode API (Vercel function)"]
  HV -->|"2) Enqueue {publicationId,userId}"| Q["SQS: backup-jobs queue"]
  Q -->|"3) Trigger/poll"| W["Lambda: backup worker"]
  W -->|"4) Read posts for publication"| HAPI["Hashnode data/API (posts)"]
  W -->|"5) Read GitHub token"| TOK["Token store (secure)"]
  W -->|"6) Commit post content (sequential)"| GH["GitHub API (via Octokit)"]
  W -->|"7) Persist per-post result"| MDB["MongoDB (backup status)"]
  W -->|"8) Emit progress {userId,postId,status}"| WSEND["WebSocket sender"]
  WSEND -->|"9) Lookup connectionId by userId"| DDB["DynamoDB: connections (GSI byUserId)"]
  WSEND -->|"10) postToConnection(connectionId)"| APIGW["API Gateway WebSocket"]
  APIGW -->|"11) Push message"| B
```

📄 From the source: The key idea is **separation of concerns**: the main API does only the fast enqueue, the worker does the slow loop, and WebSockets handle user-visible progress. DynamoDB provides the missing state needed for “serverless WebSockets”.

## 4. How it works — step by step

We’ll trace **one post** end-to-end: `postId="p_42"` in `publicationId="pub_7"` for `userId="u_123"`. The user wants this post backed up into `repo="u_123/hashnode-backup"` as `posts/p_42.md`.

### 4.1 Numbered flow (the “happy path”)

1. **Browser loads the backup dashboard** and opens a WebSocket:
   - `wss://<api-gw>/backup?userId=u_123` (per the source’s client snippet).
2. **API Gateway accepts the connection** and assigns a `connectionId="c_abc"`.
3. **WebSocket connect route stores mapping** in DynamoDB:
   - item: `{connectionId:"c_abc", userId:"u_123"}`
4. **User clicks “Backup All My Posts”**.
5. **Hashnode API (Vercel function) enqueues a job** into SQS:
   - message body: `{publicationId:"pub_7", userId:"u_123"}`
6. **SQS triggers the backup worker Lambda** with that message.
7. **Worker fetches all posts** for `publicationId="pub_7"` (source says “get all posts by publicationId”).
8. **Worker loads the GitHub token** for `userId="u_123"` (from “we receive an access token … save securely”).
9. **Worker loops posts sequentially**. When it reaches `postId="p_42"`:
   - Build Markdown content from the post (title/body/frontmatter).
   - Call GitHub API via Octokit to upsert `posts/p_42.md`.
   - Create a commit on the repo branch (in order).
10. **Worker writes status to MongoDB**:
   - `({publicationId:"pub_7", postId:"p_42"}) → "success"`
11. **Worker sends a progress message**:
   - message: `{postId:"p_42", status:"success", done: 5, total: 6}`
12. **WebSocket sender finds `connectionId`** by querying DynamoDB’s `byUserId` index for `u_123`.
13. **WebSocket sender posts to that connection** using `ApiGatewayManagementApi.postToConnection`.
14. **Browser receives the message** and updates UI:
   - “5/6 posts backed up”
   - The row for `p_42` flips to “success”.

### 4.2 Sequence diagram (progress update for one post)

```mermaid
sequenceDiagram
  participant Br as Browser
  participant WS as API Gateway WebSocket
  participant WSH as Lambda: websocket handler
  participant DDB as DynamoDB connections
  participant API as Hashnode API (Vercel)
  participant Q as SQS
  participant BW as Lambda: backup worker
  participant GH as GitHub API (Octokit)
  participant MDB as MongoDB

  Br->>WS: Connect with userId=u_123
  WS->>WSH: connect route event (connectionId=c_abc, userId=u_123)
  WSH->>DDB: PutItem(connectionId=c_abc, userId=u_123)

  Br->>API: POST /backup-all?publicationId=pub_7
  API->>Q: SendMessage({publicationId:pub_7,userId:u_123})
  API-->>Br: 200 Accepted (job enqueued)

  Q-->>BW: Deliver message
  BW->>GH: Upsert file posts/p_42.md (sequential commit)
  GH-->>BW: Success
  BW->>MDB: Upsert status(pub_7,p_42)=success

  Note over BW,WSH: 💭 Assumption: BW triggers WSH with (userId, progress payload)\n(e.g. invoke directly or via a topic)
  BW->>WSH: Progress(userId=u_123, postId=p_42, status=success)
  WSH->>DDB: Query GSI byUserId(u_123) => connectionId=c_abc
  WSH->>WS: postToConnection(c_abc, payload)
  WS-->>Br: Message({postId:p_42,status:success,done:5,total:6})
```

## 5. Deep dive — internals

### 5.1 Hashnode API (Vercel) — enqueue only

In simple terms: **the main API does not do the backup**. It just records “backup requested” by pushing a small message into SQS.

📄 From the source: The Vercel serverless function is triggered when the user clicks “Backup All My Posts”, and it sends `publicationId` and `userId` to SQS. It returns `200` once the message is sent.

**Why this matters:** keeping the API fast prevents slow GitHub calls from consuming the same resources that serve normal user traffic.

**Concrete payload sketch:**

```json
{
  "publicationId": "pub_7",
  "userId": "u_123",
  "requestedAt": "2026-11-29T09:00:00Z"
}
```

🧠 Engineering knowledge: Adding `requestedAt` and a `jobId` (UUID) makes observability and deduplication easier, especially if the user clicks the button multiple times.

### 5.2 SQS — decoupling, buffering, and retries

In simple terms: SQS is the **mailbox** where the API drops the backup request so a worker can pick it up later.

📄 From the source: SQS receives a message and forwards it to workers; workers poll. An SQS event triggers a Lambda that executes the business logic.

**Key runtime behaviors (what the source relies on):**

- **Async decoupling:** API latency is not tied to “backup N posts”.
- **Retry behavior:** if Lambda fails, SQS can redeliver. (This is why idempotency matters.)
- **Throughput scaling:** multiple messages can be processed in parallel by multiple Lambda invocations (across different users/publications).

**Worked example: duplicate delivery (why you need idempotency):**

- Message M says `{pub_7,u_123}`.
- Worker processes posts 1..10, then crashes after posting status for post 10 but before deleting the message.
- SQS redelivers M.
- Without a “already backed up?” check, posts 1..10 might be committed again.

### 5.3 Backup worker Lambda — serialize commits, checkpoint results

In simple terms: one Lambda invocation **loops through posts and commits them to GitHub one by one**.

📄 From the source: The Lambda:

- gets all posts by `publicationId`
- gets GitHub access for the user
- loops through posts
- backs each up to GitHub

📄 From the source: They tried concurrency first, but GitHub didn’t allow two commits at nearly the same time, so they switched to sequential commits.

**A practical worker state machine (recommended):**

| State | Meaning | Stored where |
|---|---|---|
| `pending` | post discovered but not backed up | MongoDB |
| `in_progress` | worker currently backing it up | MongoDB |
| `success` | backup completed | MongoDB |
| `failed` | permanent failure after retries | MongoDB |

🧠 Engineering knowledge: This state machine is how you implement idempotency: the worker reads state before doing work, and a retry can safely skip `success`.

### 5.4 API Gateway WebSocket API — connect/disconnect/default

In simple terms: API Gateway provides the WebSocket server, and each route is a hook point to run Lambda when something happens.

📄 From the source: A WebSocket API has three main routes:

- `connect` handles connects
- `disconnect` handles disconnects
- `default` is the default route for message sending

📄 From the source: Their route responsibilities are:

- connect: save `connectionId` and `userId` in DynamoDB
- disconnect: delete `connectionId`
- default: send message to `connectionId`

**Recreated route table (from the text):**

| Route | Trigger | What it does |
|---|---|---|
| `connect` | browser opens WebSocket | Put `{connectionId,userId}` |
| `disconnect` | browser closes / times out | Delete `{connectionId}` |
| `default` | a message is routed | Find `connectionId` and `postToConnection` |

🧠 Engineering knowledge: A production WebSocket setup also needs to handle stale `connectionId`s (e.g., `GoneException`), and clean up DynamoDB when sends fail.

### 5.5 DynamoDB connection mapping table + GSI

In simple terms: DynamoDB is the **phone book** that translates `userId` into “which live WebSocket connection should I message?”

📄 From the source: Because serverless components are stateless, they must store `connectionId` somewhere. They store it on connect and remove it on disconnect. They store `userId` too so they can map to the correct user.

📄 From the source: The table’s primary key is `connectionId` and the GSI is named `byUserId` with partition key `userId`.

**Recreated item layout (no screenshot available):**

```text
Table: WebsocketConnections

Primary index (PK = connectionId)
  connectionId   userId
  -----------    ------
  c_abc          u_123
  c_def          u_999

GSI: byUserId (PK = userId)
  userId         connectionId
  -----------    -----------
  u_123          c_abc
  u_999          c_def
```

**Why the GSI matters:** connect/disconnect naturally use `connectionId`, but progress sending naturally starts from `userId`.

### 5.6 Lambda: WebSocket handler — sending messages with `postToConnection`

In simple terms: the handler receives a progress payload, finds the right connection, and pushes JSON to the browser.

📄 From the source: They show the message-sending sequence:

1. message comes with `userId`
2. get `connectionId` by `userId`
3. send message to that `connectionId`

📄 From the source: The sending code builds an endpoint from `event.requestContext.domainName` and `event.requestContext.stage`, then calls:

```js
await apiGw
  .postToConnection({
    ConnectionId: connectionId,
    Data: JSON.stringify(body),
  })
  .promise();
```

🧠 Engineering knowledge: Backend-to-WebSocket sends can fail if the client disconnected. The safe pattern is:

- attempt `postToConnection`
- if you get “gone”, delete the DynamoDB mapping
- rely on the UI to reconnect and re-associate

### 5.7 Frontend dashboard WebSocket client — receiving progress

In simple terms: the browser opens a WebSocket and treats messages as “ticks” for posts finishing.

📄 From the source: Their legacy dashboard page (Next.js + JS + class components) does:

- open WebSocket in `componentDidMount`
- set `onmessage` handler
- save received info in React state

📄 From the source: They show the skeleton:

```js
async componentDidMount() {
  this.webSocket = new WebSocket(`${githubWebsocketUrl}?userId=${userId}`);
  this.webSocket.onmessage = evt => {
    // Tick all finished posts
  }
}
```

**A concrete message payload (recommended shape):**

```json
{
  "postId": "p_42",
  "status": "success",
  "done": 5,
  "total": 6,
  "message": "Backed up to posts/p_42.md"
}
```

📄 From the source: They embedded a GIF to illustrate the progress bar (the snapshot contains only the link, not the image): `https://giphy.com/gifs/fnBIBxRR6ChSQfcYe0`.

### 5.8 GitHub backup logic — Octokit + sequential commits

In simple terms: for each post, build a Markdown file and commit it into the user’s GitHub repo. Do this in a strict sequence to preserve commit order.

📄 From the source: They use Octokit. They initially tried backing up posts “at the same time in an async fashion” but stopped because concurrent commits didn’t work.

🧠 Engineering knowledge: There are multiple ways to write files via GitHub APIs. Two common patterns are:

- **Contents API** (simple): “create or update a file at a path” which implicitly creates a commit.
- **Git data API** (advanced): create blobs → create tree → create commit → update ref.

The source does not specify which exact endpoints they use; it only states they use Octokit and that they perform “normal commits”.

**Worked example: idempotent upsert (recommended):**

- Desired path: `posts/p_42.md`
- If the file exists, update it; if not, create it.
- Use the file’s current `sha` (returned by GitHub) when updating, to avoid lost updates.
- Record a “backup version” in MongoDB (e.g., last commit SHA) so a retry can detect it already succeeded.

## 6. Scaling & performance math

💭 Assumption / hypothetical: Suppose one publication has:

- \(N = 1{,}200\) posts
- average post size \(S = 25\text{ KB}\) markdown
- average GitHub calls per post \(C = 2\) (get file metadata + create/update file/commit)

### 6.1 Total API calls and time

- Total GitHub calls \(\approx N \times C = 2{,}400\)

💭 Assumption / hypothetical: if the worker can sustainably do ~3 calls/sec (including latency and throttling), then:

- time \(\approx 2{,}400 / 3 \approx 800\) sec \(\approx 13.3\) min

That is already near a typical Lambda timeout budget in many stacks. If the repo has more posts, or rate limits force slower pacing, the job can exceed a single invocation.

### 6.2 Real bottlenecks

- **GitHub ordering constraint** (📄): you cannot commit concurrently without extra merge/rebase logic.
- **External API latency + rate limits** (🧠): GitHub may throttle; large jobs slow down.
- **Lambda max duration** (🧠): long loops can be killed mid-way and retried.

### 6.3 What changes at 10x / 100x

- **10x posts**: sequential commits amplify wall-clock time ~10x. This pushes you toward splitting the job across multiple invocations with checkpointing (or using Step Functions).
- **100x users concurrently**: SQS can buffer, but you must cap concurrency per user/repo so you don’t violate the “no concurrent commits” constraint. A simple approach is “one SQS message per publication, single worker serializes within”.

## 7. Design decisions & alternatives

📄 From the source: They chose serverless because a long-running blocking server process didn’t fit, and they wanted to outsource work from the main API.

### 7.1 Alternatives comparison (high signal)

| Option | Pros | Cons | When to choose |
|---|---|---|---|
| Long-running worker service (containers) | Easy to manage long jobs, stable connections | Operational overhead, scaling, always-on cost | When you already run a worker fleet and need complex orchestration |
| SQS + Lambda (their choice) | Simple ops, scales with demand, isolates main API | Timeouts, retries/duplicates, harder local debugging | When jobs are bursty and can be made idempotent |
| Step Functions + Lambdas | Built-in orchestration, checkpoints, retries, long workflows | More moving parts, higher complexity/cost | When “loop N posts” must exceed Lambda duration reliably |
| EventBridge + fanout | Great for event routing, decoupling | Not a queue for long job backlog by itself | When you already produce events and want multiple consumers |
| Batch commit via Git data API | Fewer commits, faster for huge N | More complex logic, still must update branch safely | When performance is critical and you can invest in correctness |

### 7.2 WebSocket alternatives

📄 From the source: They call out “Future Work” to remove Lambda by using API Gateway **Request/Response Templates**, but CDK support is hard because it requires raw CFN constructs.

🧠 Engineering knowledge: Another common alternative is **HTTP polling** (“GET job status every 2s”), which is simpler than WebSockets but increases API load and adds UI latency.

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| Duplicate SQS delivery | Same `publicationId/userId` job starts again | Duplicate commits / spam / inconsistent status | Idempotency via per-post state in MongoDB | Store checkpoint + skip `success` posts |
| Lambda timeout mid-job | CloudWatch logs show timeout; job retried | Some posts backed up, then repeats | Restart worker using checkpointed progress | Split work (batch posts), or Step Functions |
| GitHub rate limit exceeded | GitHub 403 + rate limit headers | Worker slows or fails | Backoff until reset, then resume | Throttle requests, reduce calls per post |
| GitHub token revoked | 401/403 from GitHub | All backups fail | Mark failed; prompt user to reinstall app | Token health checks and clear UX |
| Concurrent backup requests | Multiple clicks enqueue multiple jobs | Commit ordering conflicts | Deduplicate jobs by user/publication | Disable button while running; job lock in DB |
| Stale WebSocket connectionId | `postToConnection` returns “gone” | User sees no progress | Delete mapping; UI reconnects | TTL cleanup + error handling |
| DynamoDB mapping missing | Query by userId returns nothing | Cannot route progress | Skip progress message; rely on MongoDB status | Reconnect page stores mapping again |
| MongoDB write fails | Error/timeout writing status | Dashboard misses state | Retry Mongo write; store “unknown” status | Bulk writes, retries, circuit breaker |

## 9. Critical evaluation

**Strengths (📄 + 🧠):**

- Clear decoupling: main API does only enqueue.
- WebSocket progress creates a good UX for long jobs.
- DynamoDB + GSI is a pragmatic way to make “serverless WebSockets” stateful enough.

**Weaknesses / risks (🧠 Engineering knowledge):**

- A single Lambda looping sequentially can exceed timeouts for large publications.
- Duplicate delivery is inevitable; without strong idempotency, users can get duplicate commits.
- “GitHub doesn’t allow concurrent commits” is a symptom of using a simple commit strategy; you can often design around it (batching, tree API, or controlled merge).

**Improvements (clearly optional):**

- Add a `jobId` and store job state so the UI can resume after refresh.
- Use Step Functions for durable orchestration if large publications are common.
- Reduce per-post GitHub calls (batch writes) if rate limits/cost become a problem.

## 10. Interview angle (Staff / Principal)

### 10.1 How to present this design

Explain it as a **user-triggered, long-running export workflow** with three pillars:

- **Decouple** the click from the work (queue)
- **Serialize** writes to an ordered external system (GitHub commits)
- **Observe** progress and persist results (WebSocket + MongoDB)

### 10.2 Follow-up questions (with model answers)

**Q1: How do you ensure the workflow is safe with retries?**  
<details><summary>Answer</summary>
Design for at-least-once delivery: every post backup is idempotent. Persist per-post state keyed by `(publicationId, postId)` and only commit when state is `pending`. Retries re-read state and skip `success`.
</details>

**Q2: What if a publication has 10,000 posts and Lambda times out?**  
<details><summary>Answer</summary>
Add checkpointing and split work into batches (e.g., 100 posts per message) or move orchestration to Step Functions. Persist the next offset / last processed post in MongoDB so the next invocation resumes.
</details>

**Q3: Why WebSockets instead of polling?**  
<details><summary>Answer</summary>
WebSockets push progress with lower latency and less repeated API traffic. Polling is simpler, but it can overload the API for many concurrent users and adds delay between polls.
</details>

**Q4: How do you handle GitHub API rate limits?**  
<details><summary>Answer</summary>
Throttle requests, watch rate-limit headers, and implement exponential backoff with jitter on `403`/`429`. If you hit the limit, persist progress and resume after the reset window.
</details>

**Q5: How do you prevent concurrent backups for the same user/repo?**  
<details><summary>Answer</summary>
Use a distributed lock keyed by `(userId, publicationId)` in MongoDB/DynamoDB with TTL. The API rejects or coalesces new requests while a job is running.
</details>

**Q6: What would you monitor in production?**  
<details><summary>Answer</summary>
Queue depth, Lambda duration/timeouts, GitHub error rates and rate-limit events, MongoDB write latency, WebSocket send failures (gone connections), and per-job completion time.
</details>

### 10.3 Common mistakes

- Treating SQS delivery as exactly-once and not building idempotency.
- Trying to parallelize GitHub commits without an ordering strategy.
- Not persisting job progress, forcing full restarts on retry.

## 11. Key insights & reusable patterns

- **“Click → queue → worker”** is the standard pattern for user-triggered heavy jobs.
- **Progress reporting is a separate subsystem**; WebSockets are one way to do it, but you still need durable state for refreshes.
- **External systems force your concurrency model**: Git history ordering pushes you to serialize or adopt more advanced write APIs.

## 12. Common misconceptions

- “Serverless means no failures.” In reality, retries and duplicates are common; you must design around them.
- “WebSockets eliminate the need for persistence.” They improve UX, but you still need a database for job state and results.
- “GitHub forbids concurrent commits universally.” The limitation is often your chosen commit strategy; you can redesign to support safe concurrency, but it increases complexity.

## 13. Revision cheat sheet

- **Goal:** backup all posts to GitHub without slowing the main API.
- **Core components:** Vercel API → SQS → backup Lambda → GitHub (Octokit) + MongoDB (status) + WebSocket progress.
- **Key constraint:** serialize commits (no concurrent writes to same branch).
- **Hard production parts:** rate limits, retries/duplicates, timeouts, stale WebSocket connections.

## 14. Self-test questions

1. Why does Hashnode enqueue a job to SQS instead of backing up in the API request?
   <details><summary>Answer</summary>
   Because backing up all posts is slow and failure-prone. Enqueueing decouples user latency from job time and isolates the main API from GitHub outages/latency.
   </details>
2. What problem does the DynamoDB `byUserId` GSI solve?
   <details><summary>Answer</summary>
   It allows looking up `connectionId` using `userId`, so backend workers can route progress messages to the correct WebSocket connection.
   </details>
3. Why must the worker serialize commits?
   <details><summary>Answer</summary>
   Because commit history is ordered. Two concurrent commits can race on the same base commit, causing conflicts or rejected updates without extra merge logic.
   </details>
4. What does “idempotent backup” mean in this context?
   <details><summary>Answer</summary>
   Retrying the same post backup should not create duplicate commits or inconsistent status. You implement this by checkpointing and skipping posts already marked `success`.
   </details>
5. How can GitHub rate limits break this workflow?
   <details><summary>Answer</summary>
   If the worker makes too many API calls quickly, GitHub returns rate-limit errors. Without throttling/backoff, the job fails or thrashes retries.
   </details>
6. What’s the operational downside of WebSockets in serverless?
   <details><summary>Answer</summary>
   You must persist connection state (connectionId mappings), handle stale connections, and manage reconnect behavior—more moving parts than polling.
   </details>

## ✅ Source coverage map

| Source section / point | What it says (1 line) | Where covered in this note |
|---|---|---|
| Title | “How We Leverage Serverless for Backing up Your Posts.” | Title; 📰 plain English |
| Subtitle | “Serverless way with Websockets, Lambda, SQS.” | TL;DR; §3 diagram; §4 flow |
| Author/date/read time | Sandro Volpicella, Mar 30 2022, 10 min read | Header metadata; Access notes |
| Motivation | Data ownership, opt out to competitor/own blog | 📰 plain English; §2 |
| Feature (existing) | Backups existed only for newly created/updated posts | 📰 plain English; §2 |
| Feature (new) | Add “Backup All My Posts” for old posts | 📰 plain English; §2 |
| Constraint 1 | Outsource it from main API | 📰 constraints; §5.1 |
| Constraint 2 | GitHub commits cannot happen at same time | 📰 constraints; §1.7; §5.3; §5.8 |
| Constraint 3 | Users see loading/progress (5/6 succeeded) | 📰 constraints; §4; §5.7 |
| Architecture intro | Multiple AWS services, they’ll explain responsibilities | §3 diagram; §5 deep dive |
| Hashnode API | Runs as Vercel serverless; enqueues `publicationId,userId` to SQS | 📰; §5.1 |
| SQS description | Receives message, workers poll, triggers lambda | 📰; §1.1; §5.2 |
| Lambda description | FaaS; lambda gets all posts and backs them up | 📰; §5.3 |
| WebSocket need | Async flow needs progress reporting | 📰; §1.3; §4 |
| WebSocket progress | Lambda sends message per finished post | 📰; §4; sequence diagram |
| Statelessness | AWS components are stateless; need mapping | 📰; §5.5 |
| DynamoDB mapping | Save connectionId on connect; remove on disconnect | 📰; §4.1 steps 2–3; §5.5 |
| userId field | Store userId to map and target messages | 📰; §5.5 |
| DynamoDB index | connectionId primary key; userId as secondary index key | 📰; §5.5; prerequisite §1.4 |
| MongoDB | Save backup state/results in MongoDB for dashboard | 📰; §3 diagram; §5.3; failures §8 |
| Implementation intro | “Let’s implement it.” | §5 deep dive framing |
| GitHub auth | GitHub app install, access token saved securely | 📰; keywords; §4 flow step 8 |
| CDK choice | Provision resources with CDK in TypeScript | 📰; keywords; §7 design decisions |
| CDK WebSocket pain | WebSockets not straightforward; L2 alpha packages | 📰; keywords; §7.2 |
| Packages listed | `@aws-cdk/aws-apigatewayv2-alpha`, `...integrations-alpha` | 📰; keywords |
| WebSocket routes | connect/disconnect/default | 📰; §5.4 |
| Route jobs | connect saves mapping, disconnect deletes, default sends | 📰; §5.4 table |
| WebSocket CDK code | `WebSocketApi` with route integrations to `websocketHandler` | 📰; explained in §5.4 |
| DynamoDB CDK code | create table, add GSI `byUserId` | 📰; explained in §5.5 |
| Lambda handler construct | `NodejsFunction` bundles TS; memory 1024, timeout 30s, Node 14 | 📰; §5.6 |
| Env vars | includes `topicArn` and `TABLE_NAME` | 📰; §4 note; §5.6 note on assumptions |
| Send messages steps | message with userId → get connectionId → send JSON | 📰; §5.6 |
| `ApiGatewayManagementApi` code | compute endpoint; call `postToConnection` with JSON | 📰; §5.6 code block |
| Client implementation | Legacy Next.js/class components; open ws in `componentDidMount` | 📰; §5.7 |
| Client behavior | onmessage updates state; message contains postId | 📰; §5.7 |
| GIF link | Giphy link present | §5.7 |
| GitHub backup section | Lists services again: SQS, Lambda | 📰; §3 diagram; §5.2–5.3 |
| GitHub commit ordering lesson | Learned hard way; cannot do async backups; commits need order | 📰; §1.7; §5.3; §5.8 |
| Process list | Get posts; get access; loop; backup each | 📰; §4.1 steps 7–10; §5.3 |
| Octokit | Official GitHub SDK used | 📰; keywords; §5.8 |
| Summary | “That’s it!” | 📰 recap; TL;DR |
| Future work | Avoid Lambda with request templates; CFN in CDK is hard | 📰; §7.2 |
| Final words | “Typical example”; careers/DM | 📰 conclusion |

## References

- Hashnode Engineering (Internet Archive snapshot used for cached text): [How We Leverage Serverless for Backing up Your Posts](https://engineering.hashnode.com/serverless-github-backups)
