# Migrating Millions of Concurrent WebSockets to Envoy — Explained

> **Source:** [Migrating Millions of Concurrent Websockets to Envoy](https://slack.engineering/migrating-millions-of-concurrent-websockets-to-envoy/) · Slack Engineering · Mar 15, 2021 (updated Jun 21, 2021)  
> **Related sources used:**  
> - Envoy docs: [Hot restart](https://www.envoyproxy.io/docs/envoy/latest/intro/arch_overview/operations/hot_restart), [Draining](https://www.envoyproxy.io/docs/envoy/latest/intro/arch_overview/operations/draining), [xDS protocol](https://www.envoyproxy.io/docs/envoy/latest/api-docs/xds_protocol), [xDS dynamic configuration overview](https://www.envoyproxy.io/docs/envoy/latest/intro/arch_overview/operations/dynamic_configuration.html), [WebSockets sandbox](https://www.envoyproxy.io/docs/envoy/latest/start/sandboxes/websocket)  
> - HAProxy docs: [Master/worker + graceful reload](https://www.haproxy.com/documentation/haproxy-runtime-api/master-cli/), [HAProxy management signals and reload behavior](https://www.haproxy.com/documentation/haproxy-configuration-manual/new/latest/management/)  
> - WebSocket spec: [RFC 6455](https://www.rfc-editor.org/rfc/rfc6455.html)  
> **Access notes:** Source was fully accessible via fetch.  
> **Reading time:** ~55–75 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

Slack’s SREs describe a careful infrastructure migration: replacing the **global WebSocket ingress tier** that had been running on **HAProxy** with an equivalent tier running on **Envoy**, without users noticing. The interesting parts are not “Envoy is faster,” but (1) **operability under endpoint churn**, and (2) **behavioral parity**—preserving even routing quirks that downstream services accidentally relied on.

### What they were operating
- Slack has “**millions of simultaneously connected users** at peak.” (📄)
- Real-time UX (typing indicators, presence, messages) relies on WebSockets ingested by a backend called **`wss` (WebSocket Service)**, reachable at `wss-primary.slack.com` and `wss-backup.slack.com`. (📄)
- A WebSocket starts as a regular HTTPS request, then upgrades to a bidirectional stream; Slack runs different websocket services (messages, presence, and others), plus a dedicated endpoint for Slack apps. (📄)

### Why HAProxy became painful for WebSockets (the core mismatch)
The pain wasn’t raw performance—it was the combination of:
- frequent **backend endpoint list changes** (instances being added/removed/cycled),
- **long-lived connections** (websockets can last hours),
- and HAProxy’s operational model when you update endpoints by **config reload**.

Slack notes HAProxy offers two approaches:
- use the **HAProxy Runtime API**, or
- render endpoints into the config file and **reload HAProxy** (what they did for the websocket load balancers). (📄)

With reload-based updates, each reload starts a new HAProxy process for new connections while the old process stays alive for **many hours** to drain existing websockets. But you can’t accumulate too many old processes (each keeps memory, file descriptors, and an “at the time” config snapshot), and you want hosts to converge quickly to the newest config. So they had to restrict reload frequency, reap old processes, and build extra infrastructure just to manage reloads safely. (📄)

### What Envoy changed operationally
Envoy decouples “endpoint list changed” from “restart the proxy”:
- Envoy supports **dynamically configured clusters and endpoints**, so endpoint churn doesn’t require reloads. (📄)
- When code/config changes, Envoy supports **hot restart**: a new Envoy takes over listening sockets and the old process drains. (📄)
- Envoy can watch config updates on disk via **inotify**. (📄)
- Envoy can copy **counters and gauges** across hot restart so metrics don’t reset. (📄)

They also wanted Envoy’s load-balancing features:
- **zone-aware routing**
- **outlier detection** (passive health checking)
- **panic routing**, which they say was helpful during their **January 4, 2021** outage caused by widespread infrastructure network problems. (📄)

Standardization mattered: in **2019** they decided to migrate ingress from HAProxy to Envoy, and they already used Envoy as the service-mesh data plane with in-house expertise. (📄)

### How they migrated (step by step, with the numbers they report)
1. **Generate an equivalent Envoy configuration.** They reviewed their existing websocket tier config and built an equivalent Envoy configuration. (📄)
2. **Build config-generation as code in Chef.** Chef templates were too error-prone, so they built Chef libraries + custom resources that operate on a singleton config model and emit a final `envoy.yaml` that is validated before install. (📄)
3. **Iteratively test and debug routing correctness.** They used local hand-coded configs to prototype; tested routing with curl (headers/cookies/path/prefix/query params, TLS certs); used Envoy debug logging (locally); used admin endpoints `/clusters`, `/certs`, `/listeners`; and used `--mode validate` in automation to prevent invalid configs. They also ingested JSON listener logs after sanitizing PII. (📄)
4. **Run dual stacks to minimize risk.** They deployed a parallel Envoy websocket stack with equivalent config alongside HAProxy so they could roll traffic gradually and switch back quickly. The tradeoff was cost: effectively double resources during migration. (📄)
5. **Shift traffic using weighted DNS.** Their DNS records (`wss-primary` and `wss-backup`) were managed in **NS1**, and they used weighted routing to shift traffic from HAProxy to Envoy AWS NLB endpoints. (📄)
   - Early regions: roll out in steps of **10%, 25%, 50%, 75%, 100%**. (📄)
   - Later regions: faster, **25%, 50%, 75%, 100%** in **two days** (compared to earlier “one region over the course of a week”). (📄)
6. **Handle subtle parity differences by reverting and retrying.** Even with an outage-free migration, they hit many “minor problems” (timeouts, headers); they reverted, fixed, and rolled out again multiple times. (📄)

### What they learned (and the end result)
- **Reported outcome:** after a “very long and exciting **6 months**,” the entire HAProxy websocket stack was replaced globally with Envoy with **zero customer impact**. (📄)
- They found it hard to disentangle “intentional behavior” from “technical debt” in the old HAProxy config; some services relied on accidental behavior (example: being available under both vhosts), and they had to replicate those mistakes. (📄)
- They missed subtle behavior and briefly broke Slack’s **DAU metric**. (📄)
- They started without automated tests for LB config behavior; later they added comprehensive tests that generate other teams’ entire configurations so changes to the Chef libraries could be made safely. (📄)

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| Slack SRE | The Site Reliability Engineers operating Slack’s edge/proxy infrastructure and leading the migration. |
| WebSocket | A long-lived bidirectional connection that starts as HTTP and upgrades, used for real-time Slack features. |
| RFC 6455 | The official WebSocket spec defining handshake and frame semantics. |
| HTTPS / TLS / `wss://` | Encrypted WebSockets, where the initial handshake and subsequent stream are protected by TLS. |
| HTTP Upgrade / `101 Switching Protocols` | The response that confirms switching protocols from HTTP to WebSocket. |
| Long-lived connections | Connections that can persist for hours, so reloads must avoid mass disconnect/reconnect storms. |
| `wss` (WebSocket Service) | Slack’s backend service that ingests websocket connections and connects them to message/presence/etc. systems. |
| `wss-primary` / `wss-backup` | Public endpoints used by clients to reach the websocket ingress tier, providing redundancy. |
| HAProxy | The original load balancer used for websocket ingress, which required reloads to converge on backend endpoint changes. |
| HAProxy reload / graceful reload | Starting a new HAProxy process to handle new connections while old processes drain existing long-lived connections. |
| Runtime API (HAProxy) | An API for changing runtime state (including endpoints) without a full config reload, mentioned as an alternative approach. |
| Endpoint churn | Frequent changes to the set of healthy backend instances, which drives config/state updates at the load balancer layer. |
| Process reaping | Periodically terminating old draining HAProxy processes so they don’t pile up forever. |
| Envoy | The replacement proxy used for websocket ingress, selected for dynamic configuration, hot restart, and feature set. |
| Listener (Envoy) | A bound socket that accepts downstream connections (TCP/TLS/HTTP). |
| Route (Envoy) | Request matching rules that decide which upstream cluster should receive traffic. |
| Cluster (Envoy) | A logical upstream service definition (and its endpoints) used for routing and load balancing. |
| Endpoint (Envoy) | A concrete upstream host address within a cluster, which can change dynamically. |
| Filter (Envoy) | A stage in Envoy’s request/connection processing pipeline (e.g., TLS termination, routing). |
| Dynamic clusters/endpoints | Envoy’s ability to update upstream membership without reloading the proxy process. |
| Hot restart (Envoy) | A process-level restart strategy that transfers listening sockets to a new Envoy process while draining old connections. |
| Draining (Envoy) | Gracefully moving traffic away from an old proxy instance while allowing existing connections to finish. |
| inotify | Linux filesystem notifications; Envoy can watch config changes via inotify. |
| Counters and gauges | Metrics that Envoy can copy from parent to child process during hot restart to avoid resets. |
| Zone-aware routing | Sending traffic preferentially to same-AZ upstreams to reduce latency/cost and avoid cross-zone bottlenecks. |
| Outlier detection | Passive health checking that ejects problematic upstream hosts based on observed failures. |
| Panic routing | Routing to all upstream hosts (healthy or unhealthy) when healthy percentage drops below a threshold, improving survivability. |
| January 4, 2021 outage | Slack outage referenced where panic routing was useful due to widespread infrastructure network issues. |
| Chef | Slack’s configuration management system used to generate and deploy Envoy configs. |
| `envoy.yaml` | The generated Envoy configuration artifact installed on each host. |
| `--mode validate` | Envoy validation mode used to reject invalid configs before deployment. |
| Envoy admin interface | Debug endpoints like `/clusters`, `/certs`, `/listeners` that inspect live config/state. |
| curl | A tool used to validate routing rules (headers/cookies/path/query) during testing. |
| Debug logging | Very verbose Envoy logs used in development to explain routing decisions. |
| PII | Personally Identifiable Information; logs were sanitized before ingestion. |
| Weighted DNS | Gradually shifting traffic by adjusting DNS weights to reduce risk and allow rollback. |
| NS1 | The DNS provider Slack used to implement weighted routing for `wss-*` hostnames. |
| AWS region | Geographic deployment units; Slack rolled out region by region. |
| NLB (AWS Network Load Balancer) | The AWS load balancer endpoints used behind DNS for HAProxy and Envoy stacks. |
| Dual stacks | Running both HAProxy and Envoy in parallel to enable safe migration at the expense of cost. |
| Timeout/header mismatches | Subtle config differences that can break clients/services even when the migration is “outage-free.” |
| Vhost (virtual host) | Hostname-scoped routing boundary; some accidental HAProxy vhost behavior had to be preserved. |
| DAU metric | Daily Active Users metric; Slack notes they broke this briefly due to missed subtle behavior. |
| Config test framework | Automated tests they added later to verify that generated configs preserve intended (and accidental) behavior. |

## TL;DR (5 bullets max)

- 📄 From the source: Slack replaced a global HAProxy-based WebSocket ingress tier with Envoy, completing a gradual weighted-DNS rollout with **zero customer impact**, despite many subtle config mismatches.
- 📄 From the source: The main driver was operability: HAProxy reloads created many long-lived draining processes and required extra control infrastructure; Envoy supports **dynamic endpoints** and **hot restarts** without dropping existing connections (they drain).
- 🧠 Engineering knowledge: WebSockets are **long-lived upgraded HTTP/1.1 connections**; any reload/drain strategy must avoid “reconnect storms” and respect the fact that upgraded streams can’t be gracefully told “go away” the same way normal HTTP requests can.
- 🧠 Engineering knowledge: The migration’s “real work” was configuration correctness: generating equivalent Envoy listener/route/cluster/filter behavior, validating timeouts/headers, and building a safe rollout + rollback loop.
- 🧠 Engineering knowledge: Staff/Principal takeaway: this is an infra migration pattern—**shadow stack**, **shift traffic gradually**, **build config tests**, and treat edge behavior as a contract you must preserve, even if it’s accidental.

## 1. Prerequisites — concepts you need first

- **WebSocket (RFC 6455)**: starts as an HTTP/1.1 `GET` request with `Upgrade: websocket`, then switches to a bidirectional TCP-like stream once the server replies `101 Switching Protocols`. 📄 RFC 6455 defines the handshake.
- **Load balancer for long-lived connections**: unlike short HTTP requests, connections can live minutes to hours; reloads must not drop or synchronously churn connections.
- **Graceful reload vs hot restart**:
  - 🧠 Engineering knowledge: “Graceful reload” usually means “new process accepts new conns; old process keeps existing conns until they finish.”
  - 📄 HAProxy master-worker overlaps old/new workers during reload; old worker exits when its last connection closes.  
  - 📄 Envoy hot restart starts a new Envoy, transfers listen sockets, then drains old connections; counters/gauges can be transferred. (See Envoy hot restart docs.)
- **Envoy building blocks** (📄 Slack source, plus docs):
  - **Listeners**: bind sockets; accept downstream connections.
  - **Routes**: match requests and choose upstream clusters.
  - **Clusters**: logical upstream services (with endpoints).
  - **Filters**: processing chain (TLS, HTTP connection manager, routing).
- **xDS**: Envoy’s dynamic configuration APIs: LDS/RDS/CDS/EDS deliver listeners/routes/clusters/endpoints; dependency chain is Listener → RouteConfiguration → Cluster → ClusterLoadAssignment. 📄 Envoy xDS protocol docs.

## 2. The problem

### Context and requirements

- 📄 From the source: Slack has a global customer base with **millions of simultaneously connected users** at peak.
- 📄 From the source: Most real-time features (typing indicators, presence, messages) rely on WebSockets ingested by “wss” (WebSocket Service) via `wss-primary.slack.com` and `wss-backup.slack.com`.
- 🧠 Engineering knowledge: Requirements for this ingress tier typically include:
  - high connection concurrency (millions),
  - minimal disconnects during deploys/config updates,
  - predictable failover across regions,
  - consistent routing behavior (headers, cookies, vhosts, path routing),
  - observability (per-route/cluster stats, logs), and safe debugging.

### Previous architecture and why it broke

- 📄 From the source: Slack historically used HAProxy for all ingress; WebSockets had dedicated HAProxy instances in multiple AWS regions to terminate close to users and forward to backends.

The operational pain points:

- 📄 From the source: **Hot restarts / reloads were hard**. Endpoint lists change frequently; for the WebSocket HAProxy tier they rendered backends into the config file and reloaded. They kept old processes alive for hours to drain long-lived connections, but couldn’t let too many old processes accumulate; they restricted reload frequency and periodically reaped old processes.
- 📄 From the source: Managing HAProxy reloads required extra infrastructure.

Why this is structurally painful (mechanics):

- 📄 From HAProxy docs: In master-worker mode, a reload overlaps workers: the “leaving” worker stops receiving new connections while the new worker accepts new ones; the leaving worker exits only after its last connection closes. Long-lived/idle connections can keep it alive a long time.
- 🧠 Engineering knowledge: With WebSockets, “last connection closes” may be *hours* later, so you can accumulate a pile of draining workers each holding:
  - memory for per-connection state,
  - file descriptors,
  - its own snapshot of config, stats, and runtime state.

### Why the new solution is necessary

- 📄 From the source: Envoy reduces overhead via:
  - **dynamic clusters/endpoints** (no reload just because endpoints changed),
  - **hot restart** for code/config updates,
  - and advanced LB features they wanted (zone-aware routing, outlier detection, panic routing).
- 📄 From the source: Standardization mattered: Slack already used Envoy as the service mesh data plane and had in-house Envoy expertise.

## 3. The solution at a glance

```mermaid
flowchart LR
  C["Client (Slack app)"] -->|TLS + HTTP/1.1| E["Edge LB tier (HAProxy → Envoy)"]
  E -->|Upgraded TCP stream| W["#quot;wss#quot; (WebSocket Service)"]
  W --> M["Messages backend"]
  W --> P["Presence backend"]
  W --> O["Other realtime backends"]

  subgraph Regions["Multiple AWS regions"]
    E
    W
  end
```

- 📄 From the source: Slack built an Envoy-based WebSocket stack equivalent to HAProxy, ran both stacks in parallel during migration, then used weighted DNS to shift traffic gradually.

## 4. How it works — step by step

### Running example (one connection)

We’ll trace what happens when a Slack client connects to the primary WebSocket endpoint and upgrades the connection.

#### Step 0: TCP + TLS

- 🧠 Engineering knowledge: `wss://` implies WebSocket over TLS. The client opens a TCP connection, then performs a TLS handshake.

#### Step 1: HTTP Upgrade handshake

- 📄 From RFC 6455: The client sends an HTTP/1.1 request like:
  - `GET /... HTTP/1.1`
  - `Upgrade: websocket`
  - `Connection: Upgrade`
  - plus `Sec-WebSocket-Key` and `Sec-WebSocket-Version`.
- 📄 From RFC 6455: Server replies `101 Switching Protocols` with `Sec-WebSocket-Accept` derived from the key + GUID.

After that:

- 🧠 Engineering knowledge: The connection is now a long-lived, bidirectional stream. Many HTTP-layer behaviors (retries, redirects) no longer apply meaningfully.

#### Step 2: L7 routing decision at the edge

- 📄 From the source: Slack had multiple websocket services: messages, presence, and others; also an endpoint for apps.
- 📄 From the source: Their Envoy configuration maps:
  - listeners → routes → clusters, via filters (Envoy’s core model).
- 🧠 Engineering knowledge: The routing key could include host, path, headers, cookies, SNI, etc. The migration must preserve all those matching rules.

#### Step 3: Proxy upgrades correctly

- 📄 From Envoy docs: Envoy supports WebSocket upgrades by enabling `upgrade_configs` for `websocket` in `HttpConnectionManager` (or per-route). This tells Envoy to proxy the upgraded stream upstream.

#### Step 4: Long-lived connection behavior (timeouts, keepalives)

- 📄 From the source: They hit subtle differences like timeout values and headers; they reverted, fixed, and rolled out again.
- 🧠 Engineering knowledge: For WebSockets, “timeout” bugs are a top cause of disconnects:
  - idle timeouts,
  - proxy read/write timeouts,
  - TCP keepalive mismatches,
  - upstream disconnect propagation behavior.

### Migration rollout flow (global)

1. **Generate equivalent Envoy config**  
   - 📄 From the source: They reviewed the HAProxy websocket tier config and generated equivalent Envoy config.
2. **Build config generation tooling in Chef**  
   - 📄 From the source: Static templating was cumbersome; they built Chef libraries + custom resources that model a singleton Envoy config per host, assembling listeners/routes/clusters and validating at end of run.
3. **Iteratively test routing behavior**  
   - 📄 From the source: They tested header/cookie-based routing, path/prefix/query routing, and TLS certs, using curl and Envoy debug logging/admin endpoints.
4. **Stand up parallel stacks**  
   - 📄 From the source: They ran both HAProxy and Envoy stacks (double resources) to allow safe traffic shifting and quick fallback.
5. **Shift traffic with weighted DNS**  
   - 📄 From the source: DNS records `wss-primary.slack.com` and `wss-backup.slack.com` managed via NS1; they used weighted routing to shift traffic from HAProxy to Envoy NLBs in gradual increments per region.
6. **Fix mismatches + continue rollout**  
   - 📄 From the source: They repeatedly reverted, fixed issues, and rolled forward.

### Sequence diagram (upgrade + routing + migration)

```mermaid
sequenceDiagram
  participant U as User client
  participant D as DNS (weighted)
  participant LB as Edge LB (HAProxy/Envoy)
  participant W as 'wss' backend

  U->>D: Resolve wss-primary.slack.com
  D-->>U: Return NLB target (weighted)
  U->>LB: TLS handshake + HTTP GET Upgrade
  LB->>W: Proxy upgrade + route to correct cluster
  W-->>LB: 101 Switching Protocols
  LB-->>U: 101 Switching Protocols
  Note over U,LB: Long-lived websocket stream established
```

## 5. Deep dive — internals

### 5.1 Why WebSockets make reloads hard

#### WebSockets are “upgraded” HTTP connections

- 📄 From RFC 6455: the WebSocket opening handshake is an HTTP Upgrade request, intended to be compatible with HTTP intermediaries.
- 🧠 Engineering knowledge: Once upgraded, you effectively have a stream that:
  - may stay idle for long periods,
  - may carry many small frames,
  - is sensitive to any midstream proxy restart.

#### Graceful reload on long-lived connections ⇒ process pile-up

- 📄 From Slack source: HAProxy reloads created new processes; old ones drained for hours. Slack limited reload frequency and reaped old processes.
- 📄 From HAProxy docs: leaving worker continues serving existing connections; exits only after the last connection closes.
- 🧠 Engineering knowledge: If backend churn forces frequent config reloads, you get a fundamental conflict:
  - you want config convergence *now*,
  - but you also want to keep old conns for hours.

That’s the core reason “dynamic endpoints” are valuable: endpoint churn no longer implies reload churn.

### 5.2 Envoy hot restart + draining: what it really guarantees

- 📄 From Envoy hot restart docs:
  - new Envoy initializes (loads config, does initial discovery/health checks),
  - then it takes over listen sockets from the old process,
  - old process starts draining connections,
  - counters are transferred; many gauges are transferred.
  - **existing connections are not transferred** to the new process; they must drain or be terminated.

So “no dropped connections” means:

- 🧠 Engineering knowledge: new connections are accepted by the new process,
- 🧠 Engineering knowledge: old connections survive until they naturally end *or* until the drain logic forces closure.

#### Draining WebSockets is special

- 📄 From Envoy draining docs: Upgraded (e.g., WebSocket) streams “send no further response and cannot be told to go away,” so when the connection is drained proactively they are reset/closed.

Translation:

- 🧠 Engineering knowledge: With WebSockets you don’t get an HTTP response boundary to attach “Connection: close” to; draining eventually becomes “close the connection,” so you must manage reconnect storm risk (spread draining, choose drain times).

### 5.3 Dynamic configuration: endpoints vs clusters vs listeners

- 📄 From the source: Envoy allowed dynamically configured clusters/endpoints, removing the need for reloads when endpoint lists change.
- 📄 From Envoy xDS docs: you can make configuration dynamic at different layers:
  - EDS for endpoints,
  - CDS for clusters,
  - RDS for routes,
  - LDS for listeners.

Key production insight:

- 🧠 Engineering knowledge: you want the most frequently changing data (endpoints) to be the most dynamically delivered (EDS), so “instance churn” doesn’t force process churn.

### 5.4 Load balancing features Slack called out (what they buy you)

- 📄 From the source: Envoy provides zone-aware routing, outlier detection, and panic routing; panic routing helped during a network outage because it can route to unhealthy backends when healthy % falls below a threshold.

What these mean in practice:

- 🧠 Engineering knowledge: **Zone-aware routing** reduces cross-AZ latency and cost and avoids creating hot links between zones.
- 🧠 Engineering knowledge: **Outlier detection** (passive health) ejects upstream hosts that fail or exhibit high error rates, without relying solely on active health checks.
- 🧠 Engineering knowledge: **Panic routing** is a deliberate “degrade to keep service alive” mode: if health checks are misleading during infrastructure events, routing to “unhealthy” may actually be better than failing requests outright.

### 5.5 Configuration generation as “software,” not templates

- 📄 From the source: They began with Chef templates but found it error-prone; they built Chef libraries/custom resources, never writing intermediate (possibly invalid) configs; validate at end; install only if valid.

Why this is a Staff-level move:

- 🧠 Engineering knowledge: Config generation is a compiler problem:
  - many teams contribute fragments,
  - you need a typed model,
  - you need validation and tests,
  - you want deterministic output and safe rollbacks.

### 5.6 Testing approach: what was missing and why it mattered

- 📄 From the source: They initially had no testing framework for LB configs; they relied on manual checks and asking service owners; later they added comprehensive tests that generate teams’ full configs to validate changes to Chef resources.

Engineering translation:

- 🧠 Engineering knowledge: The edge LB is a giant implicit API contract. Without tests, migrations become archaeology: “why is this rule here?” and “who relies on it?”

## 6. Scaling & performance math

All numbers below are illustrative; Slack doesn’t publish exact per-connection resource usage in the source.

### 6.1 Why “millions of concurrent connections” is expensive

- 📄 From the source: millions of simultaneously connected users at peak.
- 💭 Assumption / hypothetical:
  - Peak concurrent WebSockets \(N = 5{,}000{,}000\)
  - Per-connection memory overhead in proxy \(m = 30\text{ KB}\) (buffers, structs, TLS state; depends heavily on config)

Memory just for connection state:

\[
5{,}000{,}000 \times 30\text{ KB} \approx 150\text{ GB}
\]

Interpretation:

- 🧠 Engineering knowledge: even if \(m\) is smaller, at millions of conns you’re forced to treat:
  - file descriptors,
  - kernel accept queues,
  - TLS CPU,
  - per-connection buffers,
as first-class constraints.

### 6.2 Reconnect storms: why draining strategy matters

- 💭 Assumption / hypothetical:
  - If you disconnect 1M clients in 60 seconds, that’s ~16.7k reconnects/sec, plus TLS handshakes and auth.
- 🧠 Engineering knowledge: Draining tries to spread disconnects over time; Envoy’s gradual strategy increases drain probability over drain time. (See Envoy CLI drain strategy docs.)

Practical implication:

- 🧠 Engineering knowledge: drain time is not just “be nice”; it’s capacity planning for the reconnection path (auth, session, backend state).

## 7. Design decisions & alternatives

### HAProxy vs Envoy for WebSocket ingress

| Dimension | HAProxy | Envoy |
| --- | --- | --- |
| Endpoint churn | Often implies reload unless runtime API used carefully | Dynamic endpoints via EDS/xDS/filesystem watchers |
| Restarts | Graceful reload overlaps workers; long-lived conns keep old workers alive | Hot restart drains; transfers listen sockets; stats can be preserved |
| Observability | Strong, but tooling varies by deployment | Rich stats + admin interface; widely used patterns in mesh |
| Feature set | Very capable; mature | Very capable; especially for L7 routing/filters and dynamic config |
| Migration risk | Lower if already deployed | Requires config model translation and behavioral parity |

### Alternatives

- 🧠 Engineering knowledge: NGINX, AWS ALB/NLB combos, or custom gateways can terminate WebSockets, but:
  - dynamic config and fine-grained L7 routing often pushes you toward Envoy-like systems,
  - standardization with a service mesh can dominate the choice.

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
| --- | --- | --- | --- | --- |
| Timeout mismatch (idle/read) | Spike in disconnects; client reconnects | User-visible latency, missed realtime updates | Revert traffic weight; adjust timeouts | Golden config tests; canary region |
| Header/routing mismatch | Wrong backend; broken feature | Partial outages | Roll back; add regression tests | Diff-based config tests; “expected routing” unit tests |
| Draining causes reconnect storm | Auth/TLS saturation metrics | Widespread reconnect failures | Increase drain time; reduce rollout speed | Spread drains; rate-limit reconnect paths |
| Endpoint discovery bug | Increased 5xx; connection failures | Regional impact | Failover to backup endpoint | Dual stack during migration; EDS health checks |
| Observability gap | Missing logs/metrics | Slower incident response | Add log ingestion and dashboards | Treat observability as launch gate |
| “Accidental behavior” removed | Unexpected downstream failures (e.g., DAU metric break) | Hidden regressions | Restore behavior temporarily; coordinate with owners | Contract tests + stakeholder review |

Operational tooling called out in the source:

- 📄 From the source: Envoy admin endpoints `/clusters`, `/certs`, `/listeners`; local debug logging; `--mode validate` gating config installs.

## 9. Critical evaluation

What Slack did particularly well:

- 📄 From the source: parallel stack + weighted DNS migration with small increments per region.
- 📄 From the source: willingness to revert quickly, fix, and roll forward repeatedly.
- 🧠 Engineering knowledge: investing in configuration-as-code libraries and tests turns a scary migration into a repeatable engineering capability.

What the source doesn’t cover (but matters):

- 💭 Assumption / hypothetical: how client reconnect backoff was tuned to avoid synchronized reconnects.
- 💭 Assumption / hypothetical: exact strategies for TLS cert rotation and session resumption at this scale.
- 💭 Assumption / hypothetical: detailed SLOs (disconnect rate budgets during deploys).

## 10. Interview angle (Staff / Principal)

### How to present this design in an interview

Tell it as a migration story with explicit risk controls:

- Preserve behavior (even “mistakes”) until you can safely deprecate.
- Build a parallel system and shift traffic gradually.
- Instrument everything; treat disconnects as a top-line KPI.
- Turn config into software: typed model, validation, tests.

### Follow-up questions with model answers

- **Q: Why did dynamic endpoints matter so much?**  
  **A:** Endpoint churn is frequent. If every change requires a reload, you accumulate draining processes or disconnect users. With dynamic endpoint discovery, instances can come/go without reloading the proxy.

- **Q: Does Envoy hot restart mean zero disconnects?**  
  **A:** Not exactly. Existing connections are not transferred to the new process; they are drained. WebSockets can’t be gracefully “finished” like normal HTTP requests, so draining eventually closes them—just spread out to avoid storms.

- **Q: How do you validate you didn’t change routing behavior?**  
  **A:** Build config tests: given request attributes (host/path/headers/cookies/SNI), assert which upstream cluster is selected, plus expected header mutations and timeouts. Treat it like an API contract.

- **Q: What is the rollback strategy?**  
  **A:** Weighted DNS made rollback “reduce weight back to HAProxy.” Running dual stacks during migration is expensive but buys safety.

### Common mistakes

- Migrating “fast” without a dual-stack rollback path.
- Missing subtle differences in defaults (timeouts, header normalization).
- Failing to build tests, causing repeated rediscovery of old decisions.

## 11. Key insights & reusable patterns

- **Long-lived connections invert the restart problem.** Draining is a capacity and UX problem, not just a process lifecycle feature.
- **Dynamic endpoint discovery is the real win.** It decouples service churn from proxy churn.
- **Config is code.** For critical edge layers, invest in libraries + validation + tests.
- **Migrations are about parity first, improvements later.** Preserve contracts; optimize after.

## 12. Common misconceptions

- “WebSockets are just HTTP.” (They start as HTTP, then become a long-lived stream with different semantics.)
- “Hot restart transfers connections.” (Envoy hot restart drains; it does not transfer existing connections.)
- “Once migrated, the job is done.” (You still need config governance and regression tests.)

## 13. Revision cheat sheet

- **WebSocket handshake:** HTTP/1.1 `Upgrade: websocket` → `101 Switching Protocols` (RFC 6455).
- **HAProxy reload:** overlap workers; old worker lives until last conn closes (problem for WebSockets).
- **Envoy hot restart:** new process takes listen sockets; old drains; stats may be preserved; connections not transferred.
- **xDS layering:** LDS/RDS/CDS/EDS; make endpoints dynamic to avoid reloads.
- **Migration pattern:** dual stack → weighted shift → fast rollback.

## 14. Self-test questions

<details><summary>Why do WebSockets cause “process pile-up” during graceful reloads?</summary>
Because graceful reload keeps existing connections alive in the old process. WebSockets are long-lived and may stay open for hours, so old workers stick around and accumulate if reloads happen frequently.</details>

<details><summary>What does Envoy hot restart guarantee, and what does it not guarantee?</summary>
It guarantees new Envoy can take over listening sockets and old Envoy can drain, so you can restart code/config without immediately dropping connections. It does not transfer existing connections to the new process; they must drain or be terminated.</details>

<details><summary>Why is configuration testing critical in proxy migrations?</summary>
Because proxy behavior (routing, header mutation, timeouts) becomes an implicit contract many downstream services depend on, often unintentionally. Without tests, you can’t safely change or refactor config generators.</details>

## References

- Slack Engineering — [Migrating Millions of Concurrent Websockets to Envoy](https://slack.engineering/migrating-millions-of-concurrent-websockets-to-envoy/)  
- Envoy — [Hot restart](https://www.envoyproxy.io/docs/envoy/latest/intro/arch_overview/operations/hot_restart)  
- Envoy — [Draining](https://www.envoyproxy.io/docs/envoy/latest/intro/arch_overview/operations/draining)  
- Envoy — [xDS REST and gRPC protocol](https://www.envoyproxy.io/docs/envoy/latest/api-docs/xds_protocol)  
- Envoy — [xDS configuration API overview](https://www.envoyproxy.io/docs/envoy/latest/intro/arch_overview/operations/dynamic_configuration.html)  
- Envoy — [WebSockets sandbox](https://www.envoyproxy.io/docs/envoy/latest/start/sandboxes/websocket)  
- HAProxy — [Master CLI / master-worker architecture](https://www.haproxy.com/documentation/haproxy-runtime-api/master-cli/)  
- HAProxy — [Management: stopping/restarting/reload behavior](https://www.haproxy.com/documentation/haproxy-configuration-manual/new/latest/management/)  
- RFC Editor — [RFC 6455: The WebSocket Protocol](https://www.rfc-editor.org/rfc/rfc6455.html)
