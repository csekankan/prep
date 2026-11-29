# How We Build Serverless Audio Blogs with AWS on a Scale — Explained

> **Source:** [How We Build Serverless Audio Blogs with AWS on a Scale](https://engineering.hashnode.com/how-we-build-serverless-audio-blogs-with-aws-on-a-scale) · Hashnode · Feb 4, 2022
> **Concept:** 08-cloud-kubernetes-and-cost
> **Related sources used:** none
> **Access notes:** the live `engineering.hashnode.com` was down (HTTP 500/504), so the text was read from an Internet Archive snapshot (Dec 2024), images not captured, diagrams recreated from text.
> **Reading time:** ~45 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

📄 From the source: Hashnode has a feature that turns a text blog post into an audio “podcast-like” experience. A reader can hit play and listen to the article instead of reading it.

📄 From the source: The implementation is **fully serverless** on AWS. It’s an **event-driven** pipeline: a blog post event arrives, the system converts the text to speech, stores the generated audio, and updates the blog post to reference it.

📄 From the source: Hashnode chose serverless for three reasons:

- 📄 From the source: **Infrastructure**: they don’t want to pick instance types or manage servers. They want to focus on business logic and user experience.
- 📄 From the source: **On-demand costs**: the workload is spiky and naturally event-driven. After audio is generated, there is no background work.
- 📄 From the source: **Scaling**: Hashnode already gets **10,000 blog posts/month**, and they expect growth. With serverless, auto-scaling is built in.

📄 From the source: The architecture has six components:

- Hashnode API (Node.js, Express)
- Amazon SQS
- AWS Lambda
- Amazon Polly
- Amazon S3
- MongoDB

📄 From the source: The flow starts in the Node.js API. When a post is created/published, an internal event is triggered (example name: `post_published`). If audio blogs are enabled for that post, the API pushes a message to an SQS queue.

📄 From the source: SQS buffers bursts. If many posts arrive in the same second, SQS queues them and Lambda processes them in batches. SQS can “launch several Lambdas” (i.e., scale concurrent invocations) to drain the queue.

📄 From the source: Lambda runs the business logic. The input is the blog post content (Markdown). The Lambda:

- sanitizes the Markdown/HTML down to “pure text”
- converts the text into **SSML** (Speech Synthesis Markup Language) so Polly can produce more natural audio (for example by adding `<speak>` and `<break>` tags)
- splits the SSML into chunks because Amazon Polly can only handle **1,500 characters per request**
- calls Polly on each chunk to get audio buffers (MP3)
- concatenates all chunk audio buffers into one
- uploads the MP3 to S3

📄 From the source: Hashnode uses **Amazon Polly** for text-to-speech. The voice used in their example is **Matthew**.

📄 From the source: The final MP3 files live in **S3**. MongoDB stores blog posts, and each blog post has an `audioUrl` attribute containing the S3 URL. Hashnode then embeds that URL into the blog post UI so the reader can play it.

📄 From the source: The post also includes a “starter repo” using the AWS CDK (TypeScript) that provisions an S3 bucket, an SQS queue, and a Lambda, then wires SQS as an event source for the Lambda and grants permissions. The example stack configures:

- Lambda memory: **1024 MB**
- Lambda timeout: **15 seconds**
- SQS batch size: **10**
- IAM: a broad policy allowing `polly:*` on `*`
- S3 bucket: public access granted, and Lambda read/write

📄 From the source: To test, you can create a Lambda test event from the `SQSEvent` template. The repo example reads `record.body` and turns that string into audio, then returns an S3 URL like:

📄 From the source:
`https://serverlessttspollystack-generatedaudio...s3-us-west-1.amazonaws.com/50`

📄 From the source: They claim the solution “scales” and give an example: if audio blogs are enabled on a blog with **30 blog posts**, it will finish in **under 10 seconds**.

📄 From the source: In the deep dive, they walk through:

- a CDK “app” entrypoint that instantiates a single stack
- a `ServerlessTtsPollyStack` stack defining the queue, bucket, and Lambda, plus permissions and the SQS event source
- the Lambda code that builds SSML (with `ssml-builder`), splits it (`ssml-split`), calls Polly, concatenates buffers, and uploads to S3

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| Audio blog | A text post that also has a generated MP3 and a “play” UI. |
| Serverless | You deploy functions/services and AWS manages servers, scaling, and availability (you pay per use). |
| Event-driven pipeline | A workflow kicked off by a “something happened” event (post published) rather than a cron loop. |
| Express | Node.js web framework used for Hashnode’s API. |
| `post_published` event | An internal “post was created/published” trigger that starts audio generation when enabled. |
| Amazon SQS | Managed queue used to buffer post events and feed them to Lambda. |
| At-least-once delivery | SQS may deliver a message more than once; consumers must be idempotent. 🧠 |
| Batch (SQS → Lambda) | Lambda can receive up to \(N\) messages in one invocation; source uses `batchSize: 10`. |
| Backpressure | Using a queue to absorb bursts so downstream (Polly) isn’t overwhelmed. 🧠 |
| AWS Lambda | Serverless compute that runs the audio-generation logic per queue batch. |
| Cold start | First Lambda invocation after being idle may take longer (runtime init). 🧠 |
| SSML | Markup language for speech synthesis, e.g. `<speak>` and `<break>`. |
| `ssml-builder` | Library used to generate SSML with chainable calls like `.say()` and `.pause()`. |
| `ssml-split` | Library used to split SSML into chunks that fit Polly’s length limits. |
| 1,500-character limit | Amazon Polly input size limit referenced by the source, driving the chunking step. |
| Amazon Polly | AWS text-to-speech service that returns audio for SSML input. |
| VoiceId `Matthew` | Specific Polly voice used in the source’s example. |
| Audio buffer | In-memory bytes returned from Polly for each chunk (MP3 data). |
| `Buffer.concat` | Node operation to stitch chunk audio bytes into one MP3. |
| Amazon S3 | Object storage where generated MP3 files are stored. |
| S3 object key | The “filename” in a bucket. The example uses a random number as key (not production-ready). |
| Public bucket access | The example bucket is granted public access, so URLs can be played without signing. |
| `ContentType: "audio/mp3"` | Metadata set when uploading to S3 so browsers treat the object as MP3 audio. |
| MongoDB | Database where Hashnode stores blog posts, including the `audioUrl` field. |
| `audioUrl` | Per-post field pointing to the generated S3 audio URL. |
| AWS CDK | Infrastructure-as-code framework used to define AWS resources in TypeScript. |
| CDK app | The entrypoint that creates one or more stacks (here: one). |
| CDK stack | A deployable unit that contains the SQS queue, S3 bucket, and Lambda configuration. |
| `NodejsFunction` | CDK construct that builds a Node Lambda from a TypeScript/JS entry file. |
| IAM policy statement | Permissions given to the Lambda role; the example allows `polly:*` on all resources. |
| Event source mapping | Lambda configuration that pulls messages from SQS and invokes the function. 🧠 |
| Timeout (15s) | Max runtime per Lambda invocation in the example CDK stack. |
| Memory (1024MB) | Configured memory size for the Lambda in the example CDK stack. |
| `SQSEvent` | The AWS Lambda event shape for an SQS-triggered invocation. |
| `Records[]` | Array of SQS messages in an `SQSEvent`. |
| `record.body` | The actual text payload from an SQS message. |
| ETag | S3 response field used as a quick check that `putObject` succeeded. |
| “Not meant for prod” | Source note acknowledging the random key approach is demo-quality. |

## TL;DR (5 bullets max)

- **Event-driven serverless TTS**: Hashnode converts published posts into MP3 using an SQS → Lambda → Polly pipeline, storing the result in S3 and the URL in MongoDB.
- **Why serverless here**: spiky workload, no always-on servers, and auto-scaling for a growing blog platform (10k posts/month).
- **The key implementation trick**: turn Markdown into SSML, then split into \(\le 1500\) character chunks for Polly, synthesize each chunk, and concatenate buffers.
- **CDK makes it reproducible**: a simple TypeScript stack provisions queue, bucket, Lambda, and wiring (batch size 10, 1024MB, 15s).
- **Production needs hardening**: idempotency, safer S3 keys, narrower IAM, retry/DLQ strategy, and better observability than the demo.

## 1. Prerequisites — concepts you need first

### Event-driven pipelines (events, queues, consumers)

**What it is:** You model work as “an event happened” plus a handler. A queue sits in the middle so producers and consumers scale independently.

**Why it matters here:** Audio generation is triggered by `post_published`. SQS is the buffer that makes “bursts of posts” safe and cheap.

**How it works (tiny example):** Imagine 3 posts published at once.

```json
{"type":"post_published","postId":"p_123","title":"Hello","markdown":"..."}
```

The API pushes 3 messages into SQS. Lambda polls SQS, receives (say) 2 messages in one batch and 1 message in a second batch, and processes them independently.

### Amazon SQS basics (batching and at-least-once)

**What it is:** A managed queue where producers `SendMessage` and consumers `ReceiveMessage`. Messages are removed only when acknowledged (deleted) by the consumer.

**Why it matters here:** SQS absorbs traffic spikes and lets AWS scale Lambda consumers. It also means your handler must tolerate duplicates.

**How it works (tiny example):** If Lambda times out after synthesizing audio but before deleting the message, SQS will redeliver. Without idempotency, you might generate and upload audio twice for the same post.

### AWS Lambda execution model (timeouts, memory, concurrency)

**What it is:** A function that runs per event. You configure memory and timeout; AWS runs many copies in parallel when needed.

**Why it matters here:** The source’s CDK config (1024MB, 15s) bounds how much text and how many Polly calls you can do per invocation.

**How it works (tiny example):** With `batchSize: 10`, one invocation may process up to 10 posts. If one post takes too long, the whole batch risks timing out, causing retries and duplicates.

### Text-to-speech with SSML (making speech sound natural)

**What it is:** SSML (Speech Synthesis Markup Language) is XML-like markup that tells a text-to-speech engine *how* to speak, not just *what* to speak. You wrap your text in `<speak>...</speak>` and can add structure and prosody hints: pauses (`<break>`), sentence/paragraph boundaries (`<s>`, `<p>`), emphasis (`<emphasis>`), and “say-as” rules (e.g., spell an acronym). The output is still “just audio”, but SSML gives you control over pacing and readability.

**Why it matters here:** The source explicitly converts text to SSML before calling Polly, so audio sounds more natural than a flat read.

**How it works (tiny example):**

💭 Assumption / hypothetical: This is the plain text you want spoken:

`This audio blog is powered by Hashnode. Title: Hashnode Culture Update. Bullet one: We ship fast. Bullet two: We write docs.`

One reasonable SSML rendering is:

```xml
<speak>
  This is Hashnode.
  <break time="1s"/>
  Today we announce a new feature.
</speak>
```

And here’s a version that better matches a blog post structure (intro, title, bullets):

```xml
<speak>
  This audio blog is powered by Hashnode.
  <break time="1s"/>
  <p><emphasis level="moderate">Hashnode Culture Update</emphasis></p>
  <p>Bullet one, we ship fast.<break time="300ms"/>Bullet two, we write docs.</p>
</speak>
```

🧠 Engineering knowledge: In this pipeline, SSML also interacts with chunking. If you split SSML mid-tag or mid-sentence, Polly may reject it (invalid XML) or the speech cadence can sound choppy. Libraries like `ssml-builder` and `ssml-split` help keep the SSML valid and split near safe boundaries while honoring the 1,500-character limit mentioned in the source.

### Object storage URLs (S3 keys and public readability)

**What it is:** S3 stores blobs under keys (like filenames). A “public bucket” allows anyone with the URL to fetch the object.

**Why it matters here:** The audio player needs an HTTP-accessible MP3. The source demo uses public access so the URL is directly playable.

**How it works (tiny example):** Upload to key `audio/p_123.mp3` and store `https://<bucket>.s3-<region>.amazonaws.com/audio/p_123.mp3` in MongoDB.

### Infrastructure as code with AWS CDK (stacking resources)

**What it is:** CDK lets you define AWS resources in code and deploy them as CloudFormation stacks.

**Why it matters here:** The source provides a starter CDK repo that can be cloned and deployed to get a working queue/bucket/Lambda setup quickly.

**How it works (tiny example):** A stack creates `Queue`, `Bucket`, `NodejsFunction`, then attaches `SqsEventSource(queue, { batchSize: 10 })`.

## 2. The problem

📄 From the source: Hashnode wants to provide an “audio-enabled podcast experience” for blog posts: hit play, listen to the post.

📄 From the source: The workload is a great match for events. A post is published, you do some compute for a short time (convert text to audio), then you’re done.

📄 From the source: Requirements and constraints implied by the design:

- **Functional**: convert Markdown text posts to spoken audio; store and serve the MP3; associate it back to the post (`audioUrl`).
- **Non-functional**: no always-on infrastructure to manage; must handle bursts; must scale to at least current load (**10k posts/month**) and growth.
- **External service limit**: Polly only accepts **1,500 characters** per synthesis request (as stated in the post), forcing chunking.

🧠 Engineering knowledge: There’s also a hidden requirement: the system must handle retries and duplicates safely (because queues and Lambdas are at-least-once by default).

## 3. The solution at a glance

```mermaid
flowchart LR
  A["Hashnode API (Node.js + Express)"] -->|"post_published event"| B["Audio enabled?"]
  B -->|"yes, push message"| Q["Amazon SQS queue"]
  B -->|"no"| N["Do nothing"]

  Q -->|"event source mapping (batchSize=10)"| L["AWS Lambda (TTS worker)"]
  L -->|"build SSML + split ≤1500 chars"| P["Amazon Polly"]
  P -->|"MP3 chunk buffers"| L
  L -->|"concat MP3 + putObject"| S["Amazon S3 (audio objects)"]
  L -->|"write audioUrl"| M["MongoDB (post record)"]
  S -->|"public URL"| M
```

One sentence: **publish post → enqueue work → Lambda turns text into SSML, chunks it, calls Polly, stores MP3 in S3, then stores the S3 URL in MongoDB so the post can be played.**

## 4. How it works — step by step

We’ll trace one concrete running example: a single blog post becoming audio end-to-end.

### Running example input

💭 Assumption / hypothetical: A user publishes this post:

- `postId`: `p_7f3a`
- `title`: `Hashnode Culture Update`
- `markdown` (snippet):

```md
# Hashnode Culture Update

Welcome to **Hashnode**!

<p>We’re building a healthier culture.</p>

- We ship fast
- We write docs
```

### Step-by-step flow (numbered)

1. 📄 From the source: The Node.js API emits an internal `post_published` event when a post is created/published.
2. 📄 From the source: If audio is enabled for the post, the API pushes a message to SQS.
   - 💭 Assumption / hypothetical message body (what the Lambda needs):
     - `title`: `"Hashnode Culture Update"`
     - `content`: the post body in Markdown
3. 📄 From the source: SQS buffers the event(s). If many posts are published close together, they queue up.
4. 📄 From the source: Lambda receives an `SQSEvent` with `Records[]` (up to batch size 10 in the CDK example).
5. 📄 From the source: For each record, Lambda sanitizes the Markdown/HTML down to plain text.
   - 💭 Example output text: `Welcome to Hashnode! We’re building a healthier culture. We ship fast. We write docs.`
6. 📄 From the source: Lambda builds SSML to improve naturalness.
   - It prefixes a fixed intro (“This audio blog is powered by Hashnode…”), pauses, then reads the title and content.
7. 📄 From the source: Lambda splits the SSML into chunks because Polly accepts only **1,500 characters** per request.
8. 📄 From the source: For each chunk, Lambda calls Polly’s `synthesizeSpeech` with `TextType: "ssml"`, output `mp3`, and `VoiceId: "Matthew"`.
9. 📄 From the source: Lambda concatenates the chunk audio buffers into one MP3 buffer.
10. 📄 From the source: Lambda uploads the MP3 to S3 (sets `ContentType: "audio/mp3"`).
11. 📄 From the source: Lambda returns and/or records the public S3 URL (the demo uses `https://<bucket>.s3-us-west-1.amazonaws.com/<key>`).
12. 📄 From the source: The blog post record in MongoDB stores that URL in `audioUrl`, enabling the “hit play” experience.

### Sequence diagram (what calls what)

```mermaid
sequenceDiagram
  participant U as User
  participant API as Hashnode API
  participant SQS as Amazon SQS
  participant L as Lambda TTS worker
  participant P as Amazon Polly
  participant S3 as Amazon S3
  participant DB as MongoDB

  U->>API: Publish post (title + markdown)
  API->>API: Emit post_published
  API->>SQS: SendMessage(post payload)
  SQS->>L: Invoke with SQSEvent (batch)
  L->>L: Sanitize Markdown to text
  L->>L: Build SSML + split into ≤1500 char chunks
  loop For each chunk
    L->>P: synthesizeSpeech(ssml chunk, VoiceId=Matthew)
    P-->>L: MP3 chunk bytes
  end
  L->>S3: putObject(mp3 buffer, ContentType=audio/mp3)
  S3-->>L: ETag
  L->>DB: Update post audioUrl = S3 URL
  DB-->>L: OK
  L-->>SQS: DeleteMessage (ack)
```

## 5. Deep dive — internals

### Node API: emitting `post_published` and enqueueing work

In simple terms: **the API decides whether a post should get audio, and if yes, it pushes a “generate audio” job into SQS.**

📄 From the source: Hashnode’s API is Node.js with Express. For “some actions”, it triggers events via an event listener. Example: publishing a post emits `post_published`. If audio is enabled, it pushes a message to SQS.

🧠 Engineering knowledge: This separation matters: the API stays fast (enqueue is quick), and the heavy lifting happens async.

Worked payload (concrete shape):

```json
{
  "postId": "p_7f3a",
  "title": "Hashnode Culture Update",
  "markdown": "# Hashnode Culture Update\n\nWelcome..."
}
```

### Amazon SQS: buffering bursts, batching, and retries

In simple terms: **SQS is the shock absorber between “posts published” and “CPU/network heavy TTS work”.**

📄 From the source: Many events in the same second will be queued and sent to Lambda. Messages can be bundled and worked on in batches. SQS “launches several lambdas” to work on messages.

🧠 Engineering knowledge: Important operational properties:

- **At-least-once**: a message may be delivered more than once.
- **Visibility timeout**: once received, the message is hidden for a period; if not deleted, it reappears.
- **Batch failure semantics**: depending on config, one bad message can cause reprocessing of the batch (or partial batch response can isolate failures).

ASCII sketch:

```
API -> [SQS queue] -> Lambda workers
          ^
     burst buffer
```

### Lambda: preprocessing, SSML, chunking, Polly calls, S3 upload

In simple terms: **the Lambda transforms “text” into “a single MP3 file” and uploads it.**

📄 From the source: The Lambda takes the blog post, extracts content/title, sanitizes HTML to pure text, converts to SSML, splits into \(\le 1500\) char chunks, calls Polly for each, concatenates audio buffers, then uploads to S3.

📄 From the source: Example SSML building code:

```ts
import Speech from "ssml-builder";

const speech = new Speech();
speech
  .say(HASHNODE_INTRO)
  .pause("1s")
  .say(title)
  .pause("500ms")
  .say(content);
```

📄 From the source: Example deep-dive Lambda code (key ideas, paraphrased):

- receives `SQSEvent`, loops `event.Records`
- `ssmlSplit.split(speechOutput)` with `hardLimit: 1500`
- `polly.synthesizeSpeech({ TextType: "ssml", OutputFormat: "mp3", VoiceId: "Matthew" })`
- `Buffer.concat(audioStreams, totalLen)`
- `s3.putObject({ ContentType: "audio/mp3" })`

Mermaid flowchart (internal Lambda steps):

```mermaid
flowchart TD
  R["SQSEvent.Records[]"] --> F["for each record.body"]
  F --> T["sanitize markdown/html -> plain text"]
  T --> S["build SSML (intro + pauses + text)"]
  S --> C["split SSML into chunks (≤1500 chars)"]
  C -->|map| P["Polly synthesizeSpeech(chunk) -> AudioStream"]
  P --> A["collect AudioStreams"]
  A --> B["Buffer.concat -> one MP3 buffer"]
  B --> U["S3 putObject(ContentType=audio/mp3)"]
  U --> O["return URL / persist URL"]
```

🧠 Engineering knowledge: Where time is spent:

- **CPU**: sanitization, SSML generation, concatenation (usually minor).
- **Network**: Polly calls (often dominant), S3 upload.

### SSML chunking: why the 1,500 character limit changes your design

In simple terms: **you can’t send a whole long post to Polly in one go, so you must split and then stitch audio back together.**

📄 From the source: Polly can only handle **1,500 characters** at one time, so they split SSML using `ssml-split` (hard limit 1500).

Worked example (small numbers):

- Suppose SSML output is 3,400 characters.
- With a 1,500 hard limit you’ll get batches like: 1,500 + 1,500 + 400.
- That means **3 Polly calls**.

Tradeoff (what you gain vs risk):

- 🧠 Engineering knowledge: More chunks → more API calls → higher latency and more partial-failure points.
- 🧠 Engineering knowledge: Larger chunks reduce overhead but are bounded by the hard limit.

### Amazon Polly: turning SSML into MP3 bytes

In simple terms: **Polly is a “speech synthesizer API”: input text/SSML → output audio bytes.**

📄 From the source: Polly supports different languages and voices; the voice used is **Matthew**.

📄 From the source: The deep dive shows parameters:

```ts
const params = {
  Text: text,
  TextType: "ssml",
  OutputFormat: "mp3",
  VoiceId: "Matthew",
};
```

🧠 Engineering knowledge: Polly requests are typically rate-limited per account/region; SQS buffering helps you smooth spikes, but you may still need concurrency caps (reserved concurrency) to avoid throttling storms.

### Amazon S3: storing the MP3 and making it playable

In simple terms: **S3 is the “audio file system”: one object per generated MP3, addressed by a URL.**

📄 From the source: They concatenate buffers, upload to S3, and store all audio files there.

📄 From the source: The demo code generates a random numeric key:

```ts
// This is not meant for a prod use 😜
const s3Key = String(Math.floor(Math.random() * (100 - 0 + 1)) + 0);
```

Why that’s risky (and what production would do instead):

- 🧠 Engineering knowledge: With only 101 possible keys, collisions are guaranteed under load. Use a deterministic key like `audio/<postId>.mp3` or a UUID.
- 🧠 Engineering knowledge: Public bucket access is convenient but risky; consider private buckets with signed URLs or CloudFront with signed cookies.

### MongoDB: attaching `audioUrl` back to the post

In simple terms: **once audio is generated, MongoDB stores the URL so the UI can show a play button.**

📄 From the source: Each blog post has an additional attribute `audioUrl` where the S3 audio URL is saved and embedded into posts.

🧠 Engineering knowledge: Updating the DB should be **idempotent**:

- If the same post job runs twice (duplicate SQS delivery), the second run should overwrite the same `audioUrl` key and ideally the same S3 key (deterministic), not create two different audio objects.

Worked update example:

```js
db.posts.updateOne(
  { _id: "p_7f3a" },
  { $set: { audioUrl: "https://<bucket>.s3-<region>.amazonaws.com/audio/p_7f3a.mp3" } }
)
```

### CDK stack: what gets provisioned and why

In simple terms: **CDK provisions the queue, bucket, and Lambda, then wires permissions and the SQS trigger.**

📄 From the source: The CDK app (`bin/serverless-tts-polly.ts`) instantiates a single stack called `ServerlessTtsPollyStack`.

📄 From the source: In `lib/serverless-tts-polly-stack.ts`, the stack:

- creates an SQS queue (`PollyQueue`)
- creates an S3 bucket (`GeneratedAudio`)
- creates a Node Lambda (`tts-polly`) with `memorySize: 1024`, `timeout: 15s`
- sets env `bucketAudioBlogs: bucket.bucketName`
- attaches IAM permissions (`polly:*`)
- configures the SQS event source with `batchSize: 10`
- grants bucket public access, and grants Lambda read/write to bucket

Architecture diagram (deployment view):

```mermaid
flowchart LR
  subgraph AWS["AWS account/region"]
    Q["SQS: PollyQueue"] -->|"event source mapping"| L["Lambda: tts-polly\n(1024MB, 15s)"]
    L -->|"synthesizeSpeech"| P["Polly API"]
    L -->|"putObject"| B["S3: GeneratedAudio\n(public)"]
  end
```

🧠 Engineering knowledge: In production you’d typically tighten the IAM policy to only the required Polly actions, consider removing public bucket access, and add encryption and access logging.

## 6. Scaling & performance math

📄 From the source: Hashnode gets **10,000 blog posts/month**.

Back-of-the-envelope (labelled assumptions):

- 💭 Assumption / hypothetical: 10,000 posts/month ≈ 333/day ≈ 14/hour ≈ 0.004 posts/sec on average.
- 💭 Assumption / hypothetical: real traffic is bursty, e.g. 50 posts published in a 10-second burst after a scheduled release.

Why SQS matters under bursts:

- Without SQS, the API or worker tier must absorb the burst immediately.
- With SQS, the API does a quick enqueue and returns; workers drain at the pace allowed by Polly + your concurrency limits.

Time per post model (very rough):

- 💭 Assumption / hypothetical: average post after sanitization becomes 3,000 SSML chars.
- Polly limit 1,500 chars → ~2 chunks/post.
- 💭 Assumption / hypothetical: each Polly call takes 300–800ms wall time (network + synthesis), so 2 calls ≈ 0.6–1.6s.
- 💭 Assumption / hypothetical: S3 upload ~100ms for a small MP3.

So a single-threaded Lambda might take ~0.7–1.8s per post. But the pipeline is parallel:

- SQS fans out to many concurrent Lambda invocations.
- Inside one invocation, the code uses `Promise.all` to process chunks and records in parallel (source deep dive uses `Promise.all`).

Reconciling the “30 posts under 10 seconds” claim:

- 📄 From the source: “30 posts … finished in under 10 seconds.”
- 💭 Assumption / hypothetical: If each post is ~1s of Polly time but you run ~30 Lambdas concurrently (or a few Lambdas each processing multiple posts in parallel), total wall time can drop below 10s because work is mostly parallel I/O.

Real bottleneck to watch:

- 🧠 Engineering knowledge: Polly throttling (account limits) and Lambda concurrency limits are typical bottlenecks, not SQS throughput.

What changes at 10× / 100×:

- At 100k–1M posts/month, average rate is still low, but peak bursts likely grow.
- You will likely need:
  - reserved concurrency + rate limiting to avoid Polly throttles
  - DLQs and replay tooling
  - deterministic S3 keys + idempotency tokens keyed by `postId`

## 7. Design decisions & alternatives

📄 From the source: Hashnode chose serverless to avoid infra, pay on-demand, and get scaling “included”.

Comparison table (common alternatives):

| Option | Pros | Cons | When to choose |
|---|---|---|---|
| SQS + Lambda + Polly (source) | Simple, cheap for spiky loads, auto-scaling, minimal ops | Needs careful idempotency, retries, concurrency caps, cold starts | Best when workloads are event-driven and bursty |
| ECS/Fargate workers consuming SQS | More control over runtime, easier warm pools, stable latency | More ops and capacity planning | When you need predictable latency or heavy CPU workloads |
| Step Functions orchestrating Polly + S3 + DB | Built-in state, retries, per-step timeouts, observability | More moving parts, potentially higher cost | When you need multi-step workflows with human-in-the-loop or long-running steps |
| Kinesis instead of SQS | High-throughput ordered streams | More complex scaling, ordering constraints, shards | When you need ordered processing or stream semantics |

Key design choice explained:

- 🧠 Engineering knowledge: SQS is “buffer + retry”. Lambda is “elastic compute”. Polly is “managed TTS”. Together they match the “do work only when a post arrives” requirement.

## 8. Failure scenarios & operations

Table of practical failures (and what to do about them):

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| SQS duplicates | same `postId` processed twice | duplicate S3 objects, DB flapping | make writes idempotent (same S3 key), de-dupe by `postId` | deterministic keys, idempotency tokens |
| Lambda timeout (15s) | Lambda errors/metrics, retries | message reappears, reprocessing | tune batch size, split work, increase timeout | per-record time budgets, partial batch response |
| Polly throttling | Polly error codes, increased latency | backlog grows in SQS | retry with backoff, cap concurrency | reserved concurrency, token bucket limiter |
| SSML invalid | errors in logs for a chunk | post audio generation fails | send to DLQ, alert, fix sanitizer | validate SSML before calling Polly |
| S3 upload failure | missing ETag, errors | no audio URL saved | retry upload, keep job in queue | retries, exponential backoff |
| Public URL exposure | security review findings | unintended access to private content | make bucket private, use signed URLs | least privilege, private buckets |
| MongoDB update failure | DB errors, missing `audioUrl` | audio exists but not linked | retry update, reconcile job | outbox/inbox patterns, idempotent updates |
| Bad chunk stitching | audio glitches between chunks | poor user experience | regenerate audio, improve splitting | align splits to sentence boundaries (where possible) |

Operational basics worth adding (not in the demo):

- 🧠 Engineering knowledge: CloudWatch metrics/alarms on queue depth, Lambda errors, Polly errors.
- 🧠 Engineering knowledge: DLQ for poisoned messages, plus a replay tool.

## 9. Critical evaluation

Strengths:

- 📄 From the source: clean separation of concerns and “plugging services and events together”.
- 🧠 Engineering knowledge: SQS + Lambda is a robust pattern for bursty async work.

Weaknesses / risks (some acknowledged by the source):

- 📄 From the source: the demo uses random S3 keys and says it’s not production-ready.
- 🧠 Engineering knowledge: broad IAM permission (`polly:*` on `*`) is risky.
- 🧠 Engineering knowledge: public bucket access is convenient but may violate privacy/security needs.
- 🧠 Engineering knowledge: the pipeline must be idempotent and retry-safe, otherwise duplicates create cost and inconsistency.

Improvements you’d expect in a production-grade version:

- deterministic S3 keying by `postId`
- narrow IAM permissions
- DLQ + alerting + replay
- per-post status tracking (`audioStatus: pending|ready|failed`) in DB
- using CloudFront for distribution and caching

## 10. Interview angle (Staff / Principal)

How to present this design:

- Start from requirements: async, spiky workload, low ops, fast API response.
- Explain the pipeline and where state lives: queue for buffering, S3 for blobs, DB for metadata.
- Call out limits and how you handle them: Polly’s 1,500 char limit → SSML chunking and stitching.
- Discuss reliability: retries, idempotency, DLQ, observability.

Follow-up questions (with model answers):

1) **How do you avoid generating audio twice for the same post?**  
<details><summary>Answer</summary>Use an idempotency key = `postId`. Make the S3 object key deterministic (`audio/<postId>.mp3`). On retry/duplicate, you overwrite the same object and set the same `audioUrl`. Optionally store an `audioGenerationRequestId` and ignore stale jobs.</details>

