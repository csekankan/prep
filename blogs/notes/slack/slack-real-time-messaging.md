# Real-time Messaging (Slack) — Explained

> **Source:** [Real-time Messaging](https://slack.engineering/real-time-messaging/) · Slack Engineering · Sameera Thangudu · April 11, 2023
> **Concept:** 04-streaming-cdc-and-queues
> **Related sources used:** none
> **Access notes:** Source was accessible. Post diagrams were inspected via the embedded images on the page.
> **Reading time:** ~45 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

📄 From the source: The post starts with an analogy: satellite radio broadcasts a signal from ground stations up to geostationary satellites and back down to a huge area. Slack’s job is similar in spirit: broadcast messages and events to many recipients in real time, but across the Internet and across the world.

📄 From the source: Slack sends **millions of messages every day** across **millions of channels**. User traffic has a predictable day shape: most users are online between **9am and 5pm local time**, with two daily peaks around **11am** and **2pm**, and a lunch dip in between. The peak times differ by region, so the “prime time” curves are offset.

📄 From the source: The post explains Slack’s real-time messaging architecture and zooms in on the services that deliver:
- Chat messages
- “Events” (state updates, like reactions or a member joining)
- Presence (the green dot)

📄 From the source: Slack’s core real-time services are written in Java:
- **Channel Servers (CS)**
- **Gateway Servers (GS)**
- **Admin Servers (AS)**
- **Presence Servers (PS)**

### Server overview (what each service does)

📄 From the source: **Channel Servers (CS)** are **stateful** and **in-memory**. They hold “some amount of history of channels” and are responsible for sending/receiving messages for the channels they own.

📄 From the source: A CS does not own channels by team. Instead, channels are assigned using **consistent hashing**:
- Every channel ID is hashed.
- The hash maps the channel to a **unique** CS host.
- At peak times, roughly **16 million channels are served per CS host**.

📄 From the source: Slack uses the word “channel” as an abstract routing unit. A “channel ID” may represent a Slack channel, but also other entities like **user**, **team**, **enterprise**, **file**, or **huddle**.

📄 From the source: **Consistent hash ring managers (CHARMs)** manage the consistent hash ring for channel servers.
- They detect and replace unhealthy CSs quickly.
- A replacement CS is ready to serve traffic in **under 20 seconds**.
- Because a team’s channels are spread across all CSs, replacing one CS impacts only a small number of teams at a time; affected users see elevated message delivery latency for **less than 20 seconds**.

📄 From the source: CS discovery uses **Consul** (service discovery). CHARMs define/manage the hash ring and publish its configuration. Other services (AS, GS, CS) read the up-to-date config from Consul.

📄 From the source: **Gateway Servers (GS)** are also **stateful** and **in-memory**. GS is the interface between Slack clients and channel servers:
- Holds user info and WebSocket channel subscriptions.
- Unlike other services, GS is deployed across multiple geographic regions, so clients connect to a nearby region.
- Slack has a draining mechanism for region failures that shifts users from a bad region to the nearest good region.

📄 From the source: **Admin Servers (AS)** are **stateless** and **in-memory**. They sit between Webapp (the HTTP backend) and channel servers.

📄 From the source: **Presence Servers (PS)** are **in-memory** and track which users are online (green dots).
- Users are hashed to individual PSs.
- Clients query presence via WebSocket using GS as a proxy.
- A client only receives presence notifications for the subset of users currently visible in its UI.

### Slack client setup (how a client starts receiving real-time updates)

📄 From the source: Each Slack client maintains a persistent **WebSocket** connection to receive real-time events and keep its UI state updated.

📄 From the source: On boot:
1. The client fetches a user token and WebSocket setup info from **Webapp** (Slack’s Hacklang codebase hosting the client APIs and the JavaScript that renders Slack clients).
2. The client opens a WebSocket connection to the nearest **edge region**.
3. **Envoy** forwards the connection to a GS. Slack uses Envoy for load balancing across services and for **TLS termination**.
4. GS fetches user info (including the list of channels the user is in) from Webapp, then sends the first message down the WebSocket.
5. GS asynchronously subscribes to the relevant channel servers (based on consistent hashing) so it can receive broadcasts for those channels.

### Send a message to a million clients in real time (fanout)

📄 From the source: Once WebSocket is set up, a message sent to a channel is broadcast to all online clients in that channel. Slack observes that the “multiplicative factor” (broadcasts per incoming message) varies by region (likely due to factors like team sizes).

📄 From the source: Message flow:
1. Client calls a Webapp API to send a message.
2. Webapp forwards the message to Admin Server (AS).
3. AS hashes the channel ID to find the responsible CS and routes the message.
4. CS broadcasts the message to every GS across the world that is subscribed to that channel.
5. Each GS forwards the message to all connected clients subscribed to that channel ID.

📄 From the source: The post illustrates this with three clients: A and B connected to the same edge region, C connected to a different region. A sends, B and C receive.

### Events (state updates) and transient events

📄 From the source: In addition to chat messages, Slack has “events”: real-time updates that change the client’s state. Examples: adding a reaction, adding a bookmark, joining a channel. There are hundreds of event types and they flow similarly to chat messages.

📄 From the source: Slack observed regular spikes in message delivery. The cause is that reminders, scheduled messages, and calendar events often happen at the **top of the hour**, producing periodic bursts.

📄 From the source: Slack also has **transient events**, which are not persisted in the database and take a slightly different path. “User typing” is one example:
- Client sends a typing event over WebSocket to GS.
- GS routes it to the channel’s CS using the consistent hash ring.
- CS broadcasts it to all subscribed GSs (globally).
- GSs forward it to connected clients in that channel.

### What’s next (scale and latency target)

📄 From the source: Slack’s real-time servers handle:
- **Tens of millions of channels per host**
- **Tens of millions of connected clients**
- Global delivery in **500ms**

📄 From the source: The architecture scales linearly, and Slack expects it to support more customers, but they’re still working to reach the next order of customer scale.

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| Slack client | A desktop/mobile/web Slack app that maintains UI state and a persistent connection for real-time updates. |
| Real-time messaging | Delivering messages/events quickly to online recipients, typically via a long-lived connection instead of polling. |
| WebSocket | A long-lived, bidirectional TCP-based protocol (initiated over HTTP) used here so the server can push updates to clients. |
| Persistent connection | A connection kept open for a long time so the server can push data without a new request per event. |
| Event | 📄 A real-time update that changes client state (reaction, bookmark, member join, etc.). |
| Transient event | 📄 An event not persisted to the database (example: “user typing”), still broadcast in real time. |
| Channel (routing channel) | 📄 An abstract ID used for routing; can represent a Slack channel, user, team, enterprise, file, huddle, etc. |
| Channel ID | The identifier hashed to pick the responsible channel server. |
| Fanout / broadcast | Sending one incoming message to many recipients (many GSs and then many clients). |
| Multiplicative factor | 📄 The ratio between message “received” and “broadcast” counts; depends on how many recipients each message reaches. |
| Region | A geographic deployment location (edge regions near users; a “main region” holding core backends). |
| Edge region | 📄 The region a client connects to for low-latency WebSocket access; traffic is proxied to GS. |
| Main region | 📄 The region hosting Webapp and channel servers in the diagrams (where CS/AS live). |
| Gateway Server (GS) | 📄 Stateful, in-memory WebSocket interface; holds user info and per-channel subscriptions; deployed multi-region. |
| Channel Server (CS) | 📄 Stateful, in-memory service responsible for a subset of channel IDs; broadcasts to GSs subscribed to those channels. |
| Admin Server (AS) | 📄 Stateless, in-memory service that routes messages/events from Webapp to the correct CS using the hash ring. |
| Presence Server (PS) | 📄 In-memory service tracking online users and presence notifications; users are hashed to PSs. |
| Stateful service | A service whose correct behavior depends on local state kept in memory (subscriptions, recent history, etc.). |
| Stateless service | A service that can handle requests without relying on per-instance in-memory state (easy to scale/replace). |
| In-memory | Data kept in RAM for speed; must be rebuilt after process restart. |
| Consistent hashing | A hashing scheme that maps keys to nodes and minimizes remapping when nodes are added/removed. |
| Hash ring | The logical ring used in consistent hashing; nodes own key ranges on the ring. |
| Consistent hash ring managers (CHARMs) | 📄 Slack’s managers for the CS consistent hash ring; replace unhealthy CS quickly; publish ring config. |
| Service discovery | Mechanisms for services to find other services and their configs at runtime. |
| Consul | 📄 Slack’s service discovery tool used to publish and read the hash ring/config for CS discovery. |
| Envoy | 📄 Proxy used at Slack for load balancing and TLS termination; forwards WebSocket connections to GS. |
| TLS termination | Ending TLS at a proxy (Envoy) so backend services can talk in plaintext within a trusted network (policy-dependent). |
| Subscription | A record that “this GS wants updates for channel X” or “this client wants updates for channel X”. |
| Webapp | 📄 Slack’s Hacklang backend hosting APIs called by clients; also includes JavaScript for rendering clients. |
| Hacklang | A typed PHP-derived language used by Slack for Webapp (as described in the post). |
| Vitess | 📄 The database/storage system shown in the message journey diagram where Webapp stores messages. |
| Latency | Time between sending and receiving; the post notes elevated latency during CS replacement and ~500ms global delivery. |
| Draining mechanism | 📄 Slack’s approach to region failure: move users from a bad GS region to a nearby good region. |
| Load balancing | Distributing traffic across service instances (Envoy does this at Slack). |
| Peak time | 📄 Times during the work day when most users are online (two peaks around 11am and 2pm local). |
| Presence dot | 📄 The “green dot” UI indicator powered by the presence servers. |

## TL;DR (5 bullets max)

- **Slack delivers real-time chat + events via WebSockets**, using regional Gateway Servers for low-latency client connections. 📄
- **Channel Servers own channel IDs via consistent hashing**, enabling linear scale and limited blast radius during failures. 📄
- **Admin Servers route Webapp-originated sends to the correct Channel Server**, based on the consistent hash ring config stored in Consul. 📄
- **Channel Servers broadcast to subscribed Gateways globally**, and each Gateway fans out to its connected clients. 📄
- **Transient events (like “user typing”) skip persistence** but still use the same CS→GS→client broadcast path. 📄

## 1. Prerequisites — concepts you need first

### WebSockets (server push over one connection)

**What it is:** A WebSocket is a long-lived connection where both client and server can send messages at any time.

**Why it matters here:** Slack needs to push messages/events instantly without the client polling every second.

**How it works (tiny example):** A client upgrades an HTTP request to WebSocket, then keeps a single TCP connection open. If the server needs to send 10 updates in a minute, it writes 10 frames on that same socket, instead of waiting for 10 new HTTP requests.

### Consistent hashing (stable routing as servers change)

**What it is:** A technique to map keys (channel IDs) to servers so that adding/removing a server only remaps a small fraction of keys.

**Why it matters here:** Channel ownership must be stable (so state stays hot in memory), but servers still fail and get replaced.

**How it works (tiny example):** Put servers on a ring at positions \(h(server)\). For a channel key \(k\), compute \(h(k)\) and walk clockwise to the first server. If one server disappears, only keys that landed on it move to the next server.

### Publish/subscribe (who should receive what?)

**What it is:** Producers publish messages to a topic/key; consumers subscribe to the topics/keys they care about.

**Why it matters here:** A CS must send a channel’s messages only to GSs that currently have online users in that channel.

**How it works (tiny example):** If GS1 has users in channel `C123`, it sends `SUBSCRIBE(C123)` to the owning CS. When the CS receives a new message for `C123`, it forwards it to GS1 (and any other subscribed GS).

### Fanout math (why broadcast counts explode)

**What it is:** The cost of delivering one message scales with the number of recipients.

**Why it matters here:** A single “send” can become thousands of downstream deliveries (GS-to-client).

**How it works (tiny example):** If one message is posted to a channel with 200 online members, the system does ~200 client deliveries. If the sender posts 5 messages, that becomes ~1,000 deliveries. The “multiplicative factor” is roughly online_recipients_per_message.

### Service discovery (finding the right server)

**What it is:** A shared registry/config store that lets services find addresses/configs of other services dynamically.

**Why it matters here:** AS/GS must know which CS owns a channel ID right now, especially during CS replacement.

**How it works (tiny example):** A manager publishes the current hash ring config. Routers query it and compute `owner = ring.lookup(channel_id)` locally, then dial that owner.

### In-memory state vs durability (fast, but rebuildable)

**What it is:** Keeping state in RAM is fast, but it disappears on restart; durable state must be stored elsewhere.

**Why it matters here:** CS/GS/PS hold routing + subscription state in memory for speed, while messages/events may also need durable persistence.

**How it works (tiny example):** A GS restart loses “which sockets are subscribed to which channels”; clients reconnect and resubscribe. A chat message, meanwhile, should be persisted (or it can vanish for offline users).

## 2. The problem

📄 From the source: Slack must deliver chat messages and a large variety of real-time events to online users, across the world, with strong user experience expectations (messages “feel instant”).

📄 From the source: Traffic is highly diurnal and region-dependent (two daily peaks around 11am and 2pm local time).

📄 From the source: Some traffic is bursty in a clock-like way (events scheduled at the top of the hour).

🧠 Engineering knowledge: These facts create a hard systems problem:
- **Low latency**: the transport must support server push (WebSockets).
- **Exploding fanout**: a “send” becomes many deliveries.
- **Multi-region**: users connect from everywhere, so the edge must be close to them, but the routing logic must still be consistent.
- **Fast failure recovery**: stateful in-memory servers can be very fast, but failures must be handled without long brownouts.

💭 Assumption / hypothetical: A naive approach (one central message server per team, or broadcasting from one region to all clients directly) would hit at least one of:
- Hotspots (one team’s busiest channels overload a single box)
- High latency (far-away users suffer)
- Slow recovery (moving channel ownership on failure causes minutes of cache misses / reconnect storms)

## 3. The solution at a glance

```mermaid
flowchart LR
  %% Regions
  subgraph Edge["Edge regions (near users)"]
    E1["Envoy (TLS termination + LB)"]
    GS1["Gateway Server (GS)"]
  end

  subgraph Main["Main region (core backends)"]
    Web["Webapp (Hacklang APIs)"]
    AS["Admin Server (AS)"]
    CS["Channel Servers (CS pool)"]
    PS["Presence Servers (PS pool)"]
    CH["CHARMs (ring managers)"]
    Con["Consul (service discovery/config)"]
    DB["Vitess (message storage)"]
  end

  Client["Slack client"] -->|"HTTPS boot data"| Web
  Client -->|"WebSocket connect"| E1 -->|"proxy"| GS1
  GS1 -->|"fetch user + channels"| Web
  Web -->|"store message"| DB
  Web -->|"send channel msg/event"| AS -->|"route by channel_id"| CS
  GS1 -->|"subscribe to channel_ids"| CS
  CS -->|"broadcast to subscribed GS"| GS1
  GS1 -->|"fanout to sockets"| Client

  Client -->|"presence query/notifications"| GS1 -->|"proxy"| PS
  CH -->|"publish ring config"| Con
  CS -->|"register"| Con
  AS -->|"read ring config"| Con
  GS1 -->|"read ring config"| Con
```

📄 From the source (one-paragraph view): Slack keeps per-user WebSocket state in multi-region Gateway Servers close to users. It keeps per-channel routing/state in Channel Servers sharded by consistent hashing. Admin Servers route “sends” from Webapp to the correct Channel Server. Channel Servers broadcast to only the Gateways that subscribed for a channel, and Gateways then fan out to connected clients. A ring manager publishes the current consistent hash ring config via Consul so routing stays correct during failures and replacements.

## 4. How it works — step by step

We’ll trace one running example end-to-end.

**Running example (concrete data):**
- Channel ID: `C123` (represents a Slack channel, but it could also be a file/huddle/etc.) 📄
- Clients:
  - Client A (edge region 1)
  - Client B (edge region 1)
  - Client C (edge region 2)
- Message payload (simplified):
  - `channel_id="C123"`
  - `sender_user_id="U111"`
  - `text="ship it"`
- Transient typing event payload (simplified):
  - `channel_id="C123"`
  - `user_id="U111"`
  - `typing=true`

### 4.1 Client boot + WebSocket setup

📄 From the source (numbered flow, expanded):
1. Client calls Webapp to fetch token + WebSocket setup info.
2. Client opens WebSocket to nearest edge region.
3. Envoy forwards the WebSocket to a Gateway Server (GS).
4. GS fetches the user profile and the list of the user’s channels from Webapp.
5. GS sends an initial “hello / reconnect” style message down the socket.
6. GS asynchronously subscribes to the Channel Servers (CSs) that own the user’s channel IDs.

### 4.2 Send a persisted chat message (A sends, B/C receive)

📄 From the source (numbered flow, expanded):
1. Client A sends an HTTP request to Webapp “send message to `C123`”.
2. Webapp stores the message (the diagram shows Vitess).
3. Webapp sends the channel message to Admin Server (AS).
4. AS looks up `owner = ring.lookup(hash(C123))` and routes to the owning CS.
5. The owning CS broadcasts the message to all GSs subscribed to `C123`.
6. Each subscribed GS forwards the message to all WebSockets subscribed to `C123` in its region.
7. Clients B and C receive the message in real time (and A can also receive its own echo, depending on client semantics).

```mermaid
sequenceDiagram
  participant A as ClientA
  participant W as Webapp
  participant D as Vitess
  participant S as AdminServer
  participant C as ChannelServer
  participant G1 as GatewayR1
  participant G2 as GatewayR2
  participant B as ClientB
  participant CC as ClientC

  A->>W: HTTP sendMessage(channel_id=C123, text)
  W->>D: store(message for C123)
  W->>S: forward(message for C123)
  S->>C: routeToOwner(hash(C123), message)
  C->>G1: broadcast(C123, message)
  C->>G2: broadcast(C123, message)
  G1->>B: wsPush(C123, message)
  G1->>A: wsPush(C123, message)
  G2->>CC: wsPush(C123, message)
```

### 4.3 Send a transient typing event (not persisted)

📄 From the source: Transient events (like “user typing”) aren’t persisted, but they still route to the owning CS and broadcast to subscribed GSs.

```mermaid
sequenceDiagram
  participant A as ClientA
  participant G1 as GatewayR1
  participant C as ChannelServer
  participant G2 as GatewayR2
  participant B as ClientB
  participant CC as ClientC

  A->>G1: wsSend(typing, channel_id=C123)
  G1->>C: routeToOwner(hash(C123), typingEvent)
  C->>G1: broadcast(C123, typingEvent)
  C->>G2: broadcast(C123, typingEvent)
  G1->>B: wsPush(C123, typingEvent)
  G2->>CC: wsPush(C123, typingEvent)
```

## 5. Deep dive — internals

### 5.1 Channel Servers (CS): per-channel ownership and broadcast

In simple terms: A CS is the “home” for a slice of channel IDs. When a message/event for `C123` arrives, the owning CS knows which Gateways are interested and pushes it to them.

📄 From the source: CS is stateful and in-memory, and at peak times serves about **16 million channels per host**.

🧠 Engineering knowledge: A practical CS implementation typically needs fast lookups like:
- `channel_id -> set<gateway_connection>` (who is subscribed?)
- possibly `channel_id -> recent_history` (the post says “some amount of history”)

💭 Assumption / hypothetical (data structure sketch):

```
ChannelServer memory
  ringRange: [token_a, token_b)
  subscriptions:
    C123 -> {GS_r1_conn, GS_r2_conn, ...}
    C999 -> {GS_r3_conn, ...}
  recentHistory:
    C123 -> [m1, m2, m3]
```

🧠 Engineering knowledge: Broadcast is effectively:
1. Look up subscriber GS set for the channel ID.
2. Send the event once per subscribed GS (not once per end-user).
3. Let each GS fan out to its local sockets (closer to users, fewer cross-region sends).

### 5.2 Gateway Servers (GS): WebSocket termination and per-user subscriptions

In simple terms: GS is the “real-time edge” for Slack clients. It holds WebSockets and knows what each connected user is subscribed to.

📄 From the source: GS is stateful and in-memory, holds user info and WebSocket channel subscriptions, and is deployed across multiple geographic regions.

📄 From the source: GS can drain users from an unhealthy region to a nearby healthy region.

🧠 Engineering knowledge: GS usually maintains at least two maps (for fast fanout and cleanup on disconnect):

| Needed lookup | Why |
|---|---|
| `socket -> set<channel_id>` | When a socket disconnects, quickly unsubscribe it from all channels. |
| `channel_id -> set<socket>` | When a message for `C123` arrives, push to all sockets subscribed to `C123`. |

💭 Assumption / hypothetical (local fanout loop):

```
onMessageFromCS(channel_id, payload):
  for ws in localSubscribers[channel_id]:
    ws.send(payload)
```

🧠 Engineering knowledge: Keeping GS multi-region reduces user latency, but adds a key constraint:
- A CS broadcast must reach “the right GS instances globally” that currently have subscribers.
- This is why GS-to-CS subscription state matters: it limits global traffic to only interested GSs.

### 5.3 Admin Servers (AS): routing from Webapp to CS

In simple terms: AS is a router. It takes “send message/event for channel X” from Webapp and forwards it to the CS that owns channel X.

📄 From the source: AS is stateless and in-memory. It discovers CS through the consistent hash ring and routes messages accordingly.

🧠 Engineering knowledge: Stateless routing is powerful operationally:
- You can scale AS horizontally behind a load balancer.
- Instance restarts don’t lose correctness (ring config can be reloaded).

💭 Assumption / hypothetical (routing logic):

```
owner = ring.lookup(hash(channel_id))
rpc(owner, payload)
```

### 5.4 CHARMs + Consul: keeping the hash ring correct during failures

In simple terms: CHARMs manage which CS nodes exist and what part of the keyspace they own. Consul is the shared place where that “ring config” is published so routers can find the right CS.

📄 From the source: CHARMs replace unhealthy CSs quickly; a new CS is ready in under **20 seconds**. During replacement, affected teams see elevated latency for **less than 20 seconds**.

📄 From the source: CSs are registered in Consul; CHARMs push consistent hash config; AS and GS read CS config from Consul.

This is the blog’s discovery diagram, recreated:

```mermaid
flowchart TD
  CS["Channel Server (CS)"] -->|"register"| Con["Consul"]
  CH["CHARM"] -->|"query for CSes"| Con
  CH -->|"push consistent hash config"| Con
  AS["Admin Server (AS)"] -->|"read CS config"| Con
  GS["Gateway Server (GS)"] -->|"read CS config"| Con
```

🧠 Engineering knowledge: Why consistent hashing + fast replacement helps:
- If a CS dies, only its key ranges move (not the whole world).
- If replacement is fast, the window where routing is unstable is short.
- Because teams are spread across CSs, only a slice of teams see the impact at once (lower blast radius). 📄

### 5.5 Presence Servers (PS): presence at scale without spamming clients

In simple terms: PS tracks “who is online” and streams presence changes, but only for the small set of users each client is currently looking at.

📄 From the source: Users are hashed to PSs; clients query via WebSocket using GS as a proxy; and clients only receive presence notifications for the subset of users visible in the UI.

🧠 Engineering knowledge: This “visible subset” constraint is a crucial scaling trick:
- Without it, a client in a large workspace could subscribe to presence for tens of thousands of users, creating massive fanout.
- With it, the client subscribes to (say) the ~50–200 users on screen right now. 💭

💭 Assumption / hypothetical (worked example):
- Your DM sidebar currently shows users `[U2, U3, U9]`, so the client subscribes to presence for those IDs.
- You scroll; now you see `[U9, U10, U11]`, so the client unsubscribes `U2, U3` and subscribes `U10, U11`.

```mermaid
sequenceDiagram
  participant Client as SlackClient
  participant G as GatewayServer
  participant P as PresenceServer

  Client->>G: wsSubscribePresence([U2,U3,U9])
  G->>P: subscribe(user_ids)
  P-->>G: presenceChange(U3, online)
  G-->>Client: wsPushPresence(U3, online)
```

💭 Assumption / hypothetical (presence subscription):
- When the user opens a DM list, the client asks “subscribe to presence for these user IDs”.
- When the visible list scrolls, the client unsubscribes old IDs and subscribes new IDs.

### 5.6 Two kinds of traffic shapes: diurnal curves and top-of-hour spikes

In simple terms: Slack load is not uniform. There is a daily “workday” curve plus periodic spikes caused by scheduled events.

📄 From the source: Online users peak during local business hours, with two daily peaks (around 11am and 2pm) and a lunch dip. Different regions have offset peaks.

🧠 Engineering knowledge: That implies capacity planning must consider:
- **Regional peaks** (not just global averages)
- **Burst tolerance** (spikes above the smooth curve)

📄 From the source: Scheduled reminders / scheduled messages / calendar events trigger regular spikes at the top of the hour.

💭 Assumption / hypothetical (visual intuition):

```
message_rate
   ^
   |                 /\      /\                (diurnal curve: two peaks)
   |                /  \____/  \____
   |_____._____.___/________________\_____.___ time
          |     |     |     |     |
         hh:00 hh:00 hh:00 hh:00 hh:00        (top-of-hour bursts)
```

| Traffic shape | Typical cause | Why it matters operationally |
|---|---|---|
| Diurnal curve 📄 | People work in local business hours | Scale by region and time-of-day, not global daily average |
| Regular spikes 📄 | Scheduled jobs at the top of the hour | Requires burst capacity, smoothing, or controlled queuing |

💭 Assumption / hypothetical: Systems often mitigate such spikes via jitter (spread work over a window), rate limits, and queueing. Slack’s post doesn’t describe mitigation; it only identifies the cause.

### 5.7 Why transient events skip persistence (and what that buys you)

In simple terms: Typing indicators are useful only “right now.” Persisting them would add cost and complexity without improving correctness.

📄 From the source: Transient events are not persisted and use a slightly different flow.

🧠 Engineering knowledge: Skipping persistence helps:
- Lower write load on the database
- Lower tail latency (no storage dependency on the critical path)
- No need to replay old typing indicators to offline clients

| Property | Persisted message | Transient event (typing) |
|---|---|---|
| Stored durably? | Yes (diagram shows a DB write) 📄 | No 📄 |
| Useful to replay later? | Yes (for offline users, history) 🧠 | No (stale within seconds) 🧠 |
| Main cost driver | Fanout + storage writes 🧠 | Fanout only (no storage) 🧠 |

```mermaid
flowchart LR
  A["Slack client"] -->|"wsSend typing"| G["Gateway Server (GS)"]
  G -->|"route by channel_id"| C["Channel Server (CS)"]
  C -->|"broadcast"| G
  C -.->|"no DB write"| X["(no persistence)"]
```

The UI that a transient “typing” event produces (from the post):
- “Sameera Thangudu is typing” under the compose box. 📄

## 6. Scaling & performance math

📄 From the source: The architecture supports “tens of millions of channels per host,” “tens of millions of connected clients,” and global delivery in **500ms**.

This section uses **hypothetical numbers** to make the scaling levers concrete. (Slack does not publish the exact values in this post.)

### 6.1 Fanout dominates compute and bandwidth

💭 Assumption / hypothetical:
- Suppose 5 million messages/day are sent globally.
- Average send rate \(= 5,000,000 / 86,400 \approx 58\) messages/sec.
- During peak, assume 20× the average \( \Rightarrow \) ~1,160 messages/sec.

Now add fanout:
- If a typical channel has 20 online recipients during peak, then peak deliveries \(\approx 1,160 \times 20 = 23,200\) client deliveries/sec.
- If some channels have 1,000 online recipients, a single message becomes 1,000 deliveries (and can create visible spikes).

📄 From the source: Slack explicitly observes that the “multiplicative factor” varies by region.

🧠 Engineering knowledge: The key optimization in this architecture is **two-stage fanout**:
1. Cross-region: CS sends to a small set of subscribed GSs (per channel).
2. In-region: each GS sends to many sockets locally.

This reduces “global” traffic because CS does not need to send a copy to every end-user directly.

### 6.2 Consistent hashing keeps scaling roughly linear

📄 From the source: Each CS owns a subset of channel IDs via consistent hashing.

🧠 Engineering knowledge: If load is reasonably distributed across channel IDs, adding CS capacity increases throughput roughly linearly:
- Double CS hosts ⇒ each host owns ~half the channel keyspace ⇒ ~half the message load (ignoring skew).

💭 Assumption / hypothetical: Real systems have skew (hot channels). Handling skew typically requires:
- Virtual nodes / better hashing spread
- Hot-key mitigation (split big channels, shard by thread, or per-channel partitions)
Slack’s post doesn’t cover skew handling; treat this as a general concern.

### 6.3 Fast replacement bounds the “rehash pain” window

📄 From the source: A replacement CS is ready in under 20 seconds, and affected users see elevated delivery latency for less than 20 seconds.

🧠 Engineering knowledge: For stateful in-memory servers, the worst case is:
- routing changes + cold caches + resubscriptions cause a short period of slower delivery
Fast replacement reduces user-visible impact by shrinking the window where state must be rebuilt.

### 6.4 Latency budget: why 500ms is hard

📄 From the source: Slack delivers messages across the world in 500ms.

🧠 Engineering knowledge: Global latency includes:
- client→edge RTT
- proxying through Envoy
- GS→CS and CS→GS hops (potentially cross-region)
- GS→client push
Even if each hop is “only” 50–100ms at p95, stacking several can approach 500ms. This architecture reduces hops on the hot path by keeping WebSockets close to users (GS in-region) and limiting cross-region broadcasts to only subscribed GSs.

## 7. Design decisions & alternatives

### Why this design works well (based on the post + engineering tradeoffs)

| Design choice | What it buys you | What it costs / risks |
|---|---|---|
| Stateful, in-memory GS for WebSockets 📄 | Very low per-message overhead; fast local fanout; natural place for per-socket state | Reconnect storms on GS failures; careful memory management needed |
| Stateful, in-memory CS owning channel IDs 📄 | Hot channel state lives in RAM; routing is simple by channel ID | Hot-channel skew risk; needs fast failover and ring management |
| Consistent hashing for channel→CS mapping 📄 | Minimal remapping on changes; stable ownership improves cache locality | Requires a correct, shared view of the ring across services |
| Ring managers (CHARMs) + shared config (Consul) 📄 | Fast CS replacement and up-to-date routing | Operational complexity (health checks, rollout, config propagation) |
| Two-stage fanout CS→GS→clients 📄 | Limits cross-region traffic; pushes heavy fanout to edges | Needs accurate GS subscriptions; can amplify if subscriptions get too broad |

### Alternatives you might consider (and when they fit)

🧠 Engineering knowledge (not described in the post):

| Alternative | When it’s attractive | Why Slack’s approach may still win here |
|---|---|---|
| Pure pub/sub broker (e.g., Kafka topics per channel) | Great for durable streams and replay | Per-channel topics explode; real-time delivery needs low-latency fanout to WebSockets |
| Central “presence + messaging” monolith | Simple to reason about early on | Hotspots and high latency for global users; scaling becomes hard |
| Clients poll over HTTP/long-poll | Works when updates are infrequent | Slack has continuous updates; polling wastes bandwidth and adds latency |
| Use a distributed cache for subscriptions (instead of GS memory) | Easier failover (state externalized) | Higher latency and more network hops; harder to keep per-socket state consistent |

## 8. Failure scenarios & operations

This table mixes 📄 facts from the post with 🧠 general operational practices (Slack doesn’t enumerate all of these details).

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| CS host unhealthy 📄 | CHARMs health checks / failed heartbeats 🧠 | Elevated message delivery latency for a subset of teams for <20s 📄 | Replace CS; new CS serves traffic in <20s 📄 | Fast health checks; automated replacement; capacity headroom 🧠 |
| Ring config out of date in AS/GS 🧠 | Routing errors, increased retries, wrong-owner responses | Message delays or drops until corrected | Refresh from Consul; retry with updated ring | Versioned ring config + rollout discipline; monitoring for mismatch |
| GS region outage 📄 | Regional health / draining trigger | Clients in that region would lose WebSocket | Drain users to nearest healthy region 📄 | Multi-region GS; automated failover; client reconnect logic 🧠 |
| GS overload (too many sockets / fanout) 🧠 | High CPU, event loop lag, socket send queues | Increased latency; disconnects | Shed load; scale GS; backpressure | Per-channel fanout limits; autoscaling; admission control |
| Hot channel (extreme fanout) 🧠 | Per-channel send rate spikes; GS fanout CPU spikes | Tail latency spikes; potential drops | Rate limit; degrade typing indicators; split hot channels | Hot-key mitigation strategies; per-feature QoS |
| Presence subscription explosion 🧠 | Clients subscribe to too many users | Fanout storm and high bandwidth | Enforce “visible subset” rule 📄; cap subscriptions | Product constraints + server-side enforcement |
| Scheduled top-of-hour burst 📄 | Periodic spikes in delivery graphs | Temporary queuing / latency | Queue smoothing / spreading (if implemented) | Jitter schedules; smoothers; capacity planning for spikes 🧠 |

## 9. Critical evaluation

**Strengths (from the design):**
- 📄 **Clear sharding key**: everything routes by channel ID.
- 📄 **Limited blast radius**: team channels spread across CSs, so one CS replacement hits only some teams.
- 📄 **Multi-region user experience**: GS runs close to users; region draining supports continuity.
- 🧠 **Two-stage fanout**: reduces cross-region traffic and central bottlenecks.

**Weaknesses / risks (engineering concerns):**
- 🧠 **Stateful services amplify failure modes**: restarts can cause reconnect storms and resubscription bursts.
- 🧠 **Skew is the enemy of “linear scaling”**: a few huge channels can dominate load even if hashing is perfect.
- 🧠 **Config correctness is critical**: inconsistent ring views lead to wrong routing and retries.
- 🧠 **Backpressure is non-negotiable**: a slow client must not slow a GS fanout loop for everyone else.

**Potential improvements (hypothetical):**
- 💭 Add per-feature QoS: prioritize chat messages over typing indicators when overloaded.
- 💭 Use adaptive batching on CS→GS to reduce overhead during bursty periods.
- 💭 Apply jitter to scheduled event emission to reduce top-of-hour spikes (if user experience allows).

## 10. Interview angle (Staff / Principal)

### How to present this design in an interview

Explain it as: **“Multi-region WebSocket edge + consistent-hash sharded channel core + two-stage fanout.”**

Walk through:
1. Requirements: low-latency push, massive fanout, multi-region, predictable + bursty traffic.
2. Key decision: route by channel ID, keep hot routing state in memory.
3. Reliability: consistent hashing + fast replacement bounds the failure window.
4. Performance: CS→GS subscriptions reduce cross-region fanout; GS does local fanout.

### Follow-up questions (with model answers)

**Q1: Why consistent hashing instead of a central directory service?**  
**A:** Consistent hashing allows every router (AS/GS) to compute ownership locally from a shared ring config. It avoids a directory lookup per message and minimizes remapping when CS nodes change. 📄/🧠

**Q2: Why have GS in multiple regions but keep CS in a “main region” in the diagrams?**  
**A:** WebSockets are latency-sensitive, so termination close to users improves UX. Keeping CS in one region simplifies channel ownership and subscription management. The tradeoff is cross-region CS↔GS traffic and dependency on the main region. 📄/🧠

**Q3: Where does the fanout happen, and why is that good?**  
**A:** Fanout happens in two steps: CS broadcasts once per subscribed GS (global), then GS broadcasts to many sockets (local). This limits global traffic and lets you scale GS capacity near users. 📄/🧠

**Q4: What happens when a CS is replaced?**  
**A:** CHARMs replaces unhealthy CS quickly and publishes updated ring config so routing changes. Users whose channels were on that CS see elevated latency for less than 20 seconds while state warms up. 📄

**Q5: How would you handle a “hot channel” with 50k online users?**  
**A:** You need hot-key mitigation: per-channel rate limits, hierarchical fanout trees, or splitting the channel keyspace (e.g., shard by thread/partition) so one CS/GS pair isn’t the bottleneck. This is not in the post, but it’s the classic risk with key-based sharding. 🧠

**Q6: Why are typing indicators transient?**  
**A:** They are time-sensitive, not useful to replay later, and would add unnecessary storage writes. Skipping persistence reduces latency and cost. 📄/🧠

### Common mistakes

- Treating “messages/sec” as the main number and ignoring “deliveries/sec” (fanout).
- Ignoring skew: assuming hashing automatically balances hot channels.
- Forgetting multi-region complexity: subscription correctness and cross-region links become core concerns.

## 11. Key insights & reusable patterns

- **Shard by a stable key** (channel ID) and keep ownership stable with consistent hashing.
- **Two-stage fanout**: global broadcast to a small set of edge nodes, then local fanout to end clients.
- **Keep user-facing connections close to users** (regional WebSocket gateways).
- **Bound failure pain** with fast replacement and minimal remapping.
- **Constrain subscriptions** (presence only for visible users) to keep fanout manageable.

## 12. Common misconceptions

- “WebSockets are the whole solution.”  
  WebSockets are just the transport. The hard part is routing, fanout, and failure handling at scale.

- “Consistent hashing eliminates hotspots.”  
  It reduces reshuffling, but hot channels can still overload a single owner.

- “If it’s in memory, it’s unreliable.”  
  In-memory state can be reliable if it’s rebuildable quickly and failure recovery is fast (as with sub-20s CS replacement). 📄/🧠

## 13. Revision cheat sheet

- **Client setup**: Client boot → Webapp token/setup → WebSocket to edge → Envoy → GS → GS fetch user+channels → GS subscribes to CSs. 📄
- **Send message**: Client → Webapp → (store in Vitess) → AS → CS(owner(C123)) → broadcast to subscribed GSs → GS fanout to sockets. 📄
- **Transient event**: Client → GS → CS(owner) → broadcast to GSs → fanout; no persistence. 📄
- **Core sharding key**: `channel_id` hashed on the consistent hash ring. 📄
- **Ops numbers**: ~16M channels/CS host (peak), CS replace <20s, elevated latency <20s, global delivery ~500ms. 📄

## 14. Self-test questions

1. Why is the “multiplicative factor” (broadcasts per message) the main scaling concern?
2. Where does consistent hashing show up in the message send path?
3. What state does GS likely hold in memory, and why can’t it be fully stateless?
4. Why does CS broadcast to GSs instead of directly to clients?
5. Why do top-of-hour scheduled events create spiky graphs?
6. What makes presence scalable in this design?
7. What is the failure impact of replacing a CS, and why is it bounded?

<details><summary>Answer</summary>

1. Because the work is proportional to recipients, not sends; one send can become thousands of deliveries.  
2. AS/GS compute the CS owner from `hash(channel_id)` using the ring config.  
3. WebSocket sockets, user info, and per-channel subscriptions, enabling fast fanout and cleanup on disconnect.  
4. CS doesn’t own client sockets; GS does. Sending to GSs reduces cross-region copies and keeps local fanout near users.  
5. Many reminders/scheduled jobs fire on hour boundaries, causing synchronized bursts. 📄  
6. Clients only subscribe to presence for users currently visible, limiting fanout. 📄  
7. Elevated latency for <20 seconds for a subset of teams, because a replacement CS comes up quickly and only part of the keyspace moves. 📄  

</details>

## ✅ Source coverage map

| Source section / point | What it says (1 line) | Where covered in this note |
|---|---|---|
| Satellite analogy intro | Slack’s real-time broadcast resembles satellite broadcast | Blog in plain English (intro) |
| Scale claim | Millions of messages/day across millions of channels | Blog in plain English; §6 |
| Daily traffic shape | 9–5 local usage; peaks at 11am and 2pm; lunch dip; regional offsets | Blog in plain English; §5.6 |
| Services list | Core Java services: CS, GS, AS, PS | Blog in plain English; Keywords |
| CS description | CS are stateful, in-memory; hold some channel history | Blog in plain English; §5.1 |
| Consistent hashing mapping | CS mapped to subset of channels via consistent hashing | Blog in plain English; §1; §5.4 |
| 16M channels/host | At peak, about 16 million channels served per CS host | Blog in plain English; §5.1; §13 |
| “Channel” definition | Channel ID can represent user/team/enterprise/file/huddle/channel | Blog in plain English; Running example; Keywords |
| CHARMs role | Manage ring; replace unhealthy CS quickly | Blog in plain English; §5.4 |
| Under-20s replacement | New CS ready in under 20 seconds | Blog in plain English; §5.4; §6.3 |
| Latency impact bound | Elevated delivery latency for less than 20 seconds | Blog in plain English; §5.4; §8 |
| Consul diagram | CS registers; CHARM publishes ring config; AS/GS read config | §5.4 Mermaid “discovery diagram” |
| GS description | GS stateful/in-memory; holds user info and WS subscriptions; multi-region | Blog in plain English; §5.2 |
| Region draining | Seamlessly switch users from bad region to nearest good region | Blog in plain English; §8 |
| AS description | AS stateless/in-memory; interfaces Webapp and CS | Blog in plain English; §5.3 |
| PS description | PS in-memory; green dots; users hashed; visible-subset notifications | Blog in plain English; §5.5 |
| Client setup flow | Boot: token/setup from Webapp; WS to edge; Envoy→GS; GS fetch user channels; subscribe to CSs | Blog in plain English; §4.1 |
| Broadcast stats chart | Broadcast count differs from received count; multiplicative factor varies by region | Blog in plain English; §6.1 |
| Message send path | Webapp→AS→CS→GS→clients (A/B/C example) | Blog in plain English; §4.2 sequence diagram |
| Events definition | Events change client state; examples listed | Blog in plain English; Keywords |
| Spiky delivery graph | Regular spikes explained by top-of-hour scheduled events | Blog in plain English; §5.6; §8 |
| Transient events | Not persisted; typing example; alternate flow | Blog in plain English; §4.3; §5.7 |
| “What’s next” numbers | Tens of millions of channels/host; tens of millions clients; 500ms global delivery; linear scalability | Blog in plain English; §6; §13 |
| Hiring note | Mention of open role | Not relevant to system design; omitted intentionally |

## References

- Slack Engineering — Sameera Thangudu, “Real-time Messaging” (April 11, 2023): [https://slack.engineering/real-time-messaging/](https://slack.engineering/real-time-messaging/)
