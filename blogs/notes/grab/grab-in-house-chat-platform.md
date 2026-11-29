# How Grab Built an In-house Web Chat Platform — Explained

> **Source:** [How We Built Our In-house Chat Platform for the Web](https://engineering.grab.com/how-we-built-our-in-house-chat-platform-for-the-web) · Grab · 29 Jun 2020
> **Concept:** 13-notifications
> **Related sources used:** none
> **Access notes:** Full source text was provided locally (offline copy). Post images were not captured, so diagrams are recreated from the text.
> **Reading time:** ~55 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

📄 From the source: Grab built an in-house chat platform to connect passengers and drivers during a booking, and also for social sharing (chat with friends and family).

📄 From the source: They focused on **consumer support chat**, replacing a third-party live chat tool they had used for years with their newly developed platform.

📄 From the source: As part of that work, they **extended the chat platform to the web** to integrate with their internal **Customer Support portal** (where support agents handle cases).

📄 From the source: This was the first time Grab introduced chat on the web, and they ran into a key browser-specific problem: **users (especially agents) keep many tabs open**.

📄 From the source: In their mobile apps, most communication happens over **TCP** via a **TCP gateway** that processes incoming messages, authenticates users, and routes messages to the right backend services.

📄 From the source: Their TCP connections were **unicast**: **only one active connection per user** is allowed at any time. This matched their product rule that users can log in from only one device at a time.

📄 From the source: This model breaks on the web. A user can open multiple browser tabs, and each tab creates its own socket connection. Because the server only allows one active connection per user, **older tabs get disconnected** and therefore stop receiving messages.

📄 From the source: Customer Support agents “love their tabs” and keep “a gazillion” open, so disconnecting older tabs would be very disruptive.

📄 From the source: One obvious answer is to change the TCP connection strategy to **multicast** (allow multiple connections per user). But Grab concluded this would be a huge undertaking and could introduce many unknowns.

📄 From the source: Instead, they chose a **hybrid** browser-side approach using two relatively lesser-known browser APIs: **SharedWorker** and **BroadcastChannel**.

📄 From the source: The post then introduces “Basics”:

- 📄 From the source: JavaScript in the browser runs in a **single-threaded** environment.
- 📄 From the source: **Workers** let you run background **OS-level threads** in the browser.
- 📄 From the source: With a **WebWorker**, the main thread and worker thread can exchange messages using `postMessage`.
- 📄 From the source: Important note: `worker.postMessage` is **not** the same as `window.postMessage` (similar-looking name, different mechanism).

📄 From the source: A **SharedWorker** is like a WebWorker, but **shared across browser contexts** (tabs/windows) for the same origin. There is only one instance of the worker running for the domain across tabs.

📄 From the source: SharedWorkers use **MessagePort** to pass messages. When you create a SharedWorker, you must call `mySharedWorker.port.start()` to establish the connection.

📄 From the source: On the worker side, there is an `onconnect` callback for each connecting browser context so the worker can set up per-tab listeners.

📄 From the source: Under the hood, a SharedWorker spawns a **single OS thread per worker script per domain**. Example: if `worker.js` runs in `https://ce.grab.com`, the code inside `worker.js` runs exactly once for that domain.

📄 From the source: One reason Grab picked SharedWorker is that you can have **multiple worker scripts** in the same origin, each managing different functionality.

📄 From the source: The second API is **BroadcastChannel**. Grab needed cross-tab state sync: in a multi-tab environment, users can send messages from any tab and then switch to another tab; the state should stay consistent.

📄 From the source: BroadcastChannel creates a **message bus** that allows passing messages between multiple browser contexts within the same origin.

📄 From the source: Communication via BroadcastChannel is restricted to the **same origin**.

📄 From the source: After introducing these building blocks, Grab describes how their web chat rooms are powered:

- 📄 From the source: They built a **Chat SDK** that abstracts calls to the worker and the underlying transport.
- 📄 From the source: The SDK exposes a small interface: send a message, send a read receipt, subscribe/unsubscribe to events, and close.
- 📄 From the source: The SDK “does all the heavy lifting” to manage the connection to their TCP service and keep information in sync across tabs.

📄 From the source: Implementation outline:

- 📄 From the source: In the SharedWorker, they keep a list of connections (ports) from each browser context.
- 📄 From the source: When a socket event arrives, the worker publishes it only to the **first active connection**.
- 📄 From the source: The SDK in the leader tab listens to the event, processes it, sends an **acknowledgment** back to the server, and then publishes the event to a BroadcastChannel so all tabs can update their UI state.

📄 From the source: With this design, there is **only one connection** between the web app and the TCP service, no matter how many tabs are open.

📄 From the source: They also list caveats:

- 📄 From the source: SharedWorker developer experience is poor: fewer resources, can be confusing.
- 📄 From the source: They had trouble bundling worker code, but a plugin from GoogleChromeLabs helped.
- 📄 From the source: Debugging SharedWorkers is non-obvious. Chrome has a dedicated page: `chrome://inspect/#workers`.
- 📄 From the source: Browser support is not universal. It works in Chrome, Firefox, Opera; Safari and most mobile browsers lack support. This was acceptable because the use case was an internal portal and all users were on Chrome.

📄 From the source: One subtle production hazard is a deploy-time “shared race.” SharedWorker uniqueness is determined by origin + script name. If a user has one tab open before a deploy and another after a deploy, it’s possible to end up with **two different versions** of the same script active.

📄 From the source: Grab built a wrapper over SharedWorker that “cedes control” to the latest connection, ensuring only one version of the worker is active.

📄 From the source: They wrap up by saying they built the web solution as a reusable SDK for internal portals and public-facing websites, for quick integration and a powerful user experience, and hope the post helped readers understand SharedWorker and BroadcastChannel in production.

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| TCP gateway | A Grab backend component that terminates client TCP connections, authenticates, and routes messages to internal services. |
| TCP connection (unicast) | Grab’s “one active connection per user” rule, meaning later connections replace earlier ones. |
| Unicast vs multicast (connections) | “Unicast” here means a single allowed connection per user; “multicast” means allowing multiple simultaneous connections per user (e.g., one per tab/device). |
| Socket connection | A long-lived network connection (TCP/WebSocket-like) used for real-time bidirectional messaging. |
| Browser context | One execution environment such as a tab, window, or iframe, each with its own JS main thread. |
| Main thread | The browser thread that runs most JS and UI work, typically single-threaded per context. |
| Worker | A browser facility to run JS on a background thread, communicating with the main thread via message passing. |
| WebWorker | A dedicated worker instance owned by a single context (one tab creates one worker). |
| SharedWorker | A worker that can be shared across multiple tabs/windows for the same origin, enabling singleton-like background logic. |
| OS-level thread (browser) | An actual system thread that the browser schedules separately from the UI thread, used for worker execution. |
| `postMessage` (worker) | The worker messaging API to send structured messages between main thread and worker thread/ports. |
| `window.postMessage` | A different browser messaging API for cross-window/frame communication; the blog notes it is not the same as `worker.postMessage`. |
| MessagePort | One endpoint of a message channel used by SharedWorkers to communicate with each connected context. |
| `onconnect` (SharedWorker) | A callback fired in the worker when a new browser context connects, allowing the worker to capture that context’s port. |
| BroadcastChannel | A browser API that provides a pub/sub “bus” for same-origin contexts (tabs/windows) to exchange events. |
| Same-origin restriction | Security boundary: BroadcastChannel messages are only delivered to contexts with the same origin (scheme + host + port). |
| Chat SDK | Grab’s client-side library that hides worker + transport complexity and exposes a simple chat interface to the app. |
| Read receipt | A message sent to indicate a user has read a chat message, typically used for UI indicators. |
| ACK (acknowledgment) | A confirmation back to the server that a client received/processed an event, used for reliability and delivery tracking. |
| Leader tab / first connection | The design choice where the SharedWorker forwards inbound socket events only to the first connected tab, which then broadcasts to others. |
| State sync across tabs | Keeping UI state (messages, receipts, unread counts) consistent in multiple tabs via intra-browser messaging. |
| `beforeunload` | A browser event fired when a page is about to unload, used here to disconnect a tab’s port cleanly. |
| Worker bundling | Packaging worker code into a production build pipeline, which can be tricky because workers load scripts separately. |
| SharedWorker inspection | Chrome debugging surface at `chrome://inspect/#workers` for viewing and debugging active SharedWorkers. |
| Deploy-time “shared race” | A scenario where two versions of the same worker script can run concurrently across tabs during a deployment. |
| Wrapper over SharedWorker | Grab’s additional logic to ensure only the newest worker version owns the connection/control. |

## TL;DR (5 bullets max)

- **Grab’s mobile-style “one TCP connection per user” design breaks on the web** because users can open many tabs, causing older tabs to disconnect.
- **Instead of reworking the server-side connection model to multicast**, they used **SharedWorker** to keep one shared connection per origin across tabs.
- **BroadcastChannel keeps all tabs in sync** by distributing incoming events (and outgoing sends) across contexts within the same origin.
- **They used a leader tab pattern**: the SharedWorker forwards inbound socket events to one tab, which ACKs and then broadcasts to others.
- **SharedWorker has real production caveats**: bundling/debugging friction, incomplete browser support, and deploy-time version races.

## 1. Prerequisites — concepts you need first

### 1.1 Unicast vs multicast connections (in this blog)
**What it is:** “Unicast” means the server allows **exactly one** active connection per user. “Multicast” means it allows **many** concurrent connections per user (tabs/devices).
**Why it matters here:** Web users open multiple tabs. Unicast forces the server to drop older tabs.
**How it works (worked example):**
- Tab A connects as user `u123` → server stores active connection = A.
- Tab B connects as `u123` → server replaces active connection = B, disconnects A.
- Result: Tab A UI is “alive” but will never receive new chat events.

### 1.2 Browser concurrency: why workers exist
**What it is:** Each tab’s JS runs mostly on one main thread, so heavy background work or long-lived connection logic can block UI.
**Why it matters here:** Chat needs a long-lived connection and event processing without tying it to a single tab.
**How it works (worked example):** A Worker runs on a separate browser-managed thread. You send it `{type:'PING'}`; it replies `{type:'PONG'}` via message passing rather than shared memory.

### 1.3 WebWorker vs SharedWorker
**What it is:** A WebWorker is owned by one context; a SharedWorker can be shared by many contexts on the same origin.
**Why it matters here:** Grab needs **one shared singleton** for the connection, not one per tab.
**How it works (worked example):**
- With WebWorker: 10 tabs → 10 workers → likely 10 socket connections.
- With SharedWorker: 10 tabs → 1 shared worker → 1 socket connection (worker multiplexes ports).

### 1.4 MessagePort and structured message passing
**What it is:** SharedWorkers communicate with each tab using a `MessagePort` (a per-connection message endpoint).
**Why it matters here:** The SharedWorker must talk to every tab independently (connect/disconnect, send/receive events).
**How it works (worked example):** Each tab has a port. Tab 3 sends `{topic:'NEW_MESSAGE', payload:...}` to the worker. The worker can respond only to Tab 3’s port, or iterate all ports.

### 1.5 BroadcastChannel (same-origin pub/sub)
**What it is:** A browser-provided broadcast bus where all same-origin tabs that open channel `incoming_events` receive posted messages.
**Why it matters here:** Once one tab receives an inbound server event, all other tabs must update state.
**How it works (worked example):** Tab A calls `channel.postMessage({type:'MESSAGE', id:7})` → Tabs B/C/D receive `onmessage` and update UI without any server round-trip.

### 1.6 Acknowledgments (ACKs) and why they exist
**What it is:** A client-to-server confirmation that an event was received (and often processed).
**Why it matters here:** Only one tab should ACK the server for an inbound event, otherwise the server may see duplicates or incorrect delivery state.
**How it works (worked example):** Server sends message `m42`. Leader tab receives it and sends `ACK(m42)`. Other tabs only update UI via BroadcastChannel and do not send ACKs.

## 2. The problem

📄 From the source: Grab’s real-time messaging for passenger/driver apps mostly uses TCP connections via a TCP gateway.

📄 From the source: The gateway authenticates and routes messages to services. The system assumes **one active connection per user**.

📄 From the source: This assumption holds when “one device per user” is enforced, but it fails in web workflows:

- **Functional requirement:** Support agents must keep multiple web tabs open and still receive chat events.
- **Non-functional requirements:** Real-time delivery, consistent state across tabs, minimal disruption to the existing backend, and “works in the supported browser set” (internal portal on Chrome).

📄 From the source: The naïve web approach (each tab opens a socket) violates the unicast constraint:

- Older tabs are disconnected.
- Disconnected tabs silently miss inbound events.
- Agent productivity is impacted because agents expect all their tabs to stay “live.”

📄 From the source: Changing the backend to allow multicast connections was considered, but was deemed a large effort with many unknowns.

## 3. The solution at a glance

In simple terms: **Put one shared network connection behind all tabs** and use **local browser messaging** to keep every tab’s UI state consistent.

```mermaid
flowchart LR
  subgraph BrowserOrigin["Browser (same origin)"]
    T1["Tab 1, support UI"] -->|"MessagePort"| SW["SharedWorker, connection manager"]
    T2["Tab 2, support UI"] -->|"MessagePort"| SW
    T3["Tab 3, support UI"] -->|"MessagePort"| SW

    SW -->|"Inbound events to leader tab only"| L["Leader tab SDK handler"]

    L -->|"Publish event"| BC["BroadcastChannel, incoming_events"]
    BC -->|"Deliver to all tabs"| T1
    BC -->|"Deliver to all tabs"| T2
    BC -->|"Deliver to all tabs"| T3
  end

  SW <-->|"Single socket connection"| GW["TCP gateway, chat service"]
```

📄 From the source: Grab implemented this via a reusable **Chat SDK**.

- 🧠 Engineering knowledge: This is essentially a **client-side fanout** design. Instead of the server maintaining multiple sockets per user, the browser maintains one shared socket and fans out to tabs locally.

## 4. How it works — step by step

### Running example
We’ll trace one inbound message and one outbound message for support agent `agent_17` who has **three tabs** open on the Customer Support portal.

- Tab A: ticket `#9841`
- Tab B: ticket `#9920`
- Tab C: ticket `#10005`

All three tabs need to show the same conversation state for whichever chat room they’re viewing.

### Step-by-step flow (numbered)

1. **Each tab loads the Chat SDK.**
   - The SDK opens a `BroadcastChannel('incoming_events')`.
   - The SDK connects to a `SharedWorker('./worker')` and starts its port.

2. **The SharedWorker keeps a list of connected ports.**
   - When each tab connects, `onconnect` runs and adds the port to `connections`.

3. **Exactly one socket is created.**
   - The first tab to connect asks the worker to `CONNECT`.
   - The worker creates `SocketManager(...)` only if `socket` is not already set.

4. **Inbound event arrives from the server.**
   - The server pushes `{type:'NEW_MESSAGE', id:'m42', room:'ride_55', text:'Driver arrived'}`.
   - The worker forwards the inbound event to only `connections[0]` (the “leader”).

5. **Leader tab processes and ACKs the server.**
   - The leader SDK handler receives the event.
   - It sends `ACK(m42)` back to the worker, which forwards it to the socket.

6. **Leader publishes to all tabs.**
   - The leader posts the event to `BroadcastChannel('incoming_events')`.
   - Tabs A/B/C all receive `onmessage` and update their UI state.

7. **Outbound message from any tab stays in sync.**
   - Suppose Tab B sends “Hello, how can I help?”
   - Tab B posts the send request to the worker (so it goes over the one socket).
   - Tab B also posts the outgoing message to `BroadcastChannel` so Tabs A/C can reflect it immediately in their cached state (e.g., last message preview).

### Sequence diagram

```mermaid
sequenceDiagram
  participant TB as Tab B (SDK)
  participant TA as Tab A (SDK)
  participant TC as Tab C (SDK)
  participant SW as SharedWorker
  participant SRV as Chat backend

  TB->>SW: CONNECT (port registered)
  TA->>SW: CONNECT (port registered)
  TC->>SW: CONNECT (port registered)
  SW->>SRV: Establish single socket

  SRV-->>SW: NEW_MESSAGE m42
  SW-->>TB: Deliver inbound event (leader)
  TB->>SW: ACK m42
  SW->>SRV: ACK m42
  TB-->>TA: BroadcastChannel incoming_events, m42
  TB-->>TC: BroadcastChannel incoming_events, m42

  TA->>SW: Send outbound message
  TA-->>TB: BroadcastChannel outgoing sync
  TA-->>TC: BroadcastChannel outgoing sync
  SW->>SRV: Outbound message over single socket
```

## 5. Deep dive — internals

### 5.1 Why “single socket per origin” fixes the tab problem

In simple terms: **Tabs stop competing** for “the one allowed connection,” because only the SharedWorker owns the real connection.

🧠 Engineering knowledge: If the backend expects one connection per user, the easiest way to keep that invariant is to ensure the browser also creates only one connection per user session.

**What changes compared to the old approach?**

| Approach | Connections with 20 tabs | Failure mode |
|---|---:|---|
| One socket per tab | 20 | Unicast server drops older tabs; tabs miss messages |
| SharedWorker singleton socket | 1 | Requires careful local fanout and leader logic |

### 5.2 WebWorker basics in the blog’s terms

In simple terms: A WebWorker is a background thread you can send messages to and receive messages from.

📄 From the source (adapted):

```js
// main thread
const worker = new WebWorker('./worker.js');
worker.postMessage({ message: 'Ping' });
worker.onMessage((e) => {
  console.log('Message from the worker');
});

// worker.js
onMessage = (e) => {
  console.log(e.message);
  this.postMessage({ message: 'pong' });
};
```

🧠 Engineering knowledge: The key mental model is **no shared mutable state**. You pass structured messages (often cloneable objects) across a boundary.

### 5.3 SharedWorker as a singleton connection manager

In simple terms: SharedWorker lets you run one piece of code once per origin and let every tab talk to it.

📄 From the source: Creating the worker yields a `port` that you must `start()`, then you can `postMessage`.

```js
// main thread (tab)
const mySharedWorker = new SharedWorker('./worker.js');
mySharedWorker.port.start();
mySharedWorker.port.postMessage(message);

// worker.js
onconnect = (e) => {
  const port = e.ports[0];
  port.onmessage = handleEventFromMainThread.bind(port);
};
```

🧠 Engineering knowledge: The worker maintains **one global state** (its JS module state) and a set of `MessagePort`s—one per connecting context. That makes it a natural place to keep a single socket and multiplex requests.

### 5.4 BroadcastChannel as the tab-to-tab sync bus

In simple terms: BroadcastChannel is an in-browser pub/sub system for same-origin tabs.

📄 From the source (adapted):

```js
const channel = new BroadcastChannel('chat_messages');
channel.onmessage = ({ data }) => {
  console.log('Received', data);
};

const sendMessage = (message) => {
  const event = { message, type: 'new_message' };
  send(event);
  channel.postMessage(event);
};

const off = () => channel.close();
```

🧠 Engineering knowledge: This is used for **local fanout**: it’s faster and more reliable (fewer moving pieces) than asking the server to reflect state between tabs.

### 5.5 The Chat SDK interface (what the app sees)

In simple terms: The app calls a tiny SDK surface; everything else (workers, ports, socket management, fanout) is hidden.

📄 From the source:

```ts
export interface IChatSDK {
  sendMessage: (message: ChatMessage) => string;
  sendReadReceipt: (receiptAck: MessageReceiptACK) => void;
  on: (callback: ICallBack) => void;
  off: (topic?: SDKTopics) => void;
  close: () => void;
}
```

🧠 Engineering knowledge: This interface design is intentional: it makes the worker pattern portable and swappable (you could later replace the transport without rewriting app code).

### 5.6 Worker-side connection registry + “leader delivery”

In simple terms: The SharedWorker keeps a list of connected tabs and forwards inbound socket events to only one of them.

📄 From the source (adapted):

```js
let socket;
let instances = 0;
let connections = [];

onconnect = (e) => {
  const port = e.ports[0];
  port.start();
  port.onmessage = handleEventFromMainThread.bind(port);
  connections.push(port);
  instances++;
};

const callback = (topic, payload) => {
  // Publish ONLY to the first connection
  connections[0].postMessage({ topic, payload });
};

const handleEventFromMainThread = (e) => {
  switch (e.data.topic) {
    case 'CONNECT':
      if (!socket) socket = new SocketManager({/*...*/});
      else callback('CONNECTED', '');
      break;
    case 'CLOSE':
      const idx = connections.indexOf(this);
      if (idx != -1 && instances > 0) {
        connections.splice(idx, 1);
        instances--;
      }
      break;
    default:
      socket.sendMessage(e.data);
  }
};
```

🧠 Engineering knowledge: This is a **leader tab** architecture.

- The SharedWorker is the **shared transport**.
- One tab (the first connected) is the **event processor**.
- Other tabs are **replicas** that apply events from BroadcastChannel.

Why send inbound events only to the first connection?

- It avoids multiple tabs racing to ACK the same server event.
- It reduces duplicated local work.

What can go wrong?

- If the leader tab is backgrounded or frozen, it can slow event processing.
- If the leader closes, the worker must ensure `connections[0]` is updated to a new leader.

### 5.7 SDK-side fanout + ACK

In simple terms: One tab gets inbound events from the SharedWorker, ACKs the server, then broadcasts to all tabs.

📄 From the source (adapted):

```js
class GrabChatSDK {
  constructor(config) {
    this.channel = new BroadcastChannel('incoming_events');
    this.channel.onmessage = ({ data }) => {
      // handle events from other tabs
    };

    this.worker = new SharedWorker('./worker', {
      type: 'module',
      name: `${config.appID}-${config.appEnv}`,
      credentials: 'include',
    });

    this.worker.port.start();
    this.worker.port.postMessage({ topic: 'CONNECT', payload: {/*...*/} });
    this.worker.port.onmessage = this._handleIncomingMessage;
    addEventListener('beforeunload', this._disconnect);
  }

  sendMessage(message) {
    worker.postMessage({ topic: 'NEW_MESSAGE', payload: {/*...*/} });
    this.channel.postMessage({/* outgoing sync */});
  }

  _handleIncomingMessage(event) {
    worker.postMessage({ topic: 'ACK', payload: {/*...*/} });
    if (shouldBroadcast(event.type)) this.channel.postMessage(event);
    this.callback(event);
  }

  _disconnect() {
    this.worker.port.postMessage({ topic: 'CLOSE' });
    removeEventListener('beforeunload', this._disconnect);
  }
}
```

🧠 Engineering knowledge: The important invariants are:

- **Single network connection**: only the worker creates the socket.
- **Single ACK source**: only the leader tab ACKs inbound events.
- **Deterministic state sync**: BroadcastChannel distributes the canonical event stream to every tab.

### 5.8 The deploy-time “shared race” and why it’s tricky

In simple terms: During deployments, you can accidentally run two SharedWorkers at once, each from a different build.

📄 From the source: SharedWorker uniqueness is origin + script name. If Tab 1 loaded before deploy and Tab 2 loaded after deploy, they might end up with **two different versions** of the same script.

🧠 Engineering knowledge (what this implies):

- Both versions might attempt to own the socket.
- You can get duplicated ACKs/outbound sends.
- Different event schemas between versions can break message handling.

📄 From the source: Grab built a wrapper that “cedes control” to the latest connection so only one version remains active.

💭 Assumption / hypothetical (one way to implement this):

- Each worker instance has a monotonically increasing `buildId`.
- Tabs send `HELLO(buildId)`.
- If a worker sees a higher `buildId`, it closes its socket and tells tabs to reconnect to the newer worker.

```mermaid
flowchart TD
  O[Old tab, old worker] -->|connects| WO[SharedWorker v1]
  N[New tab, new worker] -->|connects| WN[SharedWorker v2]
  WN -->|claims leadership| X{Who owns socket?}
  WO -->|cedes control, closes socket| X
  X -->|single owner| WN
```

## 6. Scaling & performance math

In simple terms: The big win is preventing **connection explosion** and **server-side disconnect churn** when users open many tabs.

💭 Assumption / hypothetical:

- A support agent keeps **25 tabs** open.
- There are **2,000 concurrent agents**.
- Each socket connection costs the backend (gateway + service) about **60 KB** of memory for buffers + bookkeeping (illustrative only).

### Without SharedWorker (one socket per tab)

- Total sockets: \(25 	imes 2000 = 50{,}000\) connections.
- Memory: \(50{,}000 	imes 60	ext{ KB} pprox 3	ext{ GB}\) just for connection overhead.

And that ignores:

- TLS/session overhead (if applicable)
- Per-connection CPU wakeups and heartbeats
- Reconnect storms when tabs get disconnected

### With SharedWorker (one socket per agent session)

- Total sockets: \(1 	imes 2000 = 2{,}000\).
- Memory: \(2{,}000 	imes 60	ext{ KB} pprox 120	ext{ MB}\).

### What becomes the bottleneck?

- 🧠 Engineering knowledge: With a single socket, the bottleneck shifts from “too many connections” to **leader tab processing throughput** and **BroadcastChannel delivery overhead**.

### 10× and 100× growth

- At **10× agents** (20,000 agents): SharedWorker still scales linearly to 20,000 sockets, which is plausible with appropriate gateway sizing.
- At **100× agents** (200,000 agents): You likely need multi-region load balancing, more aggressive backpressure, and careful gateway resource planning—but SharedWorker still prevents the tab multiplier from destroying you.

## 7. Design decisions & alternatives

In simple terms: Grab chose SharedWorker + BroadcastChannel because it solved the multi-tab problem **without changing the backend’s one-connection model**.

### Alternatives

| Option | How it works | Pros | Cons / why not |
|---|---|---|---|
| Server-side multicast connections | Allow multiple connections per user on the gateway/services | Simple client; works everywhere | 📄 From the source: huge undertaking, many unknowns; needs backend changes and new failure modes |
| One WebSocket per tab + sticky routing | Each tab connects, server tries to route to same user session | Easy client | Still multiple connections, still churn; unicast constraint remains |
| LocalStorage “storage event” sync | Tabs write to localStorage; others observe changes | Works in older browsers | Lower throughput, awkward semantics, potential size limits and race conditions |
| Service Worker as broker | Use Service Worker to mediate network and tab communication | Powerful; offline support | More complex lifecycle; may not map cleanly to long-lived sockets; debugging complexity |
| SharedWorker only (no BroadcastChannel) | Worker fans out events to every port | Centralizes logic | More complicated worker state management; higher per-event fanout work inside worker |

### When to choose what

- Choose **SharedWorker + BroadcastChannel** when:
  - You control the browser environment (e.g., internal portal on Chrome).
  - You want a **singleton connection** shared across tabs.
  - You want to minimize backend changes.
- Choose **server-side multicast** when:
  - You must support Safari/mobile broadly.
  - You cannot rely on SharedWorker availability.
  - You prefer server-side complexity over client-side complexity.

## 8. Failure scenarios & operations

In simple terms: The major risks are lifecycle edge cases (tab close, worker restart), browser support gaps, and version races.

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| Leader tab closes | Worker’s `CLOSE` removes port; `connections[0]` changes | Inbound events may pause briefly | Promote new leader (new `connections[0]`), continue | Ensure worker always selects a valid leader and handles empty connections |
| SharedWorker crashes/restarts | Missing heartbeats; ports error | Socket drops, no inbound events | Reconnect socket, re-register ports | Keep reconnection logic in SDK/worker; backoff retries |
| BroadcastChannel messages dropped | Tabs don’t receive expected event IDs | Tab UIs become inconsistent | Request a state refresh from leader/tab | Add periodic state reconciliation (e.g., fetch latest conversation state) |
| Tab in background throttled | Delayed ACKs or processing | Increased latency, possible timeouts | Choose leader based on visibility; re-elect | Prefer worker-driven processing or leader election sensitive to tab state |
| Deploy-time “shared race” | Two workers observed; duplicated sends/ACKs | Duplicates, inconsistent state | Cede control to latest, close old | 📄 From the source: wrapper that ensures only one version owns control |
| Safari/mobile unsupported | User reports missing feature | Chat broken in those browsers | Fallback to single-tab mode or server-side multicast | Gate feature to supported browsers (as Grab did for internal Chrome users) |
| Worker bundling misconfigured | Worker not found, runtime errors | No chat connection | Fix build pipeline | Use worker bundling tooling/plugin (blog references GoogleChromeLabs plugin) |
| Debugging blind spots | Hard to reproduce | Longer MTTR | Use `chrome://inspect/#workers` | Document runbooks, add client-side logging and correlation IDs |

## 9. Critical evaluation

In simple terms: This is a pragmatic solution for an internal Chrome-only environment, but it introduces client-side complexity that must be managed deliberately.

**Strengths**

- Avoids major backend change (no need to redesign the TCP gateway for multi-connection users).
- Dramatically reduces connection count and reconnect churn for multi-tab workflows.
- Encapsulates complexity in an SDK that can be reused across internal and public sites.

**Weaknesses / hidden assumptions**

- Assumes SharedWorker and BroadcastChannel are available and stable in the target browser set.
- Leader tab model can create performance and correctness edge cases (background tab throttling, leader closing).
- Deploy-time races require extra, non-trivial version coordination.

**Improvements you might consider** (🧠 Engineering knowledge)

- Make the SharedWorker the canonical processor (worker does ACK + BroadcastChannel publishing), removing dependency on a leader tab’s health.
- Add explicit leader election based on tab liveness and visibility, not “first connection.”
- Add periodic reconciliation (fetch latest room state) to recover from missed local events.

## 10. Interview angle (Staff / Principal)

In simple terms: Present this as a **client-side architecture change** that preserves a backend invariant (“one active connection per user”) while supporting multi-tab usage.

### How to explain it crisply

- State the constraint: backend assumes a single connection per user.
- Identify the mismatch: web tabs create multiple connections.
- Show the key idea: SharedWorker owns one connection, BroadcastChannel fans out events.
- Call out production issues: browser support and deploy races.

### Follow-up questions (with model answers)

**Q1: Why not just allow multiple connections per user on the backend?**

<details><summary>Answer</summary>
📄 From the source: Grab considered multicast TCP but found it would be a large effort with many unknowns. 🧠 Engineering knowledge: backend multicast changes routing, presence, delivery semantics, and increases operational complexity; client-side singleton is often cheaper if the browser environment is controlled.
</details>

**Q2: Why do you forward inbound events to only one tab?**

<details><summary>Answer</summary>
To avoid duplicated ACKs and duplicated processing. One tab acts as the “leader” and publishes a single canonical event stream to BroadcastChannel for all tabs.
</details>

**Q3: What’s the biggest reliability risk in this design?**

<details><summary>Answer</summary>
Leader tab lifecycle and version races. If the leader is closed or throttled, inbound processing can stall. During deployments, two worker versions can run simultaneously unless you explicitly coordinate.
</details>

**Q4: How would you make it work for Safari/mobile?**

<details><summary>Answer</summary>
If SharedWorker is unavailable, you need an alternative: server-side multicast, a Service Worker broker (if suitable), or a constrained UX (single-tab support). The right answer depends on the product requirement for multi-tab and browser support.
</details>

**Q5: How do you debug SharedWorker issues in production?**

<details><summary>Answer</summary>
📄 From the source: Chrome provides `chrome://inspect/#workers` for inspecting SharedWorkers. 🧠 Engineering knowledge: add structured client logs, correlation IDs per connection/session, and metrics on reconnect attempts and event lag.
</details>

**Q6: How do you prevent the deploy-time “shared race”?**

<details><summary>Answer</summary>
📄 From the source: Grab built a wrapper that cedes control to the latest connection, ensuring only one worker version is active. A common approach is exchanging a build/version ID and having older workers close their sockets.
</details>

### Common mistakes

- Ignoring browser support and shipping to Safari/mobile without a fallback.
- Treating BroadcastChannel as durable (it’s not a persisted log).
- Allowing multiple tabs to ACK the same inbound event.

## 11. Key insights & reusable patterns

- **Preserve backend invariants by moving complexity to the edge** when you control the client environment.
- **Singleton broker + local fanout** is a powerful pattern for multi-tab “one session” constraints.
- **Leader-based processing** simplifies ACK semantics but requires lifecycle handling and (often) leader election.
- **Version coordination is part of real-time systems**, even in the browser.

## 12. Common misconceptions

- “SharedWorker means there can never be two workers.”
  - 📄 From the source: deploy-time races can create two versions.
- “BroadcastChannel works across different origins.”
  - 📄 From the source: it’s restricted to same-origin contexts.
- “Workers share memory with the main thread.”
  - 🧠 Engineering knowledge: the model is message passing; shared memory is a special case and not assumed here.

## 13. Revision cheat sheet

- **Problem:** Web multi-tab breaks one-connection-per-user (unicast) backend.
- **Core idea:** Single shared socket in a SharedWorker + BroadcastChannel to sync tabs.
- **Leader flow:** Worker delivers inbound to one tab → that tab ACKs → broadcasts.
- **Caveats:** Browser support gaps, bundling/debugging friction, deploy-time version races.

## 14. Self-test questions

1) Why does a unicast connection model break in a multi-tab web app?