2) **What’s the bottleneck at scale?**  
<details><summary>Answer</summary>Typically Polly throttling and Lambda concurrency limits, not SQS. You cap concurrency, add backoff, and watch queue depth. If Polly becomes the limiter, you may need quota increases or regional spreading.</details>

3) **Why not do it synchronously in the API request?**  
<details><summary>Answer</summary>TTS can be seconds of work and is failure-prone. Synchronous generation increases API latency and couples user experience to Polly availability. Async via SQS keeps API fast and resilient.</details>

4) **How do you handle partial failures in a batch of 10 SQS messages?**  
<details><summary>Answer</summary>Prefer partial batch response so only failed records are retried. If not available, reduce batch size or isolate failures by processing one record at a time and explicitly tracking per-record status, then deleting successful messages.</details>

5) **What security concerns exist with public S3 URLs?**  
<details><summary>Answer</summary>Public buckets expose content to anyone with the link. Use private buckets + signed URLs or CloudFront signed cookies, and scope access based on the post’s visibility. Log access and encrypt at rest.</details>

Common mistakes candidates make:

- ignoring at-least-once delivery and idempotency
- forgetting Polly input limits and SSML validation
- using random S3 keys without collision control or lifecycle policies
- having no DLQ/replay story

## 11. Key insights & reusable patterns

