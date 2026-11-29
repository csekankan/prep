# Behind the feature: The hidden challenges of autosave — Explained

> **Source:** [Behind the feature: The hidden challenges of autosave](https://www.figma.com/blog/behind-the-feature-autosave/) · Figma · 2020-10-27
> **Concept:** 05-databases-storage-and-caching
> **Related sources used:** none
> **Access notes:** Source was provided as a local cached Markdown copy (`sources/cache/figma-autosave.md`). The post links to earlier Figma articles about multiplayer technology and plugin sandboxing, but those sources were not available locally, so this note explains the needed background from general engineering knowledge instead. Images/animations were not captured, so diagrams are recreated from text.
> **Reading time:** ~45 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

📄 From the source: Figma expanded autosave so you can work **offline** without worrying about losing changes. In the past, Figma (as an online app) “flushes changes to the server as soon as they’re made,” but offline changes can’t sync until you reconnect. Until this work, if your browser/tab/computer crashed while offline, you could lose edits.

📄 From the source: The new behavior is: when a document becomes disconnected from the server, edits **save to disk** so they persist even if the Figma tab closes. When you reload the document later (even in a new tab), those changes are restored and uploaded to the server.

📄 From the source: At face value, this might sound easy (“saving the file to disk periodically”). The real challenge is the interaction with Figma’s **multiplayer** (real-time collaboration) model. Figma’s collaborative system resolves conflicts during normal online editing, but autosave targets a very different regime: being disconnected for **minutes to hours**, leaving local changes on disk for **days**, while other clients might keep editing the same file on the server.

### Why “just save the whole file” didn’t work

📄 From the source: The intuitive approach is to serialize (convert) the in-memory document into a backup file and write it to disk. Restoring would be “open the backup.”

📄 From the source: In Figma’s context, that approach is not practical:

- 📄 From the source: Figma documents are represented as a tree of layers (nodes), called the **scenegraph**, which is the central data structure.
- 📄 From the source: Users create very large documents. Figma regularly sees files that are **tens of MB compressed**, and **hundreds of MB in memory**.
- 📄 From the source: Serializing the largest files can take **a few seconds**—enough to disqualify an earlier implementation attempt elsewhere in the product.
- 📄 From the source: Autosave performance requirements are higher: even a 10–20× speedup that reduces serialization to **100ms** would still be unacceptable, because Figma runs in the browser where JavaScript and WASM are effectively single-threaded. A regular 100ms pause feels like a stutter.
- 📄 From the source: Shared-memory multithreading would be nice, but browser support is limited and it’s not considered safe/reliable to depend on. Figma often splits expensive work across multiple frames, but doing any kind of concurrent serialization introduces a bigger correctness problem: the user could keep editing while serialization is reading the mutable scenegraph.
- 📄 From the source: An “ideal” fix would be to make serialization read from an immutable scenegraph, but that would require an immense rewrite because the scenegraph is used everywhere. And immutable data structures bring tradeoffs (slower writes, higher memory).

📄 From the source: Product-wise, “save the entire file” is also tricky in a cloud, multiplayer system:

- 📄 From the source: If you restore by replacing the cloud file with the backup, you might overwrite newer edits made by other collaborators.
- 📄 From the source: If you restore by making a copy, that can fail for shared-asset workflows where the original file is the source of truth (shared components in a design system).

### The key idea: save the delta (not the whole document)

📄 From the source: Instead of writing full snapshots, Figma writes **only the changes made since the document went offline** (a “delta”). This delta already exists in their collaborative editing system: it tracks which changes still need to be sent to the server and acknowledged.

📄 From the source: Their “prototypical” offline autosave flow looks like:

- User loads a document
- User goes offline
- User makes edits; edits accumulate in an in-memory **pending changes buffer**
- Pending changes are committed to disk at a regular interval
- Document closes unexpectedly
- User loads the document again
- Pending changes are deserialized and applied on top of the document
- Pending changes are uploaded to the server

📄 From the source: For on-disk storage in a browser, they chose **IndexedDB** because they need potentially large data, stored in smaller chunks (for access performance), and they care about data integrity. IndexedDB provides indices and transactional operations.

📄 From the source: The pending changes are stored as a set of **property changes**, at **per-file, per-node/layer** granularity. This is a deliberate tradeoff:

- More granular storage means overhead per row (metadata, keys, etc.)
- Less granular storage (one blob containing all changes) would force rewriting the whole blob every time any change occurs
- Per-node storage means writes between commits only touch nodes that actually changed

### Why multiplayer turns autosave into “merging branches”

📄 From the source: If history were linear, reapplying diffs is straightforward—undo/redo is basically that. In a single-user app, you could even constrain things so autosave only deals with linear history (one instance open at a time, force apply/discard autosave immediately).

📄 From the source: But collaborative editors don’t have purely linear history. Even without explicit “branches,” local edits create **implicit transient branches** all the time; they merge quickly when connected. Autosave covers longer disconnections, so your offline changes become a much more obvious branch:

- Your client’s branch: minutes/hours of local changes
- The server’s branch: changes from other clients over the same time window

📄 From the source: That means autosave often needs to **merge** your offline diff on top of the latest document from the server when you come back online.

📄 From the source: Even without other users, a single user can open the same file in multiple tabs, producing multiple sets of pending changes that must be applied sequentially on top of the latest document.

### Handling large merge conflicts: product + technical choices

📄 From the source: Most merges “just work” because Figma’s data structures support concurrent editing. But the multiplayer system assumes conflicts are small and users get immediate visual feedback. With large offline changes, the system may produce a messy merge because it doesn’t understand user intent.

📄 From the source: These large conflicts aren’t common, so rather than building a full conflict-resolution UI, Figma made an optimization/product decision:

- Automatically create a **version history checkpoint** (like a Git commit) **before and after** applying the offline diff
- This lets users revert the merge easily if it went wrong

📄 From the source: A “proper” solution would be a UI to resolve merge conflicts, but representing diffs visually in a 2D design document is still an unsolved industry problem—and likely larger than autosave itself. They intentionally chose product scope so these big projects aren’t interdependent, lowering coordination overhead and letting them validate incrementally.

📄 From the source: They also mitigate via UI in the file browser that prompts users to restore changes. The UI is deliberately prominent so users don’t miss crash recovery, and so it’s clear this is for crash recovery—not long-term local storage (since only diffs are stored). That prominence creates a new requirement: do not show restore prompts unless users “expect” to have lost changes.

### Preventing “stale changes” on disk

📄 From the source: A very common scenario is: tab stays open; client writes pending changes to disk; later the tab reconnects, uploads changes, and then clears those changes from disk. An important invariant is:

📄 From the source: **Changes stored on disk must exactly equal pending changes stored in memory.**

📄 From the source: If disk is missing a change: data loss risk.
📄 From the source: If disk has extra/stale changes: UX confusion and potentially correctness bugs (a stale “set height to 100” could overwrite a newer “set height to 50” if applied later), especially with branching history. Even if reversible via checkpoints, it looks like “Figma lost edits,” which damages trust.

📄 From the source: They found multiple causes of stale changes:

- Asynchrony: on reconnect, the client sends pending changes and waits for server **acknowledgement**. Until ack, closing the tab risks losing unsaved changes, so Figma prevents closing. A change is “stale” as soon as it arrives at the server, but it’s safe to clear from disk only after the client receives the ack. So the document stays “unsaved” until changes are acknowledged and cleared from disk.
- Subtle observer/no-op bug: their implementation tracks changes using a document change **observer**. On reconnect, they reapply local offline changes on top of the latest server document. If a local change matches the server’s latest state, the property setter can no-op and short-circuit before notifying observers. Then the autosave system never learns it should remove that change from disk.

📄 From the source: Their fix was to be conservative: after reconnecting, erase the on-disk changes and **re-serialize all pending changes** (ensuring disk matches memory). IndexedDB can do this in a single transaction.

### The blog’s big lesson: “essential complexity”

📄 From the source: Some autosave complexity is accidental (specific to architecture choices), but many wrinkles are fundamentally due to branching caused by multiplayer. Collaborative editing is a **leaky abstraction**: it introduces asynchronous behavior and transient branches that seep into other features and make them harder.

📄 From the source: This kind of complexity is representative of building reliable collaborative systems at Figma.

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| Autosave | Persisting a user’s edits locally so they can be recovered after crashes or tab closes, especially while offline. |
| Offline mode / disconnected | A state where the client can’t reach the server, so edits can’t be uploaded or acknowledged yet. |
| Flush to server | Sending edits to the backend immediately as they occur, rather than batching for later. |
| Scenegraph | Figma’s core document model, a tree of layers/nodes representing the design. |
| Node / layer | A single element in the scenegraph (shape, group, component instance), identified by an ID. |
| Serialize / serialization | Converting in-memory data structures into bytes (e.g., JSON/binary) for storage or transfer. |
| Snapshot | A complete copy of the document state at a point in time (as opposed to incremental changes). |
| Delta / diff | A representation of changes since a base version (e.g., “node 15 height: 50→100”). |
| Pending changes buffer | In-memory queue/log of local edits not yet fully synced and acknowledged by the server. |
| Acknowledgement (ack) | Server confirmation that it received and accepted a set of changes; used to decide when it’s safe to clear local persistence. |
| IndexedDB | Browser database API designed for large structured data, with transactions and indices. |
| Object store (IndexedDB) | The main storage collection in IndexedDB, roughly like a table keyed by a primary key. |
| Index (IndexedDB) | Secondary lookup structure to query object store entries by a field other than the primary key. |
| Transaction (IndexedDB) | An atomic group of reads/writes that either all commit or all roll back, used here to keep disk state consistent. |
| Data integrity | Ensuring the persisted autosave data isn’t partially written or internally inconsistent after crashes/reloads. |
| Granularity | How small each stored change record is (per-file blob vs per-node property changes). |
| Redundant I/O | Rewriting large amounts of unchanged data when only a small subset changed. |
| Stutter | Noticeable UI pause; in a 60fps UI, anything near 100ms is very visible. |
| Frame budget | Time available per rendering frame (e.g., ~16.7ms at 60fps) before the UI drops frames. |
| JavaScript event loop | The single-threaded execution model where long work blocks UI updates and input handling. |
| WASM (WebAssembly) | Bytecode that runs in the browser; often faster than JS, but still subject to the same main-thread blocking when used there. |
| Shared memory multithreading | Using multiple threads sharing memory (e.g., SharedArrayBuffer) to parallelize work; browser support/security constraints limit reliance. |
| Split across frames | Scheduling heavy work in small chunks spread over multiple animation frames to reduce visible jank. |
| Concurrency (client) | Doing overlapping work (e.g., serialize while user edits), which requires careful consistency management. |
| Immutable data structure | A structure that is never modified in place; updates create a new version, enabling safe concurrent reads. |
| Linear history | A single sequence of edits (like a simple undo/redo chain) with no concurrent branches. |
| Branching history | Concurrent edits form branches that later merge, common in collaborative editors. |
| Transient branch | A short-lived divergence in state during online collaboration that merges quickly; autosave makes it long-lived. |
| Merge | Combining two divergent edit histories (offline edits + server edits) into a single document state. |
| Merge conflict | A merge result that’s technically valid but undesirable (e.g., large-scale clashing edits that produce a messy design). |
| Version history checkpoint | A saved restore point (like a Git commit) created around risky operations so users can revert. |
| Crash recovery | Restoring unsaved work after unexpected termination (tab close, browser crash, power loss). |
| Restore prompt (UX) | UI that asks the user to restore autosaved changes, which must be prominent but not shown incorrectly. |
| Invariant | A condition that must always hold; here, disk-stored changes must match in-memory pending changes. |
| Document change observer | Mechanism that listens to document mutations and records what needs upload/persistence. |
| No-op setter | A property set operation that detects “value unchanged” and exits early without emitting change events. |
| Leaky abstraction | A system boundary that doesn’t fully hide internal complexity; multiplayer introduces branching/asynchrony that affects many features. |
| OT / CRDT (context) | Two common families of algorithms for collaborative editing; this note mentions them only to explain why “branching + merge” exists conceptually, not to claim Figma uses either. |

## TL;DR (5 bullets max)

- **Autosave in a collaborative web app is fundamentally a “branch + merge” problem**, not a “write a file periodically” problem.
- **Full-file snapshots were too slow and too risky** (large documents, main-thread stutter, and potential overwrites in shared cloud files).
- **Figma persisted only deltas**: pending per-node property changes, written to IndexedDB in transactions for integrity.
- **Correctness hinged on a strict invariant**: disk state must match in-memory pending changes, despite async ack and subtle no-op observer cases.
- **Product decisions mattered as much as engineering**: checkpoints and prominent restore UX avoided building a full visual conflict-resolution system.

## 1. Prerequisites — concepts you need first

### Delta logs vs snapshots (incremental persistence)

**What it is:** A snapshot stores the entire state; a delta log stores “changes since base.”  
**Why it matters here:** Autosave needs to persist offline work without blocking the UI by serializing huge documents.  
**How it works (tiny example):** Suppose the base document says `node15.height = 50`. A delta stores `{nodeId: 15, prop: "height", value: 100}`. On restore, load the base doc from server, then apply deltas in order to reconstruct your offline edits.

### Browser main thread and frame budget (why 100ms hurts)

**What it is:** Most JS/WASM execution happens on the browser’s main thread; long tasks block rendering and input.  
**Why it matters here:** Serializing “hundreds of MB in memory” can take seconds; even 100ms causes visible jank in an editor.  
**How it works (tiny example):** At 60fps you get ~16.7ms/frame. A 100ms serialization blocks ~6 frames, so the cursor and canvas “freeze” momentarily.

### IndexedDB transactions (atomicity for crash recovery)

**What it is:** IndexedDB is a browser DB with object stores, indices, and transactions.  
**Why it matters here:** Autosave must not leave half-written deltas on disk after crashes/tab closes.  
**How it works (tiny example):** In one transaction: delete old deltas for `fileId=F1`, then write the new set. If the tab dies mid-transaction, IndexedDB rolls back, avoiding a mixed old/new state.

### Collaborative editing implies branching (even without explicit branches)

**What it is:** When two clients edit concurrently, their changes diverge temporarily and must merge. Systems often use OT or CRDT-like ideas to converge.  
**Why it matters here:** Offline edits create a long-lived divergence: your local “branch” vs the server’s evolving state.  
**How it works (tiny example):** Client A offline sets `color=red` while Client B online sets `color=blue`. When A reconnects, the system must merge these divergent edits into one consistent document.

### Acks and “pending” buffers (when is it safe to delete local state?)

**What it is:** Clients track which edits are not yet durably accepted by the server; the server confirms via acknowledgements.  
**Why it matters here:** Clearing autosave data too early risks data loss; clearing too late risks stale restores and user confusion.  
**How it works (tiny example):** If you upload delta batch #17 and crash before ack, you must keep batch #17 on disk. After ack arrives, it’s safe to remove #17 from disk.

## 2. The problem

### Context and requirements

📄 From the source: Figma is browser-based, cloud-based, and real-time. When online, edits are sent to the server immediately.  
📄 From the source: Offline, edits can’t sync; users risk losing work if the tab/browser/computer dies before reconnect.

So autosave must:

- **Persist offline edits to local disk** so they survive tab/browser crashes.
- **Restore edits reliably** when the user later opens the document again.
- **Upload restored edits safely** to the server without corrupting the shared file.

Non-functional requirements (implied by the post):

- **Performance:** No regular UI stutter (even ~100ms pauses are unacceptable).
- **Correctness:** No data loss and no stale/duplicate restores.
- **Collaboration safety:** Don’t overwrite newer edits made by others while you were offline.
- **User trust/UX:** Only prompt users to restore changes when those changes are real and expected.

### Previous architecture and why it broke

📄 From the source: A naive full-document snapshot approach fails because:

- Documents are huge (tens of MB compressed; hundreds of MB in memory).
- Serialization can take seconds; even 100ms regularly is too janky on the browser main thread.
- A full backup restore can overwrite newer cloud edits; keeping a copy can break “source of truth” workflows.

### Why the new design is needed

📄 From the source: The hard part is not disk persistence alone. The hard part is **autosave + multiplayer**:

- Offline changes are a branch that must be merged onto the latest server version.
- Multi-tab edits create multiple local branches that must apply sequentially.
- Large merges can be messy, and stale local persistence can actively corrupt perceived correctness.

## 3. The solution at a glance

```mermaid
flowchart LR
  U["User edits (online or offline)"] --> C["Client document (scenegraph)"]
  C --> O["Change observer"]
  O --> P["Pending changes buffer (in-memory)"]

  P -->|"periodic commit"| IDB["IndexedDB (per-file, per-node deltas)"]

  subgraph Net["When connected"]
    P -->|"upload pending"| S["Server (source of truth)"]
    S -->|"ack"| ACK["Ack status"]
  end

  subgraph Recover["After crash/tab close"]
    IDB -->|"load deltas"| R["Restore: apply deltas onto latest doc"]
    S -->|"download latest doc"| R
    R --> P
    P -->|"upload"| S
  end

  ACK -->|"safe to clear"| IDB
```

📄 From the source: Instead of saving full snapshots, Figma persists **deltas** (pending changes) to IndexedDB in chunks, keyed by file and node. When a user comes back after being offline or after a crash, the client loads the latest document from the server, applies the locally saved deltas, and then uploads those deltas—while carefully clearing on-disk state only when it’s safe (post-ack) and ensuring the disk state matches the in-memory pending state.

## 4. How it works — step by step

### Running example (we’ll trace this end-to-end)

💭 Assumption / hypothetical: A tiny Figma-like scenegraph:

- `nodeA` (a rectangle): `{fill: "white", height: 50}`
- `nodeB` (text): `{text: "Hello"}`

You open file `F1` online, then go offline for 20 minutes, edit `nodeA` and `nodeB`, then your laptop battery dies. Later you reopen the file while online again.

### Numbered flow (offline autosave + restore)

1. **Load base state**  
   📄 From the source: Client loads the document from the server into the in-memory scenegraph.

2. **Disconnect happens**  
   📄 From the source: The document becomes disconnected from the server (offline).

3. **User edits generate deltas**  
   Example deltas created locally:
   - Set `nodeA.fill = "red"`
   - Set `nodeA.height = 100`
   - Set `nodeB.text = "Hello world"`

4. **Observer records pending changes**  
   📄 From the source: A document change observer tracks what should be uploaded or persisted.  
   The pending buffer might look like:

   | fileId | nodeId | prop | value |
   |---|---|---|---|
   | F1 | nodeA | fill | "red" |
   | F1 | nodeA | height | 100 |
   | F1 | nodeB | text | "Hello world" |

5. **Periodic commit writes pending changes to disk**  
   📄 From the source: The buffer is committed to disk on an interval.  
   📄 From the source: They store per-node property changes so they only write what changed between commits.

6. **Crash/tab close**  
   📄 From the source: The document closes unexpectedly.

7. **Reopen later: restore pending changes**  
   📄 From the source: On reopening the document, the client:
   - downloads the latest document from the server
   - loads pending changes from IndexedDB
   - applies them on top of the downloaded base state

8. **Upload restored changes, then clear safely**  
   📄 From the source: Pending changes are uploaded to the server and only cleared from disk once acknowledged.  
   📄 From the source: After reconnect, they may erase and re-serialize pending changes in one IndexedDB transaction to avoid subtle stale-disk bugs.

### Sequence diagram (including ack + disk clearing)

```mermaid
sequenceDiagram
  participant User as User
  participant Client as Figma client
  participant DB as IndexedDB
  participant Server as Figma server

  User->>Client: Edit while offline
  Client->>Client: Append deltas to pending buffer
  Client->>DB: Transaction, write per-node deltas

  User->>Client: Tab closes or crashes

  User->>Client: Reopen document later
  Client->>Server: Download latest document
  Server-->>Client: Latest document state
  Client->>DB: Read saved deltas
  DB-->>Client: Deltas
  Client->>Client: Apply deltas on top of latest doc
  Client->>Server: Upload deltas
  Server-->>Client: Ack uploaded deltas
  Client->>DB: Clear acknowledged deltas (transaction)
```

## 5. Deep dive — internals

### 5.1 Why snapshotting is a trap in browser-based collaborative apps

In simple terms: **Snapshotting a huge mutable document on the main thread causes jank, and snapshot restore can clobber newer collaborative edits.**

📄 From the source: Figma sees files tens of MB compressed and hundreds of MB in memory; serialization can take seconds, and even 100ms stutters are unacceptable in a single-threaded browser runtime.

#### Worked performance intuition (using the blog’s numbers)

| Item | Value |
|---|---|
| Largest files (compressed) | 📄 “tens of megabytes” |
| Largest files (in memory) | 📄 “hundreds of megabytes” |
| Serialization time | 📄 “a few seconds” |
| Hypothetical optimized serialization | 📄 “10–20×” faster → “100ms” |

🧠 Engineering knowledge: Even if you could chunk serialization across frames, you now have a consistency problem: you are reading from a structure the user keeps mutating.

#### Consistency sketch (mutable reads vs edits)

```
Time →

Serialize thread:   read nodeA ---- read nodeB ---- read nodeC
User edits:                 edit nodeB  edit nodeC

Result: your snapshot can contain a mix of "before" and "after" states unless you add
locking/versioning/immutability.
```

📄 From the source: Making the scenegraph immutable would simplify this, but would require large rewrites and introduces write/memory tradeoffs.

### 5.2 The delta model: “pending changes” as the unit of persistence

In simple terms: **Persist the same change log you already need for server sync, instead of serializing the entire scenegraph.**

📄 From the source: Figma already maintains a delta of changes that need to be sent to and acknowledged by the server. Autosave writes this delta to disk and later replays it.

#### A concrete representation (per-node property changes)

📄 From the source: Pending changes are stored “per-file, per-node/layer” as property changes.

💭 Assumption / hypothetical: A normalized key design:

- Primary key: `(fileId, nodeId, propName)`
- Value: `{value, lastUpdatedAt, clientTabId}` (the last two are optional fields you might track)

This yields efficient writes when only some nodes change between commits.

#### Granularity tradeoff table (from the blog’s reasoning)

| Option | What you store | Pros | Cons |
|---|---|---|---|
| Single blob per file | One object containing all pending changes | Simple, few rows | Every small edit rewrites the whole blob (redundant I/O) |
| Per-node (chosen) | Property changes grouped by node | Only write nodes that changed between commits | More per-row overhead (keys/metadata) |
| Per-operation log | Append each edit operation | Great write pattern (append) | Requires compaction/GC; restore replays long logs |

📄 From the source: Figma chose per-node property changes to balance overhead vs redundant writes.

### 5.3 IndexedDB schema and transactional writes (durability and integrity)

In simple terms: **Use IndexedDB because it supports large data, chunked access, and transactions to avoid partial autosave state.**

📄 From the source: They chose IndexedDB for large data, chunking for access performance, and integrity, citing indices and transactions.

#### One plausible schema (illustrative)

💭 Assumption / hypothetical: Two object stores:

- `pendingByNode`
  - key: `(fileId, nodeId)`
  - value: `{ props: {fill:"red", height:100}, updatedAt }`
  - index: `fileId` (to fetch all nodes for a file)
- `meta`
  - key: `fileId`
  - value: `{ lastCommitAt, baseServerVersion }`

🧠 Engineering knowledge: A design like this lets you:

- Read “all pending changes for file F1” quickly via an index
- Write updates atomically via a transaction
- Clear the file’s pending changes quickly (delete by `fileId` index scan, or maintain explicit key sets)

#### Transaction flow (erase + rewrite to maintain the invariant)

📄 From the source: After reconnect, they found it safer to erase and re-serialize all pending changes in a single transaction.

```mermaid
flowchart TD
  A["Begin IndexedDB transaction"] --> B["Delete all rows for fileId=F1"]
  B --> C["Write current in-memory pending changes for F1"]
  C --> D["Commit transaction"]
  D --> E["Invariant holds: disk == memory"]
```

### 5.4 Autosave in multiplayer is branch-and-merge, not linear replay

In simple terms: **Offline edits are a branch that must merge onto a server state that may have moved on.**

📄 From the source: In online collaboration, transient branches merge quickly; offline makes the branch long-lived (minutes/hours, possibly days on disk). Other clients may have produced many changes on the server meanwhile.

#### Branch picture (recreated from the text’s description)

```mermaid
flowchart LR
  B0["Base (time you went offline)"] --> L1["Local offline edits (delta)"]
  B0 --> S1["Server edits from other clients"]
  S1 --> S2["More server edits"]
  L1 --> M["Merge: apply local delta on latest server doc"]
  S2 --> M
```

🧠 Engineering knowledge: Even if your delta is “property sets,” applying them on a new base can overwrite newer values unless your collaboration model has a well-defined resolution strategy. The blog doesn’t specify Figma’s exact algorithm, so treat this as a conceptual model:

- Some systems resolve by ordering edits by timestamps or server sequence numbers
- Some use OT/CRDT-style convergence rules
- Many also use “last write wins” for particular property fields

The key point from the blog: autosave creates merges that are larger and more subtle than the “small conflict while both users are online” case.

### 5.5 Multi-tab edits: sequentially applying multiple local branches

In simple terms: **Even one user can fork history by editing the same file in multiple tabs, producing multiple pending buffers that must apply in a deterministic order.**

📄 From the source: Multiple tabs can create multiple sets of changes; these must be applied sequentially on top of the latest doc.

💭 Assumption / hypothetical: You can think of each tab’s offline delta as its own branch. A safe restore flow is:

1. Load latest server doc
2. Apply tab A’s pending changes
3. Apply tab B’s pending changes
4. Upload in the same order (or rebase later tabs on the state after earlier deltas)

#### Ordering table (illustrative)

| Delta source | Example | Why order matters |
|---|---|---|
| Tab A | `nodeA.height = 100` | Creates base for later changes |
| Tab B | `nodeA.height = 50` | If applied later, it overwrites Tab A |

🧠 Engineering knowledge: Without a clear ordering rule (e.g., per-tab logical clock or “most recent base version”), restore can become nondeterministic.

### 5.6 Large merge conflicts and “checkpointing” as a pragmatic product tool

In simple terms: **When automatic merge might produce a mess, make it reversible with checkpoints instead of trying to perfectly resolve intent.**

📄 From the source: Figma’s multiplayer system is designed for small conflicts with immediate feedback, not huge offline merges. It “does not understand user intent,” so large-scale merges can be messy.

📄 From the source: Their mitigation: automatically create version history checkpoints before and after applying the diff, so users can revert the merge.

#### Checkpoint flow (recreated)

```mermaid
sequenceDiagram
  participant Client as Client
  participant Hist as Version history
  participant Doc as Document

  Client->>Hist: Create checkpoint "Before autosave restore"
  Client->>Doc: Apply autosave delta (merge)
  Client->>Hist: Create checkpoint "After autosave restore"
```

📄 From the source: They intentionally didn’t block autosave on building a full visual conflict-resolution UI because that’s a larger, still-unsolved problem for 2D documents; decoupling lowers coordination overhead and lets each project ship independently.

### 5.7 The “stale changes” problem: keeping disk and memory exactly aligned

In simple terms: **Autosave only works if the on-disk deltas are exactly the same as the in-memory pending deltas—no missing entries and no extras.**

📄 From the source: This invariant is central. Missing changes risk data loss; extra/stale changes risk incorrect restores and user distrust.

#### Why stale is worse than redundant (small example)

Suppose the true latest state (already on server) is `node15.height = 50`, but disk still has an old delta `node15.height = 100`.

- If the user later restores autosave, applying the stale delta sets height back to 100.
- To the user, this looks like “Figma lost recent edits,” even if a checkpoint allows reverting.

#### Two root causes the blog highlights

1. **Async ack timing**  
   📄 From the source: A change becomes stale as soon as the server receives it, but you can only safely clear it from disk after the client receives ack. So “unsaved” spans: upload → wait for ack → clear disk.

2. **Observer not firing due to no-op setters**  
   📄 From the source: On reconnect, local changes are reapplied on top of latest server doc. If a local change matches server state, the setter no-ops and short-circuits before observers run. Then autosave isn’t notified to clear that change from disk.

#### Conservative fix: erase-and-rewrite (transactionally)

📄 From the source: Their fix is to erase what’s on disk and re-serialize all pending changes after reconnect, in one IndexedDB transaction.

```mermaid
flowchart LR
  R["Reconnect"] --> D["Download latest doc"]
  D --> A["Apply local deltas in memory"]
  A --> T["Txn: delete disk deltas, rewrite from memory"]
  T --> U["Upload pending changes"]
```

🧠 Engineering knowledge: This is a classic “make the persisted state a deterministic function of in-memory state” strategy. It trades extra I/O at reconnect time for much stronger correctness guarantees.

### 5.8 “Essential complexity”: multiplayer makes many features harder

In simple terms: **You can simplify some implementation details, but you can’t remove the fundamental branching/asynchrony that collaboration introduces.**

📄 From the source: The blog distinguishes accidental complexity (specific architecture wrinkles) from essential complexity caused by multiplayer’s branching model. Multiplayer isn’t a sealed black box; it leaks into other features.

🧠 Engineering knowledge: A helpful mental model is that in collaborative apps, “the truth” is distributed:

- The client needs to be responsive and keep local intent
- The server is the coordination point for shared state
- The network introduces delay and partitions (offline)

#### Concrete “leaky abstraction” examples (how multiplayer shows up in autosave)

| Multiplayer reality | What it forces autosave to handle | Tiny example |
|---|---|---|
| Branching is normal | Restore is a merge, not a replay | Your offline delta must apply on top of a newer server document |
| Delivery is asynchronous | “Safe to delete” needs ack, not “sent” | Upload succeeds server-side, but client crashes before ack arrives |
| Multiple writers exist | You can’t assume one instance per file | Same user edits in two tabs and both accumulate pending deltas |
| Intent is ambiguous | Automatic merge can be “correct” but undesirable | Two large edits collide and the result looks messy to a designer |

Autosave is where all three collide: local durability, distributed convergence, and UX expectations.

## 6. Scaling & performance math

### Why snapshot autosave doesn’t fit a 60fps editor

📄 From the source: Serializing the largest files takes “a few seconds,” and even if improved 10–20× to “100ms,” it’s still unacceptable.

🧠 Engineering knowledge: Put those numbers against frame budgets:

- At 60fps, per-frame budget ≈ \(16.7\text{ms}\).
- A 100ms pause blocks ≈ \(100 / 16.7 \approx 6\) frames.
- If autosave runs, say, every 5 seconds (💭 hypothetical), that means a visible freeze every 5 seconds—unacceptable in an interactive editor.

### Delta persistence write amplification (why per-node granularity helps)

💭 Assumption / hypothetical: Suppose:

- You edit ~50 nodes over a minute offline.
- Each node has ~3 properties changed on average.
- Each stored property change row costs ~150 bytes (key + metadata + value).

Then stored autosave size ≈ \(50 \times 3 \times 150 = 22{,}500\) bytes (~22KB).  
Even if that estimate is off by 10×, it’s still small compared to tens of MB snapshots.

📄 From the source: The real scaling benefit they emphasize is I/O pattern:

- Per-node storage avoids rewriting the whole pending-change set on every small edit.
- IndexedDB lets you store many small chunks and update them transactionally.

### 10× and 100× scale considerations

🧠 Engineering knowledge:

- **10× larger documents:** Snapshot cost grows with full document size; delta cost grows with how many nodes you actually touched while offline. Offline edits are usually sparse relative to entire file size, so delta approach scales better.
- **100× longer offline windows:** Pending deltas can grow large over days. Systems often need compaction (e.g., coalesce multiple “set prop” updates into the last value per prop) to keep restore time bounded. Figma’s per-node property model naturally supports overwriting older property values with the latest.
- **More concurrent editors/tabs:** Merge complexity increases; checkpointing and conservative resync become even more valuable to preserve user trust.

## 7. Design decisions & alternatives

### Snapshot vs delta autosave (the central tradeoff)

| Approach | How it works | Why you’d choose it | Why it hurts here |
|---|---|---|---|
| Full snapshot | Serialize entire scenegraph to disk periodically | Simple restore story; independent of collaboration model | 📄 Too slow/janky for huge docs on browser main thread; restore can overwrite newer cloud edits |
| Delta (chosen) | Persist pending changes since disconnect; replay/merge later | Fast incremental writes; aligns with collaboration sync model | Requires careful invariant management, merge semantics, and stale-change prevention |

### Local persistence API choices (browser)

📄 From the source: They needed large storage, chunking, and integrity; they chose IndexedDB for indices + transactions.

| API | Pros | Cons (in this context) |
|---|---|---|
| IndexedDB | Large storage, structured records, indices, transactions | More complex programming model |
| localStorage | Simple | Synchronous (blocks), small limits, no transactions, poor for large data |
| Cache Storage (Service Worker) | Good for request/response caching | Not a general structured DB for arbitrary deltas |
| File System Access API | More “real file” semantics | Not consistently available / permission UX; collaboration semantics still hard |

### Handling merge conflicts: “resolve intent” vs “make it reversible”

📄 From the source: Visual diff/merge for 2D documents is unsolved and may be bigger than autosave.

| Option | Pros | Cons |
|---|---|---|
| Build conflict-resolution UI | Could handle rare messy merges more cleanly | Large project; hard UX; blocks shipping |
| Checkpoints before/after merge (chosen) | Fast to ship; makes rare bad merges reversible | Doesn’t prevent messy merges; relies on users noticing/reverting |

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| Client crashes while offline before disk commit | No disk rows for recent edits | Data loss for the last interval | None, work is gone | Commit deltas frequently; keep commits small |
| Client crashes mid-disk write | Corrupted/partial autosave state | Restore may fail or apply inconsistent deltas | Roll back transaction; fall back to last committed state | 📄 Use IndexedDB transactions for atomic updates |
| Disk has stale deltas after reconnect | Restore prompt appears unexpectedly; may overwrite newer values | User confusion; perceived “lost edits” | Revert using checkpoints | 📄 Keep invariant disk==memory; conservative erase+rewrite on reconnect |
| Ack never arrives (network flakiness) | Pending buffer never becomes “safe to clear” | Disk fills; tab “unsaved” longer | Retry upload; keep deltas on disk | Timeouts; idempotent retry; backoff |
| Two tabs produce deltas with incompatible ordering | Non-deterministic restore results | Incorrect final document state | Manual revert; checkpoints | Deterministic ordering rule; rebase later tab deltas |
| Large offline merge produces messy document | User sees unexpected state | Loss of trust; extra work | 📄 Use version history checkpoints to revert | Better UX prompts; educate “crash recovery” intent |
| IndexedDB quota exceeded (very long offline) | Write fails; errors from DB | Autosave stops persisting; data loss risk | Prompt user; reduce stored deltas | Compaction; store only latest per property; warn earlier |
| Restore applies deltas to wrong base version | Merge semantic mismatch | Incorrect final state | Revert and retry with correct base | Track base server version in metadata; re-download before apply |

## 9. Critical evaluation

### Strengths

- **Aligns persistence with sync model:** Using the pending-change delta avoids duplicate representations.
- **Performance-aware:** Avoids main-thread snapshot serialization for huge docs.
- **Correctness-first on reconnect:** Conservative erase-and-rewrite is a robust way to re-establish invariants.
- **Pragmatic product mitigation:** Checkpoints reduce the blast radius of rare bad merges without blocking shipping.

### Weaknesses / hidden assumptions

- **Merge semantics are still the core risk:** The post doesn’t specify the exact merge rules; any ambiguity here can surface as “lost edits.”
- **Long offline windows may need compaction/GC:** Per-node property changes help, but extreme cases (days offline, many changes) can still grow large.
- **Reliance on IndexedDB behavior across browsers:** Different browsers have different quota policies and performance characteristics (🧠 general risk).
- **UX trust is fragile:** Because the restore prompt is prominent, any stale delta bug becomes highly visible.

### Improvements (hypothetical, not from the source)

💭 Assumption / hypothetical:

- Add explicit “base version” metadata: persist the server version/hash at disconnect time to reason about how far the server advanced.
- Implement delta compaction: keep only the latest value per (node, prop) and optionally store “delete/tombstone” markers.
- Add telemetry: measure “stale restore prompt rate,” “restore success rate,” and “merge revert rate” to catch regressions early.

## 10. Interview angle (Staff / Principal)

### How to present this design in an interview

Explain autosave as an intersection of:

- **Local durability** (disk writes must survive crashes)
- **Distributed consistency** (offline edits are a branch that merges with server edits)
- **Interactive performance** (no main-thread jank)
- **User trust/UX** (restore prompts must be correct and reversible)

Then walk through the delta + IndexedDB + ack invariant + checkpoint mitigation.

### Follow-up questions (with model answers)

**Q1: Why not just snapshot the document every N seconds?**  
**Answer:** 📄 The source says Figma documents can be huge; serialization can take seconds, and even ~100ms is unacceptable in a single-threaded browser. Also, snapshot restore can overwrite newer cloud edits in multiplayer.

**Q2: What’s the key correctness invariant for delta autosave?**  
**Answer:** 📄 Disk-stored deltas must exactly equal in-memory pending deltas. Missing entries risk data loss; extra/stale entries risk incorrect restores and user confusion.

**Q3: Why does collaboration turn autosave into a merge problem?**  
**Answer:** 📄 Offline edits are effectively a long-lived branch; meanwhile the server keeps receiving edits from other clients. On reconnect you must merge your offline diff onto the latest server document.

**Q4: How do you prevent partial/corrupt autosave state if the tab crashes mid-write?**  
**Answer:** 📄 Use transactional persistence (IndexedDB transactions) so commits are atomic, and on reconnect prefer conservative recomputation (erase+rewrite) to restore invariants.

**Q5: How do you handle rare but severe merge conflicts at scale?**  
**Answer:** 📄 Figma uses product + technical mitigation: create version history checkpoints before/after applying the diff so users can revert. A full visual conflict-resolution UI is likely a bigger project.

**Q6: What’s a subtle bug you’d watch for in observer-driven change tracking?**  
**Answer:** 📄 No-op setters can short-circuit and skip observers, causing deltas not to be cleared from disk. A conservative fix is to recompute persisted deltas from authoritative in-memory state.

### Common mistakes

- Treating autosave as purely a storage problem and ignoring merge semantics.
- Clearing disk state on “upload sent” rather than “ack received,” causing data loss.
- Not designing for multi-tab and long offline windows.
- Shipping a prominent restore UX without strong stale-delta protections.

## 11. Key insights & reusable patterns

- **Persist deltas, not snapshots, when snapshots are expensive** and you already need a change log for sync.
- **Make persisted state a deterministic function of in-memory state** (erase+rewrite) when incremental bookkeeping is error-prone.
- **Use transactions to protect invariants** across crashes and reloads.
- **When perfect conflict resolution is too hard, design reversibility** (checkpoints) and scope the UX accordingly.
- **Assume collaboration leaks into everything:** features that seem local often become distributed-systems problems.

## 12. Common misconceptions

- “Autosave is just writing a backup file.”  
  📄 In multiplayer/offline, it’s also merge + conflict + UX trust.

- “If the server has received the changes, you can clear local disk.”  
  📄 The client must wait for ack; otherwise a crash can lose the only proof the server accepted them.

- “Stale deltas are harmless because they no-op.”  
  📄 With branching history, stale deltas can overwrite newer values and create perceived data loss.

- “Observer-based tracking always sees every change.”  
  📄 No-op setters can skip observers; reconnect replay can hide these cases.

## 13. Revision cheat sheet

- **Problem:** offline crash recovery in a real-time collaborative editor.  
- **Why snapshots fail:** huge docs + browser main thread → jank; restore can overwrite newer cloud edits.  
- **Core design:** persist **pending deltas** to IndexedDB transactionally.  
- **Restore:** download latest doc → apply deltas → upload → clear on ack.  
- **Invariant:** disk deltas == in-memory pending deltas.  
- **Hard parts:** branching history + merges; stale deltas; multi-tab ordering; rare large conflicts.  
- **Mitigation:** checkpoints before/after applying autosave diffs.

## 14. Self-test questions

1) Why is “serialize the whole file every N seconds” unacceptable for Figma?  
<details><summary>Answer</summary>
📄 The source says large files serialize in seconds and even 100ms causes main-thread stutter in a browser; autosave needs higher performance than that. Also, snapshot restore can overwrite newer collaborative edits.
</details>

