# How Discord Reduced WebSocket Traffic by 40% — Explained

> **Source:** [How Discord Reduced Websocket Traffic by 40%](https://discord.com/blog/how-discord-reduced-websocket-traffic-by-40-percent) · Discord · September 20, 2024
> **Concept:** 10-api-design-and-gateways
> **Related sources used:** none
> **Access notes:** Used the locally cached source text at `/Users/kjana/Downloads/blogs/sources/cache/discord-websocket-traffic-reduction.md` (images not captured), recreated charts/diagrams from the text. No web fetching performed.
> **Reading time:** ~45 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

📄 From the source: Discord’s client apps maintain a long-lived WebSocket connection to a real-time service Discord calls the **gateway**, which delivers “what’s happening right now” updates.

📄 From the source: Since late 2017, Discord has compressed gateway messages with **zlib**, making payloads “2 to 10 times smaller.”

📄 From the source: Over ~6 months in 2024, Discord worked to reduce bandwidth used by clients (especially iOS and Android), expecting that lower bandwidth would correlate with a more responsive experience.

📄 From the source: They revisited **zstandard (zstd)** (released in 2015) because it offers:
- Higher compression ratios and shorter compression times (in general)
- **Dictionaries** (pre-shared “known patterns” to improve compression, especially early / on small inputs)

📄 From the source: Discord tried zstd in 2019, but it was “desktop-only” and used too much RAM, so it wasn’t worth it then.

📄 From the source: For the 2024 effort, they started with a **dark launch** experiment:
- The gateway would compress a small % of production traffic with both zlib and zstd
- They would record metrics comparing the two
- They would discard zstd-compressed data (so clients didn’t need to support zstd yet)
- This avoided a ~month lead time to ship zstd support to desktop + iOS + Android before knowing if it helped

📄 From the source: Initial dark-launch results were surprising and “underwhelming”: **zstd performed worse than zlib**.

📄 From the source: They compared using **compression ratio**:
- Compression ratio = uncompressed_size / compressed_size
- Higher is better

📄 From the source: Example from their dispatches (op 0):
- `user_guild_settings_update` compression ratio: **13.95 with zlib** vs **12.26 with zstd**

📄 From the source: Their “MESSAGE_CREATE” payload (chat message event) looked dramatically worse:
- Average compressed size with zlib: ~**250 bytes**
- Average compressed size with (non-streaming) zstd: **>750 bytes**

📄 From the source: Root cause: their zlib setup used **streaming compression**, while their initial zstd setup did not.
- Their gateway payloads are usually small (a few hundred bytes)
- With non-streaming compression, each message is compressed “from scratch,” so the compressor has little history/context to exploit
- With streaming compression, the compressor keeps a long-lived context for the whole WebSocket connection and “learns” repeated structures across messages, improving compression on future messages

📄 From the source: They asked: can we make zstd stream the same way? “Sorta.”
- Gateway is written in **Elixir**
- zstd supports streaming, but the Elixir/Erlang bindings they looked at didn’t
- They chose `ezstd` because it supported dictionaries (needed later)
- `ezstd` didn’t support streaming at the time, so Discord **forked it** to add streaming support, then contributed it upstream

📄 From the source: After repeating the dark launch with **zstd streaming**, results improved a lot.
- For MESSAGE_CREATE:
  - Compression ratio increased from ~**6** to almost **10**
  - Payload size dropped from ~**270 bytes** to ~**166 bytes**
- This trend held for most dispatch types: zstd streaming outperformed zlib in compression ratio and compression time

📄 From the source: Compression time per byte also improved (for MESSAGE_CREATE):
- zlib: ~**100 microseconds per byte**
- zstd streaming: ~**45 microseconds per byte**

📄 From the source: After proving zstd streaming was better than zlib streaming, they tried to push further in three directions:
1) **Tuning zstd parameters** (trade speed vs memory vs ratio)
2) **Dictionaries** (pre-seed compressor/decompressor with shared patterns)
3) **Buffer upgrading** during off-peak (use extra memory/compute to compress more)

📄 From the source: Tuning:
- They focused on three knobs: `chainlog`, `hashlog`, `windowlog`
- They picked: compression level **6**, `chainlog=16`, `hashlog=16`, `windowlog=18`
- These are slightly above defaults and “comfortably fit” in gateway node memory

📄 From the source: Dictionaries:
- The gateway can encode payloads as **JSON** or **ETF** (Erlang Term Format), so they needed two dictionaries (JSON and ETF), because a JSON dictionary won’t help ETF and vice versa
- Dictionaries must be shared with clients, so training data had to be free of PII
- They collected **120,000 messages**, split by encoding (ETF/JSON), anonymized them, and trained dictionaries using `zstd --train`

📄 From the source: Dictionary results:
- For a large “READY” payload (one of the first and largest payloads when you connect):
  - Size: **2,517,725 bytes** uncompressed
  - Default zstd compressed: **306,745 bytes** (baseline)
  - With dictionary: **306,098 bytes** (only ~**600 bytes** better)
- For a smaller payload “TYPING_START”:
  - Uncompressed: **636 bytes**
  - Compressed without dictionary: **466 bytes**
  - Compressed with dictionary: **187 bytes**
  - Much better improvement on small payloads (where there’s little history for the compressor to “learn”)

📄 From the source: In production dark launch, dictionaries were mixed:
- READY improvements were minimal
- Some dispatches got better, but some got worse (MESSAGE_CREATE got worse with the dictionary)
- They decided **not to continue** with dictionaries because the marginal wins weren’t worth the added complexity across gateway + all clients

