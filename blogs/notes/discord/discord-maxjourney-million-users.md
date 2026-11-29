# Maxjourney: Pushing Discord’s Limits with a Million+ Online Users in a Single Server — Explained
> **Source:** [Maxjourney: Pushing Discord’s Limits with a Million+ Online Users in a Single Server](https://discord.com/blog/maxjourney-pushing-discords-limits-with-a-million-plus-online-users-in-a-single-server) · Discord · Oct 25, 2023
> **Concept:** 09-scalability-performance-and-reliability
> **Related sources used:** none
> **Access notes:** Source was read from local cache (`sources/cache/discord-maxjourney-million-users.md`). Images/graphs were not captured, so diagrams are recreated from the text. The post references a previous “Manifold” blog post, but it was not available in the local cache. A “code snippet” for worker processes is referenced in the text but was not present in the cached capture.
> **Reading time:** ~55 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

📄 From the source: Discord runs a lot of its real-time server (“guild”) logic in Elixir. As Discord’s user base and biggest servers (“communities”) grew, the *largest single servers* started approaching throughput limits and slowing down. Over a few years, Discord scaled individual servers from “tens of thousands of concurrent users” to “approaching two million concurrent users”, including Midjourney: **10M+ members** and **1M+ online** (connected) at any given time.

📄 From the source: The core scaling problem is **fanout**. When one user sends a message (or joins voice, updates presence, etc.), Discord must update the UI for *everyone online in the same guild* who’s allowed to see it.

📄 From the source: Discord models this with:
- **One Elixir process per guild** as a central routing point.
- **One Elixir process per connected client session** (one per user connection).
- The guild process tracks which sessions are connected and **fans out** events to those session processes.
- Each session forwards updates to the client over a **WebSocket**.

📄 From the source: They don’t just shard a guild into multiple processes because some features need a full, consistent view of guild state in one place (examples given: “showing the list of people in a voice channel” and “maintaining channel member lists”).

📄 From the source: Fanout makes the odds “against us” because:
- Activity in a guild grows with number of people in it.
- Work per event also grows with number of people online (fanout targets).
- Net effect: **work scales quadratically** with online users.

📄 From the source: They illustrate with a simple example. If \(N\) people are online and each sends 1 message:
- \(N=1{,}000\) ⇒ about **1 million** notifications
- \(N=10{,}000\) ⇒ about **100 million** notifications
- \(N=100{,}000\) ⇒ about **10 billion** notifications

📄 From the source: Beyond throughput, they also care about **responsiveness**. Operations that take multiple seconds make Discord feel “laggy”: message delivery should feel instant, joining voice should be immediate, etc.

📄 From the source: Their approach was:
1. Get real data on what guild processes spend time and memory on.
2. Use that to find bottlenecks and push limits outward via multiple classes of optimizations:
   - Do less work when possible.
   - Split fanout across multiple machines/processes.
   - Keep expensive operations from blocking the “main” guild event loop.
   - Avoid garbage-collection pathologies.

### Understanding performance: time

📄 From the source: The simplest debugging tool is taking a stack trace of an Elixir process via `Process.info(pid, :current_stacktrace)`. If a process is stuck waiting, stack traces quickly reveal what it’s waiting on.

📄 From the source: To get a more statistical view, they sample **1,000 stack traces** with **100 ms sleep** between samples. That takes “a couple minutes” and gives a strong picture of what the process is doing over time.

📄 From the source: For deeper insight, they instrumented the **guild process event processing loop** to record:
- Count of messages by type.
- Max / min / average / total processing time per type.

📄 From the source: This let them ignore operations that account for **< 1%** of total time (unless they’re “extremely bursty”) and focus on expensive operations.

📄 From the source: A time-by-operation breakdown made it easy to see the impact of changes. They cite a graph showing a big performance win on **presence update processing**, and a smaller win on **normal message processing** a couple days earlier.

### Understanding performance: memory

📄 From the source: Memory matters both for machine sizing and for **garbage collector** performance. They used `erts_debug.size` to analyze heap usage, but it’s “extremely slow” on large objects.

📄 From the source: To make it feasible, they wrote a helper library that **samples** large (non-struct) maps and lists to estimate memory usage instead of walking every element.

📄 From the source: The memory analysis helped:
- Understand GC behavior.
- Find which fields were worth optimizing vs irrelevant.

### “Do less work”: passive sessions

📄 From the source: A direct way to push a throughput bottleneck outward is doing less work. One big win was realizing that clients don’t need full-fidelity updates for every guild at all times.

📄 From the source: Original behavior: every user receives every action they’re allowed to see in all guilds they’re in.

📄 From the source: Observation: users can be in many guilds but not actively viewing many of them. So Discord created “passive connections”:
- **Active**: user is “clicked in” and should receive all relevant updates.
- **Passive**: user is not focused on that guild, so Discord sends less / deferred updates.

📄 From the source: This avoids:
- Permission checks for every message for passive users.
- Sending large volumes of data to clients that won’t render it.

📄 From the source: Result: in large servers, about **90%** of user–guild connections were passive. That made fanout about **90% less expensive**.

📄 From the source: They note a scaling intuition: a **10× reduction in work** roughly translates to only a **~3× win** in maximum community size (because the baseline workload grows roughly with \(N^2\)).

### “Use more machines”: relays

📄 From the source: A single Elixir process ultimately runs on a single scheduler thread at a time, so there’s a per-core throughput ceiling. A standard way to push beyond that is splitting work across multiple processes/machines.

📄 From the source: Discord introduced **relays** that sit between guild processes and user sessions:
- Sessions connect to relays (instead of directly to the guild process).
- Relays do fanout and permission checks.
- The guild process stays the “authoritative” coordinator for guild-wide state and routing.

📄 From the source: Capacity: Discord handles up to **15,000 connected sessions per relay**.

📄 From the source: This required deciding what runs:
- **Only in relays**
- **Only in the guild**
- **Either place** (shared logic)

📄 From the source: They refactored most fanout logic into a shared library used by both guilds and relays. Some logic didn’t fit that model. Example: voice state management was implemented by having the relay **proxy** messages to the guild with minimal changes.

📄 From the source: A key early design choice was to store the **entire list of members** in each relay’s state. That made relay logic simpler because it always had all member information.

📄 From the source: At Midjourney scale (many millions of members), this became problematic:
- “Dozens of copies” of “tens of millions of members” across relays ⇒ huge RAM waste.
- Spinning up a new relay required serializing and sending all member info ⇒ the guild would stall for “tens of seconds”.

📄 From the source: Fix: they added logic for a relay to materialize only the small subset of members the relay actually needed.

### Keeping servers responsive (not just high-throughput)

📄 From the source: Timing instrumentation helped in a different way here: instead of chasing operations with the biggest total time, they focused on operations with high **per-call durations**, because those cause noticeable stalls.

#### Worker processes + ETS

📄 From the source: The biggest responsiveness culprit was rare operations that had to run in the guild process and iterate over “all the members” (example: an `@everyone` ping requires checking who can see the message).

📄 From the source: Ideal goal: run expensive work while the guild keeps processing new events. But Elixir processes don’t share memory easily, so “handoff to a worker” requires a shared data store.

📄 From the source: They used **ETS** (Erlang Term Storage): an in-memory database allowing multiple processes to safely read/write shared data. It’s slower than reading process heap data, but still fast, and it reduces the guild process heap size, lowering GC latency.

📄 From the source: They built a hybrid member-list structure:
- Store the full list of members in ETS (shared).
- Keep a small set of “recent changes” (inserts/updates/deletes) in the guild process heap.
- Because most members aren’t changing frequently, the “recent changes” set stays small.

📄 From the source: With the member list in ETS, they can spawn worker processes and pass the ETS table identifier. Workers do expensive scans without blocking the guild’s event loop.

📄 From the source: One concrete use case is **handing off** a guild process from one machine to another (maintenance/deploy):
- Start a new guild process on the destination machine.
- Copy state from old guild to new guild.
- Reconnect all sessions to the new guild.
- Process the backlog built during the move.

📄 From the source: The expensive part is sending the member data, which can be **multiple GB**. Using a worker process allowed sending “most of the members” while the old guild continues doing other work, cutting “minutes of stalling” during handoff.

#### Manifold Offload and a garbage-collection trap

📄 From the source: They explored another change to improve both throughput and responsiveness: extend **Manifold** (from a previous Discord blog post) to use a separate **sender process** that does fanout to recipient nodes. The goals:
- Reduce guild-process work.
- Insulate the guild from BEAM backpressure if network connections between guilds and relays temporarily back up.

📄 From the source: When they enabled this “Manifold Offload” feature, they saw “massive performance degradation” even though it should have reduced work.

📄 From the source: Investigation showed the extra work was mostly **garbage collection**.

📄 From the source: They used `erlang.trace` to collect data for every time the guild process did a GC. This gave insight into frequency and triggers.

📄 From the source: Reading BEAM’s GC code led them to the culprit: the **virtual binary heap**. It is meant to let BEAM reclaim memory used by binaries (e.g., strings/byte buffers) that are not stored in the process heap, even if the process otherwise wouldn’t need GC.

📄 From the source: Their usage pattern caused a bad tradeoff:
- They repeatedly triggered major (full) GC to reclaim a couple hundred KB…
- …but the major GC cost involved copying a heap that was **gigabytes**.

📄 From the source: BEAM exposes a tuning knob: the process flag `min_bin_vheap_size`. Increasing it from the default to “a few megabytes” stopped the pathological major-GC triggering.

📄 From the source: With that tuning, the performance regression disappeared, they could enable Manifold Offload, and they observed a “significant performance win”.

📄 From the source: They close by saying these are “the tip of the iceberg” of ongoing work, and that their instrumentation helps them stay ahead of new bottlenecks as communities grow.

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| Guild | Discord’s term for a server, a community with channels, roles, and members. |
| Session | An Elixir process representing a connected client (a user’s Discord app instance). |
| Elixir process | A lightweight concurrent unit on BEAM, not an OS process, with its own mailbox and heap. |
| BEAM | The Erlang VM that runs Erlang/Elixir code, schedules processes, and manages GC. |
| Fanout | Taking one event (message, presence update) and delivering it to many recipients’ sessions. |
| Permission check | Filtering which sessions should receive an event based on roles/channels/visibility rules. |
| Throughput limit | The maximum rate of events a component can process before it saturates and queues build up. |
| Responsiveness | How quickly a guild can process individual actions without multi-second stalls. |
| Quadratic scaling | Work growing like \(O(N^2)\) when both event rate and per-event fanout size scale with \(N\). |
| WebSocket | Persistent client connection used to stream real-time updates to Discord clients. |
| Central routing point | The single guild process that coordinates and routes all guild events/state. |
| Wall time analysis | Sampling stack traces over time to see what code paths dominate execution. |
| Stack trace sampling | Taking many stack traces (e.g., 1,000 samples) to statistically estimate where time goes. |
| `Process.info(pid, :current_stacktrace)` | Elixir/Erlang introspection call used to get a process’s current stack. |
| Instrumentation | Recording per-operation counts and latencies in the guild event loop. |
| Operation type | A category of guild work (presence update, normal message, voice update, etc.). |
| Bursty workload | Spiky traffic where low-total operations can still cause user-visible stalls. |
| Heap memory | Per-process memory region holding Erlang terms; copying GC pauses depend on heap size. |
| `erts_debug.size` | A low-level memory sizing tool in Erlang runtime, expensive on large structures. |
| Sampling estimator | Their helper approach: estimate size of large lists/maps by sampling instead of full traversal. |
| Garbage collection (GC) | BEAM’s memory reclamation, including minor and major collections with copying costs. |
| Passive connection | A user–guild connection where the client isn’t actively viewing the guild and receives reduced updates. |
| Active connection | A user–guild connection that gets full updates because the client is focused on that guild. |
| Relay | A middle-tier process/machine that holds session connections and performs fanout + permission checks. |
| Shared library | Refactored code used in both guilds and relays for consistent fanout behavior. |
| Voice state management | Tracking who is in which voice channel; cited as requiring proxying through guild logic. |
| State serialization | Converting in-memory member data to bytes to transfer to a new relay or new machine. |
| ETS | Erlang Term Storage, an in-memory table store that multiple processes can read/write safely. |
| Worker process | A helper process spawned to run expensive scans/operations without blocking the guild loop. |
| Hybrid member store | Members stored in ETS, with “recent changes” cached in guild heap for fast incremental updates. |
| Handoff | Moving a guild process from one machine to another (deploy/maintenance) with reconnect and backlog drain. |
| Backlog | Events that accumulate while a guild is temporarily busy or migrating. |
| Manifold | Discord system mentioned as existing fanout infrastructure, extended here with an offload sender. |
| Sender process | A separate process that sends fanout traffic, intended to reduce guild work and isolate backpressure. |
| Backpressure | When slow downstream links/consumers cause upstream sends to block or queue. |
| `erlang.trace` | Runtime tracing used to log GC events and triggers for investigation. |
| Virtual binary heap | BEAM mechanism tracking off-heap binary memory so it can trigger GC for binary reclamation. |
| Major (full) GC | A full heap collection that copies large heaps and is expensive at multi-GB sizes. |
| `min_bin_vheap_size` | BEAM process flag to tune when virtual-binary-heap pressure triggers a major GC. |

## TL;DR (5 bullets max)

- **Discord’s biggest “guilds” use one Elixir process as a central router, so fanout + permissions create \(O(N^2)\) pressure as online users grow.**
- **They improved observability with stack-trace sampling and per-operation timing + memory instrumentation to find true bottlenecks.**
- **They cut work massively with “passive sessions” (≈90% passive in large servers), avoiding most permission checks and fanout sends.**
- **They scaled beyond a single process/machine using “relays” (≈15k sessions per relay), and later avoided copying whole member lists at Midjourney scale.**
- **They kept latency low using ETS + worker processes and fixed a BEAM GC pathology in “Manifold Offload” by tuning `min_bin_vheap_size`.**

## 1. Prerequisites — concepts you need first

### Elixir/BEAM process model (mailboxes, heaps, scheduling)
**What it is:** An Elixir “process” is a lightweight unit with its own mailbox and heap, scheduled by BEAM onto CPU cores. It is not an OS process.  
**Why it matters here:** Discord uses **one process per guild** and **one per session**, so scaling and pauses are dominated by what happens inside those processes (message handling + GC).  
**How it works (tiny example):** If a guild process receives events `E1..E5` faster than it can handle them, they queue in its mailbox. The *latency* of `E5` includes the time to handle `E1..E4`. That’s why long “scan all members” operations create visible stalls.

### Fanout + permission filtering (why it tends toward \(O(N^2)\))
**What it is:** For each input event, you must decide which of \(N\) online recipients should get it and send them updates.  
**Why it matters here:** Discord’s core challenge is that both event rate and recipients scale with community size.  
**How it works (tiny example):** If 10,000 users each send 1 message, and each message must be considered for 10,000 recipients, you do \(\approx 10^8\) “deliver-or-drop” decisions even before bytes hit the network.

### Responsiveness vs throughput (different metrics, different fixes)
**What it is:** Throughput is “events/sec sustained”; responsiveness is “per-event latency and tail latency”.  
**Why it matters here:** Discord needed both: avoid saturating at 100% busy *and* avoid multi-second pauses.  
**How it works (tiny example):** A system can do 100k events/sec (high throughput) but still have 2–5 second pauses if a single-threaded loop occasionally runs a 2-second scan. Users feel the pause, not the average rate.

### ETS (shared memory for Elixir processes)
**What it is:** ETS is a shared in-memory table store in the Erlang VM, allowing concurrent reads/writes across processes.  
**Why it matters here:** Discord uses ETS so worker processes can scan member lists without copying multi-GB structures into each worker’s heap.  
**How it works (tiny example):** Put `members` into ETS keyed by `user_id`. A worker gets the ETS table id and runs a match/select to find “members who can see channel X”. The guild process keeps handling new events while the worker runs.

### BEAM garbage collection (why large heaps are dangerous)
**What it is:** BEAM uses per-process GC; major collections copy live data, so cost scales with heap size.  
**Why it matters here:** Discord’s guild processes can have very large heaps (GBs). Triggering major GC too frequently can dominate CPU time.  
**How it works (tiny example):** If a process has a 4 GB heap and major GC runs, it may need to traverse/copy much of that live data. Doing that to reclaim only 200 KB is a terrible tradeoff.

### Backpressure (when networks slow the sender)
**What it is:** When downstream links are slow, send buffers fill and the sender must slow down, block, or enqueue more data.  
**Why it matters here:** A single guild process doing both “compute fanout decisions” and “network sends” can get stuck when one link backs up, delaying all other work.  
**How it works (tiny example):** If relay A is overloaded, sending updates to relay A blocks or queues; if the guild process is doing the sending, its mailbox handling for unrelated events also suffers.

## 2. The problem

📄 From the source: Discord’s largest guilds were “slowing down” and nearing throughput limits as:
- Discord overall grew.
- The largest communities grew even faster than the platform average.

📄 From the source: Requirements implied by the post:
- **Real-time**: clients should see events immediately (messages, voice join/leave).
- **Correctness**: permission rules must be respected (don’t leak messages to users without access).
- **Single-guild experience**: some features need a full view of guild state (voice rosters, member lists).
- **Elastic operations**: the system must survive maintenance/deploys without minutes of visible stalls.

📄 From the source: The key scaling pressure is quadratic growth:
- More users ⇒ more events
- More users ⇒ more recipients per event
- So peak cost rises fast as communities approach hundreds of thousands to millions online.

🧠 Engineering knowledge: In this kind of architecture, once a “main loop” process hits ~100% busy, you tend to see:
- Growing mailbox queues (latency blows up)
- More GC time (bigger heaps, more temporary data)
- Worse tail latency (rare expensive operations stall everything behind them)

## 3. The solution at a glance

```mermaid
flowchart LR
  subgraph Clients
    C1["Client (sender)"]
    C2["Client (recipient)"]
  end

  subgraph ElixirNodes["Discord Elixir nodes (BEAM)"]
    S1["Session process (sender)"]
    G["Guild process (one per guild)"]
    R1["Relay (fanout + permission checks)"]
    S2["Session process (recipient)"]
    ETS["ETS tables (shared member data)"]
    W["Worker process (expensive scans)"]
    SP["Sender process (Manifold Offload)"]
  end

  C1 <-->|"WebSocket"| S1
  S1 -->|"event (message, voice, etc.)"| G
  G -->|"route + minimal state ops"| R1
  R1 -->|"deliver filtered updates"| S2
  S2 <-->|"WebSocket"| C2

  G <-->|"read/write"| ETS
  W -->|"read"| ETS
  G -->|"spawn job + table id"| W

  G -->|"hand off sends"| SP
  SP -->|"send fanout to relays"| R1
```

In simple terms: Discord keeps one guild process as the “brain” for a server, but it reduces work (passive sessions), spreads fanout/permission filtering across multiple relays, offloads expensive scans to worker processes reading shared ETS state, and carefully tunes BEAM GC to avoid pauses at multi-GB heaps.

## 4. How it works — step by step

Running example (concrete): A user posts “I love jello” in a busy guild with **1,000,000 online** sessions.
- 💭 Assumption / hypothetical: 90% passive connections (matches the source’s “around 90%”).
- So: **100,000 active** connections and **900,000 passive** connections.
- 💭 Assumption / hypothetical: 20% of active users lack channel permission due to roles/private channels.

### End-to-end flow (numbered)

1. **Client sends message** over WebSocket to its `Session process (sender)`.
2. The session forwards the “message created” event to the guild’s **`Guild process`**.
3. The guild process does minimal routing/state work (e.g., identify target channel, event type).
4. The guild forwards the event to one or more **`Relays`** responsible for connected sessions.
5. Each relay:
   - Iterates its connected sessions (up to **15,000** per relay, per the source).
   - Performs permission checks using the local relay state plus shared/refactored fanout logic.
   - Sends updates to sessions that should receive it.
6. Each recipient `Session process` forwards the update to its client over WebSocket.
7. Passive connections receive reduced data (or deferred updates), skipping most per-message permission work.
8. If the event is of a rare “expensive scan all members” type (e.g., `@everyone` mention), the guild:
   - Ensures member data is in ETS.
   - Spawns a `Worker process` that scans ETS and returns a result (e.g., list of eligible recipients),
   - While the guild continues handling other events.

### Sequence diagram (guild + relay fanout)

```mermaid
sequenceDiagram
  participant Cs as Client(sender)
  participant Ss as Session(sender)
  participant G as Guild process
  participant R as Relay
  participant Sr as Session(recipient)
  participant Cr as Client(recipient)

  Cs->>Ss: Send message over WebSocket
  Ss->>G: message_created event
  G->>R: fanout request, channel and metadata
  R->>R: Filter active sessions, permission checks
  R->>Sr: deliver message update
  Sr->>Cr: Push update over WebSocket
```

## 5. Deep dive — internals

### Why “one guild process” is both powerful and risky

In simple terms: one process owning guild state makes correctness easier (one authoritative view), but it becomes the bottleneck when work or pauses scale with online users.

📄 From the source: Discord kept one guild process because some features need a full view (voice channel rosters, member lists).  
🧠 Engineering knowledge: This is the classic “single-writer per shard” tradeoff:
- **Pros**: simpler invariants, no distributed locks inside a guild, easy ordering of events.
- **Cons**: one event loop becomes the throughput and tail-latency limiter.

Worked example (mailbox latency):  
💭 Assumption / hypothetical: a guild processes 5,000 events/sec on average. If a rare operation blocks the guild for 2 seconds, the mailbox accumulates ~10,000 events. Even after the block ends, users experience “catch-up lag” until that backlog is drained.

### Measuring time with stack trace sampling and per-op metrics

In simple terms: before optimizing, Discord made the guild event loop observable so they could focus on what actually dominated time.

📄 From the source: They used:
- Single stack traces (`Process.info(pid, :current_stacktrace)`) to see what a stuck process waits on.
- Statistical sampling: 1,000 stack traces with 100 ms spacing (minutes of runtime).
- Event loop instrumentation capturing count + min/max/avg/total time per operation type.

🧠 Engineering knowledge: Per-op histograms (p50/p95/p99) are even better than averages for responsiveness, because averages can hide tail stalls. The post doesn’t mention percentiles, but their “max/min/avg” is already a strong start.

Recreated “time by operation” sketch (from the described graph):  

```text
Total guild CPU time by operation type (conceptual)

Time ^
     |        presence_updates (dominant)   _
     |                                   _/ \_
     |  normal_messages                _/      \_
     |                               _/          \_
     |  everything_else  ____________/              \_________
     +--------------------------------------------------------> days
                       (change A)         (change B)

Interpretation: a targeted optimization reduces presence update cost sharply, and a smaller earlier
change reduces normal message cost.
```

### Memory analysis: why “size estimation” matters at Midjourney scale

In simple terms: when your state is huge, naïvely measuring it can be so expensive that it becomes its own outage risk, so you measure by sampling.

📄 From the source: `erts_debug.size` is too slow on large objects; Discord wrote an estimator that samples large maps/lists.  
🧠 Engineering knowledge: This is a common pattern in production profiling:
- Use approximate measurement for huge structures.
- Focus on “which fields dominate” rather than exact bytes.

Worked example (why sampling helps):  
💭 Assumption / hypothetical: A “members” list has 10,000,000 entries. Walking every entry to size it is \(O(N)\) and could take seconds-to-minutes. Sampling 10,000 entries gives a good estimate of average element size and total memory with much lower cost.

### Passive sessions: turning “fanout to everyone” into “fanout to the people who care now”

In simple terms: Discord stopped doing full permission-filter fanout for users who aren’t currently looking at the guild.

📄 From the source: They separated connections into “active” vs “passive”.  
📄 From the source: Around **90%** were passive in large servers, leading to **~90% less expensive fanout**.

🧠 Engineering knowledge: This is an instance of “demand-driven propagation”:
- Don’t compute results until someone needs them.
- Especially valuable for UI-driven products where a user can only actively view one place at a time.

Worked math example (using the running example):  
- 1,000,000 online sessions  
- 90% passive ⇒ only 100,000 active  
If fanout/permission checks scale with recipients, this is close to a **10× reduction** in per-message work.

📄 From the source: They caution that 10× less work gives only ~3× bigger max community size, because baseline work grows ~quadratically.  
🧠 Engineering knowledge: If cost \(\propto N^2\), then reducing cost by 10× lets you increase \(N\) by \(\sqrt{10} \approx 3.16\).

### Relays: scaling beyond a single guild process

In simple terms: relays split the “deliver to thousands of sessions with permission checks” work across more machines, while the guild remains the authoritative coordinator.

📄 From the source: Sessions connect to relays; relays do fanout + permission checks; capacity is **15,000 sessions/relay**.

```mermaid
flowchart LR
  G["Guild process (authoritative)"] -->|"fanout tasks"| R1["Relay 1"]
  G -->|"fanout tasks"| R2["Relay 2"]
  G -->|"fanout tasks"| Rn["Relay N"]

  R1 -->|"deliver updates"| S1["Sessions (<=15k)"]
  R2 -->|"deliver updates"| S2["Sessions (<=15k)"]
  Rn -->|"deliver updates"| Sn["Sessions (<=15k)"]
```

🧠 Engineering knowledge: This design is effectively a two-level fanout tree:
- Level 1: guild to relays (smaller fanout)
- Level 2: relays to sessions (parallelized fanout)

📄 From the source: They refactored shared fanout logic into a library used by guilds and relays.  
📄 From the source: Voice state management didn’t fit cleanly, so relays proxy voice messages to the guild.

### Relay state: why “copy all members everywhere” breaks at 10M members

In simple terms: duplicating huge state across relays makes adding capacity painfully slow and memory-hungry.

📄 From the source: Initially, each relay stored the entire member list for simplicity.  
📄 From the source: At Midjourney scale:
- Dozens of copies of tens of millions of members wasted RAM.
- Booting a new relay required serializing and sending all members, stalling the guild for “tens of seconds”.

🧠 Engineering knowledge: This is a classic anti-pattern: “stateful scale-out by cloning the whole world.” It works until the state is big enough that replication itself becomes the bottleneck.

📄 From the source: Fix: keep only the subset of members a relay actually needs.  
💭 Assumption / hypothetical: “needs” might mean “members with active sessions on that relay” plus a small neighborhood of cached data used for permission decisions.

Worked example (why full-member replication explodes):  
💭 Assumption / hypothetical:
- Midjourney-sized guild has 10,000,000 members.
- A relay would otherwise hold one `member_record` per member.
- Average `member_record` size is 400 bytes in memory (very rough, just for scale math).

Then one relay’s member list is \(\approx 10{,}000{,}000 \times 400\text{B} = 4\text{GB}\).  
With 30 relays, that’s \(\approx 120\text{GB}\) of duplicated member state—before accounting for allocator overhead and other relay state.

Recreated comparison table (full copy vs needed subset):

| Relay member state strategy | What the relay stores | Operational consequence at 10M members |
|---|---|---|
| Full copy (initial design) | Every member in the guild | Huge RAM duplication, and booting a new relay requires serializing + transferring GBs, stalling the guild (the source reports “tens of seconds”) |
| “Needed subset” (fixed design) | Only members relevant to that relay’s connected sessions (plus small cached extras) | Much smaller steady-state memory, and faster relay creation because only a small slice must be transferred |

### Worker processes + ETS: making rare global scans not stall the guild

In simple terms: put big shared data in ETS, then spawn workers to scan it while the guild keeps processing other messages.

📄 From the source: They used ETS because processes don’t share memory nicely. ETS is safe for multi-process access and helps reduce guild heap size (less GC latency).  
📄 From the source: They used a hybrid structure: main member list in ETS + small recent-changes set in the guild heap.

Recreated “hybrid state” sketch:

```text
Guild process heap (small, fast)
  - recent_changes: {user_id -> patch}  (inserts/updates/deletes since last ETS merge)
  - other small guild state

ETS table (shared, large)
  - members: {user_id -> member_record} for millions of members

Worker process
  - reads ETS.members + recent_changes snapshot logic
  - computes expensive result (e.g., who can see @everyone ping)
```

🧠 Engineering knowledge: The “recent changes” overlay is a common technique:
- ETS gives shared access to the bulk data.
- The overlay keeps hot updates fast and avoids rewriting big tables for every change.

### Fast guild handoff: migrating multi-GB state without minutes of stall

In simple terms: use workers to ship big member state in the background while the old guild still handles traffic.

📄 From the source: Handoff steps include starting a new guild process, copying state, reconnecting sessions, and draining backlog. The member state can be multiple GB. Workers let Discord send most of the member state while the guild continues to work, reducing stalls from minutes.

🧠 Engineering knowledge: This is basically a “live migration” problem. The general strategy is:
- Copy bulk state first (while still serving).
- Switch over and copy the small “delta” at cutover time.
- Reconnect clients and drain buffered events.

Recreated handoff flow (bulk copy + delta cutover):

```mermaid
flowchart TD
  Old["Old guild process (serving)"] -->|"keep handling events"| Old
  Old -->|"spawn worker"| W["Worker process"]
  W -->|"bulk-copy members (GBs) from ETS/heap"| New["New guild process (warming)"]
  Old -->|"buffer new events during cutover window"| Buf["Backlog buffer"]
  Old -->|"reconnect sessions to new"| New
  Buf -->|"replay buffered events"| New
  New -->|"becomes authoritative"| Done["Cutover complete"]
```

Worked example (why “bulk first” matters):  
💭 Assumption / hypothetical:
- Member state to transfer is 3 GB.
- Network transfer is 300 MB/s effective (including serialization overhead).

If you block the guild to copy all state synchronously, you stall for \(\approx 3{,}000/300 \approx 10\) seconds *plus* reconnect/backlog time—long enough for users to notice.  
If you copy 95% of members in the background (2.85 GB) while still serving, then the cutover “delta” is only 150 MB (≈0.5 seconds at the same rate), making the visible freeze dramatically smaller.

### Manifold Offload: splitting “compute” from “send” can backfire without GC awareness

In simple terms: offloading network sending to another process reduced guild work and avoided backpressure, but initially triggered a GC mode that burned CPU copying multi-GB heaps to free tiny binary buffers.

📄 From the source: Goals of Manifold Offload were to:
- Reduce guild process work.
- Insulate guild from backpressure between guild and relays.

📄 From the source: It caused a large performance regression due to GC.  
📄 From the source: They traced every GC event via `erlang.trace` and identified virtual-binary-heap-triggered major GCs.

Worked example (why this is catastrophic):  
💭 Assumption / hypothetical: If major GC costs ~200 ms per GB of live heap (order-of-magnitude illustrative), a 5 GB heap could take ~1 second to major-GC. Triggering that repeatedly to reclaim 200 KB would peg the CPU and destroy throughput.

📄 From the source: Fix: increase `min_bin_vheap_size` to “a few megabytes” so the process tolerates more binary heap growth before forcing a major GC. After tuning, the pathology disappeared and they saw a “significant performance win.”

## 6. Scaling & performance math

### 6.1 Quadratic pressure: why “just optimize a bit” runs out

📄 From the source: If \(N\) people are online and each does one action requiring fanout to the guild:
- Notifications \(\approx N \times N = N^2\)
- \(1{,}000 \to 10^6\), \(10{,}000 \to 10^8\), \(100{,}000 \to 10^{10}\)

🧠 Engineering knowledge: The key isn’t the exact constant; it’s that every constant improvement gets eaten quickly as \(N\) grows.

### 6.2 Passive sessions math: turning \(N\) into \(pN\)

Let:
- \(N\) = online users
- \(p\) = fraction of users who are active (need full updates)

Then fanout work for many event types becomes closer to \((pN)\) recipients rather than \(N\).  
📄 From the source: In large servers, ~90% passive ⇒ \(p \approx 0.1\).

So the per-message recipient iteration is ~10× smaller.  
📄 From the source: They claim this makes fanout “90% less expensive.”

### 6.3 Why 10× work reduction gives ~3× size increase

📄 From the source: 10× less work ≈ ~3× bigger max community size.  
🧠 Engineering knowledge: If total work \(\propto N^2\), then:

\[
\frac{N_{\text{new}}^2}{N_{\text{old}}^2} = 10
\Rightarrow N_{\text{new}} = \sqrt{10}\,N_{\text{old}} \approx 3.16\,N_{\text{old}}
\]

### 6.4 Relays math: parallelizing delivery

📄 From the source: Up to 15,000 sessions per relay.  
💭 Assumption / hypothetical: For 1,000,000 online sessions, you need ~67 relays at that density (\(1{,}000{,}000 / 15{,}000 \approx 66.7\)).

🧠 Engineering knowledge: Relays reduce the per-event wall time by parallelizing the expensive “iterate sessions + permission checks + sends” work, but you must also:
- Keep relay state minimal enough to spin up relays quickly.
- Avoid guild→relay bottlenecks (guild still has to dispatch tasks and maintain state).

### 6.5 The real bottleneck: keeping the guild away from 100% busy

📄 From the source: Once they knew where time and RAM went, they pushed the guild away from saturation by:
- Removing unnecessary work (passive sessions).
- Moving fanout work out (relays).
- Running rare expensive work out-of-band (workers + ETS).
- Preventing GC disasters (virtual binary heap + tuning).

🧠 Engineering knowledge: At 10× and 100× scale, the likely failure mode is:
- Tail-latency explosions from occasional “stop-the-world-for-this-process” pauses (GC, huge scans, state copies).
- Control-plane bottlenecks (spinning up relays / migrating guilds) if state replication is too heavy.

## 7. Design decisions & alternatives

### Why keep one guild process?

📄 From the source: Some features need a full view (voice rosters, channel member lists).  
🧠 Engineering knowledge: Alternatives exist, but each adds complexity:

| Option | What it buys you | What it costs you | When it fits |
|---|---|---|---|
| Split guild into multiple shards (by channel or member range) | Parallelism inside a guild | Cross-shard coordination for voice rosters, role changes, channel visibility; harder invariants | When state can be partitioned cleanly and stale reads are acceptable |
| Keep one guild brain + split fanout (relays) | Parallel fanout without sharding core state | Relay coordination and state distribution challenges | When “delivery work” dominates and core state must stay centralized |
| Precompute permission views | Less per-message permission cost | Huge precomputed matrices at scale; invalidation complexity | When permissions change rarely and memory is plentiful |
| Move heavy logic to native code (NIFs/Rust) | Faster per-event compute | Safety risks, schedulers can be blocked; still single-loop bottleneck | When a specific computation dominates CPU and can be isolated safely |

### Why ETS + workers instead of “just spawn tasks”?

📄 From the source: Processes don’t share memory nicely; ETS is shared.  
🧠 Engineering knowledge: If you spawn workers without shared state, you end up copying GBs of data into each worker heap, which:
- Takes time to serialize/deserialize
- Increases GC pressure everywhere

### Why sender offload (Manifold Offload)?

📄 From the source: It isolates the guild from network backpressure.  
🧠 Engineering knowledge: Separating “compute who should get what” from “send bytes to downstreams” is often a good design, but the implementation must be GC-aware when huge binaries/queues are involved.

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| Guild process saturates (100% busy) | Growing mailbox length, increasing per-op timings, rising max latency | Server feels laggy, events delayed | Add relays, reduce active fanout via passive sessions, optimize hot ops | Instrumentation per-op, load shedding, capacity planning |
| Rare member-scan operation blocks guild | Spikes in max per-op duration, user-reported “freezes” | Multi-second stalls and backlog buildup | Move scan to worker reading ETS | Keep big member list out of guild heap; profile slow ops |
| Relay startup stalls guild due to huge state copy | Relay bootstrap time spikes; guild busy during relay init | Temporary freezes when scaling out | Reduce relay state to needed subset | Avoid cloning full member list; incremental state sync |
| Relay crash / partition | Missing heartbeats, disconnections, session reconnect storms | Users disconnect or miss updates | Reconnect sessions to healthy relays, resync minimal state | Capacity headroom, circuit breakers, fast relay spin-up |
| BEAM GC pathology (virtual binary heap triggers major GC repeatedly) | High GC time in traces; throughput collapse when feature toggled | Massive performance regression | Tune `min_bin_vheap_size`, roll back feature | GC-aware load tests, tracing on canaries, runtime tunables documented |
| Network backpressure between guild and relays | Send queues grow; increased send latency; BEAM backpressure symptoms | Guild slows, tail latency rises | Offload sending to sender process | Separate compute vs send; apply backpressure at edges |
| Handoff migration causes minutes-long stall | Large backlog, reconnect delays, high max durations | Temporary “dead” guild during deploy/maintenance | Worker-based bulk state transfer, then delta cutover | Practice migrations, measure, reduce state size, automate rollback |

## 9. Critical evaluation

**Strengths**
- 📄 From the source: They invested early in **measurement**, not guesswork.
- 📄 From the source: They attacked the problem from multiple angles: reduce work, parallelize, offload slow tasks, tune runtime behavior.
- 🧠 Engineering knowledge: The architecture keeps a clean correctness boundary: one authoritative guild process, with fanout delegated.

**Weaknesses / hidden assumptions**
- 🧠 Engineering knowledge: Passive sessions assume the UX can tolerate reduced real-time updates for most connections. For some products, that would be unacceptable.
- 🧠 Engineering knowledge: Relays introduce a second tier that must be operationally robust (crash recovery, resync, rolling deploys) and can become its own hotspot.
- 🧠 Engineering knowledge: ETS improves sharing but can become a contention point if hot keys or heavy scans are frequent; it also changes failure semantics (ETS tables vanish with their owning process unless configured otherwise).

**Potential improvements (hypothetical)**
- 💭 Assumption / hypothetical: Add more explicit tail-latency SLOs per operation type (p95/p99), not just averages, and auto-alert when rare operations regress.
- 💭 Assumption / hypothetical: Precompute “eligible recipients” for high-cost events like `@everyone` where permissions are stable, using incremental maintenance to avoid full scans.

## 10. Interview angle (Staff / Principal)

### How to present this design in an interview

Explain it as a “single-writer shard” system that hit scale limits, then emphasize the sequence of interventions:
- **Observe**: stack sampling + per-op timing + memory profiling.
- **Reduce work**: passive sessions as demand-driven propagation.
- **Parallelize**: relays as a fanout tree.
- **Protect latency**: ETS + workers for expensive scans, plus migration optimizations.
- **Respect the runtime**: GC tracing and tuning for offload features.

### Follow-up questions (with model answers)

1) **Why does work scale quadratically in the naive guild model?**  
<details><summary>Answer</summary>
Because both the number of events and the number of recipients grow with online users. If each of \(N\) users produces \(O(1)\) events and each event requires iterating/deciding delivery for \(O(N)\) recipients, total decisions are \(O(N^2)\). The post’s example: 100k online users saying one phrase creates ~10B notifications.
</details>

