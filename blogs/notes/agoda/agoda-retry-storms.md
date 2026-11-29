# How Agoda Solved Retry Storms to Boost System Reliability — Explained
> **Source:** [How Agoda Solved Retry Storms to Boost System Reliability](https://medium.com/agoda-engineering/how-agoda-solved-retry-storms-to-boost-system-reliability-9bf0d1dfbeee) · Agoda Engineering (Rafat Bin Islam) · 2024-08-22
> **Concept:** 09-scalability-performance-and-reliability
> **Related sources used:** none (web tools disabled, local cache only)
> **Access notes:** The source text was read from a locally cached **Freedium mirror** (`https://freedium-mirror.cfd/https://medium.com/agoda-engineering/how-agoda-solved-retry-storms-to-boost-system-reliability-9bf0d1dfbeee`), whose URL appears on line 1 of the cached file. The mirror did not include the original embedded images/graphs and some displayed equations, so diagrams were **recreated from the text** and missing formulas are described in words and re-derived as 🧠 Engineering knowledge where needed. The post appears to be a single article (not a series) based on the cached text.
> **Reading time:** ~45 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)
📄 From the source: Agoda describes a reliability failure mode called a **retry storm**: retries meant to improve reliability can *multiply* traffic during a slowdown, overload the struggling service even more, and cascade failures across a microservice chain.

📄 From the source: They ask you to imagine a chain of 10 microservices \(S0 \rightarrow S1 \rightarrow \dots \rightarrow S9\) processing **100 requests per second (rps)**. Each service interface has **a single retry** enabled.

📄 From the source: If the last service \(S9\) slows down, \(S8\) starts retrying calls to \(S9\). Those extra calls fail too (because \(S9\) is still slow), which causes upstream failures. Then \(S7\) starts retrying to \(S8\), and so on, pushing more and more duplicated traffic downstream.

📄 From the source: With one retry per hop, each hop can double outbound traffic, so the bottom service sees an exponential blow-up: for \(K\) microservices in the path and original request volume \(N\), \(S9\) can receive \(2^{K-1} \times N\) requests.

📄 From the source: With \(K=10\) and \(N=100\) rps, \(S9\) can surge from **100 rps** to **51,200 rps**—a **512×** increase—during a retry storm.

📄 From the source: Their mitigation is a **retry budget**: cap retries so that, within a time window, the system only allows retries up to a fixed percentage of normal traffic. The intent is to keep retries **proportional** to steady traffic so they cannot explode.

📄 From the source: They give an example of applying a **5% retry budget**: instead of 51,200 rps, \(S9\) would receive at most about **156 rps** (only **1.56×** normal load), which is far easier to provision for.

📄 From the source: They implement retry budgets in their **service mesh**. Agoda uses **Istio** on their private cloud. Istio’s data plane uses **Envoy** sidecar proxies to intercept service-to-service traffic. Envoy supports retry budgets as part of its circuit breaker settings, but the “official” Istio build they use does not include this feature, so Agoda implemented it in a **custom fork of Istio** to use Envoy’s retry budget capability.

📄 From the source: They clarify Envoy concepts used by the budget:
- **Active Requests**: in-flight requests already bound to a connection pool connection, waiting for response.
- **Active Pending Requests**: accepted by an Envoy worker thread but not yet attached to a connection from the pool.
- **Active Retries**: in-flight retries (concurrent retries).
- **Retry Overflow**: an Envoy counter for requests that were *not retried* due to circuit breaking / budget limits.

📄 From the source: Envoy’s retry budget limits **concurrent retries** using two knobs:
1. **Budget Percentage**: maximum concurrent retries as a percentage of \(active\_requests + active\_pending\_requests\).
2. **Minimum Retry Concurrency**: a floor, so even if the percentage yields a tiny number, Envoy still allows at least this many concurrent retries.

📄 From the source: Setting the budget directly from low-level metrics like “active requests” is hard, so they propose a simpler approach using familiar metrics:
- Look at **peak load periods** (e.g., traffic failover events).
- Use **Average Requests/s** and **Max Retries/s** under nominal conditions to compute a budget.

📄 From the source: They show a concrete example from a graph:
- Max retries/s: **5.77**
- Average requests/s: **100.77**
This yields a retry budget of about **0.057** (≈ **5.7%**), rounded to **~6%**.

📄 From the source: They warn that timeouts can undermine your retry-budget intentions. If downstream is slow and timeouts are high, more requests stay in-flight longer, which increases “active requests” and may increase the number of retries allowed (because the budget is computed from in-flight counts). In one production incident, they observed **8% retries/s vs requests/s** during a slowdown with a configured **5%** retry budget.

📄 From the source: Once configured, you should monitor **retry overflow**. Overflows tell you the budget is actively rejecting retries; that can be good (it prevents storms), but if too aggressive it may reduce client-side success and cause business impact.

📄 From the source: They discuss “low concurrency” services. When concurrency is low per pod, the computed budget can be less than 1 retry, which is impractical. They present two mitigations:
- **Minimum retry concurrency**: set a floor so transient issues can still be retried.
- **Aggregate traffic through an internal gateway**: converge calls from many client pods through a gateway cluster; apply the retry budget at the gateway for higher concurrency and tighter retry control. They mention running the internal gateway with **≥ 3 replicas** and autoscaling based on **CPU utilization**. They also run many services **active-active** across data centers to allow failover.

📄 From the source: Finally, they compare where to apply budgets:
- **Service-level** budget: one budget shared across all endpoints; simpler but can allow heavy retries to a “heavy” endpoint because “light” endpoints consume the same shared budget.
- **Endpoint-level** budget: per-endpoint budgets; better isolation, higher operational complexity.