📄 From the source: Buffer upgrading (off-peak):
- Discord traffic has a **diurnal** pattern (peak vs off-peak)
- Gateway connections are long-lived, so “traditional autoscaling” isn’t a good fit (you can’t easily drain/rebalance long-lived connections)
- That means there’s often extra memory/compute off-peak that might be used for bigger compression buffers
- They built a feedback loop per gateway node to decide what % of *new* connections would get “upgraded buffers”
- Upgraded buffers increase `windowlog`, `hashlog`, `chainlog` by 1 each
  - Since these are powers of two, +1 roughly doubles memory usage

📄 From the source: Buffer upgrading results were disappointing:
- Upgrade ratio observed: up to **30%**
- They expected closer to **~70%**
- Root cause: **memory fragmentation** and how the BEAM VM allocator requested memory from the system
  - The feedback loop measured system memory usage
  - BEAM was allocating more memory from the OS than was actually needed for connected clients, making the node “look fuller” than it truly was

📄 From the source: They tried tuning the BEAM allocator:
- Specifically `driver_alloc` (used for “driver data allocations”)
- The biggest memory user in the gateway process was the zstd streaming context implemented in C via a **NIF**
- NIF memory is allocated via `driver_alloc`
- Hypothesis: tweak `driver_alloc` settings to reduce fragmentation and raise upgrade ratios
- They eventually reverted the whole feedback-loop approach: too much effort and complexity for uncertain gains

📄 From the source: Implementation & rollout:
- Even though the initial intent was mobile-only, savings were large enough to ship to desktop too
- zstd is a C library, so each client needed bindings:
  - Android: Java binding `zstd-jni`
  - Desktop: Rust binding `zstd-safe`
  - iOS: they wrote their own bindings
- Rollout was gated behind an experiment so they could roll back quickly, validate lab results, and ensure baseline metrics weren’t harmed
- Over a few months they rolled zstd out to all platforms for all users

📄 From the source: During the zstd work, their instrumentation revealed a second, “unintended” win: **Passive Sessions V2**.
- They noticed `passive_update_v1` was **>30%** of gateway traffic *by bytes*, but only about **~2%** of dispatches *by count*
- Passive sessions exist so clients don’t receive the full “firehose” of events for guilds/servers they aren’t actively viewing
- But passive sessions still periodically receive `PASSIVE_UPDATE_V1` to stay somewhat in sync (channels, members, voice state, etc.)
- Problem: those updates were **snapshots**: even if one element changed, Discord would resend all channels/members/voice members

📄 From the source: Fix: introduce `PASSIVE_UPDATE_V2` that sends **only the delta since the last update**.
- This reduced passive-session bandwidth from **35%** of gateway bandwidth to **5%**
- That’s a **20% reduction cluster-wide**

📄 From the source: Overall outcome:
- Combined effect of zstd + passive sessions v2 reduced gateway bandwidth used by clients by **almost 40%**
- Their cluster bandwidth chart (Jan 1, 2024 → Aug 12, 2024) shows two big step changes:
  - zstd rollout in **April**
  - passive sessions v2 rollout in **late May**

📄 From the source: Lesson: good instrumentation + “critical eye” on graphs can surface large savings, sometimes as side effects of another project.

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| Gateway | Discord’s real-time service that delivers updates to clients over a long-lived connection. |
| WebSocket | A long-lived, bidirectional connection used to stream events (Discord uses it for near-real-time updates). |
| Gateway payload | One message/event sent over the gateway connection, typically a few hundred bytes in Discord’s workload. |
| Dispatch (op 0) | A gateway message type representing an event delivery (the blog compares compression across dispatch types). |
| `MESSAGE_CREATE` | A dispatch/event representing a newly created message (used heavily in the blog’s examples). |
| `READY` | A large initial payload sent after connecting, containing lots of user state (guilds, settings, read states). |
| `TYPING_START` | A small payload used to show “someone is typing…” in the client UI. |
| Bandwidth (gateway traffic) | Total bytes sent from the gateway cluster to clients. (The blog focuses on reducing this.) |
| Compression | Encoding data to fewer bytes by exploiting repetition/structure, trading CPU + memory for network savings. |
| Compression ratio | \(uncompressed\_size / compressed\_size\); higher is better. |
| zlib | A widely used compression library (DEFLATE) that Discord has used for gateway compression since 2017. |
| zstandard (zstd) | A newer compression algorithm/library; generally faster and can achieve high ratios; supports dictionaries. |
| Streaming compression | Keeping a long-lived compressor state/context so it can use history across multiple messages. |
| Compression context | The in-memory state the compressor maintains (history window, tables, buffers) across calls. |
| Dark launch | Running a feature in production but not exposing results to users, to collect metrics safely. |
| Experiment gating | Rolling out behind a feature flag/experiment to enable quick rollback and validate metrics. |
| Dictionary (zstd) | A pre-shared set of patterns that helps compress the first few KB, especially for small inputs. |
| `zstd --train` | zstd’s built-in dictionary training tool that builds a dictionary from sample payloads. |
| JSON | Text encoding of payloads (one gateway encoding method). |
| ETF | Erlang Term Format, a binary encoding used in the Erlang/Elixir ecosystem (another gateway encoding method). |
| Elixir | The language Discord’s gateway service is written in (runs on BEAM). |
| Erlang/BEAM | The VM/runtime for Erlang/Elixir; has its own memory management and allocators. |
| Binding | Language wrapper around a C library (needed to use zstd in Java/Obj-C/Rust). |
| `ezstd` | An Erlang/Elixir zstd library Discord used (forked to add streaming support). |
| NIF | “Native Implemented Function,” a way for Erlang/Elixir to call C code inside the BEAM process. |
| `driver_alloc` | A BEAM allocator used for driver/NIF-related memory (important for zstd context memory). |
| Memory fragmentation | When free memory is split into unusable chunks, making memory usage look high / allocations harder. |
| Diurnal traffic pattern | Predictable daily traffic cycles, creating different peak vs off-peak resource needs. |
| Autoscaling (long-lived connections) | Scaling is harder when connections are sticky/long-lived, because you can’t easily shed load. |
| `chainlog` / `hashlog` / `windowlog` | zstd tuning knobs controlling internal table/window sizes that trade memory/CPU for ratio. |
| Passive session | A reduced-update mode for guilds a user isn’t actively viewing, to avoid sending the full event firehose. |
| `PASSIVE_UPDATE_V1` | Older passive-session update message that sends snapshot-style state. |
| `PASSIVE_UPDATE_V2` | New passive-session update message that sends only deltas since the last update. |
| Snapshot | Sending the full state each time, even if only a small part changed. |
| Delta | Sending only what changed since a previous state. |