2) **Why not simply shard a guild into multiple Elixir processes?**  
<details><summary>Answer</summary>
The post says some features require a full, consistent view of guild state in one place (voice channel rosters, member lists). Sharding would require cross-shard coordination, increasing complexity and risking correctness/latency regressions. Instead they kept a single authoritative guild process and moved fanout outward.
</details>

3) **What’s the key idea behind “passive sessions”?**  
<details><summary>Answer</summary>
Don’t do full-fidelity work for users who aren’t looking at a guild. Mark most user–guild connections as passive and skip expensive per-message permission checks and sends. The post reports ~90% passive in large servers, giving roughly a 10× reduction in fanout cost.
</details>

4) **How do relays help, and what new problems do they introduce?**  
<details><summary>Answer</summary>
Relays parallelize “iterate sessions + permission checks + send updates” across many processes/machines, reducing the time a single guild loop spends on delivery work. They introduce state distribution, relay bootstrapping, crash recovery, and operational complexity, especially if relays need large guild state (the post’s initial “copy all members” design caused long stalls).
</details>

5) **Why does ETS + worker processes improve responsiveness?**  
<details><summary>Answer</summary>
It prevents rare expensive operations (like scanning all members for an @everyone ping or for migration) from blocking the guild event loop. ETS provides shared memory so workers can scan without copying multi-GB structures, and keeping less state on the guild heap reduces GC pauses.
</details>