- **Async offload via queue**: keep APIs fast by enqueueing heavy work.
- **Chunking around external limits**: when a dependency caps request size, split work into bounded chunks and stitch results.
- **Separate blob storage and metadata**: store MP3 in S3, store URL/status in DB.
- **Infrastructure as code**: CDK stacks make reproducible deployments and make “wiring” explicit.

## 12. Common misconceptions

- **“Serverless means no ops.”** You still operate retries, idempotency, quotas, monitoring, and security.
- **“SQS guarantees exactly-once.”** It’s at-least-once; duplicates must be handled.
- **“Public S3 URLs are always fine.”** They can be a privacy/security problem depending on the content.

## 13. Revision cheat sheet

- **Trigger**: `post_published` → enqueue to SQS when audio is enabled.
- **Worker**: Lambda reads SQS batch, sanitizes text, builds SSML, splits to \(\le 1500\) chars.
- **TTS**: Polly `synthesizeSpeech(TextType=ssml, OutputFormat=mp3, VoiceId=Matthew)`.
- **Store**: concat buffers → S3 `putObject(ContentType=audio/mp3)` → write `audioUrl` to MongoDB.
- **Scale**: SQS buffers bursts, Lambda concurrency drains backlog (watch Polly quotas).
- **Reliability**: idempotency by `postId`, DLQ + replay, alarms on queue depth and errors.

