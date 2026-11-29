# Scaling Live Streaming for 7.2M Concurrent Viewers (Meta) — Explained

> **Source:** [How we scale Live streaming for millions of viewers simultaneously](https://engineering.fb.com/2020/10/22/video-engineering/live-streaming/) · Engineering at Meta · 2020-10-22  
> **Related sources used:** [Apple HLS authoring specification](https://developer.apple.com/streaming/hls-authoring-specification-for-apple-devices.html) · [HLS draft (IETF datatracker)](https://datatracker.ietf.org/doc/html/draft-pantos-hls-rfc8216bis-19) · [NGINX `proxy_cache_lock` docs](https://nginx.org/en/docs/http/ngx_http_proxy_module.html)  
> **Access notes:** Fully accessible via `WebFetch`.  
> **Reading time:** ~40 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

Meta’s video engineers explain how they made **broadcast-quality Facebook Live streams** behave reliably at “TV expectations” scale. Their key message is that Live streaming is only as reliable as its weakest component, so you must build redundancy and stampede protection **end-to-end**: transport → ingest → processing → delivery → playback.

### Who/what and the concrete event
- Meta needs to support both **UGC Live** (user-generated content, from phones on the public internet) and **professional broadcasts** (UEFA-style events with much higher reliability expectations).
- The system “proved itself” during the **UEFA Champions League Final** live broadcast, where viewership **peaked at 7.2 million concurrent viewers** across the **Brazil** and **Spanish-speaking Latin America** streams. (📄)

### Why broadcast Live is different from UGC Live
UGC Live already deals with variable networks and occasional stalls. For high-profile broadcasts:
- viewers expect near-flawless audio/video like traditional TV,
- “rare” failures (a few seconds of stall) are unacceptable,
- and the event can run **4+ hours** when you include pre- and post-shows, so mitigations must hold for a long time, not just a short spike. (📄)

### What they built for reliable ingestion (the left side of the pipeline)
Traditional broadcasters use private, dedicated links with guaranteed bandwidth and **geographically diverse** redundancy (two independent fiber paths, or fiber plus satellite). Meta built ingestion that looks much closer to TV:

1. **Use a broadcast facility with managed encoders.** This makes it easier to connect into broadcast networks (private fiber and satellite links) instead of relying purely on the public internet. (📄)
2. **Connect the facility to Meta data centers using dedicated and diverse connections.** (📄)
3. **Ingest both a main and a backup stream.** (📄)
4. **Enable manual or automatic failover from main to backup** “while ensuring the viewing experience remains flawless.” (📄)

Their point is not “we added a backup.” It’s that a single-broadcast event changes the bar: you can’t accept machine restarts, network blips, or congestion without careful mitigations and operational readiness.

### What they built for massive delivery fanout (the right side of the pipeline)
For big events, a huge number of viewers arrive at once because the platform sends notifications when the Live stream starts. That produces a flash crowd.

The delivery failure mode they call out is the **thundering herd problem** at **edge caches**:
- if an edge cache doesn’t have the requested live segment/manifest, it forwards the request to underlying services,
- and if millions of viewers trigger many cache misses at the same time, requests stampede the backend and viewers experience lag/dropouts/disconnects.

To protect backends while keeping playback real time, they built “novel forms” of:
- **request coalescing** (collapse many identical misses into a smaller number of backend fetches), and
- **cache sharding** (spread hot keys/workloads across caches so one hot stream doesn’t overload a single cache/origin path). (📄)

### Network/ISP work was part of “the product”
Meta emphasizes that for live video at this scale, delivery is also about connectivity:
- They work with ISPs to prevent network overload and keep traffic local to a viewer’s ISP.
- They give a specific example: viewer experience in **Rio de Janeiro** was degraded by congestion between Meta and one ISP, so they increased local interconnection capacity from **20 Gbps to 120 Gbps**. (📄)
- Outcome: they were able to keep “almost all” Live video traffic within the viewer’s ISP network, keeping traffic **in-country** and off congested international links, which helps both ISPs (lower transit cost) and viewers (better quality, fewer stalls). (📄)

### What they learned next (and what they’re exploring)
After fixing ingestion and delivery to the edge, they found the next bottleneck: **last-mile radio delivery** for popular games (cellular limits). They’re exploring **LTE-Broadcast** to send one copy of the stream per cell tower instead of many unicast streams. (📄)

They also mention longer-term infrastructure investments:
- a new **submarine cable** to improve connectivity/redundancy/resilience in Latin America, and
- deploying new **edge locations** to strengthen local interconnect ecosystems and keep traffic in-country. (📄)

Finally, they preview the next operational challenge: **New Year’s Eve**, which is the inverse of the Champions League final. Instead of a small number of extremely popular broadcasts (cache optimization problem), New Year’s Eve has a huge number of simultaneous smaller-reach streams from individual devices, stressing processing, I/O, and storage in different ways. (📄)

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| Meta / Engineering at Meta | The engineering organization describing their Facebook Live/Watch streaming infrastructure in the source blog. |
| Facebook Live / Facebook Watch | Meta’s products for live and on-demand video where the described streaming system runs. |
| Live streaming | Real-time video delivery pipeline that must ingest, process, and deliver video continuously as it is produced. |
| Broadcast-quality stream | Professional, TV-like production where viewers expect near-flawless reliability and high resolution. |
| UGC (user-generated content) | Live streams produced by end users (phones, consumer devices) over the public internet with variable quality. |
| Concurrent viewers | The number of viewers watching at the same time; the source reports a peak of **7.2M** concurrents for one event. |
| UEFA Champions League Final | The exemplar broadcast event in the blog that peaked at 7.2M concurrent viewers across two regional streams. |
| Notification-driven spike | A flash crowd caused by many users receiving a “stream is live” notification and joining simultaneously. |
| End-to-end pipeline | The full chain: transport/ingest → processing → delivery → playback, where the weakest link sets reliability. |
| Transport | The network path from the broadcaster/production facility to Meta’s infrastructure. |
| Ingestion / ingest | Receiving the broadcaster’s video into Meta’s systems reliably, including redundancy and failover. |
| Broadcast facility | A facility used to interface with broadcast networks and equipment, used here to improve contribution reliability. |
| Managed encoder | Encoder equipment managed/controlled by Meta at the facility to standardize reliability and access broadcast networks. |
| Dedicated path / private link | Private connectivity (e.g., fiber/satellite) with guaranteed capacity, used by broadcasters instead of the public internet. |
| Geo-diverse paths | Redundant network paths that are physically independent, so one fiber cut/outage doesn’t kill the stream. |
| Fiber path / satellite backup | Two common redundancy options in broadcast contribution networks, cited by the blog. |
| Main stream / backup stream | Two simultaneously ingested feeds so failover does not require a cold start. |
| Failover | Switching from main to backup when quality degrades, ideally without visible disruption to viewers. |
| Processing | The compute stage that prepares streams for delivery, e.g., encoding ladders and packaging into segments/manifests. |
| Delivery fanout | Serving the same live content to many viewers simultaneously, typically via CDN edge caches. |
| CDN / edge cache | Servers close to users that cache live segments/manifests so most traffic doesn’t hit central backends. |
| Origin / backend services | The underlying services that edge caches fetch from on a miss, which must be protected from stampedes. |
| Thundering herd / cache stampede | Many cache misses for the same hot object at once, overwhelming origins and degrading playback. |
| Request coalescing | Collapsing many identical cache-miss requests into fewer backend fetches so origins aren’t overwhelmed. |
| Cache sharding | Spreading hot keys/work across multiple caches/paths to avoid one cache node or upstream becoming the hotspot. |
| ISP (internet service provider) | The viewer’s network provider; Meta works with ISPs to keep traffic local and avoid congestion. |
| Interconnection / peering capacity | Network capacity between Meta and an ISP; the blog reports increasing Rio capacity from **20 → 120 Gbps**. |
| Gbps | Gigabits per second, the unit used to express interconnect capacity in the blog’s Rio example. |
| In-country traffic | Keeping traffic within a country/ISP region to avoid congested international links and improve quality. |
| Congested international links | Overloaded long-haul routes that can increase loss/jitter, causing stalls even if servers are healthy. |
| Last-mile connectivity | The final hop to the user (often cellular/Wi‑Fi), which can become the limiting factor at massive scale. |
| Last-mile radio delivery | The cellular “over the air” link capacity limit, identified by the blog as a challenge for popular games. |
| LTE-Broadcast | A cellular multicast-like approach (eMBMS-style) to send one copy of content per cell tower instead of N unicasts. |
| Submarine cable | Undersea fiber cable infrastructure; the blog mentions one being built to improve LatAm connectivity/redundancy. |
| Edge location / POP | A point of presence where caches sit close to ISPs/users, improving latency and reducing backbone load. |
| HLS | HTTP Live Streaming, a segmented HTTP live video protocol referenced by the note’s prerequisites and links. |
| DASH | Dynamic Adaptive Streaming over HTTP, another segmented HTTP protocol often used similarly to HLS. |
| ABR (adaptive bitrate) | Player behavior that switches between different quality/bitrate renditions based on available bandwidth. |
| Segment | A short chunk of media (e.g., a few seconds) fetched over HTTP; edges cache these to absorb fanout. |
| Manifest / playlist | The file listing which segments exist and in what order (and available renditions), repeatedly fetched by players. |
| NGINX `proxy_cache_lock` | A concrete implementation example of request coalescing, where one miss populates cache and others wait. |

## TL;DR (5 bullets max)

- **📄 Meta hit 7.2M concurrent viewers** for a Champions League Final stream; the hard part was keeping ingestion + delivery reliable under notification-driven spikes.
- **📄 Ingestion was redesigned like broadcast TV**: private/dedicated links, geo-diverse paths, and main/backup streams with failover.
- **📄 Delivery’s main risk is “thundering herd”** at edge caches: cache misses can stampede origins; Meta uses request coalescing + cache sharding to protect backends.
- **🧠 Live streaming is a whole pipeline** (ingest → encode/transcode → package segments → distribute via CDN → ABR playback). The weakest link sets reliability.
- **🧠 Bandwidth math dominates**: millions of viewers × multi‑Mbps ABR renditions ⇒ tens of Tbps at peak; pushing traffic into ISP-local caches is often the win.

## 1. Prerequisites — concepts you need first

- **Adaptive bitrate (ABR)**: The player chooses among multiple encodes (“renditions”) based on bandwidth/CPU/buffer to reduce stalls. Each rendition is a different bitrate+resolution.
- **Segmented HTTP streaming (HLS/DASH)**: Video is split into small files (“segments”, often ~2–6s) and listed in a playlist/manifest. Players fetch segments over HTTP like normal web traffic.
- **Encoder vs transcoder**
  - **Encoder**: compress raw video into H.264/H.265/AV1, audio into AAC/Opus.
  - **Transcoder**: takes one encoded stream and produces multiple renditions (bitrate ladder).
- **CDN / edge cache**: Servers close to users cache content so most requests don’t reach the “origin” (backend storage/packager).
- **Thundering herd / cache stampede**: Many near-simultaneous cache misses for the same object overwhelm origins.
- **Request coalescing (collapsed forwarding)**: On a miss, allow only one request to go to origin to populate cache; others wait and reuse the result.
  - **📄 Example (NGINX)**: `proxy_cache_lock on;` ensures only one request populates a cache element; others wait up to `proxy_cache_lock_timeout` ([NGINX docs](https://nginx.org/en/docs/http/ngx_http_proxy_module.html)).

## 2. The problem

### Context and requirements (functional + non-functional)

- **📄 Meta must support both UGC Live and broadcast-quality Live**, but professional events have “TV-like” reliability expectations.
- **Functional**
  - Ingest a broadcaster’s stream (often from managed encoders).
  - Produce multiple ABR renditions.
  - Deliver to millions of viewers with minimal stalls.
  - Seamlessly fail over from main to backup feeds.
- **Non-functional**
  - **Very high fanout** (millions of concurrent viewers).
  - **Low latency tolerance** for freezes/stalls (seconds matter).
  - **Resilience** to network failures, cache stampedes, datacenter failures.
  - **Cost control**: bandwidth and compute can explode.

### Previous architecture and why it broke

- **📄 Traditional broadcast relies on private dedicated links** with guaranteed bandwidth and geo diversity.
- **📄 UGC-style ingest uses the public internet**, where congestion and failures are normal and sometimes acceptable for casual streams.
- For “one huge broadcast” events, **even “rare” failures become unacceptable**, and **notification-driven flash crowds** expose cache/origin weaknesses (thundering herd).

### Why the new solution is necessary

- **📄 The system is only as reliable as its weakest component**: transport, ingestion, processing, delivery, playback.
- Live events can run **4+ hours** including pre/post shows; mitigation must hold continuously, not just for minutes.

## 3. The solution at a glance

```mermaid
flowchart LR
  B["Broadcast production (stadium / studio)"] --> E1["Encoder (main)"]
  B --> E2["Encoder (backup)"]

  E1 --> L1["Dedicated + diverse links"]
  E2 --> L2["Dedicated + diverse links"]

  L1 --> I["Ingest (Meta edge / POP)"]
  L2 --> I

  I --> T["Transcode / encode ladder"]
  T --> P["Packager (HLS/DASH segments + manifest)"]
  P --> O["Origin (storage + manifest service)"]

  O --> C["CDN / edge caches (ISP-local where possible)"]
  C --> U["Viewers (ABR players)"]
```

One sentence: **Meta treated broadcast ingest like TV (redundant private paths + failover) and treated delivery like a flash-crowd web problem (edge caching + request coalescing + cache sharding),** so notification spikes don’t melt origins and viewers don’t stall.

## 4. How it works — step by step

### Running example

We’ll trace a **live football final** streamed to **7.2M concurrent viewers** (📄) in two language feeds.

### End-to-end flow (numbered)

1. **📄 Broadcaster outputs a main and backup contribution feed** via managed encoders at a broadcast facility.
2. **📄 The facility connects to Meta datacenters over dedicated, diverse links** (private fiber / satellite-like redundancy).
3. **📄 Meta ingests both main and backup streams**, monitoring health.
4. **📄 If the main feed degrades**, Meta can **manually or automatically fail over** to the backup while maintaining a seamless viewer experience.
5. **🧠 The processing pipeline produces an ABR ladder** (multiple renditions).
6. **🧠 The packager segments the renditions** and updates live manifests (HLS/DASH).
7. **🧠 CDN edges pull/cache segments and manifests**; most viewer requests terminate at the edge.
8. **📄 During the notification spike**, many viewers request the same “latest” manifest/segments; **request coalescing + cache sharding** prevents cache-miss stampedes.
9. **📄 Meta works with ISPs / interconnect capacity** so traffic stays inside the viewer ISP (example: Rio interconnect increased 20 Gbps → 120 Gbps).
10. **🧠 Players ABR-switch** as bandwidth changes (cellular last mile is often the limiting factor).

### Sequence diagram (viewer joins a live stream)

```mermaid
sequenceDiagram
  participant P as Player (viewer)
  participant E as Edge cache
  participant O as Origin (manifest/segments)
  participant I as Ingest/processing

  P->>E: GET "live.m3u8" (manifest)
  alt Cache HIT
    E-->>P: 200 manifest (cached)
  else Cache MISS (flash crowd)
    Note over E: Request coalescing: only one fetch populates cache
    E->>O: GET manifest (single in-flight)
    O-->>E: 200 manifest
    E-->>P: 200 manifest
  end

  loop Every segment duration (e.g. 6s)
    P->>E: GET "seg_1234.m4s"
    alt Edge HIT
      E-->>P: 200 segment
    else Edge MISS
      E->>O: GET segment (coalesced)
      O-->>E: 200 segment
      E-->>P: 200 segment
    end
  end
```

## 5. Deep dive — internals

### 5.1 Ingest: redundancy, failover, and “broadcast-grade” assumptions

- **📄 Dedicated and diverse paths**: broadcast-grade ingest assumes **the public internet is not reliable enough** for major events.
- **📄 Main + backup streams**: you ingest both so failover isn’t “cold start”.
- **🧠 Failover is harder than it sounds**
  - **Audio/video alignment**: switching must keep timestamps monotonic and avoid long discontinuities.
  - **Buffering effects**: players may have buffered main-feed segments; you need a strategy for continuity (e.g., discontinuity markers for HLS, careful GOP alignment).
  - **Operational control**: you need both automatic health-based switching and manual override for live operations.

### 5.2 Transcoding and packaging for ABR

- **🧠 ABR ladder**: Typical ladders include multiple resolutions/bitrates; the exact ladder is platform-specific.
  - 💭 Example ladder: 240p@300 Kbps, 360p@600 Kbps, 480p@1.2 Mbps, 720p@3 Mbps, 1080p@6 Mbps.
- **🧠 Segment duration is a latency tradeoff**
  - Short segments reduce end-to-end latency but increase request rate and manifest churn.
  - Longer segments reduce request overhead but increase latency and “overshoot” when bandwidth drops.
- **📄 HLS guidance (Apple)**: target durations often around **6 seconds**, segments should not exceed target by more than ~0.5s, and **live playlists should include at least six segments** ([Apple HLS authoring spec](https://developer.apple.com/streaming/hls-authoring-specification-for-apple-devices.html)).

### 5.3 CDN caching, cache sharding, and request coalescing

#### Why live is uniquely stampede-prone

- For VOD, different users often request different content.
- For Live, **millions of users request the same “latest” objects** (current manifest, latest segments) within seconds.

#### Request coalescing (collapsed forwarding)

- **Goal**: If 100k viewers trigger an edge miss for the same segment, you want **1 origin request**, not 100k.
- **📄 NGINX mechanism**: `proxy_cache_lock on;` ensures only one request populates a cache element; others wait up to `proxy_cache_lock_timeout` ([NGINX docs](https://nginx.org/en/docs/http/ngx_http_proxy_module.html)).
- **🧠 Tradeoff**: Waiting requests add tail latency; you often pair coalescing with **serve-stale** or **prefetch**.

#### Cache sharding

- **📄 Meta mentions cache sharding** as part of the thundering herd mitigation.
- **🧠 What it usually means**: distribute the same content across multiple cache nodes/paths so a single hot object doesn’t overload one machine or one upstream link.
  - Common techniques: consistent hashing by `(stream_id, segment_seq)`, partitioning by geography/ISP, splitting manifest vs segment caches.

### 5.4 Network / ISP interconnect: moving bits is the product

- **📄 Meta worked with ISPs to avoid congestion**, increasing local interconnect capacity (example: **20 Gbps → 120 Gbps** in Rio).
- **🧠 Why this matters**
  - If traffic hairpins over congested international links, stalls increase even if your datacenters are healthy.
  - ISP-local edge caches can keep traffic “in-country” and reduce both ISP transit costs and latency/jitter.

### 5.5 Last-mile is often the bottleneck

- **📄 Meta observed cellular radio limits** as a key bottleneck for popular events and explored **LTE-Broadcast** (eMBMS-style) to send one stream per cell tower instead of N unicast streams.
- **🧠 Practical takeaway**: after you fix the core pipeline, **radio spectrum + Wi‑Fi contention** becomes the limiter at mass concurrency.

## 6. Scaling & performance math

### 6.1 Peak egress bandwidth (order-of-magnitude)

- **📄 Peak concurrents:** \(N = 7.2 \text{ million}\)
- 💭 Assume average delivered bitrate across ABR is \(b_{avg} = 2.5 \text{ Mbps}\) (mix of 480p/720p with some 1080p).

\[
\text{Egress} \approx N \times b_{avg} = 7.2 \times 10^6 \times 2.5 \text{ Mbps} = 18 \times 10^6 \text{ Mbps} = 18{,}000 \text{ Gbps} = 18 \text{ Tbps}
\]

- **Interpretation**: even conservative assumptions push you into **multi‑Tbps** territory; this is why ISP-local caching and interconnect engineering is central.

### 6.2 Segment request rate at the edge

- 💭 Assume segment duration \(d = 6s\) (common for HLS live).
- Each viewer fetches roughly \(1/d \approx 0.167\) segments/sec **per track** (video + audio may differ; we’ll keep it simple).

\[
\text{Segment requests/sec} \approx 7.2 \times 10^6 \times 0.167 \approx 1.2 \times 10^6 \text{ req/s}
\]

- **🧠 Implication**: even if every request is handled by an edge cache, your edge fleet must handle **~1M+ RPS** for the hot stream.
- If cache miss ratio is just **0.1%** (💭), origin still sees ~1,200 RPS for the hot object set, which is why **coalescing** matters.

### 6.3 The real bottleneck and why the design helps

- **Bottlenecks**
  - **Origin / backend overload** from cache stampedes (thundering herd).
  - **Interconnect congestion** (ISP peering links).
  - **Last-mile cellular capacity**.
- **Design mitigations**
  - **📄 Request coalescing + cache sharding** reduce origin amplification.
  - **📄 Interconnect capacity upgrades** keep traffic local and reduce stalls.
  - **📄 Redundant ingest** prevents upstream failures from killing the stream.

### 6.4 What changes at 10× / 100×

- **10× concurrents** primarily forces:
  - More edge capacity (NICs, CPUs, kernel tuning), more peering capacity, and stricter cache stampede controls.
  - ABR ladder optimization to reduce average bitrate without quality collapse (per‑device/per‑network ladders).
- **100× concurrents** pushes into:
  - **Broadcast/multicast** on last mile (eMBMS / multicast ABR variants) or “watch parties” / local rebroadcast.
  - Heavier reliance on **hierarchical caching** (regional mid-tiers) and proactive prewarming.

## 7. Design decisions & alternatives

| Decision | Why it helps | Alternatives | Tradeoffs |
| --- | --- | --- | --- |
| **Broadcast-style redundant ingest** | Removes public-internet volatility for contribution | Pure public internet ingest (RTMP over internet), SRT over internet | Cost + operational overhead; needs facilities/partnerships |
| **HTTP segment delivery + CDN** | Reuses web caching primitives globally | WebRTC low-latency fanout, RTMP to clients | Higher latency than RTC; ABR segment overhead |
| **Request coalescing** | Prevents origin stampede | Overprovision origins, prefetch, serve-stale | Coalescing can add tail latency if lock wait is coarse |
| **ISP-local caching / peering upgrades** | Attacks bandwidth+stall root cause | Centralized CDNs only | Needs ISP coordination; footprint expansion |

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
| --- | --- | --- | --- | --- |
| **Main contribution feed degrades** | Packet loss/jitter, ingest health metrics | Stalls/quality drop | **📄 Fail over to backup feed** | Dual diverse paths, continuous monitoring, rehearsal |
| **Edge cache miss stampede** | Origin QPS spike, cache miss ratio spike | Origin overload → widespread stalls | Coalesce requests, shed load, serve stale | **📄 Request coalescing**, cache sharding, prewarm hot segments |
| **ISP interconnect congestion** | Increased RTT/loss in a region | Regional quality drop | Add capacity / reroute | **📄 Proactive peering + local caches** |
| **Segment/playlist authoring bugs** | Player error rates, manifest validation | Playback failures | Roll back packaging config | Follow HLS constraints (e.g., segment duration bounds) |
| **Transcode capacity shortfall** | Encoding queue depth | Renditions missing / late | Drop ladder levels, prioritize | Capacity planning, autoscaling, admission control |

Operational checklist (🧠):
- Monitor **stall rate**, **rebuffer time**, **startup latency**, **ABR switch frequency**, **edge hit ratio**, **origin load**, **peering utilization**, **packet loss**.
- Run **game-day drills**: kill main feed, kill a cache POP, induce cache purge, simulate notification spike.

## 9. Critical evaluation

- **Strengths**
  - **📄 Clear weakest-link thinking**: redundancy end-to-end.
  - **📄 Delivery mitigations aimed at the real scaling pain** (stampedes + ISP congestion).
- **Hidden assumptions / risks**
  - Request coalescing correctness is tricky: locking too broadly can add avoidable latency; locking too narrowly can still stampede.
  - “Keep traffic in ISP” requires sustained partnerships; footprint gaps can become regional reliability gaps.
- **Improvements (💭)**
  - Consider **serve-stale + background refresh** aggressively for manifests/segments to reduce tail latency during coalescing.
  - Use **predictive prefetch**: if segment \(k\) is hot, proactively fetch \(k+1\) into edge before it’s requested.

## 10. Interview angle (Staff / Principal)

### How to present this design in an interview

Frame it as: **“Live streaming is a distributed systems reliability + caching + bandwidth problem.”** Walk the interviewer through a concrete peak event and show you can reason about the pipeline, the stampede mechanics, and the network math.

### Follow-up questions with model answers

- **Q: Why does Live cause more cache stampedes than VOD?**  
  **A:** Live synchronizes demand: millions of clients request the same “latest” manifest/segment at nearly the same time, so cache misses amplify into origin overload unless you coalesce or prewarm.

- **Q: What’s the most cost-effective way to reduce stalls at 7M concurrents?**  
  **A:** Increase edge proximity and peering capacity so traffic stays inside ISPs, then harden cache-miss behavior (coalescing, serve-stale). Pure compute scaling usually isn’t the limiter; bandwidth/jitter is.

- **Q: What metrics best predict viewer pain?**  
  **A:** Stall rate and rebuffer time (direct pain), startup latency, and bitrate delivered. Correlate with edge hit ratio and regional packet loss.

### Common mistakes

- Treating “CDN” as a single box and ignoring cache-miss amplification.
- Only scaling the origin and forgetting ISP peering / last-mile limitations.
- Assuming failover is trivial without handling timestamp/GOP/playlist continuity.

## 11. Key insights & reusable patterns

- **Design for flash crowds at the cache layer**, not only at the origin.
- **Coalesce misses; shard hot keys**; serve stale when correctness allows.
- **Bandwidth is architecture**: peering/caching choices are as important as code.
- **Broadcast-style redundancy** applies cleanly to internet streaming ingest.

## 12. Common misconceptions

- **“ABR guarantees no stalls.”** ABR reduces stalls but cannot beat severe last-mile loss/congestion.
- **“If origin is big enough, stampedes don’t matter.”** Stampedes can scale superlinearly and collapse even “big” origins.
- **“Live is just VOD with a moving window.”** Live has synchronized demand and stricter latency/reliability constraints.

## 13. Revision cheat sheet

- **Pipeline**: ingest (redundant) → transcode ladder → package segments/manifests → CDN/edge → ABR player.
- **Hot failure modes**: main feed failure, cache stampede, peering congestion, segment authoring errors.
- **Core mitigations**: redundant links + backup feed, request coalescing, cache sharding, ISP-local caching.
- **Math to remember**: \( \text{Tbps} \approx \text{concurrents} \times \text{avg Mbps} / 10^6 \).

## 14. Self-test questions

<details><summary>Why does segment duration affect both latency and scalability?</summary>
Shorter segments reduce glass-to-glass latency (you publish playable chunks sooner), but increase HTTP request rate (more segments per minute) and manifest churn, which increases load on edges/origins and amplifies stampede risk.</details>

<details><summary>What is “request coalescing” in edge caches, and what’s the main tradeoff?</summary>
Coalescing (collapsed forwarding) lets only one request on a cache miss go to origin to populate the cache; other concurrent requests wait and reuse the result. The tradeoff is added tail latency for waiting requests and complexity around timeouts/serve-stale behavior.</details>

<details><summary>You see elevated stalls in one city during a major live event. What’s your first systems-level hypothesis?</summary>
Regional network congestion (ISP interconnect or last-mile) is a prime suspect. Check per-region packet loss/RTT, edge hit ratio, and peering utilization before blaming origin/transcoding capacity.</details>

## References

- [How we scale Live streaming for millions of viewers simultaneously](https://engineering.fb.com/2020/10/22/video-engineering/live-streaming/)
- [HTTP Live Streaming (HLS) authoring specification for Apple devices](https://developer.apple.com/streaming/hls-authoring-specification-for-apple-devices.html)
- [HTTP Live Streaming 2nd Edition draft (IETF datatracker)](https://datatracker.ietf.org/doc/html/draft-pantos-hls-rfc8216bis-19)
- [NGINX `proxy_cache_lock` directive](https://nginx.org/en/docs/http/ngx_http_proxy_module.html)
