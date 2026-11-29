# Capturing a Billion Emo(j)i-ons (Hotstar Emojis) — Explained

> **Source:** [Capturing A Billion Emo(j)i-ons](https://blog.hotstar.com/capturing-a-billion-emojis-62114cc0b440) · Hotstar · Apr 8, 2020
> **Concept:** 04-streaming-cdc-and-queues
> **Related sources used:** none
> **Access notes:** The source was provided as a local text dump copied from Medium. Embedded images/GIFs (the high-level architecture diagram, social feed GIF, and screenshots) were not captured; diagrams below are reconstructed from the article text. The post links to earlier Hotstar posts (Sports Bar design/product write-up, PubSub journey, a message-queue comparison, and a streaming frameworks comparison) but those linked articles were not fetched in this task.
> **Reading time:** ~55 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

📄 From the source: Hotstar built an interactive **Social Feed** for live sports where viewers can tap emojis to react in real time, creating an “emoji swarm” that reflects the crowd’s mood.

📄 From the source: Emoji reactions change quickly based on what’s happening (e.g., different reactions when Dhoni is batting vs keeping). Hotstar wanted to collect these **user-generated signals** in real time, aggregate them into a compact representation, and display changing moods to millions of viewers.

📄 From the source: At tournament scale, the system needs to handle **billions** of emoji submissions during a tournament. Hotstar initially used a **third-party service** but it did not meet desired performance and stability and was not cost-effective, so they rebuilt the core service in-house.

📄 From the source: The article explains the system architecture for Emojis, the key design principles, and the impact. It also notes the system paved the way for similar interactive features like **Voting**.

📄 From the source: Key design principles included:
- **Scalability**: horizontally scale using load balancers and auto-scaling.
- **Decomposition**: split the system into smaller components that can work independently and scale separately.
- **Asynchronous processing**: avoid blocking critical resources (like client connections) by doing heavy work off the request path.

📄 From the source: Clients submit emoji taps via an **HTTP API**. To keep latency low and avoid “hogging” client connections, the heavy processing is done offline. That means the API must **persist** the tap events somewhere for downstream processing.

📄 From the source: Hotstar uses a **message queue** for asynchronous communication. They evaluated options and needed **high throughput**, **availability**, **low latency**, and **consumer groups**. Kafka fit, but operating Kafka directly is effortful. Hotstar instead used **Knol**, their internal data platform “built on top of Kafka”, which provides Kafka-based capabilities in a flexible way.

📄 From the source: On writing to the queue, they contrast:
- **Synchronous** production: wait for broker acknowledgment before responding; safer for transactional data.
- **Asynchronous** production: buffer locally and respond success immediately; can risk data loss if not handled carefully.

📄 From the source: Emojis needs very low latency and can tolerate rare data loss. So they chose the **asynchronous** approach.

📄 From the source: Their API service is in **Golang**, using **goroutines** and **channels**. Emoji events to be produced are written to a channel; a producer goroutine flushes periodically to Kafka. With Kafka client libraries (they mention Confluent or Sarama), they tuned flush settings: a **500 ms flush interval** and **max 20,000 messages per request** to Kafka.

📄 From the source: For processing, the goal is to consume the Kafka stream and compute aggregates over a small time interval so users see real-time behavior. They considered Flink, Spark, Storm, Kafka Streams, and chose **Spark** for micro-batching + aggregations and community support. They wrote a Spark streaming job that aggregates over **2-second batches**, then writes the computed aggregates to another Kafka queue.

📄 From the source: For delivery to clients, Hotstar uses **PubSub**, described as “a real-time messaging infrastructure built at Hotstar” used to deliver messages to users in the Social Feed.

📄 From the source: They wrote a simple **Kafka consumer in Python** that consumes the aggregate stream (its message rate depends on the Spark batch duration), performs **normalization**, selects the **top** (more popular) emojis, and publishes them into PubSub. Clients receive PubSub messages and render the emoji animation.

📄 From the source: Impact numbers:
- During **ICC Cricket World Cup 2019**, Hotstar received **around 5 billion emojis** from **55.83 million users**.
- The system captured **more than 6.5 billion emojis** to date (as of the post).
- The same infrastructure was extended to implement **Voting**, and Hotstar had received **around 3 billion votes** to date (as of the post). They also mention the platform powers voting for several Indian reality shows.

🧠 Engineering knowledge: The core pattern here is a classic streaming pipeline:
- Put the write path on a fast, scalable “append-only log” (Kafka).
- Aggregate in short windows (micro-batches) to produce a compact state update.
- Push updates to clients using a fanout system (Hotstar PubSub).

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| Social Feed | Hotstar’s interactive UI surface where live viewers see and send reactions and receive real-time updates. |
| Emoji swarm | The visualization of crowd mood, driven by aggregated emoji taps in short time windows. |
| User-generated signal | A tap or reaction event emitted by clients that reflects audience sentiment. |
| Horizontal scalability | Adding more service instances to increase throughput (vs scaling one machine bigger). |
| Load balancer | Front door that spreads requests across many API instances for throughput and reliability. |
| Auto-scaling | Automatically adding/removing instances based on load (CPU, QPS, etc.). |
| Decomposition | Splitting into independent components so each can scale and fail separately. |
| Asynchronous processing | Handling work off the request thread so the client isn’t blocked by downstream latency. |
| Message queue | A durable buffer that decouples producers (API) from consumers (stream processor). |
| Kafka | A distributed append-only log used for high-throughput event ingestion and consumption. |
| Topic | A named stream in Kafka (emoji taps in, aggregates out). |
| Partition | A shard of a Kafka topic used for scale; within a partition, records are ordered. |
| Producer | Component that writes records into Kafka topics. |
| Consumer | Component that reads records from Kafka topics. |
| Consumer group | Multiple consumers that share a topic’s partitions for parallelism and failover. |
| Knol | 📄 From the source: Hotstar’s internal data platform built on top of Kafka, used instead of operating “raw Kafka” for each use case. |
| Synchronous produce | Produce mode where the API waits for broker acknowledgment before responding. |
| Asynchronous produce | Produce mode where the API buffers locally and responds before broker ack, trading durability for lower latency. |
| Golang goroutine | Lightweight concurrency unit in Go used to run background work (producer flush loop). |
| Go channel | A typed in-memory queue for communicating between goroutines (API handler → producer loop). |
| Sarama | A popular Go Kafka client library (mentioned as an option in the source). |
| Confluent client | Kafka client libraries maintained by Confluent (mentioned as an option). |
| Flush interval | How often a producer sends a batch to Kafka (500 ms in the source). |
| Batch size | How many messages are sent in one broker request (20,000 max in the source). |
| Spark Streaming | Streaming in Spark using repeated micro-batches to approximate continuous processing. |
| Micro-batch | A small time-sliced batch of events (2 seconds in the source) processed together. |
| Aggregation | Computing counts or summaries (e.g., emoji counts per match per window). |
| Output topic | A Kafka topic that contains computed aggregates from Spark. |
| Normalization | Transforming raw counts into a comparable scale for UI (e.g., percentages, weights). |
| Top-K | Selecting the K most popular emojis in a window to keep payloads small. |
| PubSub (Hotstar) | 📄 From the source: Hotstar’s in-house real-time messaging infrastructure that pushes Social Feed updates to clients. |
| Real-time fanout | Delivering the same update to many clients subscribed to the same live match feed. |
| Near real-time | Small end-to-end latency (seconds) that feels live to users. |
| ICC Cricket World Cup 2019 | Event during which the system saw ~5B emoji submissions from 55.83M users (source numbers). |
| Voting | A second feature built on the same streaming + fanout architecture (3B votes to date, source number). |

## TL;DR (5 bullets max)

- **Hotstar ingests emoji taps via an HTTP API, buffers them, and produces them to Kafka (via Knol) asynchronously** to keep client latency low.
- **Spark micro-batches (2s) aggregate the tap stream and publish aggregated results to an output Kafka topic**.
- **A Python consumer normalizes aggregates, selects top emojis, and publishes updates through Hotstar PubSub** so clients can render a live emoji swarm.
- **Key design principles: horizontal scaling, component decomposition, and asynchronous processing**.
- **Impact**: ~5B emojis from 55.83M users during ICC CWC 2019; >6.5B emojis total to date; same infra powers voting (~3B votes to date).

## 1. Prerequisites — concepts you need first

### 1.1 Kafka as an append-only log (topics, partitions, consumer groups)
**What it is:** Kafka is a distributed log: producers append records to a topic, and consumers read them back in order per partition.

**Why it matters here:** The emoji API must accept huge bursts of events and decouple ingestion from aggregation. Kafka provides the buffer, durability, and parallel consumption.

**How it works (tiny example):**
- Suppose topic `emoji_taps` has 4 partitions. We pick the partition key as `match_id`.
- Emoji taps for match `M123` always hash to the same partition, preserving per-match order.
- A consumer group of 4 Spark executors can each own one partition, scaling reads.

### 1.2 Producer batching vs per-message sends
**What it is:** Producers often batch many messages into fewer network requests to reduce overhead and improve throughput.

**Why it matters here:** The source explicitly tunes producer behavior (500 ms flush interval, up to 20,000 messages/request) to handle high volume.

**How it works (tiny example):**
- 💭 Assumption / hypothetical: each HTTP request is a single emoji tap.
- If you send each tap as its own Kafka produce request, you pay per-request network + broker overhead.
- If you batch 10,000 taps into one request every 500 ms, you reduce network calls and let Kafka write sequentially to the log.

### 1.3 Asynchronous request handling (decouple client latency from downstream)
**What it is:** Return success to the client once you’ve safely accepted the request locally, while the heavy work continues in the background.

**Why it matters here:** The blog’s explicit goal is “very low latency” for client emoji taps and “heavy processing offline”.

**How it works (tiny example):**
- Client sends `POST /emoji`.
- API enqueues `{match_id, emoji, ts}` into an in-memory channel.
- API responds `200 OK` immediately.
- A background goroutine flushes queued events to Kafka every 500 ms.

### 1.4 Micro-batching (Spark Streaming) and windowed aggregation
**What it is:** Spark Streaming processes data in small, repeated batches. Each batch computes results over the last interval (e.g., 2 seconds).

**Why it matters here:** Hotstar needs “near real-time” aggregation, and their chosen method is a 2-second micro-batch.

**How it works (tiny example):**
- In window s: count emoji taps by `(match_id, emoji)`.
- Output a compact update: `{match_id, window_start, counts: {"🔥":1200, "👏":800}}`.
- Downstream systems push only these aggregated updates to clients.

### 1.5 PubSub fanout (push updates to many clients)
**What it is:** A publish/subscribe system: producers publish updates to a channel/topic; clients subscribe and receive updates.

**Why it matters here:** The emoji swarm must update live for millions of viewers without each viewer polling an API.

**How it works (tiny example):**
- Server publishes an update to channel `match:M123:emoji`.
- All clients watching match `M123` receive the same update and render the animation.

### 1.6 Top-K selection + normalization for UI payloads
**What it is:** Reduce many possible emojis down to a small “top” set; transform counts into normalized weights for consistent animation.

**Why it matters here:** Sending all emoji counts would be large and noisy; the blog says they send “top (relatively more popular) emojis” after normalization.

**How it works (tiny example):**
- Raw counts in 2s: `🔥=1200, 😂=300, 😭=40, 🥶=2, ...`
- Keep top 3: `🔥, 😂, 😭`
- Normalize to percentages: `🔥=77%, 😂=19%, 😭=3%` (rounded), then animate accordingly.

## 2. The problem

📄 From the source: Hotstar wanted to make live viewing more engaging via a Social Feed with emoji reactions that update in real time. The system must handle millions of viewers reacting simultaneously.

### Requirements (functional)
- Accept emoji taps from clients over HTTP.
- Aggregate taps into a “mood” representation over short intervals.
- Deliver updates to watching clients with near-real-time latency.
- Keep payloads small enough for real-time UI updates.

### Requirements (non-functional)
📄 From the source:
- **High throughput**: handle billions of emoji submissions.
- **Low latency**: client interactions should feel instant; aggregation/delivery should be “real-time”.
- **Availability and stability**: a live sports feature cannot frequently fail.
- **Horizontal scalability**: scale out using load balancers and auto-scaling.

### Previous architecture and why it broke
📄 From the source: Hotstar used a third-party service for this feature, but it failed to meet performance and stability goals and was not cost-effective.

### Why a new design is needed
🧠 Engineering knowledge: For live events, traffic is bursty and correlated (spikes per over, wicket, boundary). You need a design where the ingestion path is simple and scalable, and the compute path can lag briefly without breaking the user experience.

## 3. The solution at a glance

```mermaid
flowchart LR
  C["Clients"] -->|"HTTP emoji tap"| LB["Load balancer"]
  LB --> API["Emoji API service (Go)"]
  API -->|"enqueue"| CH["Go channel (buffer)"]
  CH --> P["Producer goroutine"]
  P -->|"batched produce, flush 500ms, max 20k msgs"| K["Knol / Kafka: emoji_taps"]

  K -->|"stream read"| S["Spark Streaming job<br/>micro-batch 2s, aggregates"]
  S -->|"aggregates"| K2["Knol / Kafka: emoji_agg"]

  K2 --> PY["Python consumer<br/>normalize + top-K"]
  PY --> PS["PubSub (Hotstar)<br/>real-time messaging"]
  PS -->|"push updates"| C
```

In one sentence: **the API quickly accepts taps and writes them to Kafka asynchronously; Spark aggregates every 2 seconds and emits compact updates; a Python service transforms those updates and uses Hotstar PubSub to push the live swarm to clients.**

## 4. How it works — step by step

We’ll trace one running example end-to-end.

### Running example: a single emoji tap
💭 Assumption / hypothetical (schema, not from the source): the client sends

```json
{
  "match_id": "M123",
  "user_id": "U9",
  "emoji": "🔥",
  "client_ts_ms": 1710000000123,
  "device": "android"
}
```

### Step-by-step flow (numbered)
1. **Client → API**: Viewer taps 🔥 in the Social Feed. Client sends an HTTP request to the emoji API.
2. **Load balancer → API instance**: A load balancer routes the request to one API instance. Auto-scaling can add instances during spikes.
3. **API enqueues event**: The API does minimal validation and **pushes the event into a Go channel** (an in-memory buffer).
4. **API responds immediately**: The API returns success without waiting for Kafka acknowledgments (asynchronous approach).
5. **Producer goroutine batches**: A background goroutine collects queued events and periodically flushes them to Kafka.
   - 📄 From the source: flush interval is **500 ms**.
   - 📄 From the source: up to **20,000 messages** per Kafka request.
6. **Kafka persists**: Events land in `emoji_taps` topic (via Knol). Downstream consumers can process at their own rate.
7. **Spark aggregates in micro-batches**:
   - 📄 From the source: Spark reads from Kafka and computes aggregates over a **2-second batch**.
   - Example output for window `[t, t+2s)`: counts per emoji for match `M123`.
8. **Spark writes aggregate**: Spark writes aggregated results to another Kafka topic `emoji_agg`.
9. **Python consumer normalizes + top-K**: The Python consumer reads `emoji_agg`, converts counts into UI-friendly weights, selects top emojis, and publishes to PubSub.
10. **PubSub → clients**: Clients subscribed to the match feed receive the update and render the emoji animation.

### Sequence diagram

```mermaid
sequenceDiagram
  participant Client as Client app
  participant API as Emoji API (Go)
  participant Kafka as Knol/Kafka
  participant Spark as Spark Streaming
  participant Agg as Kafka emoji_agg
  participant Norm as Normalizer (Python)
  participant PS as PubSub

  Client->>API: POST /emoji {match_id, emoji, ts}
  API->>API: Enqueue to channel
  API-->>Client: 200 OK (accepted)
  API->>Kafka: Batched produce (flush every 500ms)
  Spark->>Kafka: Consume emoji_taps
  Spark->>Agg: Produce aggregates every 2s
  Norm->>Agg: Consume aggregates
  Norm->>PS: Publish top emojis update
  PS-->>Client: Push update for match channel
```

## 5. Deep dive — internals

### 5.1 API ingestion service (Go)

In simple terms: **keep the HTTP handler fast, and push work into the background using channels + goroutines.**

📄 From the source: The API uses goroutines and channels; messages to be produced are written to a channel; a producer goroutine flushes periodically to Kafka.

#### What runs where
- **Request path (sync)**: HTTP handler parses request, enqueues to channel.
- **Background path (async)**: producer goroutine reads from channel and writes to Kafka.

#### Why the channel matters
🧠 Engineering knowledge: The channel is a form of **in-memory queue** that decouples the request handler from Kafka. This helps when Kafka is slower than HTTP QPS.

#### Minimal pseudocode (illustrative)
💭 Assumption / hypothetical (not from the source):

```go
// simplified sketch
var ch = make(chan EmojiTap, 100000) // buffer size is a tuning knob

func handleEmojiTap(req Request) Response {
  tap := parse(req)
  select {
  case ch <- tap:
    return OK()
  default:
    // overload protection: either drop or apply backpressure
    // policy depends on product requirements
    return TooManyRequests()
  }
}

func producerLoop() {
  batch := make([]EmojiTap, 0, 20000)
  ticker := time.NewTicker(500 * time.Millisecond)
  for {
    select {
    case tap := <-ch:
      batch = append(batch, tap)
      if len(batch) == 20000 {
        flushToKafka(batch)
        batch = batch[:0]
      }
    case <-ticker.C:
      if len(batch) > 0 {
        flushToKafka(batch)
        batch = batch[:0]
      }
    }
  }
}
```

#### Durability vs latency trade
📄 From the source: Hotstar chose asynchronous produce because they need very low latency and data loss in rare scenarios is acceptable.

🧠 Engineering knowledge: With async produce, **the riskiest window is between accepting the request and the record being persisted in Kafka**. If the API instance crashes, buffered events can be lost.

💭 Assumption / hypothetical: Common mitigations (not stated in the source) include:
- Keep buffer small and flush frequently (they flush every 500 ms).
- Put API instances behind auto-restart and spread across zones.
- Add a “best effort” local disk WAL for the buffer (more complex).

### 5.2 Kafka/Knol ingestion layer

In simple terms: **Kafka is the shock absorber: it turns bursty write traffic into a durable stream that many consumers can read in parallel.**

📄 From the source: Hotstar uses Knol (Kafka-based) instead of managing Kafka directly.

#### Topic design (what you would normally decide)
💭 Assumption / hypothetical (the post doesn’t specify):
- `emoji_taps` topic: raw events.
- `emoji_agg` topic: aggregated per-match counts per 2-second window.
- Partition key for raw taps could be `match_id` to keep a match’s taps colocated.

#### Visual: partitions + consumer group scale-out
🧠 Engineering knowledge: consumer groups let you add more consumers to increase parallelism. Each partition is owned by at most one consumer in a group at a time.

```mermaid
flowchart LR
  subgraph T["Kafka topic emoji_taps"]
    P0["partition 0"]
    P1["partition 1"]
    P2["partition 2"]
    P3["partition 3"]
  end

  subgraph G["Spark consumer group"]
    C1["consumer 1"]
    C2["consumer 2"]
    C3["consumer 3"]
    C4["consumer 4"]
  end

  P0 --> C1
  P1 --> C2
  P2 --> C3
  P3 --> C4
```

#### Why “supports consumer groups” matters
📄 From the source: They needed consumer groups.

🧠 Engineering knowledge: Consumer groups provide:
- **Scale-out**: multiple Spark executors each read a subset of partitions.
- **Failover**: if one consumer dies, partitions are reassigned.

### 5.3 Spark streaming aggregation job

In simple terms: **every 2 seconds, Spark reads the last slice of emoji taps and computes counts, then emits a compact update.**

📄 From the source: They considered Flink, Spark, Storm, Kafka Streams and chose Spark for micro-batching + aggregations and community support.

#### What “2-second micro-batch” means in practice
- Spark creates a batch every 2 seconds.
- For each batch, it consumes all Kafka records that arrived since the last batch boundary.
- It runs distributed aggregation jobs (shuffle/groupBy) and produces an output record.

#### Worked example with numbers
💭 Assumption / hypothetical (not in the source): For match `M123` in one 2-second batch, Spark sees:

| Emoji | Count |
|---|---:|
| 🔥 | 1200 |
| 👏 | 800 |
| 😂 | 300 |
| 😭 | 40 |

Spark’s output record might be (conceptually):

```json
{
  "match_id": "M123",
  "window_start_ms": 1710000000000,
  "window_end_ms": 1710000002000,
  "counts": {"🔥": 1200, "👏": 800, "😂": 300, "😭": 40}
}
```

#### Internal pipeline sketch

```mermaid
flowchart TD
  In[Kafka emoji_taps] --> Parse[Parse records]
  Parse --> Key[Key by match_id and emoji]
  Key --> Agg[Aggregate counts per 2s batch]
  Agg --> Format[Format aggregate event]
  Format --> Out[Kafka emoji_agg]
```

#### Latency budget intuition
🧠 Engineering knowledge: Micro-batching introduces a built-in latency floor roughly equal to the batch duration.
- Batch duration: 2s
- Add producer flush: 0–0.5s (500 ms interval)
- Add network/broker + Spark scheduling
So a “few seconds” end-to-end is expected and can still feel real-time for a swarm visualization.

### 5.4 Normalization + top emoji selection (Python consumer)

In simple terms: **convert raw counts into a small, stable payload that looks good in the UI, then publish it.**

📄 From the source: Hotstar runs a simple Kafka consumer in Python; it normalizes and sends top emojis to PubSub.

#### What “normalization” likely means
💭 Assumption / hypothetical: normalization could include:
- Convert counts to percentages.
- Cap maximum weight so one emoji doesn’t dominate the animation.
- Smooth over time (e.g., EWMA) to avoid flicker.

Here’s a simple normalization that is easy to reason about:

- Counts: `🔥=1200, 👏=800, 😂=300, 😭=40`.
- Total: `2340`.
- Percentages: `🔥=51.3%, 👏=34.2%, 😂=12.8%, 😭=1.7%`.
- Top-3: `🔥, 👏, 😂`.

Output payload sent to PubSub (illustrative):

```json
{
  "match_id": "M123",
  "window_end_ms": 1710000002000,
  "top": [
    {"emoji": "🔥", "weight": 0.513},
    {"emoji": "👏", "weight": 0.342},
    {"emoji": "😂", "weight": 0.128}
  ]
}
```

#### Why top-K is important
🧠 Engineering knowledge: Emoji vocab can be large, but the UI needs a small set per update to reduce bandwidth and client work.

### 5.5 PubSub (Hotstar) delivery layer

In simple terms: **PubSub is Hotstar’s internal system that pushes real-time Social Feed updates to connected clients.**

📄 From the source: PubSub is “a real-time messaging infrastructure built at Hotstar” used to deliver Social Feed messages.

#### What a PubSub system typically provides
🧠 Engineering knowledge (general, not Hotstar-specific):
- **Subscriptions**: clients subscribe to one or more channels (e.g., match-specific feed).
- **Fanout**: one published update is replicated to many connected clients.
- **Connection management**: long-lived connections (often WebSocket) or other push mechanisms.
- **Backpressure**: slow clients should not stall fast ones.

💭 Assumption / hypothetical (channel naming): `match:M123:emoji` could be a PubSub topic.

#### Visual: publish once, fan out to many

```mermaid
flowchart LR
  N["Normalizer (Python)"] -->|"publish update"| PS["PubSub (Hotstar)"]
  PS -->|"push"| A["Client A (watching M123)"]
  PS -->|"push"| B["Client B (watching M123)"]
  PS -->|"push"| C["Client C (watching M123)"]
```

#### Why PubSub is separated from Kafka
🧠 Engineering knowledge:
- Kafka is excellent for durable ingestion and backend consumers, but is not designed to maintain millions of direct client connections.
- A dedicated PubSub layer can optimize for **low-latency push** and client connection handling.

### 5.6 Extending the same pipeline to Voting

In simple terms: **voting is the same pattern as emojis: ingest → aggregate → publish.**

📄 From the source: Emojis and Voting share a common problem: “process quantifiable user responses in near real-time”. Hotstar extended the system to power Voting and received ~3B votes to date.

🧠 Engineering knowledge: Voting differs from emojis in product semantics (often you must prevent double-voting and need stronger correctness). That can require more durable write semantics or per-user deduplication.

#### Visual: what changes for Voting vs Emojis

| Aspect | Emojis | Voting |
|---|---|---|
| UX goal | Show crowd mood | Compute poll outcome |
| Tolerance to rare event loss | 📄 From the source: acceptable | Often not acceptable (depends on rules) |
| Need to prevent duplicates | Usually not critical | Often required (one user, one vote) |
| Typical extra backend logic | None | Dedup/idempotency, user eligibility checks |
| Pipeline pieces reused | API → Kafka → Spark → Kafka → consumer → PubSub | Same, plus voting-specific correctness layers |

## 6. Scaling & performance math

📄 From the source: during ICC Cricket World Cup 2019, Hotstar got **~5B emojis** from **55.83M users**.

### 6.1 Average rate (coarse)
💭 Assumption / hypothetical: ICC CWC 2019 lasted ~46 days.

- Total seconds: \(46 \times 24 \times 3600 \approx 3.97\text{ million seconds}\).
- Average emoji rate: \(5\text{e}9 / 3.97\text{e}6 \approx 1260\) emojis/sec.

This average hides spikes; the peak is what actually drives architecture.

### 6.2 Peak rate (what you actually design for)
💭 Assumption / hypothetical: peak can be 50–200× the average during critical moments.

- If peak is 100×: \(1260 \times 100 \approx 126\text{k emojis/sec}\).
- If peak is 200×: \(252\text{k emojis/sec}\).

At 126k/sec:
- In 500 ms (producer flush): ~63k events arrive.
- The producer’s `max 20,000` per request implies **multiple produce requests per flush interval** (or multiple producer instances) to keep up.

🧠 Engineering knowledge: This is why horizontal scaling on the API tier matters: more instances means more independent producer pipelines and more network concurrency.

### 6.3 Bandwidth ballpark
💭 Assumption / hypothetical: each raw emoji event serialized is ~120 bytes on the wire (headers + JSON/protobuf + Kafka overhead).

At 126k events/sec:
- Ingest bandwidth \(\approx 126{,}000 \times 120 \approx 15.1\text{ MB/s}\) into Kafka (before replication).

Kafka replication (e.g., factor 3) multiplies disk/network internally.

### 6.4 Why aggregation reduces fanout cost
If you tried to push every tap to every client, you’d have an impossible fanout problem.

Aggregation reduces data volume by compressing many taps into one update per match per window.

💭 Assumption / hypothetical:
- Suppose you publish one PubSub update per match every 2 seconds.
- If 10 matches are live across different feeds, that’s 5 updates/sec total.
- Each update is a small payload (top-K emojis), maybe a few hundred bytes.

🧠 Engineering knowledge: This shifts cost from “events × viewers” to “matches × windows × viewers”, which is dramatically smaller.

### 6.5 The real bottleneck to watch
🧠 Engineering knowledge:
- **Hot partitions / skew**: one match dominates traffic; if partitioned by `match_id`, that partition becomes hot.
- **Spark shuffle cost**: aggregations can trigger wide shuffles; micro-batches must finish within 2 seconds to avoid lag accumulation.
- **PubSub fanout**: delivering to millions of live connections can dominate CPU/network.

## 7. Design decisions & alternatives

### 7.1 Why this design fits the requirements
📄 From the source:
- Kafka chosen for throughput/availability/latency + consumer groups.
- Spark chosen for micro-batching + aggregations + community support.
- Async produce chosen for low latency.
- PubSub used for real-time delivery.

### 7.2 Alternatives table

| Decision point | Chosen in source | Alternative | Pros | Cons |
|---|---|---|---|---|
| Queue / log | Kafka (via Knol) | Pulsar, Kinesis, RabbitMQ, SQS | Managed options reduce ops; some offer different ordering semantics | Might not match throughput/latency; consumer group semantics vary; costs differ |
| Stream processing | Spark micro-batch | Flink, Kafka Streams, Storm | Flink can offer true streaming + low latency; Kafka Streams simpler deployment | Operational complexity; ecosystem fit; need state management |
| Produce mode | Async | Sync + ack | Stronger durability, easier correctness | Higher client latency; increased tail latency under broker load |
| Delivery to clients | PubSub (internal) | Polling API, SSE/WebSockets directly from API, CDN push patterns | Simpler (polling) | Polling wastes bandwidth and increases latency; API doesn’t want millions of long-lived connections |

### 7.3 When you would choose something else
- If you need **strong correctness** (e.g., monetary transactions): choose synchronous writes with stronger guarantees.
- If you need **sub-second end-to-end latency**: choose a true streaming engine and shorter windows, but prepare for more operational and state complexity.
- If you need **per-user deduplication**: add a state store (e.g., keyed by `(user, match)`), which changes the architecture.

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| API instance crash (buffered events not flushed) | Drop in Kafka ingress, instance restarts | Possible event loss (async buffer) | Auto-restart instance; traffic shifts to other instances | Keep flush interval small (500ms); spread instances; consider durable local buffer if needed |
| Channel buffer fills (overload) | High 429s / dropped events | Users can’t submit emojis temporarily | Scale API; reduce work in handler | Backpressure, rate limit per user, autoscale triggers |
| Kafka/Knol slowdown or outage | Producer error metrics, increased lag | Ingestion stalls or drops; aggregation lag grows | Retry with backoff; failover cluster if available | Multi-AZ Kafka, quotas, capacity planning |
| Spark batch takes >2s | Streaming UI lags behind live action | Swarm updates become delayed | Add executors; tune partitions; optimize aggregation | Monitor batch duration; handle data skew |
| Consumer group rebalance | Kafka consumer metrics show rebalance events | Temporary pause in consumption | Consumers recover automatically | Stable group membership; avoid frequent deploy churn |
| Python normalizer crashes | No PubSub updates | Clients stop seeing swarm | Restart; replay from Kafka | Supervise process; make publishing idempotent |
| PubSub overload (fanout bottleneck) | Connection drops, publish latency | Updates delayed/dropped | Shed load, degrade update frequency | Backpressure per channel; reduce payload; top-K; adaptive update interval |
| Duplicate events (retries) | Count anomalies | Inflated counts | Deduplicate if needed | Idempotency keys; at-least-once semantics awareness |

## 9. Critical evaluation

### Strengths
- **Clear separation of concerns**: ingest, aggregate, deliver.
- **Scales horizontally** at the API tier and consumer tier.
- **Aggregation reduces fanout cost** dramatically.
- **Reusable platform**: same pipeline pattern reused for voting.

### Weaknesses / hidden assumptions
- **Async produce risks data loss** during crashes; the post says rare loss is acceptable.
- **Micro-batch latency floor**: a 2-second batch plus overhead may be noticeable for some interactions.
- **Hot key risk**: partitioning and aggregation can bottleneck on a single match.
- **Voting correctness**: voting often needs stronger guarantees (one user one vote), which likely needs extra state not discussed in the post.

### Improvements you might consider (generic)
💭 Assumption / hypothetical improvements:
- Adaptive window sizing (shorter windows during high engagement).
- Per-match sharding strategies to mitigate hot partitions (e.g., add salt keys and merge).
- Idempotency tokens to tolerate retries without inflation.
- Stronger buffering (disk-backed) if future requirements need less loss.

## 10. Interview angle (Staff / Principal)

### How to present this design
- Start with the product requirement: “live crowd mood at World Cup scale”.
- Frame the main constraint: bursty traffic and huge fanout.
- Describe the pipeline: **ingest → durable log → windowed aggregation → push fanout**.
- Call out explicit design tradeoffs from the source (async produce, 2s micro-batch).

### Follow-up questions (with model answers)

**Q1: Why Kafka instead of writing directly to a database?**
<details><summary>Answer</summary>
Kafka handles bursty writes efficiently as an append-only log and supports consumer groups for scalable processing. A database write path would be more expensive per event and harder to scale to extreme peaks while keeping latency low.
</details>

**Q2: What’s the risk of asynchronous produce, and how do you mitigate it?**
<details><summary>Answer</summary>
Risk is losing buffered events if the API crashes before flushing to Kafka. Mitigate by flushing frequently (500ms in the source), bounding buffer size, using backpressure, spreading instances, and optionally adding a disk-backed buffer if loss becomes unacceptable.
</details>

**Q3: Why micro-batch at 2 seconds, not per-event streaming?**
<details><summary>Answer</summary>
Micro-batching simplifies aggregation and uses Spark’s strengths. A 2-second window is a practical compromise between latency and compute efficiency. True streaming can reduce latency but increases operational complexity and state management requirements.
</details>

**Q4: Where do you expect bottlenecks at 10× scale?**
<details><summary>Answer</summary>
PubSub fanout and hot partitions are likely bottlenecks. On the compute side, Spark batch duration must stay below the window length to avoid accumulating lag. On the ingest side, producer throughput and broker IO must handle peak bursts.
</details>

**Q5: How would you make counts robust to retries and duplicates?**
<details><summary>Answer</summary>
Introduce idempotency keys (client-side event IDs) and deduplicate either at ingestion (state store) or at aggregation time. If duplicates are rare and acceptable for a swarm visualization, you may accept slight inflation, but for voting you would not.
</details>

**Q6: What changes for Voting compared to Emojis?**
<details><summary>Answer</summary>
Voting typically needs stronger correctness (e.g., one vote per user per poll), auditability, and sometimes stronger durability guarantees. That often requires a state store for deduplication and possibly synchronous ack paths or compensating logic.
</details>

### Common mistakes
- Designing for average QPS instead of burst peaks.
- Treating Kafka as a client-delivery system (it is not a fanout solution).
- Ignoring hot-key skew for a single live match.
- Choosing micro-batch windows without measuring end-to-end latency.

## 11. Key insights & reusable patterns

- **Event ingestion should be simple**: do minimal work on the HTTP request path.
- **Durable log + windowed aggregation** is a general pattern for live counters and trends.
- **Separate backend stream processing from client fanout**.
- **A single investment in streaming infra can unlock many product features** (emojis → voting → polls/trivia).

## 12. Common misconceptions

- “Real-time” always means milliseconds. For UX like emoji swarms, **seconds-level latency** can still feel live.
- Async produce means “no durability”. In reality, it means **durability after a short buffer window**, with an explicit tradeoff.
- Spark is only for batch. Spark Streaming uses micro-batches and can support near real-time aggregation patterns.

## 13. Revision cheat sheet

- **Ingest**: HTTP API (Go) → channel buffer → producer goroutine → Kafka (Knol).
- **Tune**: flush interval 500 ms, up to 20k messages/request.
- **Compute**: Spark Streaming reads Kafka, aggregates every 2 seconds, writes to output Kafka.
- **Deliver**: Python consumer normalizes + top-K → PubSub → clients.
- **Tradeoff**: async ingest = lower latency, small risk of loss.

## 14. Self-test questions

**1) Why does the API avoid heavy processing on the request path?**
<details><summary>Answer</summary>
To avoid holding client connections open and to keep tail latency low under bursty load. Heavy work is moved to offline consumers via a queue.
</details>

