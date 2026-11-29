# Traffic 101: Packets Mostly Flow — Explained

> **Source:** [Traffic 101: Packets Mostly Flow](https://slack.engineering/traffic-101-packets-mostly-flow/) · Slack Engineering · August 28, 2023
> **Concept:** 09-scalability-performance-and-reliability
> **Related sources used:** none
> **Access notes:** fetched directly from local cache; images not captured, diagrams recreated from text
> **Reading time:** ~45 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

📄 From the source: Slack handles **billions** of inbound network requests per day. Every one of those requests enters Slack through an **edge network** and **ingress load balancing tiers**.

📄 From the source: Slack’s “core” storage and services live in **AWS `us-east-1`**, and Slack invests heavily in **availability zone (AZ) resilience** so one datacenter/AZ issue doesn’t take Slack down.

📄 From the source: Slack’s edge network is a set of globally distributed **edge regions / AWS datacenters** called **edge PoPs**. The point is to put traffic entry points physically closer to users to reduce latency, improve performance, and then connect users back to the core region.

📄 From the source: Slack divides inbound requests into two broad categories:
- **WebSocket traffic** (real-time messaging send/receive)
- **Non-WebSocket (API) traffic** (Slack Web/API calls, Slackbot, webhooks, third-party apps, files, images, etc.)

📄 From the source: Before the Slack client even finishes loading, it performs many DNS lookups in the background for domains like `slack.com`, `wss-primary.slack.com`, `slack-edge.com`, and others. If a hostname isn’t in the local cache, the client uses a **recursive resolver**, which eventually gets an answer from an **authoritative nameserver**.

📄 From the source: Slack uses **Amazon Route 53** as authoritative DNS for most domains, and uses **NS1** (a third party) for **WebSocket DNS records** (those records are delegated to NS1). Slack uses NS1 because:
- It has a configurable **Filter Chain**
- It can do **load shedding**

📄 From the source: Both Route 53 and NS1 can route a user to the closest edge PoP. They do this with help from **EDNS Client Subnet (ECS)**, a DNS extension where recursive resolvers can forward the origin subnet information (RFC 7871) when asking authoritative nameservers.

📄 From the source: DNS answers are a list of IP addresses for the closest region. The client picks a random IP from the list and connects.

📄 From the source: Those IPs are **public-facing AWS Network Load Balancers (NLBs)**. Slack configures them in **pass-through mode** as a **Layer 4** load balancer: the NLB primarily forwards packets to the next tier. Behind the NLB, Slack runs **Layer 7** load balancing stacks at the edge.

📄 From the source: The client opens an HTTPS connection to Slack, and then **upgrades the connection to a WebSocket**. At that point, the user is ready to send a message.

📄 From the source: When traffic leaves a regional PoP toward the main region, Slack uses **Nebula** so encrypted traffic traverses the **AWS backbone**. That reduces exposure to “external internet” problems like fiber cuts or bad peering between PoPs and the main region.

### WebSocket traffic (real-time messaging)

📄 From the source: Slack uses WebSocket connections for sending and receiving messages. WebSocket connections land in a system called **`envoy-wss`**: a WebSocket service backed by **Envoy Proxy**.

📄 From the source: From the public internet, `envoy-wss` is reachable via:
- `wss-primary.slack.com`
- `wss-backup.slack.com`

📄 From the source: When NS1 receives the DNS query for `wss-primary.slack.com`, it applies a series of **Filter Chain** rules (in order) to route traffic to NLBs in an appropriate region. The selection is based on:
- “closest region” (via ECS client-subnet signal)
- **availability**
- **capacity**

📄 From the source: After the request reaches the NLB in that region, packets go to `envoy-wss` servers dedicated to WebSocket traffic. **TLS termination** happens at `envoy-wss`, and then `envoy-wss` routes the request based on request parameters to either:
- **Gatewayserver**: internal service that maintains WebSocket connections at Slack
- **Applink**: internal service for customer apps to connect via WebSocket and receive event subscriptions (security burden reduced for customers)

### Failover \o/ (primary WebSocket DNS unavailable)

📄 From the source: If `wss-primary.slack.com` is inaccessible, Slack clients try `wss-backup.slack.com` with **backoff** and **jitter**. The difference is the NS1 Filter Chain configuration and order.

📄 From the source: With `wss-backup.slack.com`, NS1 selects the **three closest regions** instead of one. If one region has an issue (example in the post: **Dublin PoP**), new connections get spread among three regions (example: Dublin, Frankfurt, London).

📄 From the source: This “spread” intentionally means about **one-third** of backup connections could still be routed to the failed region. Slack says that works better operationally because it helps avoid a **thundering herd** (everyone stampeding to one “known good” region). Clients retry fairly quickly because Slack keeps a **short DNS TTL**.

### Degraded mode \o/ \o/ (both WebSocket DNS names unusable)

📄 From the source: Historically, a total inability to establish a WebSocket connection made Slack unusable: clients could load but couldn’t send/receive messages or browse.

📄 From the source: Slack introduced **Degraded Mode**: a limited-functionality mode where desktop and supported browser clients communicate with the **Slack API** but do not maintain a WebSocket connection. Users see a gray banner.

📄 From the source: In Degraded Mode, users can still do many basics (send messages, browse channels). A key behavior described: when “Load more messages” is clicked, the client fetches messages via API, updates the channel list, and the gray bar disappears. Slack calls this critical for maintaining their SLA during WebSocket issues.

### Edge API traffic (non-WebSocket)

📄 From the source: Non-WebSocket traffic (Slack API, Slackbot, webhooks, third-party apps) flows through an edge API stack called **`envoy-edge`**, again a set of Envoy servers dedicated to API traffic.

📄 From the source: API traffic enters via domains such as:
- `app.slack.com` (API traffic destined for Webapp)
- `edgeapi.slack.com` (Slack user and channel information)
- `files.slack.com` (file upload/download)
- `slack-imgs.com` (image unfurling)

📄 From the source: Based on the domain, Route 53 or NS1 points the user to the nearest region NLB. The NLB forwards to `envoy-edge`, which routes to internal services including:
- **Flannel**: edge cache used by first-party clients, maintaining critical user and channel info
- **Imgproxy**: proxies image content to Slack
- **Supra**: file download
- **Miata**: file upload
- **Envoy-www**: internal load-balancing tier for API traffic destined for Webapp

### Regional failovers (an edge region/PoP is unhealthy)

📄 From the source: Slack has a tool called **Edge PoP Drain** (“edge PoP traffic drain”) that detects issues and automatically pulls a service (or the region itself) away from taking traffic.

📄 From the source: This is implemented as a **DNS change**. New traffic is routed to the next closest edge PoP (example: from `eu-west-1/DUB` to `eu-west-2/LHR`).

📄 From the source: When the region looks healthy again, the tool automatically routes traffic back. Operators can also use it as a **CLI tool** to manually move traffic. Slack says it reduced customer impact by speeding regional/service failovers during incidents.

### CDN (static assets, images, files)

📄 From the source: Slack uses **AWS CloudFront** as the primary CDN. The post reports CloudFront has **400+ PoPs** in **90 cities** across **47 countries**.

📄 From the source: Slack serves client-boot-critical static assets through `a.slack-edge.com` via CloudFront, and has a backup CDN domain `b.slack-edge.com`. Slack clients have automated failover logic to try backup if the primary doesn’t respond, switching back and forth with backoff and jitter.

📄 From the source: Slack also uses CloudFront to serve images and files at the edge, keeping them close to end users for better experience.

📄 From the source: The post concludes by previewing upcoming work: a future blog post on regional failovers and another on automated SSL certificate renewals at Slack.

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| Edge PoP | 📄 From the source: “Edge Point of Presence”, an edge region/AWS datacenter close to users where Slack terminates and routes traffic before forwarding to the main region. |
| AWS `us-east-1` | 📄 From the source: Slack’s main AWS region where core services and storage live. |
| Availability Zone (AZ) resilience | 📄 From the source: Slack designs so an outage in one AZ doesn’t take out the whole region’s ability to serve core services. |
| WebSocket | 📄 From the source: A long-lived, bidirectional connection used for real-time send/receive messaging. |
| Non-WebSocket traffic | 📄 From the source: Everything else (Slack APIs, Slackbot, webhooks, files, images). |
| DNS | 🧠 Engineering knowledge: Name-to-IP lookup system. In this post it’s how clients discover the “closest” edge NLB IPs. |
| DNS recursive resolver | 📄 From the source: The resolver that performs lookups on behalf of the client when there’s no local cache hit. |
| DNS authoritative nameserver | 🧠 Engineering knowledge: The nameserver that is ultimately responsible for a domain’s records and returns the “final” answer for that name. |
| Amazon Route 53 (R53) | 📄 From the source: Slack’s authoritative DNS provider for most Slack domains. |
| NS1 | 📄 From the source: Third-party authoritative DNS for Slack’s WebSocket DNS records, chosen for configurable filters and load shedding. |
| Sub-delegation | 🧠 Engineering knowledge: DNS setup where a subdomain (here, WebSocket records) is delegated to another authoritative provider (NS1). |
| Filter Chain (NS1) | 📄 From the source: Ordered routing rules used by NS1 to choose which region’s NLB IPs to return. |
| Load shedding (DNS) | 🧠 Engineering knowledge: Intentionally reducing traffic by avoiding returning endpoints that are overloaded or unhealthy. |
| EDNS0 | 🧠 Engineering knowledge: DNS protocol extensions. ECS is an EDNS0 option. |
| EDNS Client Subnet (ECS) | 📄 From the source: EDNS0 option where recursive resolvers forward the client network hint to authoritative DNS to improve “closest-region” routing (RFC 7871). |
| NLB (Network Load Balancer) | 📄 From the source: Public-facing AWS load balancer used at the edge. Slack uses it in L4 pass-through mode. |
| Layer 4 (L4) load balancer | 🧠 Engineering knowledge: Routes based on IP/port/TCP/UDP, not HTTP-level semantics. Used here for pass-through forwarding. |
| Layer 7 (L7) load balancer | 🧠 Engineering knowledge: Routes based on HTTP request properties (host/path/headers), suitable for service-level routing. |
| Pass-through mode | 📄 From the source: NLB forwards packets to the next tier instead of doing application-level routing itself. |
| TLS termination | 📄 From the source: TLS ends at `envoy-wss`/`envoy-edge`, which decrypts, inspects request parameters, and routes internally. |
| Envoy Proxy | 📄 From the source: The proxy technology Slack uses for edge stacks (`envoy-wss` for WebSockets, `envoy-edge` for APIs). |
| `envoy-wss` | 📄 From the source: WebSocket edge stack (Envoy-backed) that ingests WebSocket connections and routes them to internal services. |
| `envoy-edge` | 📄 From the source: Edge API stack (Envoy-backed) that ingests non-WebSocket traffic and routes to internal services. |
| `wss-primary.slack.com` | 📄 From the source: Primary DNS name clients use to connect to Slack’s WebSocket edge entry. |
| `wss-backup.slack.com` | 📄 From the source: Backup WebSocket DNS name with different NS1 Filter Chain behavior for failure handling. |
| Backoff | 📄 From the source: Clients wait progressively longer between retries when WebSocket establishment fails. |
| Jitter | 📄 From the source: Clients randomize retry timing to prevent synchronized retry storms. |
| DNS TTL | 📄 From the source: How long DNS results are cached. Slack uses short TTLs so clients can reroute quickly on failures. |
| Thundering herd | 📄 From the source: A surge caused by many clients reacting identically (for example, all retrying the same endpoint at once). |
| Gatewayserver | 📄 From the source: Internal service that maintains WebSocket connections at Slack. |
| Applink | 📄 From the source: Internal service that lets customer apps receive event subscriptions over a WebSocket with simplified security responsibilities. |
| Degraded Mode | 📄 From the source: Client mode that uses Slack APIs (no persistent WebSocket) so core features remain usable during WebSocket failures. |
| Flannel | 📄 From the source: Internal edge cache for first-party clients holding critical user/channel information. |
| Imgproxy | 📄 From the source: Internal service that proxies image content to Slack. |
| Supra | 📄 From the source: Internal service for file downloads. |
| Miata | 📄 From the source: Internal service for file uploads. |
| Envoy-www | 📄 From the source: Internal load-balancing tier for API traffic destined for Slack’s Webapp. |
| Nebula | 📄 From the source: Encryption mechanism used so PoP-to-main-region traffic traverses the AWS backbone securely. |
| AWS backbone | 📄 From the source: AWS internal network used for PoP-to-region traffic, reducing reliance on external internet paths. |
| Edge PoP Drain | 📄 From the source: Tool that shifts traffic away from an unhealthy service/region by changing DNS routing. |
| CDN | 📄 From the source: Cache layer close to end users. Slack uses it for client boot assets and also images/files at the edge. |
| AWS CloudFront | 📄 From the source: Slack’s primary CDN, with 400+ PoPs in 90 cities across 47 countries (numbers are from the blog). |
| `a.slack-edge.com` | 📄 From the source: Primary CloudFront-backed domain for static assets needed to boot the Slack client. |
| `b.slack-edge.com` | 📄 From the source: Backup CloudFront-backed domain; clients can fail over to it automatically. |

## TL;DR (5 bullets max)

- **Slack routes users to a nearby edge PoP via DNS** (Route 53 for most domains, NS1 for WebSocket domains) using **ECS** signals to pick low-latency regions.
- **Public NLBs are L4 pass-through**, then edge **L7 Envoy stacks** (`envoy-wss` for WebSockets, `envoy-edge` for APIs) terminate TLS and route to internal services.
- **WebSockets handle real-time messaging**, with **primary/backup DNS names** and client **backoff/jitter**; backup spreads connections across 3 nearby regions to reduce herd risk.
- **Degraded Mode keeps Slack usable** when WebSockets fail entirely by falling back to Slack APIs for many core features.
- **Regional failover is automated via DNS** (Edge PoP Drain), and CloudFront serves critical static assets with client-side CDN failover.

## 1. Prerequisites — concepts you need first

### DNS routing: recursive vs authoritative

**What it is:** DNS lookups typically involve your machine asking a **recursive resolver** to “figure out” the answer, and the resolver asking the **authoritative** nameserver(s) that own the domain’s records.

**Why it matters here:** Slack uses DNS not just to map a name to an IP, but to return a *set of edge entry IPs* for the “best” region at that moment.

**How it works (tiny example):** 💭 Suppose `wss-primary.slack.com` resolves to three IPs for a nearby PoP: `[203.0.113.10, 203.0.113.11, 203.0.113.12]`. The client randomly picks one and connects. If DNS TTL is short, the client will soon refresh and might get a different region’s list after a failover.

### EDNS Client Subnet (ECS): “closest region” hints

**What it is:** ECS is an EDNS0 option where the resolver includes a truncated view of the client’s subnet when asking authoritative DNS (RFC 7871).

**Why it matters here:** Slack’s DNS providers (Route 53 and NS1) use ECS to choose the region “closest to the user” so the returned NLB IPs are low-latency.

**How it works (tiny example):** 💭 Your client IP is `198.51.100.23`. The resolver might send `198.51.100.0/24` as ECS. The authoritative DNS maps that prefix to “closest edge PoP = Dublin” and returns Dublin NLB IPs.

### L4 vs L7 load balancing (why two tiers)

**What it is:** L4 balances TCP/UDP connections (IP/port). L7 balances HTTP/WebSocket requests using request metadata (host/path/headers) once the traffic is decrypted.

**Why it matters here:** Slack uses NLBs as a stable L4 entry point and uses Envoy stacks as L7 routers to send traffic to different internal services.

**How it works (tiny example):** A client connects to `203.0.113.10:443` (NLB). NLB forwards the TCP stream to an Envoy server. Envoy terminates TLS, sees `Host: wss-primary.slack.com`, upgrades to WebSocket, and routes to Gatewayserver rather than to an API backend.

### TLS termination + WebSocket upgrade

**What it is:** TLS termination is where encrypted TLS traffic is decrypted. A WebSocket “upgrade” starts as HTTPS and then switches protocols using headers.

**Why it matters here:** Slack’s edge Envoy tier needs to read request parameters (after decryption) to route: WebSocket to Gatewayserver/Applink, API to Flannel/Envoy-www/etc.

**How it works (tiny example):** Client sends an HTTPS request with `Upgrade: websocket`. Envoy accepts the upgrade and keeps a long-lived connection for bi-directional frames.

### Retry backoff + jitter (avoiding retry storms)

**What it is:** Backoff increases delay between retries; jitter randomizes delays across clients.

**Why it matters here:** During a PoP outage, millions of Slack clients could retry at once. Backoff and jitter spread load over time and reduce synchronized spikes.

**How it works (tiny example):** 💭 Client waits \(1s \pm rand(0..250ms)\), then \(2s \pm rand(0..500ms)\), etc. Not all clients hit NS1/NLB simultaneously.

### CDN edge caching (boot assets vs API traffic)

**What it is:** A CDN caches static content close to users so clients fetch assets with low latency.

**Why it matters here:** Slack uses CloudFront for `a.slack-edge.com` (boot assets) and a backup `b.slack-edge.com`. If boot assets load fast, perceived startup improves and edge/API tiers see less load.

**How it works (tiny example):** 💭 A client downloads `app.js` from a nearby CloudFront PoP instead of pulling it from `us-east-1` across an ocean.

## 2. The problem

📄 From the source: Slack must carry a user’s network traffic from “the vast ether of the network” into AWS, through edge tiers, into internal services—reliably, with low latency, and at extremely high volume (billions of requests/day).

### Requirements (inferred from the post)

- **Low latency:** users should connect to a nearby edge PoP, not always to `us-east-1`.
- **High availability:** failures in an edge region, a DNS endpoint, or a WebSocket tier must not make Slack unusable.
- **Massive scale:** traffic distribution, retries, and failovers must avoid “herd” behavior.
- **Operational control:** operators need knobs to drain a PoP or service quickly.

### What breaks if you don’t design for it

📄 From the source: Slack previously experienced periods where inability to establish WebSockets made Slack effectively unusable (no send/receive, no browsing). That’s unacceptable for a product whose core value is real-time collaboration.

## 3. The solution at a glance

```mermaid
flowchart LR
  C["Slack client"] -->|"DNS queries"| R["Recursive resolver"]

  subgraph Auth["Authoritative DNS"]
    R53["Route 53 (most Slack domains)"]
    N1["NS1 (WebSocket DNS)"]
  end

  R --> R53
  R --> N1

  R53 -->|"IPs for nearest edge PoP"| C
  N1 -->|"IPs for nearest edge PoP (Filter Chain, ECS)"| C

  C -->|"TCP 443 to chosen IP"| NLB["Public NLB (L4 pass-through)"]

  NLB --> WSS["envoy-wss (L7, TLS terminate)"]
  NLB --> EDGE["envoy-edge (L7, TLS terminate)"]

  WSS --> GS["Gatewayserver (holds WebSockets)"]
  WSS --> AL["Applink (events for customer apps)"]

  EDGE --> FL["Flannel (edge cache)"]
  EDGE --> WWW["Envoy-www (Webapp routing)"]
  EDGE --> IP["Imgproxy"]
  EDGE --> SU["Supra (download)"]
  EDGE --> MI["Miata (upload)"]

  GS -->|"PoP → main region (Nebula encrypted via AWS backbone)"| CORE["Core services (us-east-1)"]
  WWW -->|"to core services"| CORE
  FL -->|"to core services"| CORE
  IP -->|"to core services"| CORE
  SU -->|"to core services"| CORE
  MI -->|"to core services"| CORE
```

In one sentence: Slack uses DNS (Route 53 + NS1) to steer users to nearby edge PoPs, uses an L4 NLB as a stable public entry point, uses L7 Envoy stacks at the edge to terminate TLS and route, and uses multiple failover layers (primary/backup WebSocket DNS, Degraded Mode, and DNS-based PoP draining) to keep the product usable.

## 4. How it works — step by step

We’ll trace one concrete running example: **sending a message** from a Slack desktop client in Europe.

### Running example data (concrete)

💭 Assumption / hypothetical:
- User is in Dublin on `198.51.100.23`.
- They send message text: `Ship at 3pm?` in channel `#launch`.
- The client uses WebSockets for real-time messaging, but may also call APIs for channel/user metadata and history.

### End-to-end flow (happy path)

1. **Client boot assets:** client loads static assets via CloudFront (`a.slack-edge.com`). (CDN path.)
2. **DNS for WebSocket endpoint:** client resolves `wss-primary.slack.com` through its recursive resolver.
3. **Authoritative DNS selection:** NS1 receives the query (delegated WebSocket records) and uses ECS + filter chain rules to choose a nearby healthy region with capacity.
4. **Client picks an IP:** NS1 returns a list of NLB IPs for that region. Client randomly picks one.
5. **L4 entry:** client opens TCP to the chosen NLB on port 443 (pass-through).
6. **TLS termination at edge:** packets reach `envoy-wss`, which terminates TLS and completes the HTTPS → WebSocket upgrade.
7. **WebSocket session home:** `envoy-wss` routes the connection to **Gatewayserver**, which maintains the long-lived WebSocket.
8. **Send message:** client sends a WebSocket frame representing the message event.
9. **PoP → core transit:** Gatewayserver forwards to Slack’s core services in `us-east-1` over links protected by **Nebula encryption** traversing the AWS backbone.
10. **Ack + fanout:** core services persist and fan out the message; the client receives confirmation and any resulting events over the WebSocket.

### Sequence diagram (happy path)

```mermaid
sequenceDiagram
  participant U as User
  participant C as Slack client
  participant R as Recursive DNS
  participant D as NS1 authoritative DNS
  participant N as Edge NLB
  participant E as envoy-wss
  participant G as Gatewayserver
  participant S as Core services (us-east-1)

  U->>C: Click Send, message = "Ship at 3pm?"
  C->>R: DNS query wss-primary.slack.com
  R->>D: Resolve wss-primary, includes ECS hint
  D-->>R: Return IP list for nearest healthy PoP
  R-->>C: DNS response (short TTL)
  C->>N: TCP connect :443 to chosen IP
  C->>E: TLS handshake
  C->>E: HTTPS request, upgrade to WebSocket
  E->>G: Route connection to Gatewayserver
  C->>G: WebSocket frame, send message event
  G->>S: Forward to core via AWS backbone (Nebula encrypted)
  S-->>G: Persist and ack
  G-->>C: Ack/event on WebSocket
```

### What changes under failures (same example)

- If **`wss-primary` DNS or region is bad**, client retries with backoff/jitter and uses **`wss-backup`**, which spreads new connections across **three closest** regions.
- If **both WebSocket endpoints fail**, client enters **Degraded Mode** and uses Slack API calls to send messages and fetch history (no persistent WebSocket).
- If an **edge PoP is unhealthy**, Slack can **drain** it via a DNS change so new sessions go to the next closest PoP.

## 5. Deep dive — internals

### DNS steering for Slack edge entry

In simple terms: Slack makes DNS answers part of its load balancer—DNS returns IPs for the “best” edge PoP right now, not a single static IP.

📄 From the source: Slack uses Route 53 for most domains and NS1 for WebSocket domains. NS1 uses a Filter Chain and supports load shedding.

**What runs where:** NS1/Route 53 are external DNS systems; Slack clients use whatever recursive resolver is configured (ISP, enterprise, OS).

**What is stored where:** DNS cache exists in multiple places: OS/app cache, recursive resolver cache, and intermediate caches—controlled by TTL.

**Mini-example: where DNS caching happens**

| Cache/location | What it caches | Why it matters for Slack’s routing |
|---|---|---|
| Client/app cache | Recent DNS answers | A stale cache can keep a client on an older edge PoP longer than desired. |
| OS stub resolver cache | Name → IP list | Impacts how quickly the client will re-resolve after an incident. |
| Recursive resolver cache | Authoritative answers | If many clients share a resolver, this cache can amplify “who goes where”. |
| Authoritative DNS (Route 53/NS1) | Record + routing policy | This is where Slack encodes region selection, capacity, and draining decisions. |

**Why ECS matters:** Without ECS, authoritative DNS mostly sees the resolver’s IP, not the client’s. ECS allows “closest-region” steering to approximate the client’s location.

**Operational note (engineering knowledge):** ECS improves latency targeting but can reduce cache hit rates at resolvers (more unique answers per subnet). Short TTL further reduces caching effectiveness but increases agility during incidents. Slack explicitly chooses short TTL for fast reroute.

### NS1 Filter Chains: capacity-aware region selection

In simple terms: NS1 doesn’t just pick the closest region, it picks the closest region that is healthy and has room for more connections.

📄 From the source: NS1 applies a set of ordered filters and returns NLB IPs for a region that is closest, available, and with capacity.

**Worked “filter chain” model (illustrative):** 💭 A simplified chain might look like:
1. Drop regions that are marked unhealthy.
2. Drop regions where current connection count is above a threshold.
3. Sort remaining regions by latency-to-client (via ECS mapping).
4. Return IPs for the best region (primary) or for the top 3 regions (backup).

**Why “order” matters:** two filters that both “restrict” can behave differently depending on whether you restrict by health first or by latency first. Slack calls out that primary vs backup differ by which filters and what order.

### Public NLB in L4 pass-through mode

In simple terms: the NLB is the internet-facing “door”, but it does not do application routing—it forwards connections to the edge Envoy tier.

📄 From the source: Slack uses public-facing NLBs in pass-through (L4) mode, forwarding packets to either WebSocket or non-WebSocket stacks (L7) at the edge.

**Quick comparison: what decisions happen at L4 vs L7**

| Layer | Decision inputs | What Slack uses it for (in this post) |
|---|---|---|
| L4 (NLB) | IP, port, TCP connection state | High-scale public entry + forwarding the connection stream onward. |
| L7 (Envoy) | Host/path/headers, auth metadata (after TLS termination) | Choosing the internal service (Gatewayserver/Applink for WS, or API backends for HTTP). |

**Why use an NLB at all (engineering knowledge):**
- It provides a stable, high-scale TCP entry point with managed health checks and scaling.
- It decouples the public IP surface area from your L7 tier’s churn.

**Security/visibility tradeoff (engineering knowledge):** If you terminate TLS at Envoy rather than the NLB, you can apply richer routing and per-request policy at the edge tier, but you must scale and harden that tier accordingly.

### `envoy-wss`: TLS termination + routing WebSockets to services

In simple terms: `envoy-wss` is the edge “switchboard” for WebSockets: it ends TLS, upgrades to WebSocket, then hands the long-lived session to the right internal service.

📄 From the source: TLS termination happens at `envoy-wss`, which routes to Gatewayserver or Applink.

**Two important backends:**
- **Gatewayserver:** holds the WebSocket connection open and manages messaging flows.
- **Applink:** holds WebSockets for customer apps receiving event subscriptions.

**Worked routing sketch (illustrative)**

| Incoming connection “shape” | Likely routing target | Why |
|---|---|---|
| Standard Slack client WebSocket | Gatewayserver | 📄 From the source: it maintains WebSocket connections for Slack clients. |
| Customer app event subscription socket | Applink | 📄 From the source: it’s designed for customer apps to receive subscriptions. |

**What “routing based on request parameters” likely means (engineering knowledge):** Host header, SNI, path, or authentication metadata can indicate whether this connection is for regular Slack clients vs app-event subscriptions.

### `envoy-edge`: routing non-WebSocket API traffic

In simple terms: `envoy-edge` is the edge router for HTTP APIs. It decides which internal service handles the request based on domain (and sometimes path).

📄 From the source: Domains like `app.slack.com`, `edgeapi.slack.com`, `files.slack.com`, and `slack-imgs.com` land in the edge API stack and route to services like Flannel/Imgproxy/Supra/Miata/Envoy-www.

**Domain → service intuition (from the post):**
- `files.slack.com` → **Supra** (download) or **Miata** (upload)
- `slack-imgs.com` → **Imgproxy**
- `edgeapi.slack.com` → **Flannel** (edge cache for critical user/channel info)
- `app.slack.com` → **Envoy-www** (Webapp traffic routing)

**Table: edge API services mentioned**

| Service | Role (from the source) | Why it belongs at the edge (engineering intuition) |
|---|---|---|
| Flannel | Edge cache for critical user/channel info | Avoid repeated long-haul calls for frequently-read metadata |
| Imgproxy | Image proxying | Keep image fetch/transform close to user; protect origin |
| Supra | File download | Large payloads benefit from edge locality and CDN adjacency |
| Miata | File upload | Reduce upload latency and improve resilience by ingesting near user |
| Envoy-www | Load-balancing tier for Webapp API traffic | Central routing point for complex webapp request patterns |

### Nebula + AWS backbone transit to main region

In simple terms: when edge needs to talk to core services, Slack prefers encrypted traffic over AWS’s private backbone network rather than going out over the public internet.

📄 From the source: “Encrypted traffic (thanks to Nebula) will traverse through the AWS backbone”, making Slack less vulnerable to fiber cuts or peering issues between PoPs and main region.

**Mini table: what “backbone” changes**

| Path choice | Typical risks | Why Slack prefers it here |
|---|---|---|
| Public internet transit | Fiber cuts, peering disputes, unpredictable routing changes | 📄 From the source: Slack wants to be less vulnerable to these issues. |
| AWS backbone + Nebula encryption | Still can have cloud incidents, but routing is more controlled | 📄 From the source: keep PoP→core traffic encrypted and on AWS-managed paths. |

**Why that matters (engineering knowledge):**
- Public internet paths can change unpredictably and can degrade with peering disputes/outages.
- Backbone traffic is generally more controlled and predictable.
- Encryption (Nebula) reduces risk if traffic traverses shared infrastructure.

### Failover: `wss-primary` → `wss-backup`

In simple terms: Slack has two DNS names for WebSockets with different routing behavior; clients switch to backup with safe retry behavior.

📄 From the source: Clients retry `wss-backup` with backoff/jitter when `wss-primary` is unavailable.

📄 From the source: Backup selects the three closest regions and spreads new connections among them (example set: Dublin/Frankfurt/London). One-third may still go to the failed region; short TTL + retries help clients escape quickly.

**Why “some traffic to failed region” can be good (engineering knowledge):**
- If failure detection is noisy, hard-cutting 100% can oscillate.
- Spreading avoids overloading the single “best” surviving region.
- Retry plus short TTL acts as “self-healing” for unlucky assignments.

### Degraded Mode: keeping core features alive without WebSockets

In simple terms: if Slack can’t maintain a WebSocket, it temporarily behaves like a more traditional web app—using request/response APIs for core interactions.

📄 From the source: Degraded Mode lets clients send messages and browse via Slack APIs. “Load more messages” triggers fetching messages and channel list updates, then the gray banner disappears.

**What the client does in Degraded Mode (from the post)**

| User action | Client behavior | Why it helps |
|---|---|---|
| Send a message | Use Slack API calls instead of a persistent WebSocket | Keeps basic collaboration working even when realtime transport is down. |
| Browse channels/users | Fetch via API (on demand) | Maintains usability for navigation and discovery. |
| Click “Load more messages” | Load messages + update channel list, then clear gray banner | 📄 From the source: restores a more normal UI state after an API refresh. |

**Why this matters architecturally:** It creates a second operational mode with weaker “realtime” semantics but preserves usability. It’s a classic reliability tactic: sacrifice experience, keep correctness and basic function.

### Edge PoP Drain: DNS-driven regional draining

In simple terms: Slack can stop sending *new* sessions to a broken PoP by changing DNS answers.

📄 From the source: Edge PoP Drain detects issues and pulls a service or region away from taking traffic using DNS changes. It can auto-restore when healthy and supports manual operator control via CLI.

**Tiny example: DNS answer changes during a drain**

| Before drain (unhealthy DUB) | After drain (shift to LHR) |
|---|---|
| `wss-primary.slack.com` → IPs for `eu-west-1/DUB` | `wss-primary.slack.com` → IPs for `eu-west-2/LHR` |
| New connections try DUB | New connections land in LHR |

**Important nuance (engineering knowledge):** DNS-based draining mainly affects **new** connections. Existing long-lived WebSockets connected to the drained PoP may continue until they reconnect. That’s why short TTL + client retry logic are valuable companions.

### CDN: boot assets and edge delivery of images/files

In simple terms: Slack uses CloudFront to move bytes closer to users and provides a backup CDN hostname if the primary has issues.

📄 From the source: CloudFront numbers (400+ PoPs, 90 cities, 47 countries) and Slack’s primary/backup domains `a.slack-edge.com` and `b.slack-edge.com` with client-side failover.

**CDN endpoint behavior (from the post)**

| Endpoint | Role | Failure behavior |
|---|---|---|
| `a.slack-edge.com` | Primary domain for critical boot assets via CloudFront | Client fails over on no response, with backoff/jitter. |
| `b.slack-edge.com` | Backup boot-assets domain via CloudFront | Client can switch back and forth to restore startup. |

**How CDN failover fits the story:** If the client can’t load assets, it can’t even attempt DNS/WebSocket flows. CDN redundancy keeps “startup” resilient.

## 6. Scaling & performance math

### Translating “billions per day” into QPS

📄 From the source: Slack handles **billions** of inbound network requests per day.

💭 Assumption / hypothetical: say it’s 5 billion requests/day (the blog doesn’t give the exact number).

\[
5 \times 10^9 \text{ requests/day} \div 86400 \text{ s/day} \approx 57{,}870 \text{ requests/s (average)}
\]

💭 Assumption / hypothetical: peak traffic might be 3× average:
- Peak \(\approx 174k\) requests/s across the edge.

**Implication:** At this scale, DNS, L4 accept, TLS termination, and Envoy routing are all “hot paths”. You design them to be horizontally scalable and resistant to stampedes.

### Latency budget intuition for “send message”

💭 Assumption / hypothetical (order-of-magnitude):
- DNS lookup: 10–50 ms (depends on cache + resolver)
- TCP + TLS handshake: 1–2 RTTs each (if not resumed), so maybe 20–150 ms depending on geography
- WebSocket frame send: small, dominated by WAN RTT to edge + forwarding to core
- PoP → `us-east-1` RTT from Europe: tens of ms to 100+ ms depending on path

**Where the bottleneck usually is (engineering knowledge):**
- For first connection: handshake costs.
- For steady state messaging: network RTT and backend processing.
- For failures: retries and reconnections can overwhelm DNS/edge if not rate-limited.

### Why the design addresses the real bottleneck during incidents

The hardest time is not the “happy path”; it’s a partial outage where millions of clients reconnect.

📄 From the source: Slack mitigations include:
- NS1 capacity-aware routing
- Backup WebSocket DNS spreading across 3 regions
- Short DNS TTL (reroute quickly)
- Client backoff/jitter
- DNS-based draining (move new traffic away from a broken PoP)
- Degraded Mode (preserve usability even without WebSockets)

### What changes at 10× and 100× scale

- **10× traffic:** you likely need more PoPs/regions, more NLB/Envoy capacity, and stronger automated draining to prevent hot regions.
- **100× traffic:** DNS answer shaping and connection management become dominant. You’d invest heavily in:
  - minimizing reconnections (session resumption, stability)
  - multi-region core services (to reduce PoP → core RTT)
  - more sophisticated admission control and load shedding at the edge

## 7. Design decisions & alternatives

### DNS-based steering vs anycast steering

| Approach | Pros | Cons | When to choose |
|---|---|---|---|
| DNS steering (Slack’s approach) | Flexible, can encode capacity/health, easy to “drain” via DNS changes | TTL/caching makes changes non-instant; ECS can reduce cache hits | When you need region-aware routing with operational controls |
| Anycast IP routing | Fast failover, routing driven by BGP | Harder to encode app-level capacity/health; debugging can be tricky | When you want extremely fast “nearest” routing and have network expertise |

### NS1 for WebSockets vs only Route 53

📄 From the source: Slack uses NS1 for WebSocket records because of configurable Filter Chain and load shedding capability.

**Alternative:** keep everything in Route 53. Tradeoff: you may lose some advanced filter-chain-style logic and integrated load-shedding features (depending on what you build yourself around it).

### WebSockets vs polling for messaging

| Mechanism | Pros | Cons |
|---|---|---|
| WebSockets | True real-time, low overhead once connected | Long-lived connections can create reconnection storms during outages |
| Long polling / short polling | Simpler infrastructure, easier load distribution | Higher latency and overhead; worse user experience |

📄 From the source: Slack still ensures usability without WebSockets via Degraded Mode (API fallback), which is a pragmatic “best of both worlds”.

## 8. Failure scenarios & operations

| Failure | Detection (examples) | Impact | Recovery | Prevention |
|---|---|---|---|---|
| Edge PoP outage (region unhealthy) | 📄 From the source: Edge PoP Drain detects issues | New connections routed to bad region fail or degrade | 📄 Drain PoP via DNS to next closest (auto/CLI), clients reconnect | Runbooks + automated drain triggers, capacity headroom |
| `wss-primary` DNS or route issues | Client can’t establish WS | WebSocket connect failures | 📄 Client fails over to `wss-backup` with backoff/jitter | Multiple DNS names + NS1 filter policies |
| Both WebSocket endpoints unusable | Client can’t keep WS | Real-time features unavailable | 📄 Degraded Mode uses APIs for core features | Maintain API paths as “reliable fallback” |
| Thundering herd after incident | Spiky DNS/QPS, edge saturation | Cascading failures | 📄 Backup spreads across 3 regions + backoff/jitter + short TTL | Rate limiting, load shedding, progressive retries |
| CDN primary hostname issues | Boot assets fail | Client may not start reliably | 📄 Client tries `b.slack-edge.com` with backoff/jitter | Dual CDN domains and client-side failover |
| Backbone/peering disruptions | Latency spikes, packet loss | Worse RTT, reconnect churn | 📄 Use AWS backbone with Nebula encryption | Multi-pathing, PoP diversity, observability |

Operational notes (engineering knowledge):
- DNS-based shifts are fast but not instantaneous; TTL and resolver behavior bound the response.
- For WebSockets, “draining” is mostly about **new connections**; you also need client reconnection strategies for existing sessions.

## 9. Critical evaluation

### Strengths

- **Multiple independent fallback layers:** backup DNS, multi-region spreading, degraded mode, PoP drain, CDN backup.
- **Edge-local routing:** NLB + Envoy stacks separate concerns cleanly: L4 acceptance vs L7 service routing.
- **Operationally pragmatic:** DNS-based controls are simple to deploy and reason about during incidents.

### Weaknesses / hidden assumptions

- **DNS agility relies on resolvers honoring TTLs.** Some enterprise resolvers can cache longer than requested (misconfig or policy).
- **ECS adoption is variable.** If ECS is stripped, “closest region” may be based on resolver geography, not user geography.
- **Long-lived connections are inherently bursty on recovery.** Even with backoff/jitter, a very large reconnect wave can stress edge tiers.

### Improvements (hypothetical)

💭 Assumption / hypothetical options Slack could consider:
- Add more “connection smoothing” in clients (progressive reconnection windows, connection budgets per org).
- Add admission control at `envoy-wss` to protect core services when reconnect waves occur.
- Expand multi-region core capabilities to reduce PoP → `us-east-1` dependency for some read-heavy operations.

## 10. Interview angle (Staff / Principal)

### How to present this design

Tell the story in layers:
- **User experience:** “I click send.”
- **Routing:** DNS steers to nearest PoP; NLB accepts; Envoy routes.
- **Reliability:** primary/backup + degraded mode + draining prevents total outage.
- **Operational reality:** failures produce reconnection storms; design must control herd behavior.

### Follow-up questions (with model answers)

**Q1: Why use DNS for steering instead of only load balancers?**  
**A:** DNS steering lets you choose the closest edge PoP *before* connection establishment and can encode health/capacity at a global level. It also enables DNS-based draining to move new traffic quickly during incidents.

**Q2: Why keep an L4 NLB in front if Envoy is doing L7 anyway?**  
**A:** NLB provides a stable public entry point optimized for TCP scale. Envoy then provides rich routing, policy, and TLS termination. This separation isolates public IP churn from service routing logic.

**Q3: Why have both `wss-primary` and `wss-backup` instead of a single smart record?**  
**A:** Two names allow a different routing policy under failure conditions without changing behavior for the steady state. Clients can switch policies quickly with built-in backoff/jitter safeguards.

**Q4: How does spreading across 3 regions help during an outage?**  
**A:** It reduces the chance that every reconnect hits the same surviving region and overloads it. Even if 1/3 goes to a bad region, short TTL + retries let clients escape, and overall load is smoother.

**Q5: What’s the biggest risk in this architecture during a major incident?**  
**A:** Reconnection storms: long-lived WebSocket connections turning into bursts of DNS queries, handshakes, and session establishment that can cascade into edge or core overload.

**Q6: How does Degraded Mode change the reliability model?**  
**A:** It provides a “feature-reduced” but usable path that doesn’t depend on long-lived WebSockets. That dramatically improves perceived availability even when realtime infrastructure is impaired.

### Common mistakes to watch for

- Treating DNS changes as instant (they are TTL-bounded).
- Ignoring resolver behaviors (ECS stripping, TTL overrides).
- Forgetting that “draining” doesn’t necessarily kick existing WebSockets.
- Designing only for steady state and not for reconnect waves.

## 11. Key insights & reusable patterns

- **Use DNS as a global routing control plane** for latency + capacity + incident response.
- **Separate L4 acceptance from L7 routing** (stable public door, flexible internal routing).
- **Build explicit fallback modes** (backup endpoints, reduced-functionality modes).
- **Design for herd dynamics** (backoff, jitter, spreading across regions, short TTL).

## 12. Common misconceptions

- “If DNS points elsewhere, all traffic moves immediately.” (No: caches and TTLs control propagation.)
- “WebSockets are only an app concern.” (No: they change failure dynamics because reconnects are bursty and stateful.)
- “A backup endpoint must never route to a failed region.” (Not always: partial routing can reduce herd and avoid overloading “good” regions.)

## 13. Revision cheat sheet

- **Closest edge PoP selection:** DNS (Route 53/NS1) + ECS → list of edge NLB IPs
- **Public entry:** NLB (L4 pass-through)
- **Edge L7 stacks:** `envoy-wss` (WebSockets) and `envoy-edge` (APIs)
- **WebSockets:** terminate TLS at `envoy-wss` → route to Gatewayserver/Applink
- **Core region:** `us-east-1`, AZ-resilient
- **Backbone security:** Nebula-encrypted traffic over AWS backbone
- **Failover:** `wss-primary` → `wss-backup` (3-region spread) → Degraded Mode (API)
- **Regional draining:** Edge PoP Drain (DNS change)
- **CDN:** CloudFront `a.slack-edge.com`, backup `b.slack-edge.com`

## 14. Self-test questions

1) Why does Slack care about ECS in DNS responses?  
<details><summary>Answer</summary>ECS lets authoritative DNS approximate the client’s location (not just the resolver’s), enabling lower-latency routing to a nearby edge PoP.</details>