## TL;DR (5 bullets max)

- **Discord cut gateway bandwidth by ~40%** via two changes: switching to **streaming zstd** compression and replacing snapshot-like passive updates with **delta updates**.
- **The key compression lesson** was that small messages need **streaming context**; non-streaming zstd looked worse than zlib until zstd streaming was implemented.
- **Tuning helped** (level 6, `chainlog=16`, `hashlog=16`, `windowlog=18`), but **dictionaries weren’t worth it** operationally despite big wins on very small payloads.
- **Long-lived WebSocket connections break naive autoscaling**, which also complicated an attempted “off-peak bigger buffers” optimization.
- **Instrumentation side effects matter**: their zstd dashboards revealed `PASSIVE_UPDATE_V1` dominated bytes, leading to `PASSIVE_UPDATE_V2` and a big additional reduction.

## 1. Prerequisites — concepts you need first

### 1.1 WebSockets and “long-lived” connections

**What it is:** A WebSocket is a persistent, bidirectional TCP connection where server and client can send messages any time.

**Why it matters here:** Discord’s gateway connection stays open for long periods. That lets you keep **per-connection state**, like a streaming compression context, and it makes **autoscaling/draining** harder.

**How it works (tiny example):** If a client keeps one connection open for 2 hours, the server can store a per-connection object like:
- `compressor_ctx` (streaming compression history)
- `session_state` (what passive data was last sent)
If the server restarts or the connection drops, that state is lost and must be rebuilt on reconnect.

### 1.2 Compression ratio, and why “small payloads” are special

**What it is:** Compression ratio is \(uncompressed\_bytes / compressed\_bytes\). Many compressors do better when they see more data (more repetition).

**Why it matters here:** Discord’s gateway payloads are often only a few hundred bytes. With so little input, a compressor has limited evidence of repetition unless it can reuse history across messages.

**How it works (tiny example):** If every message has repeated keys like `{"t":"MESSAGE_CREATE","d":{...}}`, a streaming compressor can learn those byte patterns once and reference them repeatedly later.

### 1.3 Streaming compression (context reuse)

**What it is:** Streaming compression keeps a compression **context** across multiple writes, so later chunks can be encoded relative to earlier chunks.

**Why it matters here:** The blog’s main “why did zstd lose?” moment was “because we weren’t streaming.” Streaming turned zstd from worse-than-zlib into better-than-zlib.

**How it works (tiny example):**
- Non-streaming: compress each message separately: `compress(m1)`, `compress(m2)`, … (no shared history)
- Streaming: `start_stream()`, then `compress_next(m1)`, `compress_next(m2)`, … (shared history window)

### 1.4 zstd tuning knobs (`windowlog`, `hashlog`, `chainlog`) as “power-of-two budgets”

**What it is:** zstd has parameters that scale internal structures by powers of two (windows/tables).

**Why it matters here:** Discord wanted better compression without blowing up memory on gateway nodes, so they chose parameter values that fit.

**How it works (tiny example):** If a parameter is effectively “size = \(2^k\) units,” increasing \(k\) by 1 roughly doubles memory usage for that structure (which the blog later leverages in “buffer upgrading”).

### 1.5 Dictionaries (pre-shared history)

**What it is:** A dictionary is a pre-shared block of bytes that represents common substrings/patterns in your messages.

**Why it matters here:** Dictionaries can improve compression on the *first* few KB of a stream (or on tiny messages) where streaming history is limited.

**How it works (tiny example):** If the dictionary contains common JSON keys like `guild_id`, `channel_id`, `author`, the compressor can encode those using short references instead of repeating full strings.

### 1.6 Delta vs snapshot updates

**What it is:** A snapshot sends all state each time. A delta sends only what changed since the last version.

**Why it matters here:** `PASSIVE_UPDATE_V1` looked small by *count* but huge by *bytes* because snapshots resend mostly redundant data. Switching to deltas cut that traffic dramatically.

**How it works (tiny example):**
- Snapshot: send 10,000 channel/member records every tick
- Delta: send “member X joined voice” (1 record) if that’s all that changed

### 1.7 BEAM + NIF memory (why allocator behavior shows up in product metrics)

**What it is:** Elixir runs on the BEAM VM. NIFs run C code inside the same process and allocate memory through BEAM allocators (like `driver_alloc`).

**Why it matters here:** Discord’s zstd streaming contexts were implemented in C via a NIF and were the “bulk” of gateway memory. That interacted with allocator fragmentation and made an off-peak optimization hard.

**How it works (tiny example):** If BEAM requests memory from the OS in large chunks, system-level “used memory” may look high even when application-level “useful memory” is lower, confusing control loops based on system metrics.

## 2. The problem