📄 From the source: Conclusion: implementing Envoy retry budgets helped Agoda prevent retry storms, maintain uptime under varying load, and optimize resource utilization by limiting retry amplification.

## 📖 Keywords used in this note
| Term | Gist (what it means here) |
|---|---|
| Retry storm | A cascading failure mode where retries amplify traffic during a slowdown, worsening overload and propagating failures upstream. |
| Retry | A client-side second attempt after a failure/timeout, meant to overcome transient errors but dangerous when many clients do it at once. |
| Upstream / downstream | Caller vs callee in a service chain; storms propagate upstream (callers) while load concentrates downstream (callees). |
| Microservice chain | A request path traversing multiple services \(S0 \rightarrow \dots \rightarrow S9\); amplification compounds per hop. |
| RPS | Requests per second, the traffic rate used to quantify normal load vs storm load. |
| Cascading failure | When one service’s degradation causes others to fail (e.g., via timeouts/retries), spreading the incident. |
| Geometric series | The math pattern behind amplification when each hop multiplies traffic by a constant factor (≈2 without budgets). |
| Retry amplification | The multiplier between original request rate and downstream load due to retries (e.g., 512× at \(K=10\)). |
| Retry budget | A cap that limits retries to a fixed fraction of baseline traffic, preventing exponential retry growth. |
| Budget percentage | Envoy knob limiting concurrent retries to \(b\%\) of \(active + pending\) requests. |
| Minimum retry concurrency | Envoy knob that enforces a floor on allowed concurrent retries, especially important at low concurrency. |
| Envoy | A high-performance L7 proxy used as the data-plane sidecar in Istio; enforces retries, budgets, and circuit breaking. |
| Istio | A service mesh that deploys Envoy sidecars and configures them via control-plane policies. |
| Service mesh | Infrastructure layer for service-to-service traffic management (routing, retries, telemetry) without app code changes. |
| Data plane | The traffic-handling layer (Envoy sidecars + gateways) that actually forwards requests and enforces budgets. |
| Sidecar proxy | A proxy container running next to each service pod to intercept inbound/outbound traffic. |
| Pod | A Kubernetes scheduling unit; here, service instances with an Envoy sidecar. |
| Cluster (Envoy) | Envoy’s concept for an upstream group of endpoints; circuit breakers and retry budgets are applied at this level. |
| Circuit breaker (Envoy) | A set of limits (connections, requests, retries) that prevents overload by rejecting/limiting work. |
| Connection pool | Envoy’s pool of upstream connections used to send requests; active/pending requests relate to this pool. |
| Envoy worker thread | The thread that processes network events and request handling; requests can be accepted before being bound to a pooled connection. |
| Active requests | In-flight requests already bound to a connection, waiting for a response (Envoy metric). |
| Active pending requests | Requests accepted but waiting for a connection from the pool (Envoy metric). |
| Active retries | In-flight retry attempts currently being executed (Envoy metric). |
| Retry overflow | Counter of retry attempts that were suppressed due to circuit breaking / retry budget limits. |
| Timeout | Max time the client waits before failing a request; affects in-flight concurrency and retry dynamics. |
| Peak load / failover event | A high-traffic period used to size budgets so that “normal peak” retries still fit without overflow. |
| Internal gateway | A proxy cluster that aggregates traffic from many pods; used to apply retry budgets at higher concurrency. |
| Autoscaling | Increasing/decreasing gateway replicas based on CPU utilization to maintain capacity. |
| Active-active data centers | Running services in multiple DCs simultaneously so traffic can fail over when one DC has issues. |
| Service-level budget | One shared budget across all endpoints of a service; simpler but can have unfairness across endpoints. |
| Endpoint-level budget | Per-endpoint budget; more isolation but more configuration and maintenance complexity. |

## TL;DR (5 bullets max)
- **Retry storms are exponential**: with one retry per hop, a 10-hop chain can turn 100 rps into 51,200 rps at the tail service.
- **Retry budgets cap amplification** by limiting retries to a small fraction of normal traffic (e.g., 5% → ~156 rps at the tail for the same chain).
- **Envoy can enforce budgets** using budget percentage + minimum retry concurrency; Agoda enabled this via a custom Istio fork.
- **Timeouts and low concurrency matter**: long timeouts inflate in-flight counts, and per-pod low concurrency can make budgets too small unless you set a floor or aggregate via a gateway.
- **Operate with metrics**: watch `retry_overflow` to detect when you’re suppressing retries and tune budgets to balance protection vs success rate.

## 1. Prerequisites — concepts you need first

### Retries, and why they can backfire
**What it is:** A retry is when a client repeats a request after a failure (timeout, reset, 5xx) to “try again”.  
**Why it matters here:** If many clients retry at once, retries become *extra load* exactly when the system is least able to handle it.  
**How it works (tiny example):** A client sends 100 rps to a service. If 10% time out and every timeout triggers 1 retry, you just added ~10 rps. If timeouts rise to 50% during a slowdown, you add ~50 rps—often enough to keep the service slow, causing a feedback loop.