<details><summary>Answer</summary>
Because each tab makes a new connection, but the server only allows one active connection per user, so it disconnects older tabs and they stop receiving messages.
</details>

2) What is the key difference between WebWorker and SharedWorker for this use case?

<details><summary>Answer</summary>
WebWorker is per-tab, so you still get per-tab sockets. SharedWorker is shared across tabs per origin, enabling a single shared socket.
</details>

3) What role does BroadcastChannel play in Grab’s design?

<details><summary>Answer</summary>
It’s the local fanout bus that keeps all tabs’ state in sync by broadcasting inbound (and sometimes outbound) events across same-origin contexts.
</details>

4) Why does only one tab ACK inbound server events?

<details><summary>Answer</summary>
To avoid duplicates and conflicting delivery state. The leader tab performs ACKs, while other tabs update their UI via BroadcastChannel.
</details>

5) What is the deploy-time “shared race,” and why is it dangerous?

<details><summary>Answer</summary>
Two different versions of the worker script can be active across tabs during a deploy, potentially leading to duplicated sockets, incompatible event handling, and duplicate ACKs/sends.
</details>

6) Name two operational caveats of SharedWorker mentioned in the blog.

<details><summary>Answer</summary>
Bundling the worker code is tricky, and debugging requires using Chrome’s SharedWorker inspection page. Also, browser support is incomplete (e.g., Safari).
</details>