- **Context (functional):** Deliver real-time Discord events to clients over the gateway, including large initial state (`READY`) and many small events (`MESSAGE_CREATE`, `TYPING_START`, etc.).
- **Context (non-functional):** Reduce client bandwidth usage (especially mobile), without breaking compatibility across multiple client platforms.
- **Previous architecture:** Gateway compressed payloads with **zlib streaming** (one zlib stream per WebSocket connection).
- **Why it broke / wasn’t enough:** Discord grew, and bandwidth waste became more noticeable. Also, some gateway messages (like passive updates) were sending redundant snapshot data.
- **Why a new design was needed:** They needed a compression approach that performed well on small messages and a message design that avoided redundant bytes—while keeping rollout safe (dark launch + experiments).

## 3. The solution at a glance

```mermaid
flowchart LR
  C["Client (iOS / Android / Desktop)"] <-->|"WebSocket (long-lived)"| G["Gateway cluster (Elixir)"]

  subgraph GatewayNode["One gateway node"]
    S["Session state\n(active vs passive)"]
    Z["Streaming compression context\n(zlib or zstd)"]
    P1["Passive updates\nV1 (snapshot)"]
    P2["Passive updates\nV2 (delta)"]
    E["Experiment / dark-launch routing"]
  end

  G --- GatewayNode
  E -->|"choose algo + params"| Z
  S -->|"if passive"| P2
  P2 -->|"smaller payloads"| Z
  Z -->|"compressed frames"| C
```

Discord’s bandwidth reduction came from **two complementary levers**:
1) **Make each message smaller** with **streaming zstd** (plus modest tuning), and roll it out safely via dark launch + experiments.
2) **Send fewer redundant bytes** by redesigning a major byte-heavy dispatch (`PASSIVE_UPDATE`) from snapshot-style (v1) to delta-style (v2).

## 4. How it works — step by step

Running example: a user opens Discord on mobile, connects to the gateway, receives `READY`, then browses a large server where most channels are “passive,” while some active channels receive new messages.

1) **Connect**
   - Client opens a WebSocket to the gateway.
   - Gateway selects an experiment bucket (dark launch or real rollout).

2) **Initialize compression**
   - If on zlib (legacy): create one zlib stream for this connection.
   - If on zstd rollout: create one zstd streaming context for this connection (via `ezstd` + NIF), with chosen parameters (level 6, logs set).

3) **Send initial state**
   - Gateway sends `READY` (big) compressed with the connection’s streaming context.
   - Streaming matters less for the *first* message, but it matters more as the stream continues.

4) **Send ongoing events**
   - For each dispatch (e.g., `MESSAGE_CREATE`), the gateway writes the message into the streaming compressor, benefiting from prior history so repeated structure compresses well.

5) **Passive sessions: avoid the firehose**
   - For servers the user isn’t actively viewing, the session is marked passive.
   - Periodically, the gateway sends passive updates so the client remains loosely synchronized.

6) **Passive update v2: send deltas**
   - Under `PASSIVE_UPDATE_V2`, the gateway computes “what changed since last passive update” and sends only that delta, drastically reducing bytes.

```mermaid
sequenceDiagram
  participant U as User client
  participant W as WebSocket
  participant G as Gateway node
  participant E as Experiment router
  participant Z as Streaming compressor

  U->>W: Connect
  W->>G: Open connection
  G->>E: Assign experiment bucket
  E-->>G: Use zstd streaming (level 6)
  G->>Z: init_context(connection_id)

  G->>Z: compress(READY payload)
  Z-->>G: bytes
  G-->>U: Send compressed READY

  loop Events
    G->>Z: compress(MESSAGE_CREATE)
    Z-->>G: bytes
    G-->>U: Send compressed dispatch
  end

  loop Passive updates
    G->>G: compute PASSIVE_UPDATE_V2 delta
    G->>Z: compress(PASSIVE_UPDATE_V2)
    Z-->>G: bytes
    G-->>U: Send compressed delta update
  end
```

## 5. Deep dive — internals

### 5.1 Dark launch framework (compress twice, ship once)

In simple terms: **Measure zstd safely in production by running it “in the background” and throwing the results away.**

📄 From the source: Discord’s dark launch compressed some traffic with both zlib and zstd, recorded metrics, and discarded zstd output so clients didn’t need zstd support yet.

Why this is powerful (and common in gateways):
- You can evaluate CPU/memory/ratio on *real traffic*, including weird payload shapes, without risking client compatibility.
- You can iterate in days, not the weeks it takes to ship mobile releases.

Worked example (what the gateway might do conceptually):

| Step | zlib path (real) | zstd path (dark) |
|---|---|---|
| 1 | Serialize payload | Serialize payload |
| 2 | zlib_stream.compress(payload) | zstd.compress(payload) |
| 3 | Send zlib bytes to client | Discard zstd bytes |
| 4 | Emit metrics: ratio/time | Emit metrics: ratio/time |

Key constraint:
- zstd metrics must still include the same payload distribution as zlib (sampling must be unbiased) or you’ll compare apples to oranges.

### 5.2 Why non-streaming zstd looked worse than zlib

In simple terms: **If every message is tiny, resetting zstd for each message wastes its biggest advantage: learning repeated structure.**

📄 From the source: The gateway’s zlib used streaming compression per connection; the initial zstd implementation did not.

Recreated chart (from the blog’s described numbers):

| Payload / metric | zlib (streaming) | zstd (non-streaming, dark launch) | zstd (streaming) |
|---|---:|---:|---:|
| `user_guild_settings_update` compression ratio | 13.95 | 12.26 | (improved; not numerically specified) |
| `MESSAGE_CREATE` avg compressed size | ~250 B | >750 B | ~166 B (from ~270 B baseline in streaming test) |

🧠 Engineering knowledge: A streaming compressor maintains:
- A **history window** of previously seen bytes
- Hash/chain tables that help find repeated sequences quickly