## 14. Self-test questions

1) Why does the design use SQS between the API and Lambda?  
<details><summary>Answer</summary>To buffer bursts, decouple producer and consumer scaling, and make the workflow asynchronous so the API stays fast.</details>

2) What forces the pipeline to split SSML into multiple chunks?  
<details><summary>Answer</summary>The source states Polly can only handle 1,500 characters at a time, so SSML must be chunked to respect that limit.</details>

3) What does Lambda store in MongoDB, and why not store the audio itself there?  
<details><summary>Answer</summary>It stores `audioUrl`. MongoDB is better for metadata; S3 is optimized for large blobs like MP3s and supports direct HTTP delivery.</details>

4) What’s one risk of using a random number as the S3 object key?  
<details><summary>Answer</summary>High collision probability, leading to overwrites or failures. It also breaks idempotency because retries create different keys.</details>

5) What does “at-least-once” delivery imply for the Lambda worker?  
<details><summary>Answer</summary>The worker may process the same message multiple times, so it must be idempotent and safe under retries/duplicates.</details>

6) What are the CDK stack’s key runtime parameters in the source example?  
<details><summary>Answer</summary>Lambda memory 1024MB, timeout 15 seconds, SQS event source batch size 10, and broad `polly:*` IAM permissions.</details>

7) Why use SSML rather than plain text for TTS?  
<details><summary>Answer</summary>SSML lets you add pauses and other speech cues (like `<break>`) to make output sound more natural.</details>