7) Where should you put most of the complexity: in the backend or client?

<details><summary>Answer</summary>
It depends. In this blog’s context, the backend change was large and risky, and the client environment was controlled (Chrome internal portal), so client-side complexity was a good trade.
</details>

## ✅ Source coverage map

| Source section / point | What it says (1 line) | Where covered in this note |
|---|---|---|
| Intro: in-house chat platform | Built to connect passengers-drivers and friends/family | 📰 plain English; §2 |
| Replaced third-party support tool | Swapped old live chat for new platform | 📰 plain English; §2 |
| Extended to web for support portal | Integrated into internal Customer Support portal | 📰 plain English; §2 |
| First time introducing web chat | Faced challenges building chat on web | 📰 plain English; §2 |
| Current architecture: TCP majority | Most app comms via TCP | 📰 plain English; §2 |
| TCP gateway responsibilities | Processes incoming, authenticates, routes | Keywords; §2 |
| Unicast connections | Only one active connection per user | §1.1; §2 |
| Why unicast worked before | One device login policy | 📰 plain English; §2 |
| Why web breaks it | Multiple tabs open sockets, older disconnected | §2; §4 running example |
| Agent workflow issue | Agents keep many tabs; disruptive disconnects | §2 |
| Considered multicast | Obvious answer but huge undertaking, unknowns | §2; §7 |
| Chosen hybrid approach | Use SharedWorker + BroadcastChannel | §3; §4 |
| Basics: JS single-thread | Browser JS is single-threaded | §1.2; 📰 |
| Basics: workers are OS threads | Workers add background OS threads | §1.2; Keywords |
| WebWorker example | Example code using `postMessage` | §5.2 |
| Note: worker.postMessage vs window.postMessage | Similar name but different | 📰 plain English; Keywords |
| SharedWorker definition | Shared across contexts, one instance per domain | §1.3; §5.3 |
| SharedWorker uses MessagePort | Ports used for messaging | §1.4; §5.3 |
| Need to `port.start()` | Must start port manually | §5.3 |
| SharedWorker `onconnect` | Setup listener per connecting context | §5.3; Keywords |
| Under the hood uniqueness | Single OS thread per script per domain | 📰 plain English; §5.3 |
| Reason for choosing SharedWorker | Multiple worker scripts per origin | 📰 plain English; §5.3 |
| BroadcastChannel need | Must sync state across tabs | §1.5; §4 |
| BroadcastChannel definition | Message bus across same-origin contexts | §5.4; Keywords |
| BroadcastChannel code example | Shows onmessage/postMessage/close | §5.4 |
| SDK abstracts transport | SDK hides worker + transport details | §5.5 |
| SDK interface methods | sendMessage, read receipt, on/off/close | §5.5 |
| Worker maintains connections | Keeps all ports in worker | §5.6 |
| Inbound event to first connection | Publishes only to first active connection | §4; §5.6 |
| SDK processes, ACKs, broadcasts | Leader tab ACKs server and publishes to channel | §4; §5.7 |
| Worker connection management code | connections array, CONNECT/CLOSE default forwarding | §5.6 |
| SDK outline code | BroadcastChannel setup, SharedWorker config, beforeunload | §5.7 |
| Outcome: one connection regardless tabs | Ensures only one app-to-TCP connection | §3; §4; §5.1 |
| Caveat: SharedWorker DX | Few resources, confusing | §8; 📰 |
| Caveat: bundling trouble + plugin | GoogleChromeLabs plugin helped | §8; Keywords |
| Caveat: debugging | Use `chrome://inspect/#workers` | §8; Keywords |
| Caveat: browser support | Works in Chrome/Firefox/Opera, not Safari/mobile | §8; §7 |
| Trade-off acceptable | Internal portal users on Chrome | §2; §7 |
| Deploy race explanation | Origin+script name uniqueness can cause two versions | §5.8; §8 |
| Wrapper solution | Wrapper cedes control to latest connection | §5.8; §8 |
| Wrap-up: reusable SDK | Reusable for internal portals and public sites | 📰 plain English; §11 |
| Wrap-up: goal to teach APIs | Hope readers understand SharedWorker and BroadcastChannel | 📰 plain English; §11 |

## References

- 📄 Source: Grab Engineering, “How We Built Our In-house Chat Platform for the Web” (29 Jun 2020): `https://engineering.grab.com/how-we-built-our-in-house-chat-platform-for-the-web`