So even if each new message is only ~200–600 bytes, the compressor effectively sees “a long stream” of repeated JSON/ETF structure.

### 5.3 Implementing zstd streaming in Elixir via `ezstd` + NIF

In simple terms: **They needed zstd streaming in Elixir, so they extended a library and used native code to keep a long-lived zstd context.**

📄 From the source: Discord used `ezstd` for dictionary support, forked it to add streaming, and contributed it upstream.

What “streaming context per connection” usually means:
- **On connection open:** allocate a zstd compression context (CCtx) and optionally preconfigure parameters
- **On each message:** call “compress next chunk” into an output buffer
- **On close:** free the context

ASCII sketch (lifetime of the context):

```
WebSocket connection lifetime
|----------------------------------------------|
open            message1 message2 message3      close
  create CCtx      use CCtx repeatedly           free CCtx
```

🧠 Engineering knowledge: With a NIF-based implementation, you must be careful:
- NIFs run inside the BEAM scheduler process; long-running native work can harm latency if not handled carefully.
- Memory accounting/allocator choices matter because “native memory” may not be visible in the same way as BEAM heap memory.

### 5.4 Tuning: choosing parameters that fit memory

In simple terms: **They nudged zstd settings above default to improve compression without exceeding gateway node memory budgets.**

📄 From the source: They tuned `chainlog`, `hashlog`, `windowlog` and chose:
- compression level **6**
- `chainlog=16`, `hashlog=16`, `windowlog=18`

Why these knobs matter (intuition first):
- `windowlog` controls how far back zstd can look for repeats (bigger window ⇒ better ratio, more memory)
- `hashlog`/`chainlog` control match-finding tables (bigger tables ⇒ faster/better match search, more memory)

Mini “knob map” (visual cheat sheet):

| Knob | Think of it as | If you increase it | What you pay |
|---|---|---|---|
| `windowlog` | “How much past data can I reference?” | More long-range matches | More per-context memory |
| `hashlog` | “How big is my fast lookup table?” | Finds repeats faster / more often | More memory, some CPU |
| `chainlog` | “How much search do I do for matches?” | Potentially better ratio | More memory, more CPU |

💭 Assumption / hypothetical: If `windowlog=18`, that suggests a window size on the order of \(2^{18}\) bytes \(=\) 256 KiB (exact behavior depends on zstd mode and other settings), which is a reasonable “per-connection” budget only if you keep the number of concurrent connections per node in mind.

Worked example (connects to the blog’s later “buffer upgrading” idea):

💭 Assumption / hypothetical: If `windowlog=18` corresponds to ~256 KiB of history, then “upgrade buffers by +1” roughly means:

| Setting | Approx history window |
|---|---:|
| `windowlog=18` | \(2^{18}\) = 256 KiB |
| `windowlog=19` | \(2^{19}\) = 512 KiB |

That doubling is why off-peak upgrades can quickly become memory-bound when you have many concurrent WebSocket connections.

### 5.5 Dictionaries: why they helped tiny payloads but weren’t worth shipping

In simple terms: **Dictionaries improved some small messages a lot, but required syncing dictionary versions across every client, and results were inconsistent in production.**

📄 From the source: Discord trained two dictionaries (JSON and ETF) using anonymized data from **120,000 messages**.

Recreated results table (exact numbers from the text):

| Payload | Uncompressed | zstd (default) | zstd + dictionary | Delta |
|---|---:|---:|---:|---:|
| `READY` | 2,517,725 B | 306,745 B | 306,098 B | ~600 B better |
| `TYPING_START` | 636 B | 466 B | 187 B | 279 B better |

Why the pattern makes sense:
- Large payloads already give the compressor lots of data to learn patterns from, so the dictionary adds less.
- Tiny payloads don’t provide enough “startup history,” so the dictionary can substitute for that missing history.

Why “complexity” is real here (what you’d have to build):
- A dictionary version negotiation protocol between client and gateway
- Safe rollout of dictionary updates (backwards compatibility)
- Handling mismatch cases (client has dict v1, server wants dict v2)
- Extra memory for dictionary storage and per-context dictionary setup

📄 From the source: Production results were mixed and MESSAGE_CREATE got worse with the dictionary, so Discord stopped the dictionary effort.

### 5.6 Buffer upgrading feedback loop (and why allocator fragmentation killed it)

In simple terms: **They tried to spend “spare” off-peak memory on bigger compression buffers, but the control loop was misled by how BEAM allocates memory.**

📄 From the source: They built a feedback loop per gateway node:
- Monitor memory usage “by the clients connected to it”
- Choose a % of new connections to upgrade buffers
- Upgraded buffers increase `windowlog/hashlog/chainlog` by 1 (≈ double memory)

Recreated control-loop diagram (from the text):

```mermaid
flowchart TD
  M["Measure system memory usage\n(on gateway node)"] --> D{"Enough headroom?"}
  D -->|"yes"| U["Upgrade buffers\nfor % of *new* connections"]
  D -->|"no"| N["Do not upgrade\n(or upgrade fewer)"]
  U --> C["Higher zstd memory per connection\n(+1 logs ~ double)"]
  C --> M
```

Recreated “expected vs observed” (from the text):
- Expected upgrade ratio: ~70%
- Observed upgrade ratio: up to 30%

What went wrong:
- The feedback loop looked at *system* memory usage
- BEAM allocated significantly more memory from the system than was needed for connected clients
- That gap appeared as “memory fragmentation” from the perspective of the feedback loop

📄 From the source: Because the zstd context was implemented in C via a NIF, its memory was allocated via `driver_alloc`, so Discord explored tweaking that allocator’s settings.

Why they reverted:
- Allocator tuning can be very time-consuming and workload-specific
- The added complexity (feedback loop + tuning) didn’t justify likely gains