### Cascading failures in microservice graphs
**What it is:** A failure that spreads because services depend on other services and share finite capacity (threads, connections, CPU).  
**Why it matters here:** Retry storms are a specific cascading failure: downstream slowdown → upstream timeouts → upstream retries → even more downstream load, which slows things further. The “storm” is the *feedback loop*, not just the initial failure.  
**How it works (worked micro-example):**
- 💭 Assume 3-hop path \(S7 \rightarrow S8 \rightarrow S9\), base load 100 rps, and nominal downstream latency 50 ms.
- Under nominal conditions, \(S8\) has ~\(100 \cdot 0.05 = 5\) in-flight requests to \(S9\) (Little’s Law intuition).
- Now \(S9\) slows to 500 ms (10×). With the same arrival rate, \(S8\) now has ~\(100 \cdot 0.5 = 50\) in-flight requests.
- Those in-flight requests occupy connection-pool slots and worker capacity, increasing queueing and timeouts.
- Timeouts cause \(S8\) to retry; retries add more arrivals to \(S9\), keeping \(S9\) slow (and often making it slower).
- Then \(S7\) experiences failures calling \(S8\) and begins its own retries, amplifying load further.
**Tiny sketch:**
```
S7 -> S8 -> S9 (slow)
      ^      |
      |______|
  retries add load, which preserves slowdown
```

### In-flight concurrency (active vs pending work)
**What it is:** “How many requests are currently in progress” (in-flight). Proxies like Envoy track both bound (active) and queued (pending) requests.  
**Why it matters here:** Envoy’s retry budget is computed from in-flight counts; slowdowns increase in-flight counts, changing how many retries the budget allows.  
**How it works (tiny example):** If average latency doubles while arrivals stay constant, Little’s Law implies in-flight roughly doubles: \(L \approx \lambda \cdot W\).

### Service mesh + sidecar proxy (Envoy/Istio model)
**What it is:** A mesh inserts a proxy next to each service instance to centrally implement routing, retries, limits, and telemetry.  
**Why it matters here:** Agoda enforces retry budgets in the proxy layer (Envoy) so apps don’t need to implement storm control themselves.  
**How it works (worked example):**
- Each service pod runs two containers: the **application** and an **Envoy sidecar**.
- The app sends an outbound call (say \(S8 \rightarrow S9\)) to its local Envoy (often via localhost/iptables redirection).
- Envoy applies traffic policy: retries, timeouts, and (here) the **retry budget**.
- If a retry would exceed the budget, Envoy suppresses it and increments `retry_overflow`—no app code required.
- The mesh control plane (Istio) distributes policy so you can change behavior by config rollout instead of redeploying every service.
**Tiny sketch with the enforcement point:**
```
S8 App -> S8 Envoy [budget check] -> network -> S9 Envoy -> S9 App
```

### Circuit breaking as “budgeted failure”
**What it is:** Proactively rejecting/limiting work (connections/requests/retries) to prevent total collapse.  
**Why it matters here:** A retry budget is a circuit breaker specifically for retries: it allows some retries for transient errors but blocks the excess.  
**How it works (tiny example):** If the retry budget allows 5 concurrent retries and you try to start the 6th, Envoy increments `retry_overflow` and the retry is not executed.

## 2. The problem
- **Context:** Microservices call each other; clients and proxies often retry failed calls to improve perceived reliability.
- **Non-functional requirements:** High availability, predictable latency, and avoiding cascading failures across the service graph.
- **Previous behavior and why it broke:** With “one retry per hop”, a slowdown at the tail service triggers retries from many upstream callers. Those retries create extra traffic that worsens the slowdown and spreads failures upstream.
- **Why a new design is necessary:** Retrying “everywhere” is safe only when failures are rare and independent. During partial outages (slowdowns), retries are correlated and can create exponential traffic amplification that melts down shared infrastructure.

## 3. The solution at a glance

```mermaid
flowchart TD
  U["User traffic"] --> FE["Frontend / Edge"]

  subgraph Mesh["Service mesh (Istio control plane)"]
    CP["Istio control plane\n(config + policy distribution)"]
  end

  subgraph DC["Data center / private cloud"]
    FE --> S0P["S0 Pod\n(App + Envoy sidecar)"]
    S0P --> S1P["S1 Pod\n(App + Envoy sidecar)"]
    S1P --> GW["Internal Gateway cluster\n(Envoy)\n(retry budgets enforced here too)"]
    GW --> S8P["S8 Pod\n(App + Envoy sidecar)"]
    S8P --> S9P["S9 Pod\n(App + Envoy sidecar)"]
  end

  CP -. "pushes retry-budget\nand timeout policies" .-> S0P
  CP -. "pushes retry-budget\nand timeout policies" .-> S1P
  CP -. "pushes retry-budget\nand timeout policies" .-> GW
  CP -. "pushes retry-budget\nand timeout policies" .-> S8P
  CP -. "pushes retry-budget\nand timeout policies" .-> S9P
```

Agoda’s approach is: **enforce a retry budget in Envoy** (via the service mesh) so that, no matter how many upstream services try to retry, the mesh suppresses excess retries and prevents exponential load amplification.

## 4. How it works — step by step

### Running example
We’ll reuse the blog’s chain:
- \(K = 10\) services: \(S0 \rightarrow S1 \rightarrow \dots \rightarrow S9\)
- Base load: \(N = 100\) rps entering \(S0\)
- Each hop has “retry once on failure/timeout”
- Downstream slowdown starts at \(S9\)
- Retry budget is \(b = 5\%\) (0.05) at each hop (or enforced centrally at a gateway)

### Flow (numbered)
1. **Normal state:** Requests flow down the chain at ~100 rps, with a small nominal retry rate for transient errors.
2. **Slowdown starts:** \(S9\) responses slow, causing timeouts for callers (e.g., \(S8\)).
3. **Retry attempt happens:** \(S8\)’s Envoy tries to start a retry for failed calls to \(S9\).
4. **Budget check in Envoy:** Envoy computes allowed concurrent retries from:
   - budget percentage × \((active\_requests + active\_pending\_requests)\)
   - and a minimum retry concurrency floor
