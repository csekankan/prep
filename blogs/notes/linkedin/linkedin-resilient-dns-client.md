# Building a resilient DNS client for web-scale infrastructure — Explained

> **Source:** [Building a resilient DNS client for web-scale infrastructure](https://www.linkedin.com/blog/engineering/infrastructure/building-a-resilient-dns-client-for-web-scale-infrastructure) · LinkedIn · April 16, 2025
> **Concept:** 09-scalability-performance-and-reliability
> **Related sources used:** none
> **Access notes:** fetched directly; images not captured, diagrams recreated from text.
> **Reading time:** ~50 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

📄 From the source: LinkedIn serves over **one billion members** and runs a very large fleet of Linux hosts. DNS is foundational for everything because it maps names (like a service hostname) to IP addresses. Even if the DNS *servers* are redundant, the DNS *client side* can still become a single point of failure for applications if it’s slow, buggy, or impossible to debug.

📄 From the source: DNS infrastructure has two sides:
- **Server side**: stores and serves DNS records.
- **Client side**: caches records close to applications, often on the same host.

📄 From the source: For years, LinkedIn used **NSCD** (Name Service Cache Daemon) as the on-host DNS caching client. As the fleet grew, NSCD didn’t scale well operationally:
- **Poor visibility** into what it was doing.
- **Weak debugging tools**, making incidents slow and painful to troubleshoot.

📄 From the source: They evaluated existing alternatives like **systemd-resolved** and **Unbound**, but those didn’t fully meet their goals for **reliability, scalability, and visibility**.

📄 From the source: So they built **DCL (DNS Caching Layer)**: a high-performance, resilient DNS client cache that runs on every host and becomes a critical part of LinkedIn’s infrastructure. The blog explains its architecture, features, testing, rollout, and the observability improvements it unlocked.

📄 From the source: **How DCL is deployed**:
- It runs as a **daemon** on each host.
- It listens on **`localhost:53`** by default.
- Hosts redirect DNS queries to it by putting **localhost** in **`/etc/resolv.conf`** (so all normal OS DNS resolution paths “naturally” go through DCL).
- It supports **UDP and TCP**, so it can handle **truncated** DNS replies safely (when UDP isn’t enough).
- It ships with a **CLI diagnostic utility** to inspect performance and statistics.
- It’s managed as a **systemd service**, which gives reliable startup and allows resource constraints and security restrictions.

📄 From the source: **Configurability** is a key goal:
- Cache size and caching behavior are configurable.
- Behavior can differ by **record type** and by **DNS return code**.
- Policies can be customized per **individual domain name**.

📄 From the source: DCL adds two features to improve reliability:
- **Adaptive timeout**: instead of a fixed 5-second timeout, DCL adapts timeouts based on real-time latency measurements, inspired by **RFC 6298**.
- **Exponential backoff**: reduces load on upstream DNS servers that are already degraded.

📄 From the source: DCL also does proactive upstream protection:
- It tracks upstream error rates.
- If an upstream endpoint exceeds a failure threshold, DCL **isolates** it.
- Isolated servers get periodic **health checks** and return to service when healthy.
- If a query fails, DCL immediately retries against a healthy upstream.

📄 From the source: This mechanism has prevented major incidents, including ones where an upstream was misconfigured: the server was “reachable” on the network but unhealthy for DNS, so naïve clients would keep sending it traffic and amplify the incident.

📄 From the source: DCL supports **dynamic configuration management**:
- Config changes can be applied in real time **without restart or reload**.
- DCL can validate and deploy new configuration while continuing to serve queries.
- Code upgrades can also happen without service disruption.

📄 From the source: DCL reduces cache-related tail latency issues by:
- **Warm cache**: proactively refreshes entries before expiration so records “remain valid at all times”.
- **Cache preservation across restarts**, preventing query spikes and latency spikes during daemon restarts or reloads.

📄 From the source: **Production readiness testing** is heavy because DNS is critical:
- DCL is written in **Go**, with unit tests and strong coverage.
- Docker-based **end-to-end** tests cover functionality.
- An **open-source DNS compliance test suite** checks RFC conformance.
- LinkedIn invested in **A/B testing** DCL versus other DNS clients over extended periods, focusing on behavior, scalability, and resource efficiency.
- They did **penetration testing** to meet internal security standards.
- They validated correctness across **Java, Go, Python** (different DNS library behaviors).
- They validated across OSes including **RedHat** and **Azure Linux**.

📄 From the source: **Deployment methodology** had to avoid correlated failures because DCL runs on every host. They used a multi-layer rollout in three phases:
1. Install DCL everywhere but do not affect live DNS traffic. Use health checks, metrics, alerts to validate.
2. Gradually shift DNS traffic from NSCD to DCL (small subset → expand).
3. Stop NSCD after DCL is fully validated.

📄 From the source: They also built an **external health checker** that runs alongside DCL on every host:
- It periodically checks DCL health.
- If DCL is unhealthy, the host switches quickly to **cacheless mode** (no local DNS cache) and alerts the DNS SRE team.
- If the failure persists for more than **15 minutes**, NSCD is temporarily restarted to restore caching.
- They note they have **never needed to invoke NSCD** in production due to the validation and testing.

📄 From the source: **Observability and metrics** is one of DCL’s biggest wins:
- DCL exports per-query metrics, and when aggregated fleet-wide, these enable better alerting, debugging, and forecasting.
- This visibility helps detect upstream problems earlier and reduce the time it takes to find the root cause.

📄 From the source: **Smart DNS alerting** became feasible client-side:
- DNS traffic volume varies enormously: some hosts are low-frequency; others can do **100K QPS** (proxy / intermediary hosts).
- Server-side monitoring is noisy at this scale.
- With DCL, they can alert based on **fleet-wide aggregate patterns**.
- Example: alert when **5% of total DNS queries fail**, paging only for meaningful issues.

📄 From the source: For diagnostics, they balanced “what we want” vs “what it costs”:
- **Granular metrics**: they found a set of DNS parameters that can be exported as metrics without exploding label cardinality (small label span).
- **Scalable logs**: they log per-query details for deeper analysis (since per-query-as-metrics is impractical). They use log rotation to limit host footprint, and ship logs to a centralized logging system for analytics and security monitoring. Log level can be changed at runtime (info → debug) without restarts.
- **Query tracing and process profiles**: they added an on-demand tracing mode that captures each DNS message and identifies the *client process* that originated the query. They do this by backtracking the **UDP source port** used for the DNS query. Trace output is written as **binary files** and can be decoded to human-readable output.

📄 From the source: They built dashboards at multiple granularities (from SLI level down to per-host). Dashboard categories include:
- High-level SLIs
- Upstream server health
- Latency breakdown across the resolution path
- Per-host visibility
- Long-term trends (capacity planning, QPS growth, IPv6 adoption)
- Resource monitoring

📄 From the source: Alerting pipelines lack good end-to-end test frameworks, so they used dashboards as a workaround:
- Visualize the alert expression in a dashboard
- Overlay the threshold on historical data
- Check whether it would have fired at the expected times

📄 From the source: **DCL at scale** outcomes:
- DCL has served all internal DNS queries fleet-wide for **over a year**.
- It processes **over millions of queries per second**.
- It reduces DNS resolution latency to **sub-millisecond levels for most requests**.
- Its fault detection and isolation masks failures and prevents application impact.
- Its validation layer prevented multiple misconfiguration errors.
- Its visibility reduced **MTTD** for infrastructure outages from **hours to minutes**.
- It helps identify heavy DNS users and supports capacity planning.

📄 From the source: The post ends with acknowledgements, listing many individual contributors and leadership support for the project (including Neil Pinto).

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| DNS | The naming system that maps domain names to IP addresses, using a request/response protocol (often UDP) and heavy caching. |
| DNS client | The component on a host that sends DNS queries on behalf of applications and typically caches responses close to the application. |
| Stub resolver | The OS/library piece (often in libc) that applications call (e.g., `getaddrinfo`), which forwards queries to configured resolvers in `resolv.conf`. |
| Recursive resolver | An upstream DNS server that performs recursion: it walks the DNS hierarchy (root → TLD → authoritative) and returns a final answer to the client. |
| Authoritative DNS server | The server that is the source of truth for a zone (e.g., `linkedin.com`) and returns definitive records for names in that zone. |
| `A` / `AAAA` records | DNS record types mapping a name to an IPv4 (A) or IPv6 (AAAA) address. |
| TTL (time-to-live) | The cache lifetime attached to a DNS record, controlling how long clients/resolvers may reuse an answer before revalidating. |
| Negative caching | Caching of failures like NXDOMAIN (name doesn’t exist) to avoid repeated expensive lookups and reduce load. |
| NXDOMAIN / SERVFAIL | Common DNS return codes, “name does not exist” vs “server failure”, which clients often handle differently. |
| `resolv.conf` | The per-host configuration file that tells the stub resolver which DNS server(s) to query (LinkedIn points this at `localhost`). |
| `localhost:53` | DNS uses port 53. DCL listens locally so the host’s normal DNS stack routes queries through it. |
| UDP vs TCP in DNS | DNS usually uses UDP for low latency, but switches to TCP when responses are truncated or large. |
| Truncated response | A DNS response that sets the TC bit, telling the client to retry using TCP because the UDP payload limit was exceeded. |
| NSCD | Name Service Cache Daemon, a legacy Linux caching daemon for name service lookups, used by LinkedIn before DCL. |
| systemd-resolved | A modern Linux resolver service that can cache and manage DNS; evaluated but didn’t satisfy LinkedIn’s needs. |
| Unbound | A widely used validating recursive resolver that can also act as a local caching resolver; evaluated but not chosen for this role. |
| DCL (DNS Caching Layer) | LinkedIn’s custom on-host DNS caching daemon that replaces NSCD and adds resilience + observability features. |
| Daemon | A long-running background process on a host, typically managed by init/systemd. |
| systemd service | How DCL is managed on hosts, enabling auto-start, resource limits, and security sandboxing. |
| Adaptive timeout | DCL’s behavior of adjusting query timeouts based on observed latency instead of using a fixed timeout. |
| RFC 6298 | A standard for computing retransmission timeouts (RTO) in TCP, used as inspiration for adaptive timeout logic. |
| Exponential backoff | A retry strategy where wait time increases exponentially after failures, reducing load on struggling upstreams. |
| Upstream isolation | Temporarily removing an unhealthy upstream server from selection when error rates exceed a threshold. |
| Health check | A periodic probe to determine whether an isolated upstream (or DCL itself) has recovered and can safely rejoin. |
| Warm cache | Proactive refreshing of cache entries before expiry so requests avoid cache misses and latency spikes. |
| Cache persistence | Preserving cached entries across DCL restarts so restarts don’t cause fleet-wide cache cold-start load spikes. |
| A/B testing | Running DCL and alternative clients in parallel across subsets of the fleet to compare behavior and performance. |
| DNS compliance test suite | An external open-source suite that checks client behavior against DNS RFC expectations. |
| Penetration testing | Security testing to ensure DCL meets internal security standards before fleet-wide deployment. |
| Metrics label span | The number of distinct label values in a metric. Keeping this small prevents runaway cardinality costs. |
| Log rotation | Rotating log files on-host to cap disk usage, important when logging high-volume DNS query data. |
| Centralized logging system | A fleet-wide system that ingests logs for querying, analytics, and security monitoring. |
| Query tracing | On-demand capture of detailed DNS query/response traffic plus attribution to the initiating client process. |
| UDP source port attribution | DCL’s approach to identify the client process by tracing the UDP port used for the DNS query. |
| Cacheless mode | A fallback mode where DNS resolution continues but without local caching, used when DCL is unhealthy. |
| MTTD | Mean Time To Detect. DCL’s visibility reduces detection time for infrastructure outages. |
| SLI | Service Level Indicator, e.g. query success rate or latency percentiles, used for dashboards and alerting. |

## TL;DR (5 bullets max)

- **DCL is LinkedIn’s on-host DNS caching daemon** (listening on `localhost:53`) that replaces NSCD to improve reliability and visibility at fleet scale.
- **Resilience comes from adaptive timeouts, exponential backoff, and upstream isolation**, so the client doesn’t amplify upstream failures.
- **Latency stability comes from warm cache + cache persistence**, preventing cold-start spikes during restarts and reducing tail latency.
- **Fleet-wide observability from client-side metrics/logs/tracing** enables smarter alerting (e.g., alert if 5% of all queries fail) and faster debugging.
- **Rollout safety comes from phased deployment + an external health checker**, with cacheless fallback and a “restart NSCD after 15 minutes” last resort that hasn’t been needed.

## 1. Prerequisites — concepts you need first

### 1.1 DNS resolution path on a Linux host (stub resolver → configured resolver)

**What it is:** DNS resolution is usually initiated by application code calling a library function like `getaddrinfo("name")`. That doesn’t speak to root DNS servers directly. Instead, the OS’s **stub resolver** reads `resolv.conf` and forwards the query to one or more configured DNS servers (often a local cache, then upstream recursive resolvers).

**Why it matters here:** DCL works because LinkedIn can “drop it into” the standard Linux flow by setting `resolv.conf` to point at **localhost**. That means every language/runtime (Java, Go, Python) benefits without per-app changes, and DCL can centrally implement caching, timeouts, and observability.

**How it works (worked example):**

```text
App (Java/Go/Python)
  |
  | 1) getaddrinfo("orders.service.linkedin.internal")
  v
libc stub resolver
  |
  | 2) reads /etc/resolv.conf -> nameserver 127.0.0.1
  v
Local resolver on 127.0.0.1:53  (DCL replaces NSCD here)
  |
  | 3) either answers from cache or forwards upstream
  v
Upstream recursive DNS server(s)
  |
  | 4) does recursion and returns final A/AAAA answer
  v
libc returns IP(s) to the app
```

🧠 Engineering knowledge: DCL is conceptually a “resolver front-end” that sits between the stub resolver and upstream recursive resolvers, but it runs on every host so it can cache locally and provide host-level attribution and debug data.

### 1.2 TTLs and DNS caching semantics (positive + negative caching)

**What it is:** A DNS answer comes with a **TTL**. Caches are allowed to reuse the answer until TTL expiry. There are also **negative responses** (like NXDOMAIN) that can be cached to avoid repeated failures hammering upstream servers.

**Why it matters here:** DCL is a cache, so it must decide how long to keep records, when to refresh them (warm cache), and how to behave when upstream answers are errors. The blog explicitly calls out configurable behavior “for different record types and return codes”.

**How it works (tiny timeline example):**

```text
Assume a record:
  orders.service... -> 10.0.8.12  TTL=30s

t=0s   first lookup -> cache miss -> upstream -> store with expires_at=t+30
t=10s  lookup -> cache hit -> returns instantly
t=27s  lookup -> cache hit, but DCL warm-refreshes in background (proactive)
t=30s  if refresh succeeded -> cache stays "hot" with a new expires_at
       if refresh failed -> behavior depends on policy (serve stale? retry? error)
```

🧠 Engineering knowledge: Warm-refresh is a standard trick to reduce “tail latency spikes” caused by many entries expiring at once (a “thundering herd” of misses). You can’t invent LinkedIn’s exact stale-serving policy from this post, so treat any specific stale-while-revalidate detail as hypothetical.

### 1.3 On-host DNS caching layers (NSCD, systemd-resolved, Unbound) and why they differ

**What it is:** Linux hosts can run a local resolver/cache. Some are general-purpose (systemd-resolved), some are full recursive resolvers (Unbound), and some are legacy caches for name service lookups (NSCD). They differ in feature set, debuggability, and how easily they integrate with fleet-wide observability.

**Why it matters here:** The blog’s “why” is that NSCD couldn’t keep up operationally, and off-the-shelf alternatives didn’t match the combination of reliability + visibility LinkedIn needed. Understanding the common options clarifies why “build vs buy” might flip at web scale.

**How it works (comparison sketch):**

```text
NSCD:
  - legacy cache daemon
  - caches name service lookups
  - limited fleet observability / debugging (per LinkedIn)

systemd-resolved:
  - integrates with systemd
  - caching + link-specific DNS config
  - good general-purpose behavior, but may not expose the exact knobs/visibility needed

Unbound:
  - full recursive resolver, can validate DNSSEC
  - can run locally as caching resolver
  - heavier feature set, operationally different from a "simple client cache"
```

🧠 Engineering knowledge: “Best” depends on constraints. A custom cache layer can prioritize exactly what matters most in a large fleet: predictable performance, safe rollouts, and metrics that are designed for aggregation at scale.

### 1.4 UDP vs TCP in DNS (and what “truncated” means)

**What it is:** DNS traditionally uses UDP for speed. But UDP responses have size limits. If a response won’t fit, the server can set the **TC (truncated)** bit, and the client should retry over TCP to get the full answer.

**Why it matters here:** DCL explicitly supports UDP and TCP “to handle truncated queries”, so correctness depends on getting this fallback right. If a client fails to retry over TCP, it can treat valid answers as failures and cause outages.

**How it works (message-level example):**

```text
Client -> UDP query:  QNAME=big-record.example  QTYPE=TXT
Server -> UDP response: TC=1  (truncated)
Client -> TCP connect :53
Client -> TCP query   (same question)
Server -> TCP response (full answer)
```

🧠 Engineering knowledge: Truncation can happen more often with modern DNS (DNSSEC, large TXT records, many A/AAAA records). Supporting TCP well is part of “resilient client” engineering.

### 1.5 Timeouts, retries, and RFC 6298-style adaptive timeout (why fixed 5s is bad)

**What it is:** A timeout is “how long you wait before declaring a query failed”. A fixed default (like 5 seconds) is usually too conservative for healthy networks (adds tail latency) and too aggressive or noisy for unhealthy ones (causes retry storms). RFC 6298 describes how TCP computes an adaptive **RTO** based on measured RTT and variance.

**Why it matters here:** DCL’s adaptive timeout is one of the two features the blog highlights. The key idea is to adjust to the real observed DNS latency in the current environment, so you fail fast when you should, but don’t create spurious retries when the system is just a bit slower.

**How it works (small numbers, inspired by RFC 6298):**

```text
Keep two rolling values:
  SRTT = smoothed RTT estimate
  RTTVAR = smoothed RTT variance

Then set:
  RTO = SRTT + 4 * RTTVAR

Example measurements (ms): 2, 3, 2, 50 (spike)
  Early on: SRTT ~2-3ms, RTTVAR small -> RTO maybe ~10ms
  After spike: RTTVAR increases -> RTO increases temporarily
```

🧠 Engineering knowledge: The exact constants and smoothing factors matter, but the interview-level lesson is: **adaptive** timeouts prevent both “always wait 5 seconds” and “hammer with retries” extremes.

### 1.6 Circuit-breaker style upstream isolation + exponential backoff

**What it is:** When an upstream dependency fails, you often want to (a) reduce traffic to it quickly, and (b) avoid retrying so aggressively that you make recovery harder. “Upstream isolation” is a circuit-breaker pattern: detect high error rates → stop sending normal traffic → periodically probe → restore when healthy. Exponential backoff is a retry pacing strategy to reduce load during failure.

**Why it matters here:** The blog describes DCL tracking upstream error rates, isolating unhealthy endpoints, health-checking them, and retrying failed queries against healthy servers. This stops a degraded upstream from turning into a fleet-wide incident.

**How it works (state machine sketch):**

```text
Upstream endpoint states:
  Healthy -> (error_rate > threshold) -> Isolated
  Isolated -> (health check passes) -> Healthy

Client behavior:
  - pick from Healthy set
  - if a query fails, retry immediately with another Healthy endpoint
  - if all endpoints are unhealthy, back off exponentially
```

🧠 Engineering knowledge: The hard part is tuning thresholds so you isolate true failures quickly without flapping due to noise. Fleet-wide observability helps validate these choices.

## 2. The problem

📄 From the source: LinkedIn’s infrastructure is “web-scale” and depends on DNS for basic connectivity across a huge ecosystem of services. DNS server infrastructures are typically redundant, but the **client cache on hosts** can still cause widespread problems:
- If it fails, everything that relies on DNS sees increased latency or outages.
- If it is opaque, debugging is slow and expensive.

📄 From the source: Their legacy on-host caching client was **NSCD**, which became a poor fit as the fleet scaled:
- Insufficient visibility into behavior.
- Poor debugging tooling.

📄 From the source: They evaluated well-known alternatives (systemd-resolved, Unbound) but still had gaps versus requirements.

**Functional requirements (implied by the post):**
- Integrate with Linux’s standard resolution path (`/etc/resolv.conf`).
- Cache DNS records and handle different record types and response codes.
- Correctly support UDP and TCP (including truncation fallback).
- Provide safe config updates and safe rollouts.

**Non-functional requirements (explicit and implied):**
- **High availability** on every host.
- **Resilience** to upstream DNS degradation (don’t amplify outages).
- **Low latency** (including tail latency).
- **Operational visibility**: metrics, logs, tracing, dashboards, alerting.
- **Fleet-wide deployability**: bugs/misconfigs must not cause correlated failure.

## 3. The solution at a glance

```mermaid
flowchart LR
  App["Applications (Java, Go, Python)"] --> Stub["Stub resolver (libc)"]
  Stub -->|"reads '#quot;/etc/resolv.conf#quot;' nameserver=127.0.0.1"| DCL["DCL daemon (localhost:53)"]

  DCL --> Cache["On-host cache (warm + persistent)"]
  DCL --> Policy["Policy/config (per domain, type, rcode)"]
  DCL --> UPool["Upstream DNS resolver pool"]
  UPool -->|"UDP normally, TCP on truncation"| Upstream["Upstream recursive DNS servers"]
  Upstream --> Auth["Authoritative DNS (internet or internal)"]

  DCL --> Metrics["Per-query metrics"]
  DCL --> Logs["Rotated logs"]
  DCL --> Trace["On-demand query tracing (binary)"]
  Metrics --> Fleet["Fleet-wide aggregation"]
  Logs --> Fleet
  Trace --> Fleet

  CLI["DCL CLI utility"] --> DCL
  Systemd["systemd service manager"] --> DCL
  Health["External health checker"] --> DCL
```

📄 From the source: DCL is a per-host daemon that becomes the host’s resolver by pointing `resolv.conf` at localhost. It caches records, adapts timeouts based on observed latency, backs off when upstreams degrade, isolates unhealthy upstream endpoints, and exposes rich metrics/logs/tracing that can be aggregated across the fleet.

## 4. How it works — step by step

**Running example (💭 Assumption / hypothetical):** A service process on a host needs to connect to `db.shard7.linkedin.internal` and performs a DNS lookup for `A` and `AAAA` records.

### 4.1 Numbered end-to-end flow

1. The application calls `getaddrinfo("db.shard7.linkedin.internal")`.
2. The stub resolver reads `/etc/resolv.conf` and sees `nameserver 127.0.0.1`.
3. The stub resolver sends a DNS query to `127.0.0.1:53` (DCL), usually over UDP.
4. DCL checks its cache for `(name, type)`:
   - If there is a valid cached entry, DCL returns it immediately (sub-millisecond for most requests at scale, per the post).
   - If the entry is close to expiry, DCL may start a warm-refresh in parallel (warm cache).
5. If it’s a miss (or needs revalidation), DCL selects an upstream from its “healthy” set and forwards the query. It uses:
   - Adaptive timeouts (inspired by RFC 6298) based on measured upstream latency.
   - Exponential backoff if upstreams are failing.
6. If an upstream reply is truncated, DCL retries over TCP to fetch the full answer.
7. DCL records per-query metrics (success/failure, latency breakdown, etc.) and optionally logs details depending on configuration.
8. If an upstream endpoint’s error rate crosses a threshold, DCL isolates it and sends subsequent traffic to other endpoints. It periodically health-checks isolated endpoints and reinstates them when healthy.
9. DCL returns the DNS response to the stub resolver, which returns addresses to the application.

### 4.2 Sequence diagram (query + retry + isolation)

```mermaid
sequenceDiagram
  participant App as Application
  participant Stub as Stub resolver
  participant DCL as DCL (127.0.0.1:53)
  participant Up as Upstream DNS pool

  App->>Stub: getaddrinfo(db.shard7.linkedin.internal)
  Stub->>DCL: DNS query (A, UDP)
  alt Cache hit
    DCL-->>Stub: A answer (cached, TTL remaining)
  else Cache miss
    DCL->>Up: Forward query (adaptive timeout)
    alt UDP response truncated
      Up-->>DCL: TC=1 (truncated)
      DCL->>Up: Retry over TCP
      Up-->>DCL: Full answer
    else Normal response
      Up-->>DCL: Answer or error
    end
    DCL-->>Stub: DNS response
  end
  Stub-->>App: IP(s)

  Note over DCL,Up: DCL tracks errors, isolates bad upstreams,\nthen health-checks and reinstates.
```

## 5. Deep dive — internals

### 5.1 DCL’s “drop-in” integration on Linux (`resolv.conf`, localhost:53, systemd)

In simple terms: **DCL works because it becomes the host’s default resolver without app changes**, by listening on `localhost:53` and being configured via standard Linux DNS plumbing.

📄 From the source: DCL listens on `localhost:53` by default and is integrated by configuring localhost in `/etc/resolv.conf`. It’s managed as a systemd service and has a CLI utility for diagnostics.

```text
Why this matters operationally:
  - Works for every language/runtime (Java, Go, Python) automatically.
  - One rollout mechanism (systemd package/service) can update behavior fleet-wide.
  - If a host has an issue, per-host metrics/logs help isolate the blast radius.
```

🧠 Engineering knowledge: Systemd can enforce resource limits (CPU/memory) and sandboxing (capabilities, filesystem access). That’s a common way to prevent a “critical daemon” from becoming a security or stability risk.

### 5.2 Cache design: TTL-aware entries, negative caching, and warm refresh

In simple terms: **DCL keeps a local map of DNS answers and their expirations**, and it refreshes entries early so applications rarely pay a “cache miss” penalty.

📄 From the source: DCL supports flexible caching configuration (size, behavior by record type and return code), warm cache (proactively refresh before expiry), and cache preservation across restarts.

🧠 Engineering knowledge: A practical on-host DNS cache typically needs:
- A fast lookup structure keyed by `(qname, qtype, qclass)` (often a hash map).
- TTL tracking so expired entries don’t serve stale data accidentally.
- Separate handling for negative responses (NXDOMAIN, SERVFAIL) to avoid amplifying repeated failures.

💭 Assumption / hypothetical: One way to implement TTL tracking efficiently is to keep a min-heap (priority queue) of expiration times or a timing wheel.

```text
Cache entry example (conceptual):
  key:   ("db.shard7.linkedin.internal", "A")
  value: { ips: ["10.7.3.21"], ttl: 30s, fetched_at: t0, expires_at: t0+30 }

Warm refresh rule (conceptual):
  if now > expires_at - refresh_window:
    refresh in background to avoid a synchronized miss at expires_at
```

```text
Negative caching example:
  If a name doesn't exist (NXDOMAIN), caching that failure for a short time:
    prevents 1000 identical clients from retrying every millisecond
    reduces load and stabilizes the system during outages
```

### 5.3 Adaptive timeouts: using real latency instead of a fixed default

In simple terms: **DCL measures how fast upstream DNS usually replies, and times out accordingly**, instead of blindly waiting 5 seconds for every query.

📄 From the source: DCL dynamically adjusts timeouts based on real-time latency measurements, inspired by RFC 6298.

🧠 Engineering knowledge: The core objective of adaptive timeouts is to reduce tail latency and avoid retry storms:
- If the system is healthy (median RTT is tiny), you can fail faster and retry a different upstream rather than waiting.
- If the system is temporarily slower, you avoid declaring everything “dead” too soon.

```text
Worked intuition:
  Suppose upstream median RTT is 2ms, and P99 is 15ms.
  A fixed 5s timeout is 300x-2500x larger than needed.

Adaptive timeout picks something like "a bit above P99"
  so true failures are detected quickly,
  and normal variability doesn't cause retries.
```

### 5.4 Exponential backoff + upstream isolation (client-side circuit breaker)

In simple terms: **When upstream DNS servers are failing, DCL reduces how aggressively it retries and stops sending traffic to clearly bad endpoints**, so the client does not amplify a server-side incident.

📄 From the source: DCL tracks error rates per upstream endpoint, isolates those above a threshold, health-checks them, and reinstates them when healthy. Failed queries are immediately retried with healthy servers.

```text
Isolation loop (conceptual):
  every query -> update per-upstream success/failure counters
  if failure_rate(upstream_i) > threshold:
    mark upstream_i = Isolated

  Isolated upstreams:
    - do not receive normal traffic
    - get periodic health checks
    - return to Healthy if checks pass consistently
```

```text
Backoff effect:
  Without backoff: 1 failed query triggers many retries, multiplying load.
  With backoff: retries spread out, giving upstreams time to recover.
```

📄 From the source: This prevented incidents where upstreams were “reachable but unhealthy” due to misconfigurations; DCL could detect the functional failures and steer around them.

### 5.5 Dynamic configuration updates without restarts (and why that matters)

In simple terms: **DCL can change behavior live (cache knobs, domain policies, return-code handling) while still serving queries**, reducing deployment risk and avoiding disruption.

📄 From the source: DCL supports dynamic configuration management with real-time updates (no restart/reload). It validates and deploys new configs while continuing to serve, and supports code upgrades without disruption.

🧠 Engineering knowledge: Live config updates reduce “fleet restart storms”. At web scale, restarting a daemon on thousands of hosts at once can cause:
- Cache cold starts (more upstream load)
- Coordinated latency spikes
- Debugging complexity (many moving parts at once)

```text
Config update safety pattern (generic):
  1) parse + validate new config in memory
  2) if valid, atomically swap active config pointer
  3) continue serving queries without dropping in-flight requests
```

### 5.6 Observability pipeline: metrics, logs, tracing, and cost-aware debug knobs

In simple terms: **DCL makes DNS behavior visible at fleet scale**, but it does it in a way that keeps cost manageable by choosing what becomes metrics vs logs vs on-demand traces.

📄 From the source: DCL exports per-query metrics, and the real value comes from aggregating them across the fleet. It supports granular metrics with small label spans, scalable logs with rotation and centralized shipping, runtime log-level changes, and on-demand tracing that can attribute queries back to the originating client by UDP port backtracking. Trace is stored in binary files and decoded later.

#### Metrics (aggregate-friendly)

```text
Rule of thumb:
  - metrics: low-cardinality dimensions (cheap to aggregate fleet-wide)
  - logs: high-detail records used during investigations
  - traces/profiles: on-demand "zoom in" when you need full fidelity
```

📄 From the source: This enables smarter alerting, e.g. trigger an alert when **5% of total DNS queries fail**, rather than paging on noisy server-side signals.

#### Logs (high detail, controlled cost)

📄 From the source: Per-query logs help root-cause rare failures that metrics can’t represent. LinkedIn uses log rotation to reduce on-host footprint and ships logs to centralized logging for analytics and security monitoring.

```text
Why not metrics for every query?
  At millions QPS, per-query-as-metric would explode storage and label cardinality.
  Logs are a better fit because they can be sampled, filtered, and stored differently.
```

#### Tracing (on-demand attribution to the initiating client)

📄 From the source: On-demand tracing captures each DNS message between DCL and upstreams and identifies the client that initiated the query by tracing the UDP source port. Output is binary for efficiency and later decoding.

```text
Attribution intuition (high-level):
  Client process opens UDP socket -> gets a source port P
  DCL receives DNS query "from port P"
  By correlating port P with OS socket/process tables,
  DCL can often determine which process issued the query
```

🧠 Engineering knowledge: This is powerful for “who is hammering DNS?” questions, but it must be guarded carefully due to privacy/security and overhead. The blog implies this is enabled on demand via CLI for exactly that reason.

### 5.7 Rollout safety: phased deployment + external health checker

In simple terms: **Because DCL runs on every host, LinkedIn treated rollout as a safety engineering problem**, layering progressive rollout with host-local fail-safes.

📄 From the source: Rollout had three phases: install without traffic, progressively shift traffic from NSCD to DCL, then stop NSCD. An external health checker runs alongside DCL. If DCL is unhealthy, the host switches to cacheless mode and alerts SRE; if it persists longer than 15 minutes, NSCD is restarted as a last resort (never needed in production).

```text
Host-local fallback ladder (from the blog):
  Normal: DCL caching enabled
    |
    | if DCL unhealthy
    v
  Cacheless mode (keep resolving, but no local cache)
    |
    | if unhealthy > 15 minutes
    v
  Restart NSCD temporarily (restore caching)
```

🧠 Engineering knowledge: “Cacheless mode” is a great intermediate fallback: correctness remains, but you accept higher latency and higher upstream load, buying time to remediate without a full outage.

## 6. Scaling & performance math

📄 From the source: DCL processes **over millions of queries per second** and achieves **sub-millisecond resolution latency for most requests**. It also enabled fleet-wide alerting and reduced MTTD from hours to minutes.

💭 Assumption / hypothetical: Suppose fleet DNS volume is \(Q = 5{,}000{,}000\) queries/sec (5M QPS). Assume DCL cache hit rate is \(H = 99\%\) (plausible at scale because many names repeat). Then:
- Cache-hit QPS handled locally: \(Q \cdot H = 4.95M\) QPS
- Upstream QPS: \(Q \cdot (1-H) = 50k\) QPS

This illustrates why on-host caching is so powerful: it turns “millions QPS of latency-sensitive lookups” into a much smaller upstream load.

💭 Assumption / hypothetical: Latency budget breakdown if “most” are sub-millisecond:
- Cache-hit: ~0.1–0.5 ms (local UDP + in-memory lookup)
- Cache-miss: 1–20+ ms depending on upstream latency and retries

**The real bottleneck at 10x / 100x isn’t CPU for parsing DNS packets; it’s usually:**
- Hot names expiring together → synchronized misses (warm cache mitigates this).
- Upstream failure amplification due to retries (backoff + isolation mitigates this).
- Observability cost (metric cardinality, log volume) (the blog’s metric/log split mitigates this).

At **10x traffic**, your upstream miss QPS could still be manageable if warm cache and persistence keep hit rate high. At **100x**, policy becomes critical: you must constrain cache sizes, TTL floors/ceilings, and debug knobs so you don’t DDOS yourself with logs or retries during incidents.

## 7. Design decisions & alternatives

📄 From the source: LinkedIn moved away from NSCD due to scaling/visibility issues and found systemd-resolved and Unbound insufficient for their requirements.

| Option | Strengths | Weaknesses / risks | When you’d choose it |
|---|---|---|---|
| NSCD (legacy) | Simple and widely available | Poor visibility/debug tooling at LinkedIn scale (per source) | Small environments, low need for fleet-wide observability |
| systemd-resolved | Tight OS integration, standard component | May not expose required knobs/visibility, behavior differences across distros | When you want a standard OS-managed resolver and its feature set fits |
| Unbound (local) | Mature resolver features, can validate | Operational complexity, different goals than “client cache”, may be heavier | When you want local recursion/validation and can operate it like infrastructure |
| In-process caching in every app | Low latency per app, no daemon | Hard to standardize, hard to debug fleet-wide, rollouts per service | Small fleets, or a few apps with special needs |
| DCL (custom) | Exact knobs, resilience, fleet-wide metrics/logs/tracing | Must be maintained securely, risks correlated failure if buggy | Web-scale fleets where DNS reliability and debug visibility are top-tier concerns |

🧠 Engineering knowledge: The strongest “build” justification here is **operational visibility** + **safety mechanisms** that are explicitly designed for massive fleets (progressive rollout, cache persistence, and debugging primitives).

## 8. Failure scenarios & operations

| Failure | Detection (signals) | Impact | Recovery | Prevention |
|---|---|---|---|---|
| Upstream DNS server misconfigured but reachable | Rising error rate to one upstream; client-side metrics show skew | Increased failures/latency if clients keep choosing it | DCL isolates endpoint, retries on healthy upstreams | Error-rate thresholds + health checks + safe upstream configs |
| Upstream latency spike | Fleet-wide latency dashboards; adaptive timeout changes | Tail latency increases, risk of timeouts | Adaptive timeouts + backoff reduce retry storms | Capacity planning from trends; isolate degraded upstreams |
| DCL bug causes crashes on many hosts | External health checker detects failures | Cache misses everywhere; possible outages | Switch to cacheless mode; alert SRE; restart NSCD after 15 min if needed | Progressive rollout phases; strong testing (unit/E2E/compliance) |
| DCL memory growth due to cache misconfig | Host resource monitoring dashboards | Host instability or OOM | systemd resource limits; adjust cache size live | Config validation; safe defaults; canaries |
| Metrics label explosion (cardinality) | Metrics backend alerts, cost spikes | Monitoring disruption and cost | Reduce labels; move detail to logs | “Small label span” discipline (per source) |
| Logs overwhelm host disk | Disk usage alerts | Host issues; missing logs | Log rotation and centralized shipping | Defaults that cap log volume; runtime log-level controls |
| Need to know which process is issuing DNS | Engineers can’t attribute traffic | Slow incident response | Enable on-demand query tracing + UDP port attribution | Keep tracing off by default; CLI gating; security review |

## 9. Critical evaluation

**Strengths (📄 + 🧠):**
- 📄 From the source: Client-side resilience (adaptive timeouts, backoff, upstream isolation) prevents DNS incidents from becoming application incidents.
- 📄 From the source: Fleet-wide observability makes alerting smarter and debugging faster (MTTD hours → minutes).
- 🧠 Engineering knowledge: Local caching scales extremely well because it removes upstream load and latency from the critical path.

**Weaknesses / hidden assumptions (🧠):**
- A custom daemon on every host is a *correlation risk*: a single bug can impact thousands of hosts simultaneously.
- Warm cache and persistence help, but they must be carefully designed to avoid serving stale/incorrect data during rapid service discovery changes.
- Attribution via UDP port backtracking can be OS- and namespace-dependent (containers), and might be brittle unless engineered carefully.

**Improvements you’d ask about in an interview (💭):**
- How do they bound stale behavior (do they allow serve-stale under failure, and for how long)?
- How do they protect upstreams during fleet-wide cold starts (rate limiting, jitter, prefetch)?
- How do they canary DCL changes (per-cluster, per-role, per-ASG), and what’s the rollback story?

## 10. Interview angle (Staff / Principal)

### How to present this design

Explain it as a “reliability + observability upgrade”:
- DNS clients are usually treated as “just OS plumbing”, but at web scale they’re a dependency with failure amplification risk.
- DCL is an on-host caching resolver that prioritizes: safe integration, resilience to upstream failure, and fleet-wide debuggability.

### Follow-up questions (with model answers)

**Q1. Why isn’t server-side DNS monitoring sufficient at this scale?**  
📄 From the source: Traffic volume varies massively, and server-side signals can be noisy. Client-side aggregation across the fleet enables more meaningful alerting (e.g., 5% failure threshold).

**Q2. What failure amplification does exponential backoff prevent?**  
🧠 Engineering knowledge: Without backoff, failures trigger synchronized retries across many hosts, which can overload already-degraded upstream servers and turn a partial failure into a full outage.

**Q3. What’s the risk of a fixed 5-second DNS timeout?**  
🧠 Engineering knowledge: It makes tail latency terrible during partial failures and delays failover to healthy upstreams. It also hides performance regressions until they become incidents. Adaptive timeouts tune to reality.

**Q4. How would you design warm cache safely?**  
📄 From the source: Proactively refresh before expiry.  
🧠 Engineering knowledge: Add jitter to refresh timing, bound concurrent refreshes, and ensure refresh failures do not cause stampedes (e.g., single-flight refresh per key).

**Q5. Why keep logs and metrics separate?**  
📄 From the source: Per-query metrics are impractical at scale; logs are used for deep analysis.  
🧠 Engineering knowledge: Metrics are for aggregation and alerting; logs are for forensics. Keeping metric cardinality low is essential.

**Q6. How do you avoid correlated failure when deploying a fleet-wide daemon?**  
📄 From the source: Three-phase rollout + external health checker + cacheless fallback + “restart NSCD after 15 minutes” last resort.  
🧠 Engineering knowledge: Add canaries, staged rollouts, and easy rollback knobs.

### Common mistakes to avoid

- Treating DNS as “solved” and ignoring client behavior under failure.
- Over-instrumenting metrics until the monitoring system becomes the bottleneck.
- Rolling out a fleet-wide daemon without a host-local fallback path.

## 11. Key insights & reusable patterns

- **Client-side reliability matters**: dependencies can fail at the edge (client) even if servers are redundant.
- **Adaptive timeouts are a resilience primitive**, not a micro-optimization.
- **Circuit breakers belong in infrastructure clients**, not just application RPC libraries.
- **Observability must be designed for aggregation**: metrics for fleet patterns, logs/traces for zoom-in.
- **Progressive rollouts + local fallbacks** are the only sane way to ship host-critical software.

## 12. Common misconceptions

- “DNS is just a server problem.”  
  No: client caching and retry behavior can create outages or prevent them.

- “More metrics is always better.”  
  At millions QPS, label cardinality and storage costs can break your monitoring.

- “A local DNS cache only helps latency.”  
  It also reduces upstream load drastically and improves incident containment.

## 13. Revision cheat sheet

| Topic | Remember |
|---|---|
| Where DCL sits | `resolv.conf` points to `127.0.0.1`, DCL listens on `localhost:53` |
| Correctness | UDP by default, TCP retry on truncation |
| Resilience knobs | Adaptive timeout (RFC 6298-inspired), exponential backoff, upstream isolation + health checks |
| Latency stability | Warm cache + persistence across restarts |
| Observability | Fleet-aggregate metrics, detailed logs with rotation, on-demand tracing with client attribution |
| Rollout safety | Install first, shift traffic gradually, stop legacy, external health checker + cacheless fallback |

## 14. Self-test questions

1. Why can a DNS client cache be a “single point of failure” even with redundant DNS servers?
2. What does TTL actually mean, and what happens at TTL expiry?
3. Why must a resilient DNS client support TCP even if it normally uses UDP?
4. What is the failure amplification risk of naïve retries?
5. How does upstream isolation differ from load balancing?
6. Why are per-query DNS metrics impractical at LinkedIn-scale, and how do logs help?
7. What is “cacheless mode” and why is it a good fallback?

<details><summary>Answer</summary>
1) Because every app on a host depends on the client path. If the daemon is slow, buggy, or misconfigured, all lookups degrade.  
2) TTL is the allowed cache lifetime. At expiry, caches should revalidate; warm cache refreshes before expiry to avoid misses.  
3) DNS responses can be truncated over UDP. The client must retry over TCP to get the full answer.  
4) Many clients retrying instantly can overload upstreams further, turning partial failures into global outages. Backoff reduces this.  
5) Load balancing spreads traffic when everything is healthy; isolation removes a specific endpoint when it’s unhealthy and probes until recovery.  
6) Metrics would explode in volume/cardinality at millions QPS. Logs can store detailed per-query records with rotation and central analysis.  
7) It preserves correctness (still resolves) while removing the caching layer as a failure source, buying time during incidents.  
</details>