### 5.7 Passive Sessions v2: redesigning a byte-heavy dispatch

In simple terms: **Stop resending huge snapshots to passive clients; instead, track what changed and send only the delta.**

📄 From the source: `passive_update_v1` was >30% of gateway traffic by bytes, but only ~2% by count.

That pattern screams “payload is huge”:
- Few messages, each message is large (snapshot-like)

Recreated mechanism (high level):

| Version | What it sends | Why it’s costly |
|---|---|---|
| `PASSIVE_UPDATE_V1` | Full lists of channels/members/voice members | Resends mostly unchanged data repeatedly |
| `PASSIVE_UPDATE_V2` | Only what changed since last update | Avoids redundant bytes, especially at scale |

💭 Assumption / hypothetical (one worked example): Suppose a passive server has:
- 20,000 members
- 2,000 channels
If one member changes voice state:
- Snapshot sends “channels + members + voice” again (megabytes depending on encoding)
- Delta sends one “voice delta” record (tens to hundreds of bytes)

📄 From the source: This change reduced passive-session bandwidth from **35% → 5%** of gateway bandwidth, a **20% cluster-wide reduction**.

## 6. Scaling & performance math

This section uses the blog’s real numbers where available, and labels everything else as hypothetical.

### 6.1 Per-message impact (MESSAGE_CREATE)

📄 From the source: For MESSAGE_CREATE, zstd streaming reduced payload size from ~270 B to ~166 B in their experiment.

Compute savings per MESSAGE_CREATE:
- Savings = 270 − 166 = **104 bytes**
- Percent = 104 / 270 ≈ **38.5% smaller**

💭 Assumption / hypothetical: If a user receives 10,000 message events/day, that’s:
- 10,000 × 104 B ≈ **1.04 MB/day/user** saved on message events alone
(Real traffic varies wildly by user/server activity.)

### 6.2 Cluster-wide impact (why “40%” is plausible)

📄 From the source: Passive update v2 reduced bandwidth share from 35% to 5% (20% cluster-wide reduction).

One simple decomposition:
- Passive update v2: **~20%** reduction cluster-wide (given)
- zstd rollout: additional reduction to reach “almost 40%”

💭 Assumption / hypothetical: If after v2 you’re down 20%, and total reduction is 40%, then zstd accounts for roughly another 20% of the original baseline (not additive on the reduced baseline). In reality, interactions are more complex because compression affects all message types and their byte shares.

### 6.3 The real bottleneck: bytes on the wire vs CPU/memory

📄 From the source: zstd streaming was faster per byte than zlib (45 µs/byte vs 100 µs/byte for MESSAGE_CREATE), so CPU wasn’t worsened by the switch in their measurements.

But memory matters:
- Streaming compression needs per-connection context
- Tuning increases context memory
- “Buffer upgrading” doubled memory per upgraded connection and ran into allocator fragmentation

At 10× / 100× scale (conceptual):
- If concurrent connections per node rise, per-connection memory becomes the limiting factor even if CPU is fine.
- If message volume rises, CPU can become limiting, but in this case zstd improved CPU/byte for at least one key dispatch.

## 7. Design decisions & alternatives

### 7.1 Why streaming mattered more than “which algorithm”

| Choice | Pros | Cons | When it wins |
|---|---|---|---|
| zlib non-streaming | Simple per-message | Bad on small, repetitive payloads | Rarely, if messages are independent and large |
| zlib streaming (legacy) | Good for repeated structure | Older algorithm, slower in their measurements | Works well when you already have it deployed |
| zstd non-streaming | Easy to integrate in some stacks | Looked much worse in Discord’s workload | When payloads are large enough per message |
| **zstd streaming** | Best ratios/speed in their tests | Needs streaming support in bindings + per-conn memory | Small, structured messages over long-lived connections |

📄 From the source: Discord’s initial zstd attempt failed until they implemented streaming.

### 7.2 Why “dictionaries” were rejected (despite impressive micro-results)

| Option | Potential win | Operational cost |
|---|---|---|
| No dictionary | Simpler, fewer compatibility concerns | Leaves some gains on the table for tiny payloads |
| Dictionary | Big improvements on tiny payloads (`TYPING_START`) | Ship/upgrade dictionary to every client, negotiate versions, handle mismatch, extra testing |

📄 From the source: Mixed production results + complexity led Discord to stop dictionary work.

### 7.3 Passive updates: snapshots vs deltas

| Approach | Simplicity | Bandwidth | Failure behavior |
|---|---:|---:|---|
| Snapshot | High | Worst | Self-healing (each update is complete) |
| Delta | Medium | Best | Needs resync strategy if client/server state diverges |

📄 From the source: `PASSIVE_UPDATE_V2` cut passive bandwidth dramatically.

🧠 Engineering knowledge: Delta systems usually need:
- Version numbers / sequence IDs
- Occasional full snapshot for resync, or an on-demand “give me a snapshot” path after missed deltas

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| Client can’t decode zstd (rollout bug) | Crash/telemetry, connection failures, experiment alarms | Client unusable | Roll back experiment / revert flag | Gate behind experiments, staged rollout per platform |
| Streaming context corruption | Increased disconnects, decode errors | Lost updates until reconnect | Close connection, reconnect and rebuild context | Robust bounds checks in native code, fuzz testing |
| NIF crash / scheduler stall | Node-level latency spikes, BEAM crash reports | Partial gateway outage | Restart process, shift traffic | Keep NIF work bounded, isolate heavy work, monitoring |
| Memory fragmentation grows | OS memory high, upgrade ratio low | Reduced capacity, inability to “upgrade buffers” | Restart nodes (last resort), disable feature | Allocator tuning, avoid per-conn doubling, cap upgrades |
| Dictionary mismatch (if shipped) | Decode failures, client errors | Broken gateway session | Fall back to no-dict mode | Version negotiation, “supported dict IDs” handshake |
| Delta desync (PASSIVE_UPDATE_V2) | Client inconsistencies, checksum/version mismatch | Stale/inaccurate passive state | Request snapshot/resync | Versioning, periodic snapshots, idempotent delta application |