5. **If under budget:** Envoy sends the retry downstream (increasing load, but only within budget).
6. **If over budget:** Envoy suppresses the retry and increments `retry_overflow` (preventing the storm).
7. **Operators watch metrics:** If `retry_overflow` is too high during normal peak traffic, budget may be too strict. If it rises during incidents, it’s doing its job: preventing retry amplification.

### Sequence diagram (budget suppresses storm)
```mermaid
sequenceDiagram
  participant C as Client (S8)
  participant E8 as Envoy sidecar (S8)
  participant E9 as Envoy sidecar (S9)
  participant S9 as Service S9

  C->>E8: request (100 rps baseline)
  E8->>E9: upstream call to S9
  E9->>S9: forward
  S9-->>E9: slow / timeout risk
  E9-->>E8: timeout / error
  E8->>E8: retry decision, check retry budget
  alt budget available
    E8->>E9: retry attempt
    E9->>S9: forward retry
    S9-->>E9: response (maybe OK)
    E9-->>E8: response
    E8-->>C: response
  else budget exceeded
    E8->>E8: increment retry_overflow
    E8-->>C: fail fast (no retry)
  end
```

## 5. Deep dive — internals

### Retry storms: the amplification math
In simple terms: if every hop can “try twice”, downstream load can multiply by ~2 per hop, which becomes exponential across a long call chain.

📄 From the source: With one retry per service interface, downstream sees \(2 \times N\) from the next upstream service, and the bottom service sees \(2^{K-1} \times N\).

🧠 Engineering knowledge: You can also estimate total traffic generated across the entire chain (originals + retries) as a geometric series:
\[
N + 2N + 4N + \dots + 2^{K-1}N \;=\; (2^K - 1)N
\]

Worked example (the blog’s numbers):
- \(N = 100\) rps, \(K = 10\)
- Tail service load: \(2^{9}\cdot 100 = 512 \cdot 100 = 51{,}200\) rps ✅ matches the blog
- Total infra requests: \((2^{10}-1)\cdot 100 = 1023\cdot 100 = 102{,}300\) rps (💭 approximate model; real systems have partial retries and uneven paths)

Visual: exponential amplification along the chain
```mermaid
flowchart LR
  S0["S0\n100 rps"] --> S1["S1\n~200 rps"]
  S1 --> S2["S2\n~400 rps"]
  S2 --> S3["S3\n~800 rps"]
  S3 --> S4["S4\n~1,600 rps"]
  S4 --> S5["S5\n~3,200 rps"]
  S5 --> S6["S6\n~6,400 rps"]
  S6 --> S7["S7\n~12,800 rps"]
  S7 --> S8["S8\n~25,600 rps"]
  S8 --> S9["S9\n~51,200 rps"]
```

### Retry budgets: “make retries linear”
In simple terms: a retry budget caps retries to a small fraction of normal load, so retries cannot blow up exponentially.

📄 From the source: A retry budget allocates a fixed percentage of total requests as “permissible retries”, keeping retries proportional to outgoing request rate.

🧠 Engineering knowledge: One way to model “budgeted amplification” is: each hop can increase traffic by at most a factor of \((1+b)\), where \(b\) is the retry budget fraction (e.g., 0.05). Then tail load is bounded by:
\[
N\cdot(1+b)^{K-1}
\]

Worked example (blog’s 5% → 156 rps claim):
- \(N=100\), \(b=0.05\), \(K=10\)
- Tail bound: \(100 \cdot 1.05^9 \approx 100 \cdot 1.551 \approx 155.1\) rps ≈ **156 rps** ✅ matches the blog narrative

Visual: budgeted growth is gentle
```mermaid
flowchart LR
  A["Base\n100 rps"] --> B["After 9 hops\n≤ 156 rps (b=5%)"]
  A -. "without budget\n2^9=512x" .-> C["After 9 hops\n51,200 rps"]
```

### Why the service mesh is the right enforcement point (Envoy + Istio)
In simple terms: enforcing budgets in the proxy means you don’t rely on every application team implementing safe retry logic correctly.

📄 From the source: Agoda uses Istio on their private cloud, with Envoy as the sidecar proxy intercepting all service traffic. Envoy supports retry budgets, but Agoda’s Istio build lacked it, so they implemented it in a custom fork of Istio.

What runs where (practical mental model):
- **In each pod:** your service process + an Envoy sidecar.
- **On the network:** Envoy talks to other Envoys; apps talk only to their local Envoy.
- **Policy:** Istio configures Envoy clusters/routes/retry policies (including budgets, timeouts).

ASCII sketch:
```
S8 App -> S8 Envoy -> network -> S9 Envoy -> S9 App
         (retry budget check happens here)
```

### Envoy terms used by retry budgets (active/pending/retries/overflow)
In simple terms: retry budgets in Envoy are based on “how busy am I right now”, measured as active and pending in-flight requests, and they expose an overflow counter when retries are suppressed.

📄 From the source: Definitions:
- Active Requests: in-flight requests bound to a connection pool connection.
- Active Pending Requests: accepted by worker thread, not yet attached to a pooled connection.
- Active Retries: retries in-flight.
- Retry Overflow: retries not executed due to circuit breaking/budget.

Worked example (turning words into counts):
- Suppose a client Envoy has 80 active requests and 20 pending requests to a downstream cluster.
- Budget percentage \(= 20\%\) → allowed concurrent retries \(= 0.2 \cdot (80+20) = 20\).
- If `min_retry_concurrency = 5`, the effective allowance is `max(20, 5) = 20`.
- If 25 retries are attempted concurrently, ~5 get suppressed and increment `retry_overflow`.

### Envoy retry budget configuration knobs (what they really control)
In simple terms: budget percentage controls **how many retries can be in-flight at once**, and minimum retry concurrency ensures low-traffic clients can still retry.