6) **What went wrong with Manifold Offload, and how did they fix it?**  
<details><summary>Answer</summary>
Enabling the sender offload unexpectedly increased GC time dramatically. Tracing showed major GCs were being triggered by the virtual binary heap to reclaim small amounts of binary memory, forcing copying of multi-GB heaps. They tuned `min_bin_vheap_size` to a few MB, removing the pathological trigger and enabling a performance win.
</details>

### Common mistakes candidates make
- Treating “throughput” and “responsiveness” as the same problem and optimizing only averages.
- Ignoring the runtime (GC/backpressure) and assuming architectural changes always reduce CPU.
- Proposing “just shard the guild” without addressing correctness requirements (voice rosters, member visibility).

## 11. Key insights & reusable patterns

- **Measure before optimizing**: stack sampling + per-op timing and memory profiling guided high-ROI work.
- **Demand-driven fanout**: passive sessions are a product-aware optimization that cuts wasted compute/network.
- **Fanout trees scale**: guild→relay→session splits work while preserving a single authoritative coordinator.
- **Separate tail-latency work**: workers + shared state (ETS) prevent rare scans/migrations from stalling main loops.
- **Runtime tuning is real engineering**: GC triggers and binary heaps can dominate performance at multi-GB process heaps.

## 12. Common misconceptions