**2) What do the producer tuning values (500 ms, 20k msgs/request) achieve?**
<details><summary>Answer</summary>
They increase throughput by batching and reduce per-message overhead, while keeping a bound on added buffering latency.
</details>

**3) What does a 2-second micro-batch imply for latency?**
<details><summary>Answer</summary>
Even if everything else is instantaneous, results can only be emitted once per batch, so the system naturally adds up to ~2 seconds (plus overhead) of latency.
</details>

**4) Why use PubSub instead of having clients poll for aggregates?**
<details><summary>Answer</summary>
Polling increases latency and wastes bandwidth. PubSub can push updates to all connected clients efficiently as soon as aggregates are ready.
</details>

**5) What is the main correctness risk of async ingestion, and why is it acceptable here?**
<details><summary>Answer</summary>
Buffered events can be lost if a node crashes before flush. For an emoji swarm visualization, occasional loss does not materially affect UX, unlike financial transactions.
</details>

**6) Name one bottleneck that might appear during a popular match.**
<details><summary>Answer</summary>
Hot partition/key skew: one match’s events dominate a partition or aggregation task, causing lag and slower updates.
</details>

## ✅ Source coverage map

| Source section / point | What it says (1 line) | Where covered in this note |
|---|---|---|
| Intro (stadium vs home emojis) | Emojis let fans express themselves; at millions scale it’s a hard technical problem | 📰 plain English; §2 problem |
| Social Feed motivation | Hotstar built interactive Social Feed to engage users | 📰; §2 |
| Emoji swarm as mood | Real-time emoji changes show audience opinions | 📰; §4 running example |
| Scale goal | Need to receive billions of emoji submissions during a tournament | 📰; §6 scaling math |
| Third-party service limitation | 3rd-party had perf/stability/cost issues, so built in-house | 📰; §2 |
| What article covers | Architecture, principles, impact, and path to Voting | 📰; §3–§6; §5.6 |
| High-level design diagram | Contains architecture diagram (image) | §3 architecture mermaid (reconstructed) |
| Principle: Scalability | Must be horizontally scalable; use LBs and auto-scaling | 📰; §3 diagram; §2 requirements |
| Principle: Decomposition | Split into smaller independent components | 📰; §3; §5 |
| Principle: Asynchronous | Async processing avoids blocking and supports higher concurrency | 📰; §1.3; §5.1 |
| Client handling | Clients submit emojis via HTTP API | 📰; §4 |
| Heavy work offline | Don’t hog client connection; write data somewhere for offline processing | 📰; §4; §5.1 |
| Message queue rationale | MQ is used for async communication between apps | 📰; §1.1 |
| Requirements for queue | Need throughput, availability, low latency, consumer groups | 📰; §2; §5.2 |
| Kafka vs ops | Kafka fits but self-managing is effort; use Knol | 📰; §5.2 |
| Sync produce description | Wait for ack; retries; better for transactional no-loss data | 📰; §5.1 durability trade |
| Async produce description | Local buffer then respond; can cause loss if not handled | 📰; §1.3; §5.1 |
| Choice: async for emojis | Low latency needed; rare loss acceptable; haven’t seen loss | 📰; §5.1 |
| Go concurrency | Go has goroutines; use goroutines + channels to write to Kafka | 📰; §5.1 |
| Producer loop | Messages written to channel; producer goroutine flushes periodically | 📰; §5.1 |
| Client libs | Confluent or Sarama client libs | Keywords table; §5.1 |
| Producer tuning numbers | Flush interval 500ms; max 20k msgs/request | 📰; §4 step 5; §6 |
| Processing goal | Consume Kafka stream and compute aggregates over small interval | 📰; §4 step 7; §5.3 |
| Framework comparison | Considered Flink/Spark/Storm/Kafka Streams, chose Spark | 📰; §5.3; §7 |
| Spark rationale | Micro-batching + aggregations + community support | 📰; §5.3 |
| Spark job output | Aggregates over 2-second batch and writes to another Kafka queue | 📰; §4 steps 7–8; §5.3 |
| Delivery mechanism | Use PubSub for delivery to users in Social Feed | 📰; §1.5; §5.5 |
| PubSub definition | PubSub is Hotstar’s real-time messaging infrastructure | 📰; Keywords; §5.5 |
| Python consumer | Simple Kafka consumer in Python, rate depends on batch duration | 📰; §4 step 9; §5.4 |
| Normalization + top emojis | Normalize and send top emojis to PubSub | 📰; §1.6; §5.4 |
| Client experience | Clients receive PubSub messages and show animation | 📰; §4 step 10 |
| Impact numbers | 5B emojis, 55.83M users, 6.5B to date | 📰; TL;DR; §6 |
| Voting extension | Emojis and voting share problem; system extended | 📰; §5.6 |
| Voting number | ~3B votes to date | 📰; TL;DR; §5.6 |
| “Next time…” | Encourages users to try the Social Feed emojis | 📰; (context) |

## References

- Hotstar engineering blog: [Capturing A Billion Emo(j)i-ons](https://blog.hotstar.com/capturing-a-billion-emojis-62114cc0b440)