📄 From the source: Retry budget limits concurrent retries using:
1. Budget Percentage (as % of active + pending)
2. Minimum Retry Concurrency (floor)

Tradeoff intuition:
- Higher percentage → more retries allowed → better success during transient blips, but higher risk of amplification under partial outage.
- Higher minimum → helps low-concurrency services, but can allow “too many” retries when each pod is small but numerous.

Decision table (rule of thumb, not from the blog):
| Situation | Budget % | Min concurrency |
|---|---:|---:|
| High QPS, lots of concurrency | Low–moderate | Low |
| Low QPS per pod, but retries still needed | Low | Moderate (e.g., 1–5) |
| Known downstream fragility | Lower | Lower + prefer fail-fast |

### How to calculate a retry budget from high-level metrics
In simple terms: use peak traffic windows, measure how many retries happen during “healthy” peaks, and set a budget that accommodates that baseline without enabling storms.

📄 From the source: They propose:
- Collect metrics at peak load (e.g., failover events).
- Use average requests/s and max retries/s (instead of low-level active request counts).
- Use those to compute a budget percentage.

📄 From the source: Example numbers from their graph:
- Max retries/s = 5.77
- Avg requests/s = 100.77
- Computed budget ≈ 0.057 (≈ 5.7%), so configure ~6%.

🧠 Engineering knowledge: A simple approximation is:
\[
budget \approx \frac{\text{max retries/s}}{\text{avg requests/s}}
\]
This isn’t identical to Envoy’s in-flight definition, but it’s an operator-friendly proxy for “retry intensity” under healthy peak conditions.

### Timeouts: why they can make budgets leaky under slowdowns
In simple terms: long timeouts keep requests in-flight longer, which inflates “active requests”, which can inflate “allowed retries” if the budget is based on in-flight counts.

📄 From the source: During downstream slowdowns, active requests increase because client Envoy waits longer for responses. Since budgets are proportional to active + pending, you might see retry-rate/request-rate exceed the configured budget percentage.

📄 From the source: In one incident, they observed ~8% retry-rps vs request-rps during slowdown with a 5% retry budget.

🧠 Engineering knowledge (why this happens): If timeout is high, you can have:
- more in-flight work (\(W\) ↑)  
- connection pools saturate → pending requests ↑  
Both increase the denominator Envoy uses for allowable retries, potentially allowing more retries right when you want fewer.

Worked numeric example (in-flight inflation changes the effective “retry allowance”):
| Scenario | Arrival rate \(\lambda\) | Downstream latency \(W\) | In-flight \(L \approx \lambda W\) | Budget \(b\) | Budgeted concurrent retries \(b \cdot L\) |
|---|---:|---:|---:|---:|---:|
| Nominal | 100 rps | 50 ms | ~5 | 5% | ~0.25 |
| Slowdown | 100 rps | 500 ms | ~50 | 5% | ~2.5 |

Interpretation: even with the same configured 5% budget, the proxy may allow **more concurrent retries** during a slowdown because the system has more in-flight work (active/pending) to “anchor” the percentage to. This is why timeout tuning and inflight limits are part of making retry budgets behave predictably.

Mitigation patterns (general):
- Align timeouts across layers (client, proxy, server) so failures are detected quickly.
- Use backoff/jitter (not discussed in the blog) to avoid synchronized retries.
- Prefer retries only for safe/idempotent operations.

### Monitoring `retry_overflow`: when “blocked retries” is good news
In simple terms: overflow tells you the proxy is actively preventing retries from piling on; it’s a safety valve metric.

📄 From the source: Monitor retry overflow after setting budgets. Too much overflow during normal conditions can reduce client-side success rate and impact business.

Operator playbook (practical):
- **Overflow spikes during incident:** likely desired (storm protection active).
- **Overflow non-zero during healthy peak:** budget might be too strict *or* timeouts too low *or* downstream is already marginal.
- Correlate overflow with: downstream latency, error rate, and saturation (CPU, connection pools).

Quick interpretation table (example patterns):
| What you see | Likely meaning | Typical next action |
|---|---|---|
| `retry_overflow` ↑, latency ↑, errors ↑ | Storm protection is actively suppressing retries during a real incident | Stabilize downstream, consider failover, confirm budgets are preventing amplification |
| `retry_overflow` ↑ during healthy peak, success ↓ | Budget too strict for normal peak transient failures | Recompute budget from peak windows (📄), adjust min concurrency, revisit timeouts |
| `retry_overflow` ~0, but latency spirals during incident | Budget too loose or not applied at the right place | Lower budget, enforce at gateway, add other circuit breakers |

Visual: the “is overflow good or bad?” decision
```mermaid
flowchart TD
  O["retry_overflow rising"] --> Q{"Is this during an incident\n(latency/errors elevated)?"}
  Q -->|Yes| G["Usually good: retries suppressed\nstorm amplification reduced"]
  Q -->|No| B["Usually bad: budget too strict\nor downstream already flaky"]
  B --> T["Tune budget/min concurrency\nafter checking timeouts + downstream health"]
```

### Low concurrency services: minimum concurrency and traffic aggregation
In simple terms: if each pod has few in-flight requests, a percentage-based budget can round down to ~0 retries, so you need a floor or a place where concurrency is higher.

📄 From the source: They propose:
- Set a **minimum retry concurrency**.
- Aggregate client traffic to an **internal gateway cluster** and apply budgets there.

📄 From the source: They run the internal gateway with **minimum 3 replicas** and autoscale by **CPU utilization**. Many services run **active-active** across data centers to enable failover.