- “If a system is \(O(N^2)\), it can’t scale.”  
  Not true. You can change constants, change effective \(N\) (passive sessions), and parallelize the expensive layer (relays).

- “Offloading work always reduces load on the main process.”  
  Not necessarily. Offloads can create new allocation patterns and trigger more GC, as Manifold Offload initially did.

- “Shared state is always slower than per-process state.”  
  ETS can be slower per read than heap access, but the win is avoiding multi-GB copies and reducing GC pressure, which dominates at this scale.

## 13. Revision cheat sheet

- **Problem shape**: one guild process, many sessions → fanout + permissions → \(O(N^2)\) pressure.
- **Observability tools**: stack sampling (1k traces, 100 ms spacing), per-op timing aggregation, memory size estimation via sampling.
- **Big wins**:
  - Passive sessions (≈90% passive) → ~10× cheaper fanout → ~3× larger max \(N\).
  - Relays (≤15k sessions/relay) → parallel permission+delivery work.
  - ETS + workers → expensive scans/migrations don’t stall guild.
  - GC tuning (`min_bin_vheap_size`) → avoid major GC storms from virtual binary heap.

## 14. Self-test questions

1) What part of the architecture makes Discord guild scaling inherently “quadratic”?  
<details><summary>Answer</summary>
Events scale with online users, and recipients per event also scale with online users. That makes total delivery decisions and notification work grow like \(N^2\).
</details>

