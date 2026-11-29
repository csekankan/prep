# Unifying Messaging Experiences across LinkedIn — Explained
> **Source:** [Unifying Messaging Experiences across LinkedIn](https://www.linkedin.com/blog/engineering/messaging-notifications/unifying-messaging-experiences-across-linkedin) · LinkedIn · January 26, 2023 · Michele Ursino, Joe Xue
> **Concept:** 13-notifications
> **Related sources used:** none
> **Access notes:** fetched directly (local cache); images not captured, diagrams recreated from text
> **Reading time:** ~45 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

📄 From the source: LinkedIn’s messaging system is “the backbone” for multiple LinkedIn products: the main LinkedIn app (“Flagship”), plus business products like Recruiter and Sales Navigator, and lighter clients like LinkedIn Lite.

📄 From the source: In mid-2020, LinkedIn rebuilt the *backend* messaging platform to support rigorous instant messaging (IM) requirements globally, including threaded conversations delivered in real time (instead of their earlier, asynchronous email-like system).

📄 From the source: Even with a strong backend, *frontend* messaging development across LinkedIn remained hard. Different applications had different UI and data layers, so engineering teams struggled to deliver the same feature set and reliability across apps and devices.

📄 From the source: The hardest part for app teams was client-side data management. Messaging is highly interactive and needs quasi-real-time updates. Client code must be adaptable and fault-tolerant so messages are not lost, delayed, or shown inconsistently.

📄 From the source: LinkedIn’s solution was to package “all messaging capabilities” into an internal **Messenger SDK**. This SDK unifies frontends by providing:

- An **API library** (`messenger-api`) embedded in each host backend service that serves the client (iOS/Android/Web) and exposes a GraphQL schema for messaging.
- **Client data libraries** (`messenger-data`) for iOS, Android, and Web that keep a local “mailbox” representation up to date, including real-time event processing and local storage.

📄 From the source: The key architectural idea on clients is an **Event Driven Data Layer (EDDL)**: keep an up-to-date local view of a mailbox, continuously reconciled from (1) GraphQL queries on demand and (2) a quasi-real-time event stream that pushes updates quickly.

📄 From the source: The SDK’s API library (`messenger-api`) does three jobs:

- **Bridge**: translate client GraphQL requests into backend messaging platform calls.
- **Customize**: allow each host service to customize behavior via in-process callbacks.
- **Decorate**: let other systems fill in extra details (attachments, feed posts, etc.) in the GraphQL response according to the query.

📄 From the source: `messenger-api` also acts as the first reliability gate by validating messaging data coming from other systems (media attachments, feed posts, etc.), catching errors early.

📄 From the source: Host-specific customization is done via callback interfaces, including:

- **Request validation**: enforce permissions or access restrictions on a mailbox or operation.
- **Extension content**: add app-specific message content.
- **Decoration fields**: populate render-model fields differently based on app needs.

📄 From the source: Performance is strong because `messenger-api` is embedded directly inside the host service, and callbacks run **in-process** (no extra RPC hop).

📄 From the source: On the client side (`messenger-data`), LinkedIn built a reactive data layer so UI code is immediately notified when data changes. This enables fast rendering and fast screen updates.

📄 From the source: The client library architecture includes these components:

- **Store**: mailbox data. On mobile it’s persistent (SQLite) across sessions. On web it’s in-memory immutable state managed by Redux actions and state transitions.
- **Mailbox API**: operations like posting messages, starting conversations, reacting to messages.
- **Reactive Adapter**: platform-specific “reactivity” that observes store changes and notifies UI.
- **Realtime Manager**: subscribes/unsubscribes to real-time topics, processes events, updates the store.
- **API Connection Layer**: networking layer that performs GraphQL queries and other REST calls, then writes results into the store.

📄 From the source: This design “divides and conquers” messaging complexity by decoupling UI (rendering, interactions) from data management (sync, recovery, real-time updates).

📄 From the source: Business impact example: **InCareers** (a jobs app for Chinese Mainland-based professionals) launched in August 2022 and built messaging on top of Messenger SDK. LinkedIn reports:

- **40+ developer weeks saved** for InCareers frontend engineers.
- **+16% China sessions** and **+27% China job applies**.
- A much smaller codebase: **~1/8th the lines of code** compared to the legacy app.

📄 From the source: Platform impact: LinkedIn fully migrated flagship apps (iOS, Android, linkedin.com) to Messenger SDK for all messaging.

📄 From the source: Reported benefits include:

- Feature parity across client platforms
- More reactive and modular codebases
- Improved stability/reliability for iOS, Android, and Desktop apps
- Improved developer productivity, with some screens seeing **~10×** fewer lines of code (for example, from **~3,000 LOC** down to “a couple hundred”)

📄 From the source: Next step: add reusable **UI components** on top of the data layer SDK so teams can integrate messaging by “dropping a single high-level component” when little customization is needed.

📄 From the source: Their broader lesson: large orgs with multiple large apps should consider “thin layers” on top of reusable platform libraries, to expose core capabilities consistently up through the UI.

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| Messenger SDK | LinkedIn-internal shared frontend platform for messaging, providing shared API + client data layers across apps and devices. |
| `messenger-api` | LinkedIn-internal API library embedded into a host backend service, exposing GraphQL and bridging to the messaging platform, with customization hooks. |
| `messenger-data` | LinkedIn-internal client data libraries (iOS/Android/Web) that maintain a local mailbox view, including storage, syncing, and real-time updates. |
| Mailbox | A client-side representation of a user’s messaging data set (conversations, messages, metadata) that the SDK keeps in sync with the backend. |
| EDDL (Event Driven Data Layer) | A client data architecture where state is maintained locally and updated by processing events plus on-demand fetches, rather than by rendering directly from network responses. |
| GraphQL | Query language where clients request exactly the fields they need, and a server resolves them, often by calling other services. |
| GraphQL schema | The typed contract that defines GraphQL queries, mutations, and fields that clients can ask for. |
| Decoration | Filling in extra fields for messaging objects (like attachments or embedded feed content) according to the client’s GraphQL query. |
| Render model | A UI-friendly data shape (fields ready for rendering) derived from backend messaging objects plus decorations. |
| Callback interface | A host-provided plug-in point where the SDK calls host code to customize behavior (validation, decorations, extensions). |
| In-process callback | Running the host customization code in the same process as `messenger-api`, avoiding network calls and extra latency. |
| Request validation | Host-specific checks that allow or deny mailbox operations (permissions, access restrictions). |
| Extension content | Host-specific additions to message content, beyond what the core messaging platform provides. |
| Decoration fields | Host-specific ways to compute fields in the render model differently across applications. |
| Quasi-real-time | Near real time in practice, typically by pushing events promptly but not guaranteeing hard real-time bounds. |
| Realtime topics | Named event channels that clients subscribe to, receiving updates for mailbox changes. |
| Realtime Manager | Client component that manages subscriptions, consumes events, and turns them into store updates. |
| Store | The client-side state container for mailbox data, persistent on mobile, in-memory on web. |
| SQLite | Embedded local database used on mobile to persist mailbox state across app sessions. |
| Redux | A JS state manager that applies updates via actions and reducers (pure state transitions). |
| Reactive adapter | Client component that watches store changes and notifies UI observers so rendering updates automatically. |
| API connection layer | Client networking layer that performs GraphQL queries/REST calls and writes results into the store. |
| Threaded conversation | Messaging UI model where messages are grouped into a conversation thread, rather than a flat mailbox list. |
| Fault-tolerant client | A client implementation designed to recover from crashes, connectivity issues, partial syncs, and event loss without corrupting the mailbox view. |
| Feature parity | Delivering the same major user-visible messaging capabilities across platforms (iOS/Android/web). |
| Flagship | LinkedIn-internal name for the primary LinkedIn consumer app experience. |
| Recruiter | LinkedIn product for recruiters and hiring teams, with messaging integrated into recruiting workflows. |
| Sales Navigator | LinkedIn product for sales teams, integrating messaging with sales prospecting workflows. |
| LinkedIn Lite | Lightweight LinkedIn client optimized for constrained devices or networks. |
| InCareers | LinkedIn’s jobs application for Chinese Mainland-based professionals and companies, highlighted as an SDK adopter. |

## TL;DR (5 bullets max)

- **LinkedIn unified messaging across products by building a shared Messenger SDK**, not by forcing every app to reimplement messaging UI + data handling.
- **`messenger-api` embeds into host backend services**, exposes messaging GraphQL, validates external content, and allows in-process customization via callbacks.
- **`messenger-data` implements an event-driven, reactive client data layer**, combining on-demand GraphQL fetches with real-time event streams to keep a local mailbox in sync.
- **The SDK reduced duplicated frontend code dramatically** (in some screens ~3,000 LOC → a couple hundred) and accelerated delivery (weeks instead of months/quarters).
- **A real adopter (InCareers) reported 40+ developer weeks saved** and improved business metrics while keeping a much smaller codebase.

## 1. Prerequisites — concepts you need first

### 1.1 Event-driven state on clients (EDDL)

**What it is:** A client maintains a durable local state (the mailbox), and updates it by *processing events* (realtime updates) plus occasional fetches (GraphQL queries).

**Why it matters here:** The Messenger SDK’s core value is that apps don’t need to hand-roll mailbox syncing and event processing.

**How it works (tiny example):** If the store says `lastSeenEventId=120`, and the server pushes event `121: MessageSent(conv=7, msg=99)`, the client applies it to the local DB and the UI re-renders from the updated store, even if no screen is currently open.

### 1.2 Reactive UI updates (observer-driven rendering)

**What it is:** The UI subscribes to pieces of state. When the state changes, observer callbacks run and the UI updates.

**Why it matters here:** Messaging changes “whenever” (incoming message, read receipt, reaction), so the UI must update immediately without bespoke wiring in each feature.

**How it works (tiny example):** A conversation screen observes `messagesByConversation[7]`. When a new message is inserted, the observer fires and the list component re-renders only that thread.

### 1.3 GraphQL field selection and server-side composition

**What it is:** A client asks for exactly the fields it needs. The server resolves the requested fields, potentially calling multiple subsystems.

**Why it matters here:** `messenger-api` uses GraphQL as the API contract and as a mechanism to “decorate” messages with extra content depending on what the client requested.

**How it works (tiny example):** A client query asks for `message.text` and `message.attachment.previewUrl`. The server resolves the core message, then calls an attachment system only if `attachment` fields were requested.

### 1.4 Real-time publish/subscribe (topics + subscriptions)

**What it is:** The client subscribes to an event channel (“topic”) and receives updates when something changes.

**Why it matters here:** LinkedIn’s client data layer relies on a quasi-real-time stream to keep mailboxes fresh.

**How it works (tiny example):** Subscribe to `topic:mailbox:member=123`. When a message arrives, the backend publishes an event to that topic, and the client consumes it.

### 1.5 Local persistence and restart recovery

**What it is:** Keep mailbox state in a local store that survives app restarts (mobile via SQLite).

**Why it matters here:** If the app crashes or the phone goes offline, you still need an accurate mailbox view and a way to catch up.

**How it works (tiny example):** On startup, load conversations from SQLite, render immediately, then fetch deltas from the server and apply missing events.

## 2. The problem

### Context and requirements

📄 From the source: LinkedIn needed reliable messaging for hundreds of millions of members across many applications (Flagship, Recruiter, Sales Navigator, LinkedIn Lite) and multiple device platforms.

🧠 Engineering knowledge: Messaging clients have unusually strict UX expectations: “my message sent” should be reflected immediately, inbox state should be correct after reconnect, and conflict cases (duplicate delivery, retries) must not produce weird UI artifacts.

### Previous architecture and why it broke (for frontend teams)

📄 From the source: By mid-2020 the backend platform supported modern, real-time, threaded messaging. But frontend teams lacked a shared UI/data layer.

📄 From the source: Developers had to deal with complex client-side mailbox data management (syncing, fault tolerance, real-time updates) in each product and platform separately.

🧠 Engineering knowledge: This “N apps × M platforms” duplication usually leads to:

- Divergent behavior (feature parity gaps, different edge-case handling)
- Inconsistent reliability (one client misses recovery steps another does)
- High maintenance cost (bug fixes must be ported repeatedly)

### Why a new solution was necessary

📄 From the source: LinkedIn wanted *consistent messaging experiences* across apps/devices and higher developer productivity (weeks not quarters for new experiences).

## 3. The solution at a glance

```mermaid
flowchart LR
  subgraph Apps["LinkedIn apps (host products)"]
    F["Flagship (main LinkedIn app)"]
    R["Recruiter"]
    SN["Sales Navigator"]
    L["LinkedIn Lite"]
    IC["InCareers"]
  end

  subgraph Client["Client device"]
    UI["Messaging UI (host app code)"]
    MD["messenger-data (EDDL)"]
    ST["Store (SQLite on mobile, memory+Redux on web)"]
    RT["Realtime manager"]
    RX["Reactive adapter"]
    NET["API connection layer"]
  end

  subgraph HostAPI["Host backend service"]
    MA["messenger-api (GraphQL bridge + validation + callbacks)"]
  end

  MP["Messaging platform (backend)"]
  EXT["Other systems (attachments, feed posts, etc.)"]

  Apps --> UI
  UI --> RX
  RX --> MD
  MD --> ST
  MD --> RT
  MD --> NET
  NET -->|"GraphQL queries + REST"| MA
  RT -->|"subscribe to realtime topics"| MP
  MA --> MP
  MA -->|"decorate + validate"| EXT
```

In one sentence: **LinkedIn standardized messaging by building a shared SDK that owns the “hard parts” (GraphQL API bridging, mailbox synchronization, real-time events, and reactive updates), so each product can focus on product-specific UI and workflow.**

## 4. How it works — step by step

### Running example (we’ll trace this end-to-end)

💭 Assumption / hypothetical: A recruiter using **Recruiter** messages a candidate from the **Flagship** app. The message includes an attachment preview (e.g. a shared post). The candidate is briefly offline, then comes back online on mobile.

### End-to-end flow (numbered)

1. **User action**: Recruiter types a message and taps Send in the host app UI.
2. **Mailbox API call**: The host app calls `messenger-data`’s Mailbox API: `sendMessage(conversationId=7, text="..." , attachment=...)`.
3. **Local optimistic update** (client): `messenger-data` writes a “pending” message row to the **Store** and emits a change notification through the **Reactive Adapter** so the UI updates immediately.
4. **Network write** (client): The **API connection layer** sends a GraphQL mutation to the host backend’s `messenger-api`.
5. **GraphQL bridge + validation** (server): `messenger-api` validates and bridges the request to the backend messaging platform.
6. **Decoration** (server): If the GraphQL query asked for attachment details, `messenger-api` calls relevant external systems to populate those decoration fields.
7. **Ack** (client): The client receives the mutation result and marks the pending message as “sent” in the store.
8. **Realtime fanout** (server → client): The backend publishes an event on a realtime topic so other devices (and the recipient) learn about the new message quickly.
9. **Realtime processing** (recipient client): Recipient’s **Realtime Manager** receives the event, applies it to the store, and the recipient UI updates.
10. **Recovery path** (if offline / missed events): When recipient reconnects, `messenger-data` uses GraphQL fetches to reconcile missed data and restore mailbox correctness.

### Sequence diagram (send + realtime + recovery)

```mermaid
sequenceDiagram
  participant U as User
  participant H as Host app UI
  participant D as messenger-data (EDDL)
  participant S as Store
  participant N as API connection layer
  participant A as messenger-api (GraphQL)
  participant P as Messaging platform
  participant X as External systems (attachments, feed)
  participant RT as Realtime manager

  U->>H: Tap Send
  H->>D: sendMessage(conv=7, text, attachment)
  D->>S: write pending message
  D->>H: notify via reactive adapter
  D->>N: GraphQL mutation
  N->>A: mutation: SendMessage(...)
  A->>A: validate + callbacks (in-process)
  A->>P: create message
  A->>X: decorate fields (if requested)
  A-->>N: mutation result (messageId, state)
  N-->>D: response
  D->>S: mark sent
  P-->>RT: publish realtime event
  RT->>S: apply event
  RT-->>H: notify UI of new message
  Note over RT,H: If offline, D later fetches deltas via GraphQL and reconciles store
```

## 5. Deep dive — internals

### 5.1 `messenger-api`: bridging, customization, and validation

In simple terms: **`messenger-api` turns GraphQL requests into messaging-platform operations, while giving the host service safe plug-in points to enforce permissions and customize message rendering.**

📄 From the source: `messenger-api` is embedded inside the host service, so customizations happen in-process for performance.

#### What “embedded in the host service” buys you

🧠 Engineering knowledge: If the host service had to call a separate “messenger customization service,” every request would add:

- One more RPC hop (latency + failure mode)
- Cross-service versioning and deployment coordination

By embedding `messenger-api` directly, the host service can implement callbacks as plain function calls.

#### Callback interfaces (concrete shape)

💭 Assumption / hypothetical: A host service implements a callback interface like:

| Callback | Input | Output | Purpose |
|---|---|---|---|
| `validateRequest` | member, mailbox, operation | allow/deny | Enforce permissions (e.g. enterprise policy). |
| `extendContent` | message draft | enriched draft | Add app-specific payload into the message model. |
| `decorateFields` | message IDs, requested fields | field values | Populate render model fields (attachments, previews). |

#### First-line reliability checks

📄 From the source: `messenger-api` validates messaging data coming from other systems like attachments and feed posts.

🧠 Engineering knowledge: This reduces “poison data” propagation (bad metadata crashing clients) by sanitizing at the API boundary.

### 5.2 `messenger-data`: the EDDL client libraries

In simple terms: **`messenger-data` keeps a local mailbox correct and fresh by combining a persisted store, a real-time event stream, and on-demand GraphQL fetches.**

📄 From the source: Mobile uses SQLite for a persistent store; web uses in-memory immutable state managed by Redux actions.

#### Two sources of truth, one local view

📄 From the source: The client has two sources of data: GraphQL for complex queries on demand, and a quasi-real-time stream for rapid pushes. The local store is updated asynchronously “as soon as new data becomes available.”

🧠 Engineering knowledge: A practical way to think about it is:

- **Events** give you low-latency updates.
- **Fetches** give you correctness (catch up after gaps, load historical slices, repair).

#### A minimal mailbox schema (illustrative)

💭 Assumption / hypothetical:

| Table / collection | Key | Example fields |
|---|---|---|
| `conversations` | `conversationId` | `lastMessageId`, `unreadCount`, `updatedAt` |
| `messages` | `messageId` | `conversationId`, `senderId`, `text`, `state`, `createdAt` |
| `events` | `eventId` | `type`, `payload`, `appliedAt` |
| `sync_state` | singleton | `lastAppliedEventId`, `lastFullSyncAt` |

This is enough to support: render conversation list, render thread, optimistic sends, and event dedupe.

### 5.3 Store: SQLite (mobile) vs Redux immutable state (web)

In simple terms: **the same conceptual store exists on every platform, but the implementation matches platform constraints: SQLite for durability on mobile, Redux for predictable UI state transitions on web.**

📄 From the source: Mobile stores persist across sessions; web store is in memory as immutable state managed via actions.

```mermaid
flowchart LR
  subgraph Mobile["Mobile store (SQLite)"]
    M1["Write message row (transaction)"] --> M2["Commit to disk"]
    M2 --> M3["Query for UI render"]
  end

  subgraph Web["Web store (Redux immutable state)"]
    W1["Dispatch action"] --> W2["Reducer produces new state"]
    W2 --> W3["Selectors read state for UI render"]
  end

  M3 -->|"same mailbox abstraction"| W3
```

#### Why SQLite on mobile is common for messaging

🧠 Engineering knowledge:

- You want **fast startup**: render inbox from disk immediately.
- You want **offline access**: keep last known mailbox around.
- You want **incremental updates**: write new messages/events transactionally.

#### Why immutable state + Redux on web is common

🧠 Engineering knowledge:

- Many web UIs benefit from “time-travel” debugging and predictable reducers.
- Immutable updates make change detection (for re-render) straightforward.

### 5.4 Reactive Adapter: translating store changes into UI updates

In simple terms: **the reactive adapter watches the store and tells the UI what changed, so app teams don’t wire every edge case by hand.**

📄 From the source: Reactivity differs per platform but relies on observer functions monitoring the store.

#### Worked example: conversation list update

💭 Assumption / hypothetical:

1. Store updates `conversations[7].updatedAt` and `lastMessageId`.
2. Reactive adapter sees those keys changed.
3. Adapter notifies observers: `onConversationListChanged([7])`.
4. UI re-renders only conversation row 7, not the whole mailbox.

### 5.5 Realtime Manager: subscription lifecycle + event application

In simple terms: **the realtime manager keeps your “live mailbox” alive by subscribing to topics, consuming events, and applying them to the store.**

📄 From the source: It subscribes/unsubscribes to realtime topics, listens/processing events, and notifies the store.

```mermaid
flowchart TD
  A["App enters foreground"] --> B["Realtime manager connects"]
  B --> C["Subscribe to mailbox topics"]
  C --> D["Receive event"]
  D --> E["Deduplicate / order check"]
  E --> F["Apply to store transaction"]
  F --> G["Notify reactive adapter"]
  G --> H["UI updates"]
  H --> I["App backgrounded"]
  I --> J["Unsubscribe / disconnect"]
```

🧠 Engineering knowledge: Real-time delivery is rarely perfect on mobile. You usually need:

- Reconnect logic
- Backoff on failures
- A “repair” path that refetches state when gaps are detected

The blog implies this by emphasizing recovery of missing data and minimizing message delay/loss.

### 5.6 API connection layer: GraphQL queries, REST calls, and sync

In simple terms: **the API connection layer fetches whatever the store is missing, then writes the results into the store as state updates.**

📄 From the source: It emits GraphQL queries and other REST calls, retrieves results, and updates the store.

#### Fetch patterns you typically need in messaging

🧠 Engineering knowledge (examples of “complex queries” GraphQL helps with):

- Load conversation list: last message, unread counts, participant list
- Load thread page: messages around an anchor, plus message decorations
- Sync deltas: changes since `lastAppliedEventId` or timestamp

#### Worked example: recovery after offline gap

💭 Assumption / hypothetical:

1. Client reconnects; detects realtime missed events (gap in event IDs).
2. API connection layer issues GraphQL query: “give me mailbox changes since event 120.”
3. Response includes missing messages and new `lastAppliedEventId=130`.
4. Store applies changes; realtime manager resumes from 130.

### 5.7 Why this decouples UI from data management (the “divide and conquer”)

In simple terms: **app teams build UI on top of a stable mailbox interface, while the SDK team owns correctness, reliability, and performance of syncing and event handling.**

📄 From the source: Messaging is complex on both the UI and data sides, and the SDK architecture separates them.

```mermaid
flowchart TD
  subgraph UI["UI layer (host app code)"]
    U1["Screens: inbox, thread, composer"]
    U2["User interactions: send, react, scroll"]
  end

  subgraph SDK["Messenger SDK (shared)"]
    D1["Mailbox API (operations)"]
    D2["EDDL sync + recovery"]
    D3["Realtime processing"]
    D4["Store + reactive adapter"]
  end

  subgraph Backend["Backend systems"]
    B1["messenger-api (GraphQL bridge)"]
    B2["Messaging platform"]
  end

  U1 --> D1
  U2 --> D1
  D1 --> D4
  D2 --> B1
  D3 --> B2
```

#### Worked example: what code moves into the SDK

💭 Assumption / hypothetical:

| Concern | Without SDK (per app) | With Messenger SDK |
|---|---|---|
| Reconnect handling | Each app implements retry/backoff | Centralized in realtime manager |
| Gap repair | Each app invents its own “refresh mailbox” logic | Standard delta sync via API connection layer |
| UI update wiring | Ad hoc callbacks per screen | Reactive adapter with consistent observer model |
| Data validation | Bugs surface as client crashes | First-line checks in `messenger-api` |

🧠 Engineering knowledge: This separation is especially valuable because messaging edge cases (retries, partial sync, reconnects) are:

- Rare in any single dev’s local testing
- Highly correlated with production conditions (bad networks, large mailboxes)

Putting them in one shared library yields compounding reliability gains.

## 6. Scaling & performance math

💭 Assumption / hypothetical: If a peak of 1,000,000 active sessions each receive 0.2 incoming message events/sec on average, then peak incoming events are:

\[
1{,}000{,}000 \times 0.2 = 200{,}000 \text{ events/sec}
\]

Each event typically causes at least one store update plus a UI notification, so the system is sensitive to write amplification and over-rendering on the client.

📄 From the source: LinkedIn’s design reduces overhead by keeping callbacks in-process (`messenger-api`) and using a reactive data layer for fast, incremental UI updates.

### What changes at 10× / 100× scale

🧠 Engineering knowledge:

- At **10× more events**, you need tighter batching and coalescing (merge multiple updates before re-render).
- At **100×**, you typically need topic partitioning, connection multiplexing, and more aggressive delta-sync fallbacks (clients fall back to fetch if realtime becomes too expensive).

## 7. Design decisions & alternatives

### Why a shared SDK (data layer) instead of per-app implementations

| Approach | Pros | Cons | When to choose |
|---|---|---|---|
| Shared Messenger SDK (LinkedIn’s choice) | One place to fix reliability bugs, consistent behavior, faster product development | Requires careful versioning and cross-team coordination | Many apps share a core capability with strict correctness needs |
| Per-app messaging implementations | Local autonomy, tailored UX per app | Duplication, inconsistent edge-case handling, slow rollouts | Small orgs, or apps with truly distinct messaging semantics |

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| Client misses realtime events (offline / reconnect) | Gap in event IDs, or stale timestamps | Inbox/thread out of date | Delta sync via GraphQL, then resume realtime | Store `lastAppliedEventId`, periodic reconciliation |
| Duplicate events after reconnect | Same event ID seen twice | Double-insert messages, wrong unread counts | Idempotent apply, event dedupe table | Event IDs + unique constraints in store |
| Out-of-order delivery | Event arrives before prior update | Temporary inconsistencies | Buffer or refetch range from server | Ordering metadata + reconciliation fetch |
| Bad decoration data (broken attachment payload) | Validation failures at API boundary | Client crash or missing previews | Drop/repair decorations, return safe defaults | `messenger-api` validation as first line of defense |
| Partial write success (mutation ack lost) | Client pending state persists | “Message stuck sending” UX | Retry mutation with idempotency key, reconcile via fetch | Idempotent send + deterministic message IDs |
| Store corruption / migration bugs | DB errors on startup | App can’t load inbox | Rebuild store from server, reset local DB | Schema migrations, checksums, fallback rebuild |
| UI over-rendering on bursts | Frame drops, high CPU | Janky scrolling | Batch notifications, coalesce updates | Reactive adapter optimization, selective observers |

## 9. Critical evaluation

### Strengths

- **Strong separation of concerns**: SDK team owns correctness and reliability; product teams own UI/workflows.
- **In-process customization** in `messenger-api` minimizes latency and reduces failure modes.
- **Two-source design (events + fetch)** is a realistic approach for “live” apps where push delivery isn’t perfect.

### Weaknesses / risks (not stated in the blog)

🧠 Engineering knowledge:

- **SDK versioning risk**: shipping breaking changes across many apps can slow down iteration unless tooling and compatibility policies are strong.
- **Central team bottleneck**: the SDK team can become a gate for feature development if extension points are insufficient.
- **Observability complexity**: debugging cross-layer issues (UI ↔ store ↔ realtime ↔ API ↔ platform) needs excellent tracing and tooling.

## 10. Interview angle (Staff / Principal)

### How to present this design in an interview

Explain it as: “We turned messaging into a platform capability with a shared SDK. The core is an event-driven, reactive client data layer backed by persistent storage and reconciled by GraphQL + realtime events. On the server, we embedded the API bridge in host services to keep customization fast and reliable.”

### Follow-up questions (with model answers)

**Q1: Why do you need both realtime events and GraphQL fetches?**  
Answer: Realtime gives low latency, but mobile networks drop connections and events. Fetch is your correctness path: initial load, pagination, gap repair, and reconciliation. Together they give both freshness and correctness.

**Q2: What does “reactive” buy you beyond convenience?**  
Answer: It centralizes update propagation. Instead of each feature manually updating UI when data changes, the store is the single interface and the UI reacts to it. This prevents entire classes of stale UI bugs.

**Q3: Why embed `messenger-api` in the host service instead of a shared external service?**  
Answer: In-process callbacks remove an RPC hop, reduce tail latency, and avoid adding a new distributed failure mode. It also simplifies auth/permissions because the host service already has context.

**Q4: How would you prevent duplicate message inserts on reconnect?**  
Answer: Make event application idempotent: store event IDs, enforce uniqueness constraints, and for sends use idempotency keys so retried mutations do not create new messages.

### Common mistakes

- Trying to do messaging purely as “API calls + render response” (breaks on real-time + offline needs).
- Treating realtime as perfectly reliable (you still need repair/reconciliation).
- Letting UI directly consume events without a durable store (hard to recover and debug).

## 11. Key insights & reusable patterns

- **Turn a cross-cutting feature into a platform library** when many apps need the same correctness guarantees.
- **Use push for freshness and pull for correctness** in any “live” feature (chat, notifications, feeds).
- **Reactive data layers are reliability tools**, not just UI convenience, because they standardize propagation paths.

## 12. Common misconceptions

- “Realtime means you don’t need sync APIs.” You still need reconciliation after disconnects and for historical data.
- “A shared SDK makes everyone slower.” If extension points are strong and versioning is managed, it usually speeds teams up by removing duplicated correctness work.
- “GraphQL is only for frontend convenience.” Here it also enables controlled decoration/composition and a stable contract across platforms.

## 13. Revision cheat sheet

- **Two SDK halves**: `messenger-api` (server GraphQL bridge + customization + validation) and `messenger-data` (client EDDL + store + realtime + reactive updates).
- **Client components**: Store, Mailbox API, Reactive Adapter, Realtime Manager, API connection layer.
- **Two data sources**: GraphQL fetch (correctness) + realtime stream (freshness).
- **Primary win**: consistent behavior + much less duplicated code (up to ~10× LOC reduction for some screens).

## 14. Self-test questions

<details><summary>1) Why is messaging client state management harder than many other app features?</summary>
Answer: Messaging changes frequently and asynchronously (incoming messages, reactions, read receipts), must work across unreliable networks, and must recover after reconnect or crash without losing or duplicating updates.
</details>