Recreated architecture of the “aggregation gateway” idea:
```mermaid
flowchart LR
  subgraph Clients["Client pods (many)"]
    C1["Pod A\nEnvoy"] --> GW
    C2["Pod B\nEnvoy"] --> GW
    C3["Pod C\nEnvoy"] --> GW
  end

  subgraph Gate["Internal Gateway (>=3 replicas)"]
    GW["Gateway Envoy cluster\n(retry budget enforced)"]
  end

  GW --> D["Downstream service cluster\n(S9 endpoints)"]
```

Worked example (why aggregation helps):
- Per pod: 2 active requests → \(b=5\%\) → 0.1 allowed retries (rounding makes this useless).
- At gateway: 200 active requests aggregated → \(b=5\%\) → 10 concurrent retries allowed (enough for transient issues, still capped).

### Service-level vs endpoint-level budgets
In simple terms: one shared budget is simpler but can create unfairness across endpoints; per-endpoint budgets isolate load but increase config complexity.

📄 From the source: Service-level budget applies one budget across all endpoints; endpoint-level budget tailors to each endpoint.

Comparison (expanded, but aligned to the blog’s pros/cons):
| Choice | Good when | Risk / downside |
|---|---|---|
| Service-level budget | You want simple config + monitoring | Heavy endpoints can get overwhelmed because light endpoints “permit” retries under the same shared budget |
| Endpoint-level budget | Endpoints differ a lot (CPU cost, latency, traffic) | More config + maintenance; harder to operate |

## 6. Scaling & performance math
💭 Assumption / hypothetical: A request path length of \(K=10\), baseline \(N=100\) rps, each hop retries at most once and retry behavior is correlated during slowdown.

### Without retry budgets (storm)
- Tail load multiplier: \(2^{K-1} = 2^9 = 512\)
- Tail rps: \(512 \cdot 100 = 51{,}200\) rps (📄 From the source)

### With retry budget \(b=5\%\)
🧠 Engineering knowledge: Model tail as \(N(1+b)^{K-1}\).
- Tail multiplier: \(1.05^9 \approx 1.551\)
- Tail rps: \(155.1\) rps ≈ **156 rps** (📄 From the source outcome)

### What changes at 10× / 100× scale?
If baseline grows to \(N=1{,}000\) rps:
- Storm tail: \(512 \cdot 1{,}000 = 512{,}000\) rps (often infeasible)
- Budgeted tail (5%): \(1{,}000 \cdot 1.05^9 \approx 1{,}551\) rps (often provisionable with headroom)

The real bottleneck in retry storms is usually **shared downstream capacity** (threads/CPU/connection pools) plus **correlated retry timing**. Retry budgets attack the amplification path by limiting in-flight retries, so the downstream service is not forced into a runaway overload spiral.

## 7. Design decisions & alternatives

### Why “retry budgets in the mesh” is a strong design choice
- **Central enforcement:** works even if application code is inconsistent across teams.
- **Uniform metrics:** Envoy provides standardized counters (like `retry_overflow`).
- **Fast iteration:** change policy via mesh config rather than redeploying services.

### Alternatives and tradeoffs (comparison table)
| Option | What it is | Pros | Cons / when it fails |
|---|---|---|---|
| Retry budget (Envoy) | Cap concurrent retries as fraction of in-flight work | Prevents exponential amplification; operable with metrics | Needs careful timeout tuning; may reduce success rate if too strict |
| Remove retries | Disable retries entirely | No amplification risk | Worse UX for transient failures; pushes reliability burden elsewhere |
| Per-client backoff + jitter | Randomized delays on retries | Reduces synchronization and bursts | Still amplifies traffic; hard to standardize across clients |
| Rate limiting | Cap requests at gateway/service | Protects downstream capacity | Can reject legitimate traffic; doesn’t specifically target retries |
| Bulkhead isolation | Separate pools for different traffic types/endpoints | Limits blast radius | Operational complexity; needs good traffic classification |
| Hedged requests | Send speculative parallel request after latency threshold | Improves tail latency in some cases | Increases load; can worsen storms without strict budgets |

When to choose what:
- Choose **retry budgets** when you must keep some retries but want hard safety bounds.
- Choose **no retries** for non-idempotent operations or when downstream overload is catastrophic.
- Choose **endpoint-level budgets** when endpoints differ greatly in cost and SLOs.

## 8. Failure scenarios & operations
| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| Downstream slowdown triggers storm behavior | Rising latency, timeouts, `retry_overflow` spikes | Cascading errors upstream; potential outage | Fail over traffic (active-active DC), reduce timeouts, disable retries temporarily | Retry budgets, sane timeouts, capacity headroom |
| Budget too strict under normal peak | `retry_overflow` during healthy peak; success rate dips | Reduced client success; business impact | Increase budget, increase min concurrency, or fix downstream flakiness | Size budgets from peak healthy windows (📄) |
| Budget too loose | Low overflow but downstream saturation during incident | Storm protection ineffective | Reduce budget; tighten timeouts | Regular chaos/DR drills + capacity tests |
| Low concurrency pods can’t retry at all | Retry budget yields ~0 retries; errors on transient blips | Unnecessary failures | Set min retry concurrency; aggregate via gateway (📄) | Use per-pod and aggregate metrics to tune |
| Timeout misconfiguration | Retry% exceeds intent during slowdown (📄 8% vs 5%) | More load during incidents | Lower/align timeouts; cap inflight | Timeout alignment, connection pool tuning |
| Internal gateway overload | Gateway CPU high; increased latency; autoscaler lags | Becomes bottleneck | Autoscale, add replicas, shift traffic | Run ≥3 replicas + CPU-based autoscaling (📄) |