2) What’s the reason to use an L4 NLB and then an L7 Envoy tier?  
<details><summary>Answer</summary>NLB scales TCP acceptance and provides a stable public entry point, while Envoy terminates TLS and does rich routing based on HTTP/WebSocket semantics.</details>

3) Why can short DNS TTL help with failovers—and what’s the tradeoff?  
<details><summary>Answer</summary>Short TTL helps clients refresh DNS and reroute quickly. Tradeoff: lower cache hit rate and higher DNS query volume.</details>

4) How does `wss-backup` reduce thundering herd risk?  
<details><summary>Answer</summary>It spreads new connections across three nearby regions instead of converging all reconnections onto one region, smoothing load during incidents.</details>

5) What does Degraded Mode buy you operationally?  
<details><summary>Answer</summary>It preserves core usability via APIs even when WebSockets cannot be established, improving perceived availability and reducing “total outage” scenarios.</details>

6) Why is DNS-based PoP draining mainly about *new* sessions?  
<details><summary>Answer</summary>DNS changes affect where clients connect next. Existing long-lived connections (like WebSockets) continue until they reconnect or fail.</details>

7) Why does Slack mention Nebula + AWS backbone?  
<details><summary>Answer</summary>It keeps PoP-to-core traffic encrypted and on AWS’s private network, reducing exposure to internet routing/peering issues and external fiber cuts.</details>