2) What does Figma persist to disk for autosave: snapshots or deltas? Why?  
<details><summary>Answer</summary>
📄 Deltas (pending changes) since disconnect. It avoids expensive serialization and aligns with the collaboration system’s existing pending-change tracking.
</details>

3) Why does autosave require a merge when you come back online?  
<details><summary>Answer</summary>
📄 Offline edits form a branch while the server may have advanced from other clients; autosave applies/merges your diff on top of the latest server document.
</details>

4) What is the key invariant about disk state vs memory state in this design?  
<details><summary>Answer</summary>
📄 Disk-stored node changes must exactly equal in-memory pending node changes. Missing entries risk data loss; extra/stale entries risk incorrect restores and confusing prompts.
</details>

5) Why is it not safe to clear autosave data immediately after uploading to the server?  
<details><summary>Answer</summary>
📄 Because the client needs an acknowledgement. A crash between “upload sent” and “ack received” could otherwise lose changes that weren’t durably accepted.
</details>

6) Describe the no-op setter bug and the conservative fix.  
<details><summary>Answer</summary>
📄 If reconnect replay sets a property to the same value already in the latest server doc, the setter can no-op and skip notifying observers, so the autosave system doesn’t clear that delta from disk. The fix is to erase disk deltas and re-serialize the full pending set after reconnect in one IndexedDB transaction.
</details>