Operational metrics to watch (mesh level):
- Request rps vs retry rps (ratio)
- Latency (p50/p95/p99) downstream
- Envoy `retry_overflow`
- Connection pool saturation (pending requests)
- Gateway CPU and queueing if using internal gateway

## 9. Critical evaluation
- **Strength:** The blog’s key move is recognizing the *feedback loop* and using an **explicit budget** to break it; this is often more reliable than “best effort” client tuning.
- **Strength:** Enforcing at Envoy keeps the policy consistent across heterogeneous services.
- **Potential weakness:** Budgets based on in-flight counts can behave unexpectedly under long timeouts and slowdowns; you must treat **timeout design** as part of the retry-budget design.
- **Hidden assumption:** Retrying is safe and worthwhile. For non-idempotent operations (e.g., payments), retries can cause duplicates unless you also implement idempotency keys.
- **Improvement ideas (general):**
  - Combine retry budgets with **per-try timeouts** and **exponential backoff with jitter**.
  - Use **endpoint-level budgets** for “heavy” endpoints.
  - Consider “load shedding” modes: fail fast upstream when downstream is saturated.

## 10. Interview angle (Staff / Principal)

### How to present this design
Tell it as: **problem → amplification math → control point → operability**.
1. Retry storms are exponential along call chains.
2. A retry budget makes retry amplification bounded and predictable.
3. Service mesh (Envoy) is the right enforcement layer for consistency.
4. You operate it using overflow + retry ratio + latency metrics, and you tune timeouts and low-concurrency behavior.

### Follow-up questions (with model answers)

**Q1: Why not “just add capacity” to the downstream service?**  
Answer: Capacity helps, but storms can multiply load by hundreds of times (📄 512×). Provisioning for that is wasteful and still fragile. Budgets prevent the runaway feedback loop so capacity planning is for realistic peaks.

**Q2: What’s the main risk of retry budgets?**  
Answer: If too strict, you suppress retries that would have succeeded and reduce success rate. You need to size budgets from healthy peak traffic (📄) and monitor `retry_overflow` to tune.

**Q3: Why do timeouts interact with retry budgets?**  
Answer: Budgets are based on in-flight (active/pending) counts (📄). Slowdowns + long timeouts inflate those counts, which can increase allowed retries unless you control timeouts and inflight limits.

**Q4: How do you handle low-QPS/low-concurrency services?**  
Answer: Use a **minimum retry concurrency** floor (📄) and/or aggregate traffic through an internal gateway (📄) so budgets are computed at higher concurrency.

**Q5: Service-level vs endpoint-level budgets—how do you choose?**  
Answer: If endpoints are similar and you want simplicity, service-level is fine. If endpoints differ widely in cost/latency, endpoint-level avoids a cheap endpoint “subsidizing” retries to an expensive endpoint (📄 tradeoff).

**Q6: What metrics prove the budget is working?**  
Answer: During incidents, you should see retry ratio and in-flight stabilize while `retry_overflow` indicates suppressed retries, and downstream latency stops spiraling. Also, overall availability should degrade gracefully instead of cascading.

### Common mistakes
- Turning on retries “everywhere” without considering correlated failures.
- Not aligning timeouts, causing retry policies to behave unpredictably under slowdowns.
- Ignoring idempotency, causing retries to duplicate side effects.
- Applying one service-level budget across endpoints with wildly different cost profiles.

## 11. Key insights & reusable patterns
- **Bound feedback loops**: identify multiplicative paths (retries, fanout) and put explicit caps on them.
- **Enforce at the platform layer**: service meshes / gateways are good “policy chokepoints”.
- **Use “budgeted reliability”**: allow enough retries for transient errors, but not enough to melt the system.
- **Design timeouts with retries**: timeout is part of the retry-control system, not an independent knob.

## 12. Common misconceptions
- “Retries always improve reliability.”  
  They can reduce reliability during correlated slowdowns by causing overload.
- “Only the immediate caller retries.”  
  In a chain, **everyone** can retry and amplification compounds.
- “A retry budget means no retries.”  
  It means *bounded* retries; you still allow some to succeed on transient issues.
- “Set the budget once and forget it.”  
  The blog emphasizes monitoring overflow and tuning (📄).

## 13. Revision cheat sheet
- **Retry storm trigger:** downstream slowdown → upstream timeouts → retries → more downstream load.
- **Worst-case tail load (1 retry/hop):** \(2^{K-1}N\) (📄).
- **Budgeted tail load (model):** \(N(1+b)^{K-1}\) (🧠; matches blog’s 5% example).
- **Envoy knobs:** budget percentage + minimum retry concurrency (📄).
- **Key metric:** `retry_overflow` (📄).
- **Two “low concurrency” fixes:** min concurrency floor + internal aggregation gateway (📄).
- **Timeouts matter:** slowdowns + long timeouts inflate in-flight → can allow higher retry ratio (📄).

## 14. Self-test questions

1) Why do retry storms become exponential in a microservice chain?  
<details><summary>Answer</summary>
Because each hop can multiply the number of downstream attempts (original + retry). With one retry per hop, downstream load scales like \(2^{K-1}\) along a \(K\)-hop path (📄).
</details>

2) What is a retry budget trying to achieve?  
<details><summary>Answer</summary>
Keep retries proportional to baseline traffic so retry traffic cannot explode during incidents. In Envoy, this is enforced by limiting concurrent retries as a fraction of in-flight work (📄).
</details>

3) What are `active_requests` and `active_pending_requests` in Envoy terms?  
<details><summary>Answer</summary>
Active requests are in-flight requests bound to a connection pool connection; pending requests are accepted by a worker thread but not yet attached to a pooled connection (📄).
</details>

