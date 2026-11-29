# The infrastructure behind Twitter: scale — Explained

> **Source:** [The infrastructure behind Twitter: scale](https://blog.x.com/en/engineering/the-infrastructure-behind-twitter-scale) · Twitter Engineering · 2017-03-30  
> **Related sources used:** [Accessible mirror/translation with full text (forpes.ru)](https://forpes.ru/post/117090), [Juniper (whitepaper/summary) on TE++](https://www.juniper.net/content/dam/www/assets/white-papers/us/en/service-provider/twitter-tepp-whitepaper.pdf), [Border Gateway Protocol (BGP)](https://en.wikipedia.org/wiki/Border_Gateway_Protocol), [Clos network](https://en.wikipedia.org/wiki/Clos_network), [How Twitter Uses Redis To Scale (Haplo)](http://highscalability.com/blog/2014/9/8/how-twitter-uses-redis-to-scale-105tb-ram-39mm-qps-10000-ins.html)  
> **Access notes:** The canonical `blog.x.com` page is blocked by bot/security verification in this environment, so I used the full-text mirror/translation above plus referenced/official networking + caching sources to explain internals. All 📄 facts attributed to the mirror/translation or linked references.  
> **Reading time:** ~70 min · **Level:** Beginner → Advanced

## TL;DR (5 bullets max)

- **📄 From the source (mirror/translation):** Twitter migrated data-center networks from a mesh + IGP model to a **Clos topology with BGP**, improving failure blast radius, horizontal bandwidth scaling, and routing convergence behavior.
- **📄 From the source (mirror/translation):** For backbone traffic engineering they use **MPLS RSVP-TE** plus **TE++** to dynamically add/remove LSPs and prioritize user traffic over lower-priority replication during spikes.
- **📄 From the source (mirror/translation):** Twitter peers directly with **3000+ networks** and routes users to nearby PoPs using **BGP Anycast** instead of GeoDNS.
- **📄 From the source (mirror/translation):** Storage is a huge fraction of infra (≈45%) and includes **Hadoop/HDFS (500+ PB)**, **Manhattan (low-latency KV)**, **Graph (Gizzard/MySQL + Flock)**, **Blobstore**, caches, and messaging.
- **📄 From the source (mirror/translation):** Cache fleets run at extreme scale (e.g., “320M packets/sec” and “120 GB/s” aggregate), and operational wins came from codifying configs, benchmarking, and migration of caches onto Mesos.

## 1. Prerequisites — concepts you need first

- **ToR / leaf-spine**: top-of-rack switches; “Clos” is essentially a structured leaf-spine network enabling scale-out bandwidth.
- **IGP vs BGP**: IGP (e.g., OSPF/IS-IS) is an internal routing protocol; BGP is widely used for inter-domain routing and can also be used inside DCs (iBGP) at large scale.
- **Convergence**: how quickly the network recomputes routes after failures.
- **MPLS LSP**: label-switched paths, often used to steer traffic and reserve resources.
- **Traffic engineering (TE)**: controlling paths to meet capacity/latency goals and avoid congestion.
- **Multi-tenancy**: many internal services sharing one physical cluster safely.
- **Cache hot keys**: a small number of keys receive massive QPS (viral content, celebrity accounts).

## 2. The problem

### Context and requirements (functional + non-functional)

- **📄 From the source (mirror/translation):** Twitter grew from hosted infrastructure to operating its own global fleet, with PoPs on five continents and data centers with hundreds of thousands of servers.
- **📄 From the source (mirror/translation):** Traffic patterns changed with microservices and distributed architecture: long-lived TCP, MapReduce-like jobs, and very short microbursts.
- **Non-functional requirements (🧠):**
  - fast failure recovery (low reconvergence time)
  - predictable operations at huge routing scale
  - horizontal capacity expansion (add racks/routers without redesign)
  - protect user-facing traffic during replication/batch spikes
  - manage infra-as-code and reduce operational toil

### Previous architecture and why it broke

- **📄 From the source (mirror/translation):** Early DC networks used deep-buffer ToR switches for microbursts and core switches without oversubscription.
- **📄 From the source (mirror/translation):** By ~2015, Twitter hit scaling limits:
  - mesh topology could not keep scaling when adding racks
  - the IGP began behaving unpredictably due to routing scale and topology complexity

### Why the new solution is necessary

- **📄 From the source (mirror/translation):** They migrated to **Clos + BGP** in live networks, aiming for better scalability, routing efficiency, and reduced incident root causes (slow reconvergence, route leaks, complexity).

## 3. The solution at a glance

### High-level “Twitter at scale” mental model

```mermaid
flowchart LR
  U["Users + ISPs"] --> E["Anycast edge PoPs<br/>(frontends terminate sessions)"]
  E --> BB["Global backbone<br/>(MPLS + TE)"]
  BB --> DC["Data centers<br/>(Clos + BGP fabric)"]

  DC --> C["Caching tier<br/>(twemcache, Redis/Nighthawk, Haplo)"]
  DC --> S["Storage tier<br/>(Manhattan, MySQL, Hadoop/HDFS, Blobstore, Graph)"]
  DC --> M["Messaging + logging<br/>(Scribe→Flume, etc.)"]
```

- **📄 From the source (mirror/translation):** ~60% of traffic is carried over the global backbone to PoPs/peering points, where local frontends are closer to users.
- **🧠 Engineering knowledge:** This diagram hides an important principle: Twitter’s “scale” problems are as much about **operational safety** (blast radius, predictable change) as raw throughput.

## 4. How it works — step by step

### Running example

Trace one user request during a global event (e.g., a sports final), when traffic spikes 3–10× in a region.

### Request flow (end-to-end)

1. **📄 From the source (mirror/translation):** DNS/edge routing sends the user toward a nearby Twitter PoP.
2. **📄 From the source (mirror/translation):** With **BGP Anycast**, multiple PoPs advertise the same IP prefix and BGP chooses a “best path” based on Internet routing policy/topology.
3. **📄 From the source (mirror/translation):** Frontend servers at the PoP terminate sessions and forward requests over Twitter’s backbone toward DCs.
4. **📄 From the source (mirror/translation):** Backbone uses TE and prioritization so user traffic is preferred over lower-priority replication bursts.
5. **📄 From the source (mirror/translation):** Inside the DC, Clos+BGP fabric routes traffic to services and cache/storage tiers.
6. **📄 From the source (mirror/translation):** Caches absorb heavy read traffic to protect storage systems.

### Sequence diagram

```mermaid
sequenceDiagram
  participant User as User
  participant PoP as Edge PoP
  participant BB as Backbone
  participant DC as Data center fabric
  participant Cache as Cache tier
  participant Store as Storage tier

  User->>PoP: HTTPS request (Anycast IP)
  PoP->>BB: Forward to serving DC
  BB->>DC: TE-steered backbone path
  DC->>Cache: Read hot data
  alt cache hit
    Cache-->>DC: Response
  else cache miss
    DC->>Store: Read from storage
    Store-->>DC: Data
  end
  DC-->>User: Response
```

## 5. Deep dive — internals

## 5.1 Data-center fabric: why Clos + BGP

- **📄 From the source (mirror/translation):** Twitter moved from mesh + IGP to **Clos + BGP** because:
  - smaller blast radius from one device failure
  - horizontal bandwidth scaling
  - lower CPU overhead for routing changes and improved reconvergence
  - better control of routing policy per device/link
  - avoids OSPF complexity issues that contributed to serious incidents

**🧠 Engineering knowledge (what this means concretely):**

- **Clos (leaf-spine)**: many equal-cost paths; adding a new leaf/spine increases capacity linearly.
- **BGP inside the DC**: instead of flooding link-state (IGP), you propagate reachability/policy via BGP, often with route reflectors to scale.

```mermaid
flowchart TB
  subgraph Spine["Spine layer"]
    S1["Spine 1"] --- S2["Spine 2"]
  end
  subgraph Leaf["Leaf/ToR layer"]
    L1["Leaf A"] --- L2["Leaf B"]
    L3["Leaf C"] --- L4["Leaf D"]
  end
  S1 --- L1
  S1 --- L2
  S1 --- L3
  S1 --- L4
  S2 --- L1
  S2 --- L2
  S2 --- L3
  S2 --- L4
```

## 5.2 Backbone traffic engineering: TE++ + prioritization

- **📄 From the source (mirror/translation):** Backbone traffic grows rapidly and can spike 3–4× during DC-to-DC traffic shifts.
- **📄 From the source (mirror/translation):** RSVP-TE assumptions (gradual growth) don’t match sudden spikes; they tuned protocols for faster response.
- **📄 From the source (mirror/translation):** They implemented **priority classes**:
  - user traffic must be delivered
  - low-priority storage replication can be delayed (e.g., daily SLA)
- **📄 From the source (mirror/translation):** They introduced **TE++** to create additional LSPs as traffic rises and delete them as it falls, improving utilization and reducing CPU load from too many LSPs.

**📄 From related source (Juniper whitepaper):**

- TE++ is described as an approach to scaling RSVP-TE by dynamically managing LSPs and reducing control-plane churn, aimed at large backbones.

**🧠 Engineering knowledge (why priority matters):**

- Replication traffic is often “elastic” (delay-tolerant). Prioritization prevents it from stealing bandwidth during flash crowds, protecting user-visible latency.

## 5.3 Edge and peering: Anycast beats GeoDNS

- **📄 From the source (mirror/translation):** Twitter has direct interconnects with **3000+ unique networks**.
- **📄 From the source (mirror/translation):** They moved from **GeoDNS** (DNS location inference) to **BGP Anycast**, because:
  - DNS resolver location ≠ user location
  - Internet topology doesn’t match geography
  - Anycast lets Twitter advertise the same route from many sites and steer toward the best path given Internet routing constraints

**🧠 Engineering knowledge:** Anycast “closest” is policy-defined, not purely geographic. You still need active traffic engineering (BGP policy, prepending, communities) to avoid “wrong-way” routing.

## 5.4 Storage: the “big” part of the fleet

- **📄 From the source (mirror/translation):** Storage + messaging is ~45% of Twitter infrastructure and includes:
  - Hadoop/HDFS (real-time processing, processing, data warehouse, cold storage)
  - Manhattan (low-latency KV, multi-tenant)
  - Graph (Gizzard/MySQL + Flock)
  - Blobstore (large objects)
  - Caches
  - Messaging
  - Relational stores (MySQL/PostgreSQL) and Vertica

**📄 From the source (mirror/translation):** Concrete scale datapoints:

- Hadoop: **500+ PB**, largest cluster **10k+ nodes**, **150k apps**, **130M containers/day**
- Manhattan: read-only cluster does **tens of millions QPS**, read/write cluster does **millions QPS**, observability cluster does **tens of millions writes**
- Graph (Flock): handles **tens of millions QPS**, sharded across MySQL with **30–45k QPS per server (avg)**
- Logging: **>1 trillion messages/day**, **500+ categories**, migrating from Scribe/HDFS to Flume for better controls

**🧠 Engineering knowledge:** The recurring theme is “specialize storage engines to access patterns” (LSM vs B+tree, etc.) and protect shared platforms from abusive tenants via backpressure and request filtering.

## 5.5 Cache: protecting storage from read storms

- **📄 From the source (mirror/translation):** Cache is only ~3% of infra, but critical: it protects backend stores from heavy reads and holds expensive-to-compute objects.
- **📄 From the source (mirror/translation):** They run:
  - Twemcache (Twitter memcached)
  - Nighthawk (sharded Redis)
  - Haplo (custom Redis for timelines)
- **📄 From the source (mirror/translation):** Cache fleet scale examples:
  - “320M packets/sec” aggregate
  - “120 GB/s” aggregate delivered
  - individual clusters: **10M–50M QPS**, with **hundreds to thousands of instances**
- **📄 From the source (mirror/translation):** They wrote `rpc-perf` to understand cache behavior and doubled per-server throughput without hurting latency.
- **📄 From the source (mirror/translation):** Migrating most caching to Mesos reduced operational overhead; but it introduced “reconnect storm” risks: restarts or network spikes can look like a DDoS of connections at cache tier.

**🧠 Engineering knowledge:** Connection storms are a classic failure mode when each client maintains many TCP connections:

- a restart triggers synchronized reconnects
- SYN floods or accept queue pressure increase
- latency spikes propagate upward into user-facing paths

Mitigations include connection rate limiting, jittered reconnect backoff, and isolation by cache role (tweets vs users vs timelines).

## 5.6 Haplo (timeline cache) and HybridList

- **📄 From the source (mirror/translation):** Haplo is the “main cache for timelines”, backed by customized Redis using HybridList.
- **📄 From the source (mirror/translation):** Reported scale: **40M–100M commands/sec**, ~**800k requests/sec**.
- **📄 From related source (HighScalability):** Haplo/Nighthawk are part of Twitter’s Redis-based caching strategy at very large RAM scale.

## 5.7 Configuration management: Puppet at Twitter scale

- **📄 From the source (mirror/translation):** Puppet repo scale: **100+ commit authors/month**, **500+ modules**, **1000+ roles**, **1M+ LOC**.
- **📄 From the source (mirror/translation):** They used:
  - linting and style hooks
  - best practices documentation
  - office hours to unblock engineers
  - metrics/alerts (failed runs, drift, compile time, catalog size, etc.)
- **📄 From the source (mirror/translation):** Upgrades reduced Puppet runtime in Mesos clusters from **30+ minutes** to **<5 minutes** on average.

## 6. Scaling & performance math

### 6.1 Cache bandwidth sanity check

- **📄 From the source (mirror/translation):** 120 GB/s aggregate delivered from cache fleets.
- **🧠 Engineering knowledge (math):** 120 GB/s \(\approx 960\) Gb/s.  
  That’s roughly “a full terabit per second” of application-level payload across cache clusters, which explains why caching is treated as a first-class platform.

### 6.2 Logging volume (order-of-magnitude)

- **📄 From the source (mirror/translation):** >1 trillion messages/day.
- **💭 Assumption / hypothetical:** If average message size is 300 bytes (after encoding):
  - daily volume \(\approx 10^{12} * 300 \approx 3 * 10^{14}\) bytes \(\approx 300\) TB/day (before replication).
  This aligns with why HDFS + streaming ingestion becomes a major engineering focus.

### 6.3 Graph QPS distribution

- **📄 From the source (mirror/translation):** Flock handles tens of millions QPS, averaging 30–45k QPS per MySQL server.
- **🧠 Engineering knowledge:** This implies a fleet of hundreds of MySQL shards, and that tail latency is as much about query shape + caching as raw CPU.

## 7. Design decisions & alternatives

| Area | Twitter approach (per source) | Alternative | Why it matters |
| --- | --- | --- | --- |
| DC fabric routing | Clos + BGP | Clos + IGP/ECMP | BGP policy + scaling vs IGP convergence complexity |
| Backbone TE | RSVP-TE + TE++ | Pure IP ECMP, Segment Routing | Control vs operational complexity; response to spikes |
| Edge routing | BGP Anycast | GeoDNS | Resolver location mismatch; policy-driven routing |
| Storage platforms | Specialized engines (Hadoop, Manhattan, Blobstore, Graph) | “One store” | Match engine to access pattern; avoid one-size-fits-all |
| Caching | Massive cache fleets + benchmarks + orchestration | Smaller cache + more backend capacity | Caches protect storage from read storms and cost explosion |

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
| --- | --- | --- | --- | --- |
| IGP route churn / slow reconvergence | routing telemetry | user-visible outages | migrate to simpler fabric model | Clos + BGP (as done) |
| Backbone traffic spike (3–4×) | link utilization, RSVP state | congestion, latency | prioritize user traffic, add LSPs | TE++ automation, capacity planning |
| Storage replication burst | QoS counters | starves user traffic | throttle/priority | traffic classes + SLAs |
| Cache reconnect storm | connection rate, SYN backlog | tail latency, timeouts | rate-limit connects, stagger restarts | backoff/jitter, canary restarts |
| Hot keys (viral content) | key-QPS metrics | cache overload | in-service caching | hot-key detection and L1 caches |
| Config rollout bug (Puppet) | failed run alerts | fleet misconfig | revert env | staging envs, CI, lint hooks |

## 9. Critical evaluation

- **Strengths**
  - The network story is “design for growth”: horizontal scaling and operational predictability.
  - Clear prioritization: protect user traffic, allow elastic replication to slow down.
  - Strong infra hygiene: templated configs, regular verification, metrics-driven decisions.
- **Weaknesses / hidden assumptions**
  - Anycast and BGP policy require careful continuous tuning; “best path” may be surprising.
  - RSVP-TE/TE++ adds control-plane complexity and requires deep operational expertise.
  - Multi-tenancy is called out as a continuing source of “edge cases → dedicated clusters → ops burden”.
- **Improvements (💭)**
  - Modern approaches (Segment Routing, intent-based TE) can reduce RSVP state; but migration cost/risk is high.
  - More systematic “tenant isolation” at storage tiers reduces the need for dedicated clusters.

## 10. Interview angle (Staff / Principal)

### How to present this design in an interview

- Start with the “why”: traffic growth + microservices changed traffic shape and operational failure modes.
- Explain the pivotal migration: mesh+IGP → Clos+BGP for DC fabrics.
- Explain backbone TE: spikes, replication QoS, TE++.
- Show how caching and storage platforms are organized to keep tail latency under control.
- Emphasize operational practices: templating, validation, metrics, staged rollouts.

### Follow-up questions with model answers

- **Q: Why use BGP inside the data center?**  
  **A:** At large scale, BGP with a Clos fabric can reduce routing-state churn and give stronger policy control, with a smaller blast radius, compared to complex IGP behavior under extreme topology/routing scale.

- **Q: What’s the point of prioritizing replication traffic?**  
  **A:** It preserves user-facing latency during spikes. Replication typically has more relaxed SLAs and can be delayed without customer-visible impact.

- **Q: What’s the hardest operational issue at this scale?**  
  **A:** Safe change management. Most outages come from interactions between components under load (routing reconvergence, cache storms, misconfig), so tooling + staged rollouts matter as much as the architecture.

### Common mistakes

- Treating “traffic engineering” as purely an algorithmic problem and ignoring operational complexity.
- Designing networks for today’s capacity instead of linear scale-out.
- Ignoring cache reconnect storms and hot-key effects.

## 11. Key insights & reusable patterns

- Prefer horizontal scale-out fabrics (Clos) over topologies that require redesign.
- Replace fragile inference (GeoDNS) with routable primitives (Anycast + BGP policy).
- Use QoS to protect user-facing traffic from elastic backend work.
- Benchmark continuously and use metrics to drive capacity planning.
- Codify infra configs and roll them out in staged, testable environments.

## 12. Common misconceptions

- **“Deep buffers solve microbursts.”** They can, but they add cost/complexity; tuning TCP and end-to-end design may be better.
- **“Cache is just a performance optimization.”** At Twitter scale, cache is a *safety system* protecting storage from read storms.
- **“Anycast always sends users to the closest PoP.”** It sends users to the policy-preferred path, which often but not always matches geography.

## 13. Revision cheat sheet

- DC: mesh+IGP → Clos+BGP (scale, policy, convergence)
- Backbone: RSVP-TE + TE++ (dynamic LSPs) + traffic prioritization
- Edge: 3000+ peers, Anycast instead of GeoDNS
- Storage: Hadoop/HDFS, Manhattan, Graph (Gizzard/Flock), Blobstore, caches, messaging, SQL
- Cache: huge fleets; Mesos migration; reconnect storm mitigation
- Ops: Puppet repo scale + linting + staged envs + metrics

## 14. Self-test questions

<details><summary>Why does a Clos topology scale better than a mesh when adding racks?</summary>
Clos (leaf-spine) provides many equal-cost paths and grows by adding leaves/spines, increasing capacity roughly linearly. Mesh topologies often require more complex rewiring and routing as the network expands.</details>

<details><summary>What does TE++ add on top of RSVP-TE in the described backbone?</summary>
Per the source, TE++ dynamically creates additional LSPs as traffic increases and deletes them as it decreases, improving utilization and reducing the CPU/control-plane overhead of maintaining too many LSPs.</details>

<details><summary>Why can cache “reconnect storms” resemble a DDoS?</summary>
If thousands of clients reconnect simultaneously (after restarts or network blips) and each holds many connections, the cache tier can be flooded with connection attempts and handshake work, causing latency spikes and timeouts.</details>

## References

- Twitter Engineering: [The infrastructure behind Twitter: scale](https://blog.x.com/en/engineering/the-infrastructure-behind-twitter-scale)
- Mirror/translation (full text): [Инфраструктура Twitter: масштаб](https://forpes.ru/post/117090)
- Juniper: [Twitter TE++ whitepaper (PDF)](https://www.juniper.net/content/dam/www/assets/white-papers/us/en/service-provider/twitter-tepp-whitepaper.pdf)
- Wikipedia: [Border Gateway Protocol](https://en.wikipedia.org/wiki/Border_Gateway_Protocol)
- Wikipedia: [Clos network](https://en.wikipedia.org/wiki/Clos_network)
- HighScalability: [How Twitter Uses Redis To Scale (Haplo)](http://highscalability.com/blog/2014/9/8/how-twitter-uses-redis-to-scale-105tb-ram-39mm-qps-10000-ins.html)