<details><summary>2) What are the two data sources in LinkedIn’s client architecture and why do both matter?</summary>
Answer: GraphQL fetches for on-demand complex queries and correctness/recovery, plus a quasi-real-time event stream for low-latency updates.
</details>

<details><summary>3) What does the Store do on mobile vs web?</summary>
Answer: On mobile it’s a persistent SQLite database across sessions; on web it’s an in-memory immutable state managed by Redux actions and transitions.
</details>

<details><summary>4) What is the purpose of a reactive adapter?</summary>
Answer: It observes store changes and notifies UI code so rendering stays consistent with the latest mailbox state without bespoke wiring.
</details>

<details><summary>5) Give one reason embedding <code>messenger-api</code> in the host service improves reliability.</summary>
Answer: It avoids an extra network hop and extra distributed dependency for callbacks, reducing latency and the number of failure modes on the critical messaging path.
</details>

## ✅ Source coverage map

| Source section / point | What it says (1 line) | Where covered in this note |
|---|---|---|
| Title | Unifying messaging experiences across LinkedIn | H1, throughout |
| Date | January 26, 2023 | Metadata (Source line) |
| Co-authors | Michele Ursino and Joe Xue | Metadata (Source line) |
| Introduction: messaging importance | Opportunities arise from one conversation | 📰 intro paragraphs |
| Introduction: platform evolution | From async email-based to real-time threaded | 📰 “blog in plain English” |
| Introduction: products | Backbone for Flagship, Recruiter, Sales Navigator, Lite | 📰 + Keywords (product definitions) |
| Introduction: problem | No shared UI/data layer, hard frontend dev | §2 The problem |
| Intro: solution | Build internal Messenger SDK unifying codebases | 📰 + §3 diagram |
| Intro: productivity numbers | Up to 10× LOC reduction, 3,000 → a couple hundred | 📰 + TL;DR + §13 |
| Starting point: 2020 backend rebuild | Solid backend platform for IM requirements | 📰 + §2 |
| Starting point: need extend to clients | Manage messaging data on devices + frontend API | 📰 + §2 |
| Starting point: why hard | Interactive, quasi-real-time, fault-tolerant | 📰 + Prereqs |
| Decision | Package messaging into a feature data layer SDK | 📰 + §3 |
| Messenger SDK definition | Collection of libs for iOS/Android/Web/API | 📰 + Keywords |
| Design approach | Two library types: `messenger-api` and `messenger-data` | 📰 + §3 diagram |
| `messenger-api` bridges GraphQL | Bridges client GraphQL to backend platform | 📰 + §5.1 |
| `messenger-api` customizes behavior | Host API customizes request life cycle | 📰 + §5.1 callbacks |
| `messenger-api` decorates data | Other systems populate details per query | 📰 + Prereq GraphQL + §5.1 |
| `messenger-api` validates external data | First line of defense for reliability | 📰 + §5.1 reliability |
| Callback interfaces list | Request validation, extension content, decoration fields | 📰 + §5.1 |
| Performance claim | Embedded library, callbacks in-process | 📰 + §5.1 in-process |
| `messenger-data` goal | Up-to-date mailbox on device, synced with backend | 📰 + §5.2 |
| `messenger-data` goal | Fast rendering and updates | 📰 + Prereq reactive UI |
| Reactive approach | Notify host app immediately on data changes | 📰 + §5.4 |
| Client architecture bullets | Store, Mailbox API, Reactive Adapter, Realtime Manager, API Connection Layer | 📰 + §5 deep dive sections |
| Two data sources | GraphQL + quasi-real-time stream | 📰 + §5.2 |
| Decoupling UI and data | Divide and conquer complexity | 📰 + §5.7 |
| InCareers example | Built on SDK, saved 40+ dev weeks | 📰 business impact |
| InCareers metrics | +16% sessions, +27% job applies, 1/8 LOC | 📰 business impact |
| Conclusions: migration | Flagship apps migrated to Messenger SDK | 📰 platform impact |
| Conclusions: benefits | Feature parity, reactive modular, stability, productivity | 📰 + TL;DR |
| Next challenge | Add reusable UI components, drop-in component | 📰 final paragraphs |
| Broader lesson | Thin layers on reusable platform libraries | 📰 final paragraphs + §11 |
| Acknowledgments | Thanks to partner orgs and Messenger team | 📰 mentions (closing) |

## References

- [Unifying Messaging Experiences across LinkedIn](https://www.linkedin.com/blog/engineering/messaging-notifications/unifying-messaging-experiences-across-linkedin)