4) What does `retry_overflow` mean operationally?  
<details><summary>Answer</summary>
It counts retry attempts that Envoy chose not to execute due to circuit breaking / retry budget. It’s the main signal that storm protection is actively suppressing retries (📄).
</details>

5) Why can timeouts change retry-budget behavior during slowdowns?  
<details><summary>Answer</summary>
Slowdowns increase the time requests stay in-flight. Since retry budgets are computed from active/pending in-flight counts, those counts can rise, changing how many retries are allowed, and the observed retry-rps/request-rps ratio can exceed the configured percentage (📄).
</details>

6) Why does “minimum retry concurrency” exist?  
<details><summary>Answer</summary>
At low concurrency, a percentage-based budget can yield less than one allowed retry. A minimum concurrency floor ensures at least some retries can happen for transient failures (📄).
</details>

7) Why apply budgets at an internal gateway?  
<details><summary>Answer</summary>
Aggregating traffic increases concurrency, making the budget calculation meaningful and easier to control. It also centralizes enforcement and can improve load balancing (📄).
</details>

## ✅ Source coverage map
| Source section / point | What it says (1 line) | Where covered in this note |
|---|---|---|
| Introduction | Retry storms are surges in retries triggered by slowdowns, causing overload and cascades | 📰, §2 |
| Introduction | Goal: explain retry storms and how to use Envoy retry budgets | 📰, §3–§5 |
| Understanding Retry Storms | Example: 10 services S0–S9, 100 rps, one retry per interface | 📰, §4 Running example |
| Understanding Retry Storms | S9 slows → S8 retries → failures propagate upstream | 📰, §2, §4 Flow |
| Understanding Retry Storms | Per hop sends \(2\times N\) downstream with one retry | §5 “Retry storms” |
| Understanding Retry Storms | Bottom service sees \(2^{K-1}N\) requests | 📰, §5 “Retry storms” |
| Understanding Retry Storms | 100 rps → 51,200 rps at S9 (512×) | 📰, §5, §6 |
| Introducing Retry Budgets | Retry budget caps retries to a fixed percentage of total requests | 📰, §5 “Retry budgets” |
| Introducing Retry Budgets | With 5% budget, S9 max ~156 rps (1.56×) | 📰, §5, §6 |
| Retry Budget in Service Mesh | Service mesh provides traffic mgmt, observability, security without app code | §1 prerequisites, §5 “service mesh” |
| Retry Budget in Service Mesh | Agoda uses Istio on private cloud; Envoy is the data plane sidecar | 📰, §5 “service mesh” |
| Retry Budget in Service Mesh | Envoy supports retry budgets but their Istio build lacked it; they implemented in custom fork | 📰, §5 “service mesh” |
| Key terminologies | Active Requests definition | 📰, §5 “Envoy terms” |
| Key terminologies | Active Pending Requests definition | 📰, §5 “Envoy terms” |
| Key terminologies | Active Retries definition | 📰, §5 “Envoy terms” |
| Key terminologies | Retry Overflow definition | 📰, §5 “Envoy terms”, §5 monitoring |
| Retry Budget in Envoy | Limits concurrent retries via budget percentage and minimum retry concurrency | 📰, §5 “configuration knobs” |
| Calculation section | Use high-level metrics (avg req/s, max retry/s) instead of active requests | 📰, §5 “calculate budget” |
| Calculation section | Use peak periods like failovers for sizing | 📰, §5 “calculate budget” |
| Calculation section | Example graph values 5.77 retries/s and 100.77 req/s | 📰, §5 “calculate budget” |
| Calculation section | Budget computed ≈ 5.7% → set ~6% | 📰, §5 “calculate budget” |
| Timeouts section | Slowdowns increase active requests and can raise retry ratios | 📰, §5 “Timeouts” |
| Timeouts section | Incident: observed 8% retry-rps vs request-rps with 5% budget | 📰, §5 “Timeouts” |
| Monitoring section | Monitor retry overflow; too aggressive can harm success/business | 📰, §5 monitoring, §8 |
| Low concurrency tuning | Formula works well for highly concurrent services, but low concurrency yields tiny allowed retries | 📰, §5 “Low concurrency services” |
| Low concurrency tuning | Setting minimum retry concurrency | 📰, §5 “Low concurrency services” |
| Low concurrency tuning | Aggregating traffic to internal gateway proxy middleware | 📰, §5 “Low concurrency services” |
| Low concurrency tuning | Internal gateway: min 3 replicas + CPU autoscaling | 📰, §5 “Low concurrency services”, §8 |
| Low concurrency tuning | Active-active mode across data centers for failover | 📰, §5 “Low concurrency services”, §8 |
| Service vs endpoint budgets | Service-level: simpler but can allow heavy endpoints to be overwhelmed | 📰, §5 “Service vs endpoint” |
| Service vs endpoint budgets | Endpoint-level: granular control but more complexity | 📰, §5 “Service vs endpoint”, §7 |
| Conclusion | Envoy retry budgets prevent storms, ensure uptime, optimize resources | 📰, §11 |
| References list | Mentions Envoy retry budget docs and ResourceManager classes | References + Access notes (links not fetched) |

## References
- Original Medium post: `https://medium.com/agoda-engineering/how-agoda-solved-retry-storms-to-boost-system-reliability-9bf0d1dfbeee`
- Freedium mirror used for local cache: `https://freedium-mirror.cfd/https://medium.com/agoda-engineering/how-agoda-solved-retry-storms-to-boost-system-reliability-9bf0d1dfbeee`
- (From the source’s reference list, not fetched due to web-tool restrictions): Envoy retry budget documentation; Envoy `ResourceManager` class; retry budget calculation in `ResourceManagerImpl`; Istio service mesh documentation