Operational practices implied by the blog:
- **Dashboards first:** Their dark launch + metrics revealed both compression issues and the passive-update byte hotspot.
- **Rollout safety:** Experiments enabled rollback and baseline-metric validation.
- **Complexity discipline:** They reverted dictionary and buffer-upgrade efforts when ROI wasn’t clear.

## 9. Critical evaluation

Strengths:
- **Metrics-driven iteration:** They didn’t trust “on paper,” they dark-launched and measured on real traffic.
- **Found the real lever:** Streaming context mattered more than algorithm choice.
- **Scoped complexity:** They were willing to abandon dictionary/buffer-upgrade complexity when it didn’t pay off.
- **Discovered a bigger win:** Instrumentation uncovered passive updates as a major byte driver.

Weaknesses / risks (what you’d want to know in a design review):
- The blog doesn’t spell out the **compatibility protocol** for rolling out a new compression scheme over WebSockets (handshake details, fallbacks).
- Delta updates require a clear **resync story**; the blog doesn’t describe how `PASSIVE_UPDATE_V2` handles missed updates or divergence.
- NIF-based compression can create tail latency risks if native work blocks schedulers (depends on implementation).

Potential improvements (hypothetical):
- Use explicit “cap per-connection memory” policy tied to concurrent connection count.
- Investigate “hybrid” passive updates: delta by default + periodic snapshot for self-heal.
- Consider payload-shape optimizations (schema/field pruning) alongside compression (often yields multiplicative gains).

## 10. Interview angle (Staff / Principal)

How to present this design in an interview:
- Start from product goal: “Make mobile feel faster by reducing bandwidth and CPU.”
- Show the scientific method: hypothesis → dark launch → surprising result → root cause → fix → rollout.
- Emphasize operational safety: experiments, rollback, cross-platform clients.
- Highlight the second-order win: instrumentation exposed a different dominant bandwidth contributor.

Follow-up questions (with model answers):

1) **Why did zstd initially lose to zlib even though zstd is ‘better’?**  
<details><summary>Answer</summary>
Because the initial zstd test was non-streaming while zlib was streaming. For small, repetitive payloads, streaming context reuse dominates algorithmic differences.
</details>

2) **What’s the biggest risk in switching gateway compression algorithms?**  
<details><summary>Answer</summary>
Client compatibility and recoverability. A decode bug can brick the client experience, so you need gated rollout, handshake/fallback, and fast rollback.
</details>

3) **Why are dictionaries operationally expensive?**  
<details><summary>Answer</summary>
Both ends must share the same dictionary version. You need distribution to all clients, version negotiation, backwards compatibility, and mismatch handling, plus extra memory and testing.
</details>

4) **Why do long-lived WebSockets break naive autoscaling?**  
<details><summary>Answer</summary>
Connections are sticky and expensive to move. Scaling down requires draining, which can take a long time and can disrupt users. So you can end up with “spare” resources off-peak that are hard to reclaim.
</details>

5) **Why can allocator fragmentation ruin a feedback control loop?**  
<details><summary>Answer</summary>
If the loop uses system-level memory as its input, but the runtime allocates extra memory from the OS or fragments it, the loop perceives less available memory than truly usable, leading to conservative decisions.
</details>

6) **Snapshot vs delta: when would you prefer each?**  
<details><summary>Answer</summary>
Snapshot is simpler and self-healing but wastes bandwidth; delta is efficient but needs versioning and resync. For large mostly-stable state at scale, delta usually wins if you engineer the resync path.
</details>

Common mistakes:
- Comparing compression algorithms without matching **streaming/non-streaming** mode.
- Rolling out new compression without safe gating and a fallback.
- Adding dictionaries without a versioning/rollout plan.
- Building delta updates without designing resync and idempotency.

## 11. Key insights & reusable patterns

- **Instrument first, optimize second:** Dark launches let you measure safely on real traffic.
- **Streaming context is a first-class design choice:** For small messages on long-lived connections, it can dominate everything else.
- **Optimize bytes by changing semantics, not just compression:** Passive update v2 reduced bytes by avoiding redundant data.
- **Complexity budget matters:** Stop experiments that add operational burden without clear wins.
- **Control loops are only as good as their metrics:** If you use system memory as a proxy for “available headroom,” allocator behavior can mislead you.

## 12. Common misconceptions

- “zstd is always better than zlib.”  
  Not necessarily: **mode matters** (streaming vs non-streaming), and payload shape matters.

- “Dictionaries always help.”  
  They can help a lot on tiny payloads, but they can also regress some message types and add major rollout complexity.

- “Autoscaling always solves off-peak waste.”  
  Not for workloads dominated by **long-lived connections**; draining/migrating is hard.

## 13. Revision cheat sheet

- **Compression ratio:** \(U/C\) (bigger is better).
- **Discord’s key fix:** zstd **streaming** (per-connection context) instead of non-streaming zstd.
- **Key zstd knobs:** `windowlog`, `hashlog`, `chainlog` (power-of-two-ish budgets).
- **Dictionary tradeoff:** better tiny-payload compression vs hard cross-client versioning/rollout.
- **Passive update v2:** snapshot → delta, reduced passive bandwidth share **35% → 5%**.
- **Allocator gotcha:** NIF memory via `driver_alloc` + fragmentation can break memory-based feedback loops.