## ✅ Source coverage map

| Source section / point | What it says (1 line) | Where covered in this note |
|---|---|---|
| Title | Building a resilient DNS client for web-scale infrastructure | Title; 📰 retelling |
| Author/date | Authored by Diana S., April 16, 2025 | Header; 📰 retelling intro |
| Intro: LinkedIn scale | Over one billion members, large infrastructure | 📰 retelling first paragraphs |
| DNS foundation | DNS resolves names to IPs; backbone | 📰 retelling; Prereq 1.1 |
| Server vs client components | Two components, client caches close to apps | 📰 retelling; §2 problem framing |
| Why client resilience matters | Client failure → latency/outage risk | 📰 retelling; §2 requirements |
| Legacy NSCD | Used NSCD for years | 📰 retelling; Keywords `NSCD`; §7 alternatives |
| NSCD issues | Poor visibility + debugging | 📰 retelling; §2 problem |
| Alternatives evaluated | systemd-resolved and Unbound insufficient | 📰 retelling; Prereq 1.3; §7 table |
| Built DCL | Built DNS Caching Layer deployed across fleet | 📰 retelling; Keywords `DCL`; §3 diagram |
| DCL daemon + localhost:53 | Runs as daemon, listens on localhost:53 | 📰 retelling; §3 architecture; §5.1 |
| Redirect via resolv.conf | Configure localhost in /etc/resolv.conf | 📰 retelling; Prereq 1.1; §5.1 |
| UDP + TCP support | Supports TCP/UDP for truncation | 📰 retelling; Prereq 1.4; §4 flow |
| CLI diagnostics | CLI gives insights into performance/stats | 📰 retelling; §3 diagram; §5.1 |
| systemd management | Managed as systemd service with constraints | 📰 retelling; Keywords `systemd service`; §5.1 |
| Figure 1 | High-level architecture of DCL on every host | §3 Mermaid architecture diagram (recreated) |
| Flexible configuration | Tune cache size, record types, return codes | 📰 retelling; §5.5; Keywords policy/config |
| Per-domain policies | Custom policies for individual domains | 📰 retelling; §5.5 (generic pattern) |
| Adaptive timeout | Inspired by RFC 6298 vs default 5s | 📰 retelling; Prereq 1.5; §5.3 |
| Exponential backoff | Prevent overload of degraded upstreams | 📰 retelling; Prereq 1.6; §5.4 |
| Error tracking + isolation | Track error rates, isolate bad endpoints | 📰 retelling; §4 steps; §5.4 |
| Health checks + reinstate | Periodic checks, reinstate on recovery | 📰 retelling; Prereq 1.6; §5.4 |
| Immediate retries to healthy servers | Failed queries retried with healthy servers | 📰 retelling; §4 sequence diagram |
| Prevented major incidents | Misconfigs made upstream unhealthy but reachable | 📰 retelling; §5.4 discussion |
| Dynamic config mgmt | Apply updates live, no restart/reload | 📰 retelling; §5.5 |
| Code upgrades w/o disruption | Upgrades can be pushed without interruption | 📰 retelling; §5.5 |
| Warm cache | Refresh entries before expiry | 📰 retelling; Prereq 1.2; §5.2 |
| Cache persistence | Preserve cache across restarts | 📰 retelling; §5.2; §6 math intuition |
| Testing: Go | Built in Go with unit tests | 📰 retelling; Keywords `Go`; §2 reqs context |
| Testing: docker E2E | Docker end-to-end functional tests | 📰 retelling; Keywords `A/B testing` etc |
| DNS compliance suite | Open-source DNS RFC compliance tests | 📰 retelling; Keywords compliance suite |
| A/B testing | Compared behavior, scalability over time | 📰 retelling; Keywords `A/B testing` |
| Pen testing | Penetration testing for security | 📰 retelling; Keywords `penetration testing` |
| Multi-language validation | Tested across Java, Go, Python | 📰 retelling; §5.1 integration notes |
| Multi-OS validation | Validated on RedHat and Azure Linux | 📰 retelling; Keywords OSes |
| Deployment: risk | Correlated failure risk across thousands | 📰 retelling; §5.7 rollout safety |
| Rollout phase 1 | Install everywhere without affecting traffic | 📰 retelling; §5.7 |
| Rollout phase 2 | Shift traffic progressively from NSCD to DCL | 📰 retelling; §5.7 |
| Rollout phase 3 | Stop NSCD after validation | 📰 retelling; §5.7 |
| External health checker | Runs alongside DCL on every host | 📰 retelling; §5.7 diagram |
| Cacheless fallback | Switch to cacheless mode on issue | 📰 retelling; §5.7; failures table |
| 15-minute threshold | If failure persists > 15 min, restart NSCD | 📰 retelling; §5.7; failures table |
| Never needed NSCD | Never invoked NSCD in production | 📰 retelling; §5.7 |
| Observability: per-query metrics | Exports standard per-query metrics | 📰 retelling; §5.6 |
| Fleet aggregation value | Aggregated across fleet enables alerts/debug | 📰 retelling; §5.6; §6 |
| Smart alerting difficulty | High volume/variability; server-side noisy | 📰 retelling; §5.6 |
| 100K QPS hosts | Some proxy/intermediary hosts hit 100K QPS | 📰 retelling; §5.6 smart alerting |
| 5% failure alert | Alert when 5% of total queries fail | 📰 retelling; §5.6; TL;DR |
| Figure 2 | Error rate fluctuations, threshold, log scale | 📰 retelling; §5.6 (alerting) + note about graph recreation |
| Granular metrics | Export efficient metrics with small label span | 📰 retelling; §5.6 metrics guidance |
| Scalable logs | Use logs for detailed analysis, rotate, ship | 📰 retelling; §5.6 logs |
| Runtime log levels | Change log level without restart | 📰 retelling; §5.6 logs |
| Tracing gap | Need to know which client made a query | 📰 retelling; §5.6 tracing; failures table |
| UDP port backtracking | Identify client via UDP source port | 📰 retelling; §5.6 tracing |
| Binary trace files | Trace written as binary, decoded later | 📰 retelling; §5.6 tracing |
| Dashboards tiers | Dashboards by granularity/use case | 📰 retelling; §5.6 dashboards list |
| Latency breakdown | Dashboards show where latency occurs | 📰 retelling; §5.6 dashboards list |
| Figure 3 | Fleet-wide latency median/tails | 📰 retelling; §6 latency discussion |
| Alert testing workaround | Dashboards overlay thresholds to validate alerts | 📰 retelling; §5.6; 📰 retelling bullets |
| DCL at scale: duration | Serving all internal queries for over a year | 📰 retelling; §6 |
| DCL at scale: volume | Processes over millions of QPS | 📰 retelling; §6 |
| DCL at scale: latency | Sub-millisecond for most requests | 📰 retelling; §6 |
| DCL at scale: MTTD | Reduced MTTD hours → minutes | 📰 retelling; TL;DR; §6 |
| Identify heavy DNS users | Visibility helps find heavy users | 📰 retelling; §5.6 tracing; §6 |
| Acknowledgements | Lists contributors + leadership support | 📰 retelling final sentence |

## References

- LinkedIn Engineering, “Building a resilient DNS client for web-scale infrastructure”, April 16, 2025.
- RFC 1034, “Domain names — concepts and facilities.”
- RFC 1035, “Domain names — implementation and specification.”
- RFC 6298, “Computing TCP's Retransmission Timer” (inspiration for adaptive timeout behavior).
