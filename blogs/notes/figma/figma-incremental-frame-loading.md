# Improving performance with incremental frame loading (Figma) — Explained

> **Source:** [Improving performance with incremental frame loading](https://www.figma.com/blog/incremental-frame-loading/) · Figma (Matthew Huang, Andrew Chan) · 2024-01-23  
> **Related sources used:** [How Figma’s multiplayer technology works](https://www.figma.com/blog/how-figmas-multiplayer-technology-works/)  
> **Access notes:** Fully accessible via WebFetch. (Images omitted by extractor; all technical text was accessible.)  
> **Reading time:** ~45–65 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

Figma’s engineers describe a performance rewrite in their **prototype player** (the thing that plays interactive prototype flows). Their original implementation did the simplest thing that could work: **load the entire Figma document into memory** before showing the first screen. That design eventually became a scaling cliff.

### What went wrong (and why it got worse over time)
- As Figma documents evolved, they got much larger: more pages, bigger design systems, and “exponentially growing” component variants.
- Large prototypes started taking **minutes** to load.
- On **mobile (especially iPhones)**, memory is a hard budget. The OS often kills the process instead of letting the app grow memory freely. So “load everything” didn’t just get slow — it caused **crashes**.

Their diagnosis is blunt: it wasn’t a mysterious slow function; it was the **sheer amount of data** being downloaded and kept resident in memory.

### The idea: incremental frame loading
They coined “**incremental frame loading**” for a prototype-specific version of incremental loading: load only the data needed to render what the viewer is currently seeing, rather than the whole file.

They aligned this to a user-centric performance metric:
- **Time to interactive** is the earliest time when:
  - useful content is visible, and
  - the page responds to user interactions within **50 ms**.

To reach “interactive” for a prototype, you don’t need every screen. You need:
- the **first frame** (the starting screen), and
- any **adjacent frames** that are directly reachable by a prototype interaction (a click/tap link).

Then, when the viewer navigates:
- load the newly-viewed frame’s adjacent reachable frames,
- keep a small amount of recent history so back-navigation works,
- and (especially on mobile) evict frames you no longer need to stay within memory limits.

### The hard part: keeping real-time collaboration semantics
Figma prototypes can be edited while someone is viewing them, and those edits should show up live. Before this change, their multiplayer system assumed the client had the whole document, so syncing “the file” was straightforward.

To make partial loading work, they extended the multiplayer protocol to support **piecewise syncing** of the document tree:
1. A server session starts with an empty subscription.
2. The client sends a `query` describing which **subtrees** it wants.
3. The server replies with a `reply` containing a **snapshot** of that subtree and confirmation the query is fulfilled.
4. After that, the server streams incremental updates as `changes` messages — but only for the currently subscribed subset.

They give a concrete subscription meaning:
- A query for node `a` means “subscribe me to node `a`, **all of its ancestors**, and **all of its descendants**.”

They also walk through important edge cases that show why this is tricky:
- **Re-parenting:** if a new node becomes a descendant of a subscribed node, the server must tell the client that node exists (`node created`).
- **Unsubscribe + resubscribe:** if you stop subscribing to a subtree, it might change or be deleted while you’re unsubscribed. If you keep stale objects locally, you can render incorrect content later. Their rule is: **evict unsubscribed nodes from memory**, and on re-subscription, the server sends a **fresh version**.

### “Dependency edges” turn the tree into a graph
Some nodes’ meaning depends on other nodes elsewhere:
- **Instances** depend on their backing **component**.
- Consumers of **styles** or **variables** depend on the style/variable definitions.

So, when a client subscribes to an object, the server also subscribes it to its dependencies (and dependencies of dependencies **transitively**). Dependencies can change as the document is edited, so the server must add/remove dependencies dynamically using `node created` / `node removed` messages so the client can load or evict them.

### Desktop vs mobile: different tradeoffs
Incremental loading introduces a new UX tradeoff: if you only preload adjacent screens, fast multi-step navigation can hit spinners while new screens download.

Their solution is to **fork behavior**:
- **Desktop:** continue loading more of the prototype in the background to keep navigation snappy (more memory headroom).
- **Mobile:** load on navigation and evict “old-enough” screens to protect memory (avoid reintroducing crashes).

### The browser made “background work” surprisingly hard
Incremental loading adds background work (downloading/processing screens, computing metadata, preloading). In tests this caused device “lock-ups” (jank) because Figma runs in a mostly **single-threaded browser** environment, and they couldn’t offload work to a worker due to main-thread-only state needs.

Mitigations they shipped:
- split each incremental load into **smaller chunks** that can be processed progressively,
- **skip computing rendering metadata** (like layout and boolean operations) when that content isn’t visible,
- plus targeted optimizations of expensive flows.

They shipped this to all users and saw improved load times and a reduction in mobile crash rates (the blog describes this qualitatively rather than giving a specific percentage).

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| Figma | A browser-based collaborative design tool whose files can be edited in real time by multiple users. |
| Prototype | An interactive flow built from “screens” (frames) connected by click/tap interactions, used to preview user journeys. |
| Prototype player / prototype viewer | The runtime that renders the current screen, runs interactions/animations, and loads additional screens as you navigate. |
| Frame | A “screen” in a prototype, typically the unit you navigate between and the unit they incrementally load. |
| Document / file | The full Figma design document containing many pages/frames/components, historically loaded entirely before prototype playback. |
| In-memory | Data currently resident in RAM (not just downloaded); on mobile this is the main limiting resource. |
| Mobile memory budget | The practical cap on RAM an app can use before the OS (especially iOS) terminates the process. |
| Process kill | When the operating system forcefully terminates the app because it exceeds memory limits or becomes unstable. |
| Incremental loading | Loading only the new/needed subset of data instead of loading an entire dataset/file up front. |
| Incremental frame loading | Figma’s term for applying incremental loading to prototypes, loading only frames needed for the current viewing context. |
| Time to interactive (TTI) | The time until useful content is shown and the UI responds to interactions within **50 ms** (the blog’s definition). |
| Adjacent / reachable frames | Frames directly reachable from the current frame via a prototype interaction, which are preloaded to make the next step fast. |
| Preload / prefetch | Loading likely-next content ahead of time to reduce spinners, trading extra work/memory for faster navigation. |
| Eviction | Deleting unloaded/unsubscribed screens from memory so the client doesn’t accumulate data and exceed memory limits. |
| “Old-enough” screens | A heuristic window of previously visited frames that mobile keeps temporarily, then evicts to balance back-navigation vs memory. |
| Multiplayer | Figma’s real-time collaboration system that keeps multiple clients synchronized with a server-authoritative state. |
| CRDT | A class of replicated data structure often used for collaboration; the note mentions Figma is inspired by CRDTs but server-ordered. |
| Server-authoritative ordering | The server decides the definitive operation order, simplifying conflict handling compared to fully peer-to-peer CRDTs. |
| Datastore (real-time datastore) | The server-side state for a file that can stream edits to clients as changes happen. |
| Piecewise syncing | Syncing only a subset of a file (specific subtrees + dependencies) rather than syncing the whole file. |
| Document tree | The hierarchical parent/child structure of nodes in a Figma file, which is the basis for subtree queries. |
| Node | An element in the document tree (frame, layer, component, etc.) identified by an ID and updated by multiplayer. |
| Subtree | A node plus all of its descendants in the document tree, used as a unit of subscription in the protocol. |
| Subscription | The set of nodes a client is currently “subscribed” to receiving snapshots + change updates for. |
| `query` / `reply` / `changes` | The three message types: request a subtree (`query`), receive an initial snapshot (`reply`), then stream incremental updates (`changes`). |
| Snapshot | A point-in-time copy of the current state of a subscribed subtree, sent to establish a correct baseline. |
| Ancestors / descendants | Tree relationships included by subscription: for node `a`, subscribe to its ancestors (context) and descendants (content). |
| Re-parenting | Moving a node under a different parent in the tree, which can bring it into or out of a client’s subscribed subset. |
| `node created` / `node removed` | Change events indicating nodes entered the subscription (created) or left it (removed), enabling load/evict behavior. |
| Dependency edges | Non-tree references (e.g., instance → component) that must be included for correctness, turning a pure tree load into a graph problem. |
| Instance | A copy-like object that references a backing component, requiring updates when the component changes. |
| Component | A reusable definition that instances refer to; changes must propagate to all instances. |
| Style | A reusable design definition (e.g., text/paint) that other nodes reference, so style edits must update consumers. |
| Variable | A named value (design token) referenced by nodes, which must be kept consistent for correct rendering. |
| Transitive dependencies | Dependencies of dependencies, recursively; subscribing to an object implies subscribing to everything it depends on transitively. |
| Changing subscriptions | The client’s subscribed subset changes as the viewer navigates; correctness requires evicting unsubscribed data and resyncing later. |
| Spinner / loading indicator | The UX shown when navigation needs to download/process a not-yet-loaded frame. |
| Desktop vs mobile fork | Two policies: desktop preloads more for speed, mobile loads on-demand + evicts to stay within memory. |
| Background work | Work done while the user is interacting (downloading/processing frames, metadata computation), which can cause jank if not controlled. |
| Single-threaded browser environment | The practical constraint that most UI+JS work runs on the main thread, making it hard to parallelize heavy processing. |
| Web worker | A browser background thread; the blog notes they couldn’t safely move work there due to main-thread-only state needs. |
| Rendering metadata | Derived data like layout and boolean operations that helps rendering, which they skipped computing when off-screen. |
| Boolean operations | Geometry operations (union/intersect/subtract) used in vector rendering; expensive to compute unnecessarily. |
| Chunking / time-slicing | Splitting incremental load processing into smaller pieces to avoid long main-thread tasks and device lock-ups. |
| Subscription state machine | A mental model in the note: continuously reconcile desired subscriptions (current+adjacent+deps) with actual, query missing, evict extra. |
| Materialized view | Treating the client’s loaded subset as a continuously-updated “view” derived from the server’s full state plus subscription rules. |
| Transitive closure | The full set of nodes reachable via dependency edges, which the server may need to compute to ensure correctness. |

## TL;DR (5 bullets max)

- 📄 Figma’s prototype player used to load the **entire document** into memory before showing the first screen, which made large prototypes slow and caused **mobile crashes** due to memory limits.  
- 📄 They introduced **incremental frame loading**: load only the current frame plus **adjacent reachable frames**, then load more as the viewer navigates.  
- 📄 This required augmenting multiplayer with **piecewise syncing**: clients `query` for subtrees, server `reply` snapshots, then streams `changes` for subscribed subsets.  
- 📄 Correctness depends on handling **dependency edges** (instances/components, styles, variables) and **changing subscriptions** (evict unsubscribed nodes; re-subscribe gets a fresh snapshot).  
- 📄 Desktop and mobile diverge: desktop can preload more in background to keep navigation snappy; mobile prioritizes memory by loading on demand + evicting older screens.

## 1. Prerequisites — concepts you need first

### What “prototype player” means in Figma
🧠 The prototype player is a runtime that:
- renders the current frame (“screen”),
- handles click/tap interactions that navigate to other frames,
- applies animations/transitions,
- and keeps up with real-time edits via multiplayer syncing.

### Why memory is the killer constraint on mobile
📄 iPhones and other mobile devices have smaller memory budgets, and iOS may kill an app rather than expanding its budget. (From the source)

🧠 A key point: memory is often the first hard ceiling for “load the entire document” strategies. Once you cross it, performance isn’t just worse; the process dies.

### Multiplayer syncing in one paragraph
📄 Figma’s multiplayer keeps a server-side authoritative document state and streams edits to connected clients; it’s inspired by CRDTs but simplified because the server defines order. ([multiplayer blog](https://www.figma.com/blog/how-figmas-multiplayer-technology-works/))

## 2. The problem

### Context and requirements
📄 Early prototyping loaded the entire document containing the prototype into memory before displaying the starting screen. (From the source)

As documents grew (many pages, large design systems, exploding variants), prototypes got huge, causing:
- long load times (“minutes to load”), and
- instability/crashes on mobile due to memory usage. (From the source)

### Why the old approach fails
📄 The culprit was “sheer amount of data.” If you always load everything, large docs force large downloads + large in-memory graphs—even if the viewer only needs one screen. (From the source)

## 3. The solution at a glance

```mermaid
flowchart TD
  Viewer["Prototype viewer (client)"] -->|"Initial: current frame + adjacent frames"| Subset["Subscribed subset of doc tree"]
  Viewer -->|Navigate| UpdateSub["Update subscription (new current + adjacency)"]

  Subset <-->|query/reply/changes| MP["Multiplayer server session"]

  MP -->|Dependency expansion| Deps["Dependencies (components/styles/variables)"]
  Deps --> Subset
```

📄 Instead of loading the whole document, the client subscribes to just the pieces needed to display the current frame and near-future navigation targets, while still receiving real-time updates for that subset. (From the source)

## 4. How it works — step by step

### Running example
💭 A prototype has 200 frames. The starting frame `Home` links to `Search` and `Settings`. `Search` links to `Results` and `Details`.

Goal: show `Home` quickly and stay within mobile memory limits, while still supporting live edits.

### 4.1 Define “time to interactive”
📄 Figma defines **time to interactive** as the earliest time when:
- useful content is displayed, and
- the page responds to interactions within **50 ms**. (From the source)

This definition is important because it implies:
- you do *not* need the entire prototype loaded to declare success,
- you need enough loaded to avoid input lag.

### 4.2 Incremental frame loading policy
📄 The client initially loads:
- the first screen, and
- any **adjacent screens reachable by a prototype interaction**. (From the source)

Then:
- when the user navigates to the next screen, it loads that screen’s adjacencies, and so on. (From the source)

### 4.3 Piecewise syncing protocol (query/reply/changes)
📄 They augmented the multiplayer datastore protocol to support “query specific parts of a file.” The protocol:
1. Client sends `query` specifying subtrees it wants to subscribe to.
2. Server sends `reply` with a snapshot of the subtree (confirming fulfillment).
3. Server streams subsequent updates via `changes` messages. (From the source)

📄 Example semantics: a query of node `a` means “subscribe me to node `a`, all ancestors, and all descendants.” (From the source)

#### Sequence diagram (first subscription)

```mermaid
sequenceDiagram
  autonumber
  participant C as Client (prototype viewer)
  participant S as Multiplayer server session

  C->>S: query("Home subtree")
  S->>C: reply(snapshot("Home subtree"))
  Note over S,C: From now on, server streams updates for subscribed subset
  S-->>C: changes(nodeUpdated(...))
  S-->>C: changes(nodeCreated(...))
  S-->>C: changes(nodeRemoved(...))
```

### 4.4 Dependency edges (the “hidden correctness” part)
📄 Some objects’ properties depend on other objects:
- instances depend on their backing component,
- consumers of styles/variables depend on the style/variable definition. (From the source)

📄 Their protocol expands subscriptions to include dependencies transitively. Dependencies can also change as the document is edited. (From the source)

📄 When dependencies are added:
- server sends `node created` changes so the client learns those nodes.

📄 When dependencies are removed:
- server sends `node removed` changes so the client can evict them. (From the source)

### 4.5 Changing subscriptions (avoid stale nodes)
📄 Navigation changes what subtrees are subscribed. A key edge case: unsubscribe, the node changes or is deleted, then later resubscribe. If you kept stale local copies, you’d show incorrect content. (From the source)

📄 Their solution:
- always **evict unsubscribed nodes** from memory, and
- on resubscription, server sends a **fresh version** of those nodes. (From the source)

## 5. Deep dive — internals

### 5.1 Subscription modeling as a state machine
🧠 Think of the client as running a subscription state machine:
- **Desired subscription** = (current frame subtree) ∪ (adjacent frames subtrees) ∪ (dependencies)
- It periodically reconciles desired vs actual:
  - send `query` for missing parts,
  - evict anything no longer desired,
  - apply `changes` as they arrive.

This is essentially a streaming “materialized view” over a graph (doc tree + dependency edges).

### 5.2 Why “dependency edges” turn this from a tree into a graph
📄 The document is a tree, but dependencies add edges that can cross-cut the tree. (From the source)

🧠 That means:
- You can’t just load “frame subtree”; you must also load referenced definitions.
- The server must compute **transitive closure** over dependencies (or approximate it) for correctness.

💭 Practical implementation sketch (server-side)
```text
subscribe(nodeId):
  include ancestors(nodeId)
  include descendants(nodeId)
  include depsTransitive(nodeId)   // components/styles/variables
  include depsTransitive(descendants(nodeId))
```

### 5.3 Desktop vs mobile: two different “optimal” points
📄 Desktop continues loading all screens in the background to preserve snappy navigation. Mobile loads on navigation and evicts “old-enough” screens to reduce memory. (From the source)

🧠 This is a common pattern:
- Desktop is latency-sensitive but has more memory headroom.
- Mobile is memory-constrained; you must cap resident set size (RSS) even if it occasionally shows a spinner.

### 5.4 Browser single-thread constraints (why background work is hard)
📄 Incremental loading adds background work (download screens, compute metadata, preload more screens). They observed device “lock-ups” because the browser is “more-or-less single-threaded”; they couldn’t safely move work to workers due to main-thread-only state. (From the source)

📄 Mitigations they shipped:
- split each incremental load into smaller chunks,
- skip computation of rendering metadata (layout, boolean ops) when not visible,
- plus targeted optimizations of expensive flows. (From the source)

🧠 The general technique: **time-slicing** work to avoid long main-thread tasks (reduce “long tasks” that block input/animation).

## 6. Scaling & performance math

### 6.1 Why loading everything scales superlinearly in pain
💭 Hypothetical:
- Each frame subtree is ~5 MB of structured data in memory once parsed (textures, vectors, layout caches, etc.).
- A 200-frame prototype ⇒ ~1 GB worst-case resident memory if you keep everything.

Even if these numbers vary, the scaling shape is the point: “load all frames” scales with total doc size, not what the viewer is actually using.

### 6.2 Incremental loading changes the bound
📄 Incremental strategy only needs:
- current frame + adjacent frames,
- plus dependencies. (From the source)

💭 If average adjacency degree is 3 (each frame links to 3 others), then resident frames might be \(1 + 3 = 4\) (plus recent history). That’s a **constant-ish bound** compared to 200.

### 6.3 Time to interactive vs total load time
📄 Their objective is to improve time to interactive and stability. (From the source)

🧠 This is a key product measurement shift:
- “Total download complete” is less important than “first useful screen + responsive”.

## 7. Design decisions & alternatives

| Design | Pros | Cons | When to use |
| --- | --- | --- | --- |
| 📄 Incremental frame loading + eviction | Major memory reduction; faster first paint | More spinners on fast nav; more complex correctness | Mobile, huge docs |
| Load everything | Simple; zero spinners after load | Slow start; crashes on mobile | Small docs, desktop-only apps |
| Aggressive background prefetch | Fast navigation | Memory blow-up; main-thread lock-ups | Desktop with memory headroom |
| Server-rendered prototype frames | Low client memory | More backend cost; lower fidelity; latency | For “view-only” lightweight clients |
| “Diff-based” incremental instead of subtree snapshots | Lower bandwidth after initial | Harder to reason about; order/consistency | When you already have a robust log/CRDT model |

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
| --- | --- | --- | --- | --- |
| Subscription thrash (rapid nav) | High `query` rate; spinners | Poor UX | Debounce; keep short history | Cache adjacent frames; tune eviction |
| Dependency explosion | Large dependency closure | High memory/CPU | Limit closure; lazy-load | Track worst offenders; optimize component graphs |
| Stale nodes due to missed eviction | Visual inconsistencies | Wrong content | Force resync; invalidate cache | 📄 Always evict unsubscribed; fresh snapshots on resubscribe |
| Main-thread long tasks | Perf traces; input latency | Jank, lock-ups | Chunk work | 📄 Split loads; skip non-visible metadata |
| Real-time edits during nav | Increased `changes` volume | More CPU/bandwidth | Backpressure | Prioritize visible screen updates |

## 9. Critical evaluation

### Strengths
- 📄 Aligns architecture with user experience: load what’s needed for current interaction. (From the source)
- 📄 Keeps real-time collaboration semantics by extending multiplayer with subtree subscriptions. (From the source)
- 📄 Clear correctness approach for changing subscriptions: evict + refresh. (From the source)

### Risks / hidden complexity
🧠
- Dependencies turn “frames” into a graph problem; worst-case dependency closures can erase wins.
- Mobile eviction policies can cause “thrash” if the user navigates back and forth quickly.
- Maintaining two behaviors (desktop vs mobile) adds testing surface area.

### Improvements worth considering (hypothetical)
💭
- Predictive prefetch using transition probabilities learned from usage (careful: can increase memory).
- A dedicated worker-thread model for safe background computation (requires refactoring main-thread-only state).

## 10. Interview angle (Staff / Principal)

### How to present this design
Present it as: “Make prototype viewing scale with *interaction locality*, not document size.”
- Define time-to-interactive.
- Build a subscription-based sync protocol.
- Handle correctness: dependencies + resubscribe freshness.
- Tune for mobile vs desktop constraints.

### Follow-up questions with model answers

1) **What correctness bug happens if you don’t evict unsubscribed nodes?**  
📄 You can show stale or deleted nodes on resubscription if they changed while unsubscribed. (From the source)

2) **Why are dependency edges required?**  
📄 Instances/components, styles, and variables must stay consistent; subscribing to an object implies subscribing to its dependencies transitively. (From the source)

3) **Why is “single-threaded browser” mentioned as a blocker?**  
📄 Because background processing for incremental loads can stall animations/interactions if it runs on the main thread, and they couldn’t move it to a worker due to main-thread-only state. (From the source)

### Common mistakes
- Ignoring dependency graphs and shipping a “frame-only” loader that renders incorrectly.
- Measuring only “total load time” instead of time to interactive and crash rate.
- Over-prefetching on mobile and reintroducing memory crashes.

## 11. Key insights & reusable patterns

- Convert “load everything” into **subscription to just what’s needed**.
- Treat correctness as a first-class streaming problem: queries, snapshots, incremental changes.
- Use eviction + refresh to avoid stale state when subscriptions change.

## 12. Common misconceptions

- “Incremental loading is just lazy loading.”  
🧠 It’s also **incremental syncing** with correctness guarantees under real-time edits and dependency graphs.

- “Just prefetch everything in the background.”  
📄 They tried to balance this; it conflicts with mobile memory limits. (From the source)

## 13. Revision cheat sheet

- **Old**: load entire doc → show first frame → crashes on mobile.  
- **New**: subscribe to current frame + adjacent frames; update subscription on nav; evict old; keep real-time updates via `changes`.  
- **Protocol**: `query` → `reply(snapshot)` → stream `changes`.  
- **Hard parts**: dependency edges, resubscription freshness, main-thread jank, desktop vs mobile policy.

## 14. Self-test questions

1) What is the minimum subset needed to start interacting with a prototype?  
<details><summary>Answer</summary>
The first frame plus any adjacent frames reachable via prototype interactions, plus required dependencies (components/styles/variables).
</details>

2) How does the server keep the client up to date after a query is fulfilled?  
<details><summary>Answer</summary>
It streams incremental `changes` messages for the subscribed subset.
</details>

3) Why do you need “dependency edges” in addition to subtree subscription?  
<details><summary>Answer</summary>
Because many nodes’ rendered properties depend on other nodes not in the frame subtree (components, styles, variables), and those must update in sync.
</details>

## References

- Figma: [Improving performance with incremental frame loading](https://www.figma.com/blog/incremental-frame-loading/)  
- Figma: [How Figma’s multiplayer technology works](https://www.figma.com/blog/how-figmas-multiplayer-technology-works/)
