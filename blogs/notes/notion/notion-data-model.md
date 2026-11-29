# The data model behind Notion’s flexibility — Explained

> **Source:** [The data model behind Notion's flexibility](https://www.notion.com/blog/data-model-behind-notion) · Notion · Jake Teton-Landis · 2021-05-18  
> **Related sources used:** (none; this note relies on the primary Notion post + general systems knowledge)  
> **Access notes:** Fully accessible via WebFetch.  
> **Reading time:** ~55 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

**Who and what.** Notion is a collaborative document tool, but internally it’s closer to a flexible “information graph” than a file-and-folder editor. The post explains the **data model** that makes Notion feel like you can freely mix paragraphs, lists, pages, and database rows, then drag them around and “Turn into…” other types without losing meaning.

**The core idea: everything is a block.** In Notion, *every unit of information you can see* is a **block**: text, images, list items, a page, even a row in a database. A block is a persisted record with:

1. **`id`**: a randomly generated **UUID v4** that uniquely identifies the block.
2. **`properties`**: a per-block data map, like `title` for text content, or user-defined fields for database rows.
3. **`type`**: how the UI renders the block and how its properties are interpreted.
4. **`content[]`**: an **ordered array of child block IDs** (the downward pointers, used for rendering).
5. **`parent`**: a single upward pointer used only for **permissions**.

**Why “Turn into…” works.** Notion decouples *stored properties* from *rendering*. Changing a block’s `type` does **not** rewrite the block’s properties or children; it only changes how they’re interpreted. Their example: a `to_do` block has a `checked` property. If you transform it into a heading or callout, `checked` is temporarily ignored, but if you turn it back into a `to_do`, it’s still checked.

**Render tree: structure, not just styling.** The `content[]` pointers define the “render tree” (what appears nested under what, and in what order). Different block types render children differently (lists indent them, toggles hide/show them, pages render them on a new page).

**Indentation is structural.** In a word processor, indentation is mostly formatting. In Notion, indenting a block actually **moves its ID** into the `content[]` array of a nearby sibling (if that sibling is allowed to have children), changing the render tree.

**Why permissions need a separate parent pointer.** They *don’t* use `content[]` to compute permission inheritance for two reasons the post calls out:
1. Historically, blocks could be referenced from **multiple `content[]` arrays** (multi-parent), which makes “which permissions apply?” ambiguous (unacceptable for security).
2. Finding ancestors by scanning every block’s `content[]` is inefficient, especially on clients.

So Notion uses `parent` as an explicit upward pointer for permission checks. They note that `parent` and `content[]` largely mirror each other now, aside from edge cases they’re still cleaning up.

**Life of a block: write path from keypress to persistence.** The post traces a simple action: you press Enter in a to-do list to create a new `to_do` block.

1. **Client builds operations**: create the new block record (new UUID, `type="to_do"`, properties like an empty `title` and `checked: [["No"]]`), *and* update the parent block to insert the new block’s ID into its `content[]`.
2. **Client batches operations into a transaction**: because one UI action often changes multiple records.
3. **Client applies locally first**: it updates in-memory state immediately, so the editor updates **within a few milliseconds**.
4. **Client updates local caches**:
   - **`RecordCache`**: an **LRU cache** stored in **SQLite** (native apps) or **IndexedDB** (web-like storage) holding records you’ve accessed.
   - **`TransactionQueue`**: a durable queue (also backed by SQLite/IndexedDB) that stores outbound transactions until the server accepts or rejects them.
5. **Client sends to server**: transactions are serialized to **JSON** and POSTed to **`/saveTransactions`**.

**What the server does (`/saveTransactions`).** Their server-side algorithm is a careful “before/after” validator:

1. Load all involved blocks/parents to get a **“before”** picture in memory.
2. Duplicate that data and apply the operations to produce an **“after”** picture.
3. Validate **permissions** and **data coherency** using both before/after.
4. Commit the created/updated records to the **source-of-truth databases**.
5. Return HTTP success to the client (so it can move to the next queued transaction).
6. Schedule background work like **version history snapshots** and indexing block text for **Quick Find**.
7. Notify **`MessageStore`**, Notion’s real-time updates service, that record versions have changed.

**How real-time collaboration works.** Every client maintains a long-lived **WebSocket** to `MessageStore`. When the client renders a record (block/page/etc.), it **subscribes** to version changes for that record. When `MessageStore` pushes a “version changed” notice:

1. The receiving client compares the version against its local cached version.
2. If outdated, it calls **`syncRecordValues`** with a list of stale record IDs.
3. The server returns fresh record payloads; the client updates its cache and re-renders.

**How reading a page works (`loadPageChunk`).** When you open a page link, the client first tries memory / `RecordCache`. If it’s missing blocks, it calls **`loadPageChunk`**, which walks down the `content[]` tree and returns the blocks plus any dependent records needed to render. They note worst-case cost: a recursive crawl can mean many database trips, so they use multiple caching layers. Once loaded, Notion renders the UI with **React**.

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| **Notion** | A collaborative editor that models content as small linked records (“blocks”) instead of “files/pages as the only unit.” |
| **Data model** | The shape of persisted data and relationships (fields + pointers) that the app uses to store and retrieve information. |
| **Block** | Notion’s smallest unit of meaning: a record representing text, images, list items, pages, database rows, etc. |
| **Atomic (unit of meaning)** | Smallest piece treated as independently movable/editable data, rather than only editing whole documents. |
| **Graph-like** | Records can reference other records by ID (pointers), forming a structure more general than a strict tree. |
| **Record** | Any persisted object in Notion (blocks, users, workspaces, etc.), not just UI text. |
| **UUID v4** | Random 128-bit identifier used as a globally unique ID for blocks. |
| **`id`** | The block’s unique identifier (UUID). |
| **`type`** | The block’s kind (paragraph, to-do, toggle, page, etc.) that determines rendering and interpretation. |
| **`properties`** | Per-block attribute map (e.g., `title` text, database row fields, `checked` status). |
| **`title`** | A common property that stores text content for many block types and page titles. |
| **`checked`** | A `to_do`-specific property indicating completion state, preserved across type transforms. |
| **`content[]`** | Ordered list/array of child block IDs; defines nesting and display order (“downward pointers”). |
| **`parent`** | Single upward pointer used for permissions inheritance and ancestor traversal. |
| **Pointer (upward/downward)** | An ID reference from one record to another; downward pointers list children, upward points to owner/ancestor. |
| **Render tree** | The hierarchy implied by `content[]`, used by the UI to decide what is nested where and in what order. |
| **Indentation is structural** | Indenting in Notion changes the render tree by moving block IDs between `content[]` arrays, not just spacing. |
| **Permissions** | Access control (who can read/edit). Notion uses `parent` to compute inheritance safely and efficiently. |
| **Ancestor traversal** | Walking from a block up through parents to the workspace root, used for permission checks. |
| **Workspace** | The top-level container/root in Notion that ultimately owns pages and blocks for permissions purposes. |
| **Operation (op)** | A small change that creates or updates a single record (e.g., create a block, insert an ID into `content[]`). |
| **Transaction (app-level)** | A batch of operations that should be accepted or rejected together by the server. |
| **Local-first** | UX approach where the client applies edits immediately and syncs to the server asynchronously for low latency. |
| **In-memory state** | The client’s immediate working copy of records used to render the editor instantly. |
| **LRU cache** | Cache eviction policy that keeps recently used items and evicts least-recently-used ones to bound storage. |
| **`RecordCache`** | Notion client component that caches accessed records locally (LRU), backed by SQLite/IndexedDB depending on platform. |
| **SQLite** | Embedded local database used by Notion’s native clients to store cached records and queued transactions. |
| **IndexedDB** | Browser key/value-ish persistent storage used to keep caches/queues durable on web-like platforms. |
| **`TransactionQueue`** | Durable local queue of outbound transactions to retry offline and ensure edits aren’t lost on crashes. |
| **Durable queue** | A queue persisted to disk so enqueued work survives restarts/crashes. |
| **JSON** | Serialization format used to send transactions over HTTP to the server. |
| **`/saveTransactions`** | Notion API endpoint that validates and commits transactions into the source-of-truth databases. |
| **API server** | The backend service that receives requests, validates changes, writes to databases, and triggers background work. |
| **Source-of-truth database** | The authoritative storage for Notion records, as opposed to client caches. |
| **Before/after validation** | Server technique: load “before” state, apply ops to a copy to get “after,” then validate permissions/coherency. |
| **Data coherency** | Internal consistency rules for records (e.g., parent/child pointers make sense, ordering is valid). |
| **HTTP response** | The server’s success/failure reply that tells the client whether a transaction was committed or rejected. |
| **Version history snapshots** | Background work to preserve edit history over time for later viewing/restoration. |
| **Quick Find** | Notion’s search feature; block text is indexed so it can be searched quickly. |
| **`MessageStore`** | Notion’s real-time update service that notifies clients about record version changes. |
| **Real-time updates** | Collaboration mechanism where clients learn quickly about others’ edits via push notifications. |
| **WebSocket** | Long-lived connection used for server→client push (version change notifications). |
| **Subscription** | A client registering interest in updates for specific record IDs so it can get version notifications. |
| **Record version** | A monotonic or comparable marker indicating whether a cached record is up to date. |
| **`syncRecordValues`** | API call clients use after a version notice to fetch the latest record payloads for stale IDs. |
| **`loadPageChunk`** | API method that walks a page’s `content[]` tree and returns blocks plus dependent records needed to render. |
| **Recursive crawl** | Fetching a tree/graph by repeatedly following pointers; can be expensive without batching/caching. |
| **Caching layers** | Multiple caches (in-memory, local persistent cache, server-side caches) used to reduce database load/latency. |
| **React** | Frontend UI library Notion uses to render pages once block data is loaded in memory. |

## TL;DR (5 bullets max)

- 📄 Notion’s smallest “unit of meaning” is a **block**: everything (text, lists, images, database rows, pages) is represented as a block with `id`, `type`, and `properties`.
- 📄 Two pointers define structure: **downward `content[]`** (ordered children for rendering) and **upward `parent`** (used for permissions and ancestor traversal).
- 📄 Edits are expressed as small **operations**; the client batches them into **transactions**, applies them locally first, then persists them by POSTing to `/saveTransactions`.
- 📄 Clients cache records locally (`RecordCache`) and durably queue outgoing transactions (`TransactionQueue`) for offline/retry; real-time collaboration uses WebSocket subscriptions to `MessageStore`.
- 🧠 The design is basically: **graph-like record store + optimistic, versioned transactions + subscription-based invalidation**, which enables flexible structure *and* fast UI.

## 1. Prerequisites — concepts you need first

- **Record / entity**: a persisted object (block, user, workspace, …). In Notion terminology, these are “records.” (📄)
- **UUID v4**: randomly generated 128-bit identifier; collision probability is negligible for practical purposes. Notion uses UUID v4 for block IDs. (📄)
- **Transaction (app-level)**: a batch of changes that should commit or fail as a unit. Here it’s “a list of operations + server validation + atomic commit,” not necessarily a single SQL `BEGIN/COMMIT` (could map to one, could not). (📄 + 🧠)
- **WebSocket**: a long-lived TCP connection that supports server→client push, used for real-time updates. (📄)
- **LRU cache**: eviction policy that removes the least-recently-used items to keep storage bounded. Notion uses an LRU record cache in apps. (📄)

## 2. The problem

- **Context and requirements**
  - 📄 Users expect to freely mix content types: paragraphs next to databases, nested toggles, pages inside pages, etc.
  - 📄 Users also expect **fast transforms** (“Turn into…”) without losing intent and strong collaboration semantics.
  - 📄 Sharing requires **unambiguous permissions** inheritance.

- **Why “page-as-atom” breaks**
  - 📄 Many editors treat **pages/files** as the smallest unit, which makes structure rigid: you can’t easily “pick up” a row, list item, or callout and treat it as first-class data everywhere.
  - 🧠 Collaboration becomes harder when the unit is large: you want smaller diffs/ops, smaller conflict domains, and partial loading.

- **Key system constraints**
  - 📄 **Granularity**: edits should be expressible as changes to single records.
  - 📄 **Performance**: editor should reflect changes in milliseconds (local-first).
  - 📄 **Permissions**: must be efficient to evaluate; must not be ambiguous.

## 3. The solution at a glance

```mermaid
flowchart TD
  U["User action (type/drag/indent)"] --> C["Client state + renderer"]
  C --> OPS["Operations (create/update records)"]
  OPS --> TX["Transaction (batched ops)"]

  TX --> RC["RecordCache (LRU)\nSQLite/IndexedDB"]
  TX --> TQ["TransactionQueue\n(SQLite/IndexedDB)"]

  TQ -->|POST| API["API: /saveTransactions"]
  API --> DB["Source-of-truth record store"]
  API --> MS["MessageStore\n(realtime updates)"]

  MS -->|"WebSocket push (version notice)"| OTH["Other clients"]
  OTH -->|GET| SYNC["API: syncRecordValues"]
  SYNC --> RC2["Other client RecordCache"]
  RC2 --> R2["Other client renderer"]
```

One sentence: 📄 Notion models everything as **blocks (records)** connected by **downward content pointers** (render structure) and **upward parent pointers** (permissions), then uses **client-local transactions + server validation + realtime version notifications** to keep many clients consistent.

## 4. How it works — step by step

### Running example: two people editing a shared to-do list

💭 Hypothetical starting state: a page `P` contains a `to_do` block `A` (“Write post”) with three children items.

#### 4.1 Edit path: “press Enter to create a new todo”

1. 📄 **Client constructs a new block record**
   - Generates UUID v4 `B`.
   - Sets `type = "to_do"`.
   - Sets initial properties (`title = ""`, `checked = "No"` in their example).
2. 📄 **Client constructs operations**
   - `create` op for block `B`.
   - `update` op to insert `B` into the parent’s `content[]` at the correct position (so it renders).
3. 📄 **Client batches operations into a transaction**
   - Applies locally immediately (fast UI).
   - Persists transaction in `TransactionQueue` (durable) and updates `RecordCache`.
4. 📄 **Client sends transaction to server**
   - Serializes to JSON.
   - POSTs to `/saveTransactions`.
5. 📄 **Server validates and commits**
   - Loads “before” records (block + parents).
   - Applies ops to an “after” copy.
   - Validates permissions + coherency.
   - Commits changes to DB.
   - Notifies `MessageStore` of new record versions; schedules background work (indexing, version history snapshots).
6. 📄 **Other client gets update**
   - Maintains WebSocket to `MessageStore`.
   - Receives “record version changed” signal.
   - Calls `syncRecordValues` to fetch updated blocks, updates cache, re-renders.

### Sequence diagram

```mermaid
sequenceDiagram
  participant UI as Client UI
  participant TQ as TransactionQueue
  participant API as API (/saveTransactions)
  participant DB as DB (records)
  participant MS as MessageStore (WS)
  participant O as Other client

  UI->>UI: Build ops + apply locally
  UI->>TQ: Persist transaction (durable queue)
  UI->>API: POST /saveTransactions (transaction JSON)
  API->>DB: Load before records
  API->>API: Apply ops to copy (after)
  API->>API: Validate permissions + coherency
  API->>DB: Commit records
  API-->>UI: 200 OK (transaction accepted)
  API->>MS: Notify changed record versions
  MS-->>O: Push version notification (WebSocket)
  O->>API: POST /syncRecordValues (outdated IDs)
  API-->>O: Return updated record values
  O->>O: Update cache + re-render
```

## 5. Deep dive — internals

### 5.1 The block record model

📄 Each block has:

- **ID**: UUID v4.
- **Type**: determines rendering + which properties matter.
- **Properties**: arbitrary per-block map; `title` is common.
- **Content**: ordered list of child block IDs (downward pointers).
- **Parent**: a single block ID (upward pointer) used for permissions.

🧠 A practical storage schema (illustrative) often looks like:

```sql
-- 💭 Hypothetical physical schema
CREATE TABLE blocks (
  id UUID PRIMARY KEY,
  type TEXT NOT NULL,
  properties JSONB NOT NULL,
  content JSONB NOT NULL,          -- ordered array of UUIDs
  parent UUID,                     -- permission lineage
  version BIGINT NOT NULL,
  updated_at TIMESTAMPTZ NOT NULL
);
CREATE INDEX blocks_parent_idx ON blocks(parent);
```

🧠 Why `content[]` is an array instead of “child has parent” only:

- Rendering order matters (lists, toggles, tables, pages).
- Many UI actions are “reorder children,” which is easy if the parent owns the ordering.

### 5.2 “Render tree” vs “permission tree”

📄 Notion calls the downward hierarchy “render tree”: `content[]` defines what is shown and where.

📄 `parent` is used only for permissions because:

1. 📄 Historically, blocks could be referenced from multiple `content[]` arrays (multiple parents), which makes permission inheritance ambiguous.
2. 📄 Computing ancestors by scanning all blocks’ `content[]` on the client is inefficient.

🧠 This is a classic split:

- **Render structure**: optimized for UI composition and ordering.
- **Authority/ownership structure**: optimized for security and ancestry checks.

💭 Edge-case cleanup they mention: parent and content pointers usually mirror each other except some legacy cases.

### 5.3 Type changes (“Turn into”) without losing intent

📄 Changing `type` does not mutate `properties` or `content`; it only changes interpretation/rendering.

🧠 Why this matters for collaboration:

- You can safely replay old operations even if UI type changed.
- You preserve fields that are temporarily “ignored” by some types (e.g., a `checked` flag on non-todo types).

### 5.4 Operations and transactions: the unit of collaboration

📄 Notion expresses UI actions as **operations that create/update a single record**, then batches them into a **transaction**.

🧠 A useful mental model:

- Operation = “patch to one record”
- Transaction = “ordered list of ops that must commit together”

💭 Example transaction payload shape (illustrative, not from the post):

```json
{
  "transactions": [
    {
      "id": "tx-123",
      "ops": [
        {"op": "create", "table": "block", "id": "B", "fields": {"type": "to_do", "properties": {"title": ""}}},
        {"op": "update", "table": "block", "id": "P", "fields": {"content": {"insert_after": "A", "value": "B"}}}
      ]
    }
  ]
}
```

📄 Server-side commit flow (their described algorithm):

1. Load all records involved (“before”).
2. Duplicate “before”, apply operations to get “after”.
3. Validate permissions + coherency using before/after.
4. Commit records to database.
5. Return success; schedule background jobs; notify `MessageStore`.

🧠 This “before/after” pattern is a powerful technique:

- Makes validation deterministic (“what changed?”).
- Enables coherent checks: ordering invariants, parent/content invariants, schema/type invariants.
- Provides a natural hook for generating audit log/version history diffs.

### 5.5 Client caching: `RecordCache` + `TransactionQueue`

📄 On native apps, Notion caches accessed records in an LRU cache “RecordCache” on top of SQLite or IndexedDB.

📄 `TransactionQueue` stores transactions safely in IndexedDB/SQLite until persisted or rejected.

🧠 Why this matters:

- **Local-first latency**: the UI updates immediately even if the network is slow.
- **Offline**: you can keep editing; queue drains when connectivity returns.
- **Retry semantics**: durable queue + idempotency keys (💭 common approach) prevents losing edits on app crash.

### 5.6 Real-time updates: subscription + version invalidation

📄 Each client holds a long-lived WebSocket to `MessageStore`.

📄 When a client renders a record, it subscribes to changes for that record via WS.

📄 After `/saveTransactions`, Notion notifies `MessageStore` of new versions; clients receive version notifications and then call `syncRecordValues` to fetch actual updated data.

🧠 Notion is explicitly using **push invalidation** (small message: “version changed”) + **pull refresh** (fetch updated records).

- Pro: WS messages stay small; avoids overloading realtime service with full payloads.
- Pro: client can batch fetch many outdated records in one `syncRecordValues`.
- Con: adds one extra round trip after notification.

### 5.7 Reading a page: `loadPageChunk`

📄 To open a page, client first tries local data (memory or `RecordCache`).

📄 Missing data is fetched via `loadPageChunk`, which “descends from a starting point down the content tree” and returns blocks plus dependent records required to render.

🧠 Why `loadPageChunk` can be expensive in worst case:

- Deep trees + many dependent records.
- Recursive traversal that may require multiple DB round trips (N+1 pattern) if not carefully batched.

🧠 Typical production mitigations (not stated, but standard):

- Batch fetch blocks by IDs (set-based queries).
- Cache page chunks at multiple layers (CDN/edge, API cache, DB cache).
- Maintain “materialized adjacency” tables for content edges to make traversal cheaper.

## 6. Scaling & performance math

💭 Hypothetical but useful back-of-envelope:

- A “large” page has 5,000 blocks.
- Average block record size (ID + props + content pointers + overhead) is ~1 KB in cache.

Then one page in memory is ~5 MB of block data. Two people on the page means:

- They each subscribe to roughly 5,000 record IDs (could be fewer if subscription is chunked).
- On a burst edit that touches 20 records, `MessageStore` sends 20 version notifications to each subscriber.

🧠 Bottlenecks and how the design addresses them:

- **WS fanout cost**: notifications are small; payload is fetched separately (reduces realtime infra pressure).
- **Client CPU**: local apply is incremental; React re-render scope can be bounded by block-level components (💭 typical).
- **DB load**: `syncRecordValues` lets you batch a list of outdated record IDs into one request rather than N small reads.

At 10× scale (50k blocks/page):

- Local cache footprint becomes material; LRU is essential.
- You need chunked loading (virtualization) and progressive fetch (scroll-based).
  - 📄 Notion hints at this by calling it `loadPageChunk` rather than `loadEntirePage`.

## 7. Design decisions & alternatives

### Blocks + pointers vs “document blob”

| Approach | Pros | Cons | When it wins |
|---|---|---|---|
| 📄 **Block records** | Fine-grained ops; flexible nesting; partial loading; transforms preserve intent | More records, more joins/traversals; permission complexity | Docs with mixed content + collaboration + reuse |
| 🧠 **Single document blob** (e.g., one JSON per page) | Simple storage; simple reads | Large conflict domain; expensive partial updates; harder reuse | Small docs, low collaboration, simple permissions |

### Push payload vs push invalidation

| Strategy | Pros | Cons |
|---|---|
| 📄 Push invalidation + pull (`MessageStore` + `syncRecordValues`) | Small realtime messages; batch pulls; backpressure easier | Extra RTT |
| 🧠 Push full payload | Immediate; fewer requests | WS fanout bandwidth high; large messages; tricky backpressure |

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| Client offline | Network error; queue grows | Local edits not shared | 📄 Drain `TransactionQueue` when back online | Durable queue; show offline indicator |
| `/saveTransactions` rejects tx | 4xx response | Local state diverges | 📄 Mark tx rejected; reconcile UI | Strong server validation + clear error mapping |
| WS disconnect | Heartbeat timeout | Stale realtime updates | Reconnect; resubscribe; resync versions | Exponential backoff; “resync on reconnect” |
| Cache eviction thrash | High memory pressure | Frequent `loadPageChunk` calls | Increase cache; reduce retained records | LRU sizing; chunked rendering |
| Hot record (popular page) | Elevated subscription count | MessageStore fanout load | Load shed; batch notifications | Partition MessageStore; subscription coalescing |

## 9. Critical evaluation

- **Strengths**
  - 📄 Clear separation of concerns: rendering structure (`content`) vs permissions (`parent`).
  - 📄 Local-first UX with durable queue yields strong offline tolerance.
  - 🧠 Version invalidation is a scalable realtime pattern.

- **Weaknesses / hidden assumptions**
  - 📄 They mention historical multi-parent references; cleaning up “edge cases” is hard because it’s data migration + invariants.
  - 🧠 Storing ordered `content[]` as a single array implies larger writes when reordering (though JSON patch/delta storage can mitigate).
  - 🧠 Permission ancestry via `parent` assumes parent pointers stay consistent; repairing corruption requires tooling.

- **Improvements (hypothetical)**
  - 💭 Add a materialized edge table `(parent_id, child_id, position)` to improve queryability and reduce JSON rewrites.
  - 💭 Use server-generated operation IDs for exactly-once tx application across retries (idempotency).

## 10. Interview angle (Staff / Principal)

### How to present this design

Explain the core idea in 30 seconds:

- 📄 “We model everything as small block records. The UI manipulates blocks via operations batched into transactions. Clients apply locally, persist via a server validation pipeline, and use realtime version notifications + pull sync to collaborate. Permissions use a separate parent pointer to be unambiguous and efficient.”

### Follow-up questions with model answers

- **Q: Why not use `content[]` for permissions?**  
  📄 Because blocks may be referenced from multiple parents, making inheritance ambiguous, and ancestor traversal via reverse-searching `content[]` is inefficient; `parent` is an explicit upward pointer for permissions.

- **Q: How do you keep realtime updates scalable?**  
  📄 Push small “version changed” notifications, then pull record payloads in a batched API (`syncRecordValues`). This reduces WS bandwidth and supports backpressure.

- **Q: How do you support offline edits safely?**  
  📄 Persist outgoing transactions in a durable local queue (SQLite/IndexedDB), apply locally, and retry until server confirms acceptance or rejection.

### Common mistakes

- Confusing render tree and permission tree, or assuming they must be identical.
- Not thinking through how to *efficiently* fetch a page tree (`loadPageChunk` worst-case DB trips).
- Assuming realtime must push full payloads.

## 11. Key insights & reusable patterns

- 📄 **Dual-pointer model**: downward pointers for composition; upward pointer for authority/permissions.
- 📄 **Local-first transactions**: apply locally, persist, then sync.
- 🧠 **Push invalidation, pull data** for scalable realtime.
- 🧠 Validate by computing **before/after** states server-side.

## 12. Common misconceptions

- “Indentation is just styling.”  
  📄 In Notion it’s structural: indentation manipulates the render tree (moves blocks between `content[]` arrays).

- “Changing a block type rewrites data.”  
  📄 Notion keeps properties/content and only changes `type` interpretation.

## 13. Revision cheat sheet

- **Block** = `{id, type, properties, content[], parent}`
- **`content[]`** = ordered render children
- **`parent`** = permissions ancestry pointer
- **Client write path** = ops → transaction → apply locally → durable queue → `/saveTransactions`
- **Realtime** = WS (`MessageStore`) sends version notice → `syncRecordValues` pulls payload
- **Read path** = local cache → `loadPageChunk` as needed

## 14. Self-test questions

1) Why does Notion need both `content` and `parent` pointers?  
<details><summary>Answer</summary>
📄 `content` defines render structure but can be multi-parent/ambiguous historically and is inefficient for ancestor traversal. `parent` is an explicit upward pointer used only for permissions so inheritance is unambiguous and checks are efficient.
</details>

2) What does `/saveTransactions` do on the server, at a high level?  
<details><summary>Answer</summary>
📄 Loads “before” records, applies ops to a copy to produce “after”, validates permissions/coherency using both, commits records, returns success, schedules background work, and notifies realtime (`MessageStore`) about changed versions.
</details>

3) Why does MessageStore push “version changed” instead of full record data?  
<details><summary>Answer</summary>
🧠 To keep realtime fanout bandwidth low and let clients batch fetch updated records via `syncRecordValues` (better backpressure and caching behavior).
</details>

## References

- Notion — [The data model behind Notion's flexibility](https://www.notion.com/blog/data-model-behind-notion)