## ✅ Source coverage map

| Source section / point | What it says (1 line) | Where covered in this note |
|---|---|---|
| Title | “How We Build Serverless Audio Blogs with AWS on a Scale” | Title, 📰 |
| Author/date | Sandro Volpicella, Feb 4, 2022 | Header |
| Audio Blogs (feature) | Turn text posts into audio; hit play and listen | 📰, §2 |
| Feature restriction | Audio blogs restricted to Ambassadors | 📰 |
| Why Serverless: Infrastructure | Don’t manage infra / instance types | 📰, §7 |
| Why Serverless: On-demand costs | No 24/7 server; event-driven workload | 📰, §2, §7 |
| Why Serverless: Scaling | 10,000 posts/month, growth expected | 📰, §6 |
| Architecture overview | Six components listed | 📰, §3 diagram |
| Node API | Express; emit `post_published`; push to SQS if enabled | 📰, §4, §5 Node API |
| SQS | Queue messages, batch processing, scales Lambdas | 📰, §1 SQS, §5 SQS |
| Lambda role | Executes business logic without infra; configure memory | 📰, §1 Lambda, §5 Lambda |
| Input event | Whole blog post (need content + title) | 📰, §4 |
| Sanitization | Convert Markdown/HTML to pure text | 📰, §4, §5 Lambda |
| SSML motivation | SSML makes speech more natural; tags like `<speak>`, `<break>` | 📰, §1 SSML, §5 Lambda |
| Polly limit | Polly handles 1,500 characters at a time | 📰, §4, §5 chunking |
| SSML libraries | Uses `ssml-builder` and `ssml-split` | 📰, Keywords, §5 |
| SSML builder code | Shows chaining `.say()` `.pause()` | §5 Lambda (code) |
| Polly description | TTS service; voice Matthew | 📰, Keywords, §5 Polly |
| S3 role | Concat buffers and upload; store audio files | 📰, §5 S3 |
| MongoDB role | Post has `audioUrl` storing S3 URL | 📰, Keywords, §5 MongoDB |
| “Let’s Code” repo | CDK repo provided, clone + deploy | 📰, References |
| CDK bootstrap/deploy | `cdk bootstrap`, `cdk deploy` | 📰 |
| Test procedure | Use `SQSEvent` template, hit Test | 📰, §4 |
| Sample SQSEvent JSON | Shows Records with `body: "Hello from SQS!"` | 📰 (retold), Keywords |
| Sample response URL | Returns a public S3 URL with numeric key | 📰, §5 S3 |
| Performance claim | 30 posts finished under 10 seconds | 📰, §6 |
| Deep Dive: CDK app | `bin/serverless-tts-polly.ts` shows app + stack | 📰, §5 CDK |
| Deep Dive: stack resources | queue, bucket, Node Lambda, event source, IAM | 📰, §5 CDK |
| Stack config numbers | memory 1024, timeout 15s, batchSize 10 | 📰, Keywords, §5 CDK |
| Deep Dive: Lambda files | `functions/audio/index.ts` includes SSML split + Polly + S3 upload | 📰, §5 Lambda |
| Summary | Shows micro-service, repo, invites to careers/Twitter | 📰 (retold), §9 |

## References

- Hashnode engineering blog post (original URL): `https://engineering.hashnode.com/how-we-build-serverless-audio-blogs-with-aws-on-a-scale`
- Hashnode starter repo mentioned by the source: `https://github.com/Hashnode/serverless-tts-polly`