7) How did Figma mitigate rare large merge conflicts without building a full diff UI?  
<details><summary>Answer</summary>
📄 By creating version history checkpoints before and after applying the autosave diff, allowing easy revert if the merge outcome is messy.
</details>

## ✅ Source coverage map

| Source section / point | What it says (1 line) | Where covered in this note |
|---|---|---|
| Title + framing | Expanded autosave supports offline work without losing changes | 📰 intro; §2 |
| Motivation | Online apps flush to server; offline can’t sync; crashes risk data loss | 📰 intro; §2 |
| New behavior | When disconnected, save edits to disk; restore on reload; upload later | 📰 intro; §4 flow |
| Why this is interesting | Complexity comes from interaction with multiplayer | 📰 “why blog”; §2; §5.4; §5.8 |
| Scenegraph | Docs are a tree of layers/nodes; central data structure | 📰 snapshot section; Keywords; §2 |
| Large documents | Tens of MB compressed; hundreds of MB in memory | 📰 snapshot section; §5.1; §6 |
| Serialization cost | Biggest files take a few seconds to serialize | 📰 snapshot section; §5.1; §6 |
| 100ms still bad | Even 10–20× faster (100ms) unacceptable due to stutter | 📰 snapshot section; §6 |
| Browser constraints | JS and WASM are single-threaded for UI; multithreading limited | 📰 snapshot section; Keywords; §1 (frame budget) |
| Chunking work | Splitting across frames is typical, but concurrency introduces correctness issues | 📰 snapshot section; §5.1 |
| Mutable consistency issue | User can edit during serialization; immutable scenegraph would help but costly | 📰 snapshot section; §5.1 |
| Immutable tradeoffs | Immutable structures can slow writes and increase memory | 📰 snapshot section; §5.1 |
| Product overwrite risk | Restoring snapshot can overwrite newer collaborative changes | 📰 product issues; §2; §7 |
| Source-of-truth copy issue | Copying a file can fail for shared-asset source-of-truth workflows | 📰 product issues; §2 |
| Delta approach | Save only changes since offline; apply diff to latest doc | 📰 delta section; §3; §4 |
| Prototypical flow list | Load → offline → pending buffer → commit to disk → crash → restore → upload | 📰 delta section; §4 |
| Storage API choice | Use IndexedDB for large chunked data + integrity (indices + transactions) | 📰 delta section; Keywords; §5.3; §7 |
| Granularity choice | Store per-file, per-node property changes to balance overhead vs redundant I/O | 📰 delta section; §5.2 |
| Beyond linearity intro | Linear replay is easy (undo/redo); single-user could constrain to linear | 📰 beyond linearity; §5.4 |
| Implicit branches | Multiplayer creates transient branches that merge quickly | 📰 beyond linearity; §1 branching prereq; §5.4 |
| Offline makes branches big | Offline minutes-hours, disk days; server may change a lot | 📰 beyond linearity; §5.4 |
| Must merge | Autosave often merges diff on top of latest doc | 📰 beyond linearity; §5.4 |
| Multi-tab case | Same user can edit in multiple tabs; apply changes sequentially | 📰 beyond linearity; §5.5 |
| Large merge conflicts | Multiplayer handles small conflicts, not large offline changes; intent hard | 📰 large conflicts; §5.6 |
| Checkpoint mitigation | Create version history checkpoint before/after applying diff | 📰 large conflicts; §5.6 |
| Conflict UI hard | Visual diff/merge for 2D docs unsolved; could be larger project | 📰 large conflicts; §7; §10 |
| Decouple projects | Product decisions reduced coordination overhead and risk | 📰 large conflicts; §5.6 |
| Restore UI | File browser prompts user to restore; indicates crash recovery intent; prominent | 📰 large conflicts; §2; §8 |
| Stale changes section | Must clear disk after sync; disk must equal memory pending changes | 📰 stale changes; §5.7 |
| Missing change risk | Missing change on disk implies potential data loss | 📰 stale changes; §5.7; §8 |
| Extra/stale risk | Extra change confuses user; stale can overwrite newer change | 📰 stale changes; §5.7; §12 |
| Ack timing | Clear disk only after ack; unsaved until ack and cleared | 📰 stale changes; §1 ack prereq; §5.7 |
| Observer/no-op bug | No-op setter prevents observer; disk not cleared | 📰 stale changes; §5.7; §10 Q6 |
| Conservative fix | Erase disk and re-serialize pending changes in one transaction | 📰 stale changes; §5.3; §5.7 |
| Essential complexity | Multiplayer branching is essential complexity; leaky abstraction affects features | 📰 essential complexity; §5.8; §11 |
| Closing note | Figma has interesting engineering challenges (hiring) | 📰 conclusion; implicit in §5.8 |

## References

- 📄 Figma Blog: Rudi Chen, “Behind the feature: The hidden challenges of autosave” (Oct 27, 2020). (`https://www.figma.com/blog/behind-the-feature-autosave/`)