2) Why does focusing on per-operation max duration help responsiveness more than focusing on total time?  
<details><summary>Answer</summary>
Operations with high per-call time create visible stalls and backlog, even if they’re rare and contribute little total CPU time. Users feel the tail latency.
</details>

3) How do passive sessions reduce work without violating permissions?  
<details><summary>Answer</summary>
They avoid doing permission checks and fanout sends for users who aren’t actively viewing the guild. Permissions are still enforced for active recipients; passive recipients simply get fewer/deferred updates.
</details>

4) What was the relay design mistake at Midjourney scale, and what principle does it violate?  
<details><summary>Answer</summary>
Storing the full member list in every relay caused huge memory duplication and long stalls when creating new relays. It violates “don’t clone the whole world to scale out”; replicate only what each shard needs.
</details>

5) What is ETS used for in this post, and what problem does it solve?  
<details><summary>Answer</summary>
ETS stores the large member list in shared memory so worker processes can scan it without copying multi-GB state. This keeps the guild loop responsive and reduces GC pressure.
</details>

6) What BEAM feature triggered excessive major GC during Manifold Offload?  
<details><summary>Answer</summary>
The virtual binary heap triggered major GC to reclaim off-heap binary memory. The workload caused it to reclaim small binary amounts at the cost of copying a gigabytes-sized heap.
</details>