## 14. Self-test questions

1) Why does streaming compression help small, repetitive messages?  
<details><summary>Answer</summary>
Because the compressor keeps history and can encode repeated structures across messages, instead of relearning from scratch each time.
</details>

2) What did Discord’s dark launch avoid?  
<details><summary>Answer</summary>
Shipping client-side zstd support to all platforms before knowing whether zstd would help, saving ~a month of lead time.
</details>

3) Why did Discord train two dictionaries instead of one?  
<details><summary>Answer</summary>
Because gateway payloads can be encoded as JSON or ETF, and a dictionary trained on one encoding doesn’t help the other much.
</details>

4) Why did dictionaries help `TYPING_START` more than `READY`?  
<details><summary>Answer</summary>
Small messages lack enough data for the compressor to learn patterns; a dictionary provides that “startup history.”
</details>

5) Why can passive updates dominate bandwidth even if they’re only ~2% of dispatches?  
<details><summary>Answer</summary>
Because each passive update can be very large (snapshot-like), so bytes/message is huge even if message count is small.
</details>

6) What operational problem does experiment gating solve?  
<details><summary>Answer</summary>
It allows staged rollout, fast rollback on bugs, and validation that key metrics don’t regress.
</details>

7) What is one downside of delta-based protocols?  
<details><summary>Answer</summary>
They require versioning and a resync strategy; if a delta is missed or applied out of order, state can diverge.
</details>

## ✅ Source coverage map

| Source section / point | What it says (1 line) | Where covered in this note |
|---|---|---|
| Title / goal | Reduced WebSocket traffic by ~40% | 📰 plain English; TL;DR; §6 |
| Motivation | Reduce client bandwidth to improve responsiveness, focus on iOS/Android | 📰; §2 |
| Gateway background | Real-time updates via gateway; zlib since 2017; 2–10× smaller | 📰; Keywords; §2 |
| Why zstd | Better ratios/time; supports dictionaries | 📰; §5.5 |
| 2019 attempt | Desktop-only, too much RAM | 📰; §2 |
| Dark launch rationale | Compare zlib vs zstd without client changes; iterate faster | 📰; §5.1 |
| Initial surprise | zstd worse than zlib | 📰; §5.2 |
| Compression ratio definition | uncompressed/compressed; higher better | 📰; Keywords; §1.2 |
| Example ratio | `user_guild_settings_update` 13.95 (zlib) vs 12.26 (zstd) | 📰; §5.2 table |
| MESSAGE_CREATE size graph | ~250B (zlib) vs >750B (zstd) | 📰; §5.2 table |
| Root cause | zlib streaming vs non-streaming zstd | 📰; §1.3; §5.2 |
| Elixir bindings issue | Elixir gateway; bindings lacked streaming | 📰; §5.3 |
| ezstd choice and fork | Used `ezstd` for dict support, forked for streaming, upstreamed | 📰; §5.3 |
| Streaming results | Ratio ~6→~10; size 270→166 (MESSAGE_CREATE) | 📰; §6.1 |
| Compression time | zlib 100 µs/byte vs zstd 45 µs/byte | 📰; §6.3 |
| Tuning section | Tune chainlog/hashlog/windowlog; choose level 6, 16/16/18 | 📰; §5.4 |
| Dictionary section | Need data; `zstd --train`; JSON vs ETF dicts | 📰; §5.5 |
| PII concern | Must anonymize training samples | 📰; §5.5 |
| Sample size | 120,000 messages collected | 📰; §5.5 |
| READY numbers | 2,517,725 → 306,745; dict → 306,098 (~600B gain) | 📰; §5.5 table |
| TYPING_START numbers | 636 → 466; dict → 187 | 📰; §5.5 table |
| Prod dictionary test | Mixed results; MESSAGE_CREATE worse; abandon dictionaries | 📰; §5.5 |
| Buffer upgrading idea | Off-peak extra resources; upgrade % of new clients | 📰; §5.6 |
| Buffer upgrade mechanics | +1 to windowlog/hashlog/chainlog; ≈ double memory | 📰; §5.6 |
| Upgrade ratio result | Observed up to 30% vs expected ~70% | 📰; §5.6 |
| Root cause | Memory fragmentation; BEAM allocates more OS memory | 📰; §5.6 |
| Allocator tuning attempt | Tweak `driver_alloc`; zstd context in C NIF | 📰; Keywords; §5.6 |
| Revert feedback loop | Too complex vs gains | 📰; §5.6; §9 |
| Rollout scope | Shipped to desktop too; bindings (Java/Obj-C/Rust) | 📰; §5.3; rollout paragraph |
| iOS work | Wrote own bindings | 📰; Keywords; rollout paragraph |
| Rollout safety | Gated experiment for rollback/validation/metrics | 📰; §8 |
| Passive sessions v2 intro | `passive_update_v1` >30% bytes, ~2% dispatch count | 📰; §5.7 |
| Passive sessions purpose | Avoid firehose for unopened servers; upgrade when opened | 📰; §5.7 |
| V1 snapshot issue | Sends all channels/members/voice even if one changed | 📰; §5.7 |
| V2 delta fix | Sends only delta since last update | 📰; §1.6; §5.7 |
| Bandwidth impact | 35%→5% share; 20% cluster-wide reduction | 📰; §5.7; §6.2 |
| Big savings chart | Combined zstd + v2 almost 40%; April and late May demarcations; Jan1–Aug12 | 📰; §6.2 |
| Final lesson | Instrumentation + critical eye yields big savings | 📰; §11 |

## References

- Discord blog (source): `https://discord.com/blog/how-discord-reduced-websocket-traffic-by-40-percent`
- zstd project (background reading): `https://facebook.github.io/zstd/`