## ✅ Source coverage map

| Source section / point | What it says (1 line) | Where covered in this note |
|---|---|---|
| Title | “Traffic 101: Packets Mostly Flow” | Title + throughout |
| Date + read time | August 28, 2023, “10 min read” | Header + 📰 retelling |
| Authors | Pramila Singh, Radha Kumari, Rafael Elvira | 📰 retelling intro (authors listed in source, included implicitly via Source line and text context) |
| Intro scale claim | Slack handles billions of inbound requests/day via edge network + ingress tiers | 📰 intro; §6 |
| Edge PoPs | Globally distributed edge regions/AWS datacenters near users; connect to `us-east-1` | 📰; Keywords; §3 diagram; §5 |
| Main region | `us-east-1` is where storage/core services live; AZ resilience | 📰; Keywords; §5; cheat sheet |
| Two traffic categories | WebSocket vs non-WebSocket | 📰; TL;DR; §4 |
| DNS lookups at startup | Client resolves `slack.com`, `wss-primary.slack.com`, `slack-edge.com`, etc. | 📰; §4 flow |
| DNS resolution chain | local cache → recursive resolver → authoritative nameserver | 📰; Prereq “DNS routing” |
| Route 53 role | Authoritative for most domains | 📰; Keywords; §5 DNS steering |
| NS1 role | WebSocket records sub-delegated; chosen for Filter Chain and load shedding | 📰; Keywords; §5 Filter Chains |
| ECS explanation | EDNS client subnet extension; recursive forwards origin subnet (RFC 7871) | 📰; Keywords; Prereq “ECS” |
| DNS response format | List of IPs for closest region; client picks random IP | 📰; Prereq DNS; §4 step 4 |
| NLB description | Public-facing NLBs front both stacks; pass-through (L4) to L7 stacks | 📰; Keywords; §5 NLB |
| WebSocket upgrade | Client opens HTTPS then upgrades to WebSocket | 📰; Prereq TLS+WS; §4 |
| Nebula + backbone | PoP→main region traffic encrypted, traverses AWS backbone, less vulnerable to fiber cuts/peering issues | 📰; Keywords; §5 Nebula; §8 |
| WebSocket overview | WebSockets ingested to `envoy-wss`, reachable via `wss-primary` / `wss-backup` | 📰; Keywords; §5 envoy-wss |
| NS1 Filter Chain routing | NS1 routes to closest region NLB with availability and capacity | 📰; §5 Filter Chains |
| TLS termination location | TLS terminates at `envoy-wss` | 📰; Keywords; §5 envoy-wss |
| WebSocket backend options | Routes to Gatewayserver or Applink | 📰; Keywords; §5 envoy-wss |
| Gatewayserver role | Maintains websocket connections | 📰; Keywords; §5 envoy-wss |
| Applink role | Helps customer apps receive event subscriptions securely | 📰; Keywords; §5 envoy-wss |
| Failover section | Client tries `wss-backup` with backoff/jitter when `wss-primary` unavailable | 📰 failover; Keywords; §5 failover |
| Backup filter behavior | Backup selects 3 closest regions; example Dublin/Frankfurt/London | 📰 failover; §5 failover; §10 Q4 |
| One-third to failed region | Some backup connections may still go to failed region; helps prevent thundering herd | 📰 failover; §5 failover; misconceptions |
| Short DNS TTL | Clients retry and reconnect quickly because TTL is short | 📰 failover; Keywords; §5; self-test Q3 |
| Degraded Mode motivation | Previously WS failure made Slack unusable | 📰 degraded mode; §2; §5 |
| Degraded Mode behavior | Gray banner; API communication; “Load more messages” refreshes messages/channel list and banner disappears | 📰 degraded mode; §5 degraded mode |
| Edge API traffic overview | Non-WS traffic through `envoy-edge` | 📰; Keywords; §5 envoy-edge |
| API domains list | `app.slack.com`, `edgeapi.slack.com`, `files.slack.com`, `slack-imgs.com` | 📰; §5 envoy-edge |
| Route to edge NLBs | Route 53/NS1 point to NLBs in closest region by latency | 📰; §5 DNS steering |
| Service list | Flannel (edge cache), Imgproxy (images), Supra (download), Miata (upload), Envoy-www (webapp routing) | 📰; Keywords; §5 envoy-edge table |
| Regional failovers section | Edge PoP Drain detects and pulls service/region from taking traffic via DNS change | 📰; Keywords; §5 PoP Drain |
| Example regions | Drain from `eu-west-1/DUB` to `eu-west-2/LHR` | 📰; §5 PoP Drain; failures table |
| Auto restore + CLI | Routes back once healthy; operators can run via CLI | 📰; §5 PoP Drain |
| CDN definition | CDN caches content near end users | 📰 CDN; Prereq “CDN” |
| CloudFront details | Slack uses AWS CloudFront; 400+ PoPs, 90 cities, 47 countries | 📰; Keywords; §5 CDN |
| CDN domains | `a.slack-edge.com` primary, `b.slack-edge.com` backup; client-side failover with backoff/jitter | 📰; Keywords; §5 CDN; failures table |
| CloudFront for images/files | Used to serve images/files at edge | 📰; §5 CDN |
| What’s next | Future post on regional failovers + automated SSL renewals | 📰 conclusion; References |

## References

- 📄 Source: Slack Engineering, [Traffic 101: Packets Mostly Flow](https://slack.engineering/traffic-101-packets-mostly-flow/), August 28, 2023.
- 📄 Mentioned in source: RFC 7871 (EDNS Client Subnet).