7) What knob fixed the GC pathology, and what does changing it do?  
<details><summary>Answer</summary>
`min_bin_vheap_size`. Increasing it makes the process tolerate more virtual-binary-heap growth before triggering a major GC, preventing frequent full-heap collections for small binary reclamation.
</details>

## ✅ Source coverage map

| Source section / point | What it says (1 line) | Where covered in this note |
|---|---|---|
| Title + author + date | Post is “Maxjourney…”, by Yuliy Pisetsky, Oct 25 2023 | Header + 📰 retelling opening |
| Scaling context | Discord user base grew; largest communities grew faster; servers slowed near limits | §📰 intro, §2 |
| One process per guild | Single Elixir guild process routes events | §📰, §Keywords, §5 (“one guild process”) |
| One process per session | Per connected user session process forwards to client via WebSocket | §📰, §Keywords, §4 flow |
| Why not multiple guild processes | Need full view for voice rosters, channel member lists | §📰, §2, §7 |
| Fanout work scales against you | Both activity and per-message work scale with online users | §📰 quadratic explanation, §6.1 |
| Quadratic example numbers | 1k→1M, 10k→100M, 100k→10B notifications | §📰 quadratic example, §6.1 |
| Responsiveness importance | Multi-second expensive ops hurt message/voice experience | §📰 responsiveness, §2 |
| Need performance understanding | Must know time + RAM usage before improving | §📰 “understanding performance”, §5 measurement |
| Wall time analysis tool | Use `Process.info(pid, :current_stacktrace)` | §📰 wall time, §Keywords |
| Stacktrace sampling method | 1,000 stacktraces, 100 ms apart, couple minutes | §📰 wall time, §5 measurement |
| Event loop instrumentation | Track counts and max/min/avg/total per op type | §📰 instrumentation, §5 measurement |
| Ignore <1% ops unless bursty | Focus on expensive ops | §📰 instrumentation, §5 measurement |
| Presence update win graph | Graph shows big presence update improvement, smaller message improvement | §📰 mentions, §5 recreated sketch |
| Heap memory analysis | Memory affects machine type and GC performance | §📰 memory, §5 memory analysis |
| `erts_debug.size` too slow | Need alternative measurement approach | §📰 memory, §Keywords |
| Sampling helper library | Samples large maps/lists for estimated memory usage | §📰 memory, §5 memory analysis |
| Passive sessions idea | Don’t send everything until user clicks in | §📰 passive sessions, §5 passive sessions |
| Active vs passive lists | Keep passive connections separate from active | §📰 passive sessions, §Keywords |
| 90% passive result | ~90% connections passive in large servers; 90% cheaper fanout | §📰 result, §6.2 math |
| 10× work → ~3× size | 10× reduction gives ~3× max size | §📰 note, §6.3 math |
| Relays motivation | Split work across processes/machines to extend throughput | §📰 relays, §5 relays deep dive |
| Relays sit between guild and sessions | Relays connect to sessions and do fanout + permission checks | §📰 relays, §3 diagram, §4 flow |
| Relay capacity | Up to 15,000 connected sessions per relay | §📰 relays, §6.4 math |
| Refactor shared fanout logic | Fanout logic moved into shared library | §📰 relays, §5 relays |
| Voice state proxying | Voice state handled by proxying messages to guild | §📰 relays, §5 relays |
| Bad relay state decision | Copy full member list into each relay initially | §📰 relay state, §5 relay state |
| Midjourney scale pain | Dozens of copies of tens of millions members; new relay stalls tens of seconds | §📰 relay state, §5 relay state |
| Fix relay member subset | Identify and keep only needed members per relay | §📰 fix, §5 relay state |
| Responsiveness strategy shift | Focus on high per-call durations vs high total time | §📰 responsiveness section, §2, §5 |
| Member-iterating ops | Some ops iterate over all members; can take many seconds | §📰 worker+ETS, §5 worker+ETS |
| ETS introduction | ETS enables shared in-memory access, reduces heap/GC latency | §📰 ETS, §Keywords, §5 worker+ETS |
| Hybrid member structure | Members in ETS, recent changes in heap | §📰 ETS design, §5 hybrid sketch |
| Worker processes | Spawn workers with ETS table id to do expensive work | §📰 workers, §5 worker+ETS |
| Guild handoff use case | Move guild between machines; copy state; reconnect; process backlog | §📰 handoff, §5 handoff |
| Member data multiple GB | Workers allow shipping multi-GB members while guild keeps working | §📰 handoff, §5 handoff |
| Manifold Offload idea | Add sender process to do fanout sends; isolate backpressure | §📰 manifold offload, §5 manifold offload |
| Initial regression | Enabling offload caused massive performance degradation | §📰 manifold offload, §5 manifold offload |
| GC as culprit | Extra work mostly due to garbage collection | §📰 manifold offload, §5 manifold offload |
| `erlang.trace` used | Trace every GC to learn triggers and frequency | §📰 manifold offload, §Keywords |
| Virtual binary heap | Trigger was virtual binary heap major GC condition | §📰 manifold offload, §Keywords |
| Bad tradeoff described | Reclaim few hundred KB by copying multi-GB heap | §📰 manifold offload, §5 worked example |
| `min_bin_vheap_size` tuning | Increase to few MB to stop pathological GC | §📰 fix, §5 manifold offload |
| Significant win after fix | Offload enabled yields significant performance win | §📰 closing, §TL;DR |
| Looking forward | These are tip of iceberg; instrumentation helps find new bottlenecks | §📰 closing, §11 |
| “Code snippet” mention | Text references a simplified code snippet (not present in cache) | Access notes |

## References

- [Maxjourney: Pushing Discord’s Limits with a Million+ Online Users in a Single Server](https://discord.com/blog/maxjourney-pushing-discords-limits-with-a-million-plus-online-users-in-a-single-server)
