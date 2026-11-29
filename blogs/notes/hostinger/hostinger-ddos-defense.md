# How Hostinger Deals With DDoS Attacks — Explained

> **Concept:** 12-payments-fraud-and-security
> **Source:** [How Hostinger Deals With DDoS Attacks](https://www.hostinger.com/blog/how-hostinger-deals-with-ddos-attacks) · Hostinger (Tomas V.) · June 27, 2022
> **Related sources used:** [ExaBGP docs](https://exabgp.org/) · [sFlow overview](https://sflow.org/)
> **Access notes:** Fetched directly from local cache; images not captured, diagrams recreated from text (promotional banner text ignored).
> **Reading time:** ~55 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

📄 From the source: Hostinger’s SRE team explains how they detect and mitigate distributed denial-of-service (DDoS) attacks in their hosting infrastructure, focusing on a traffic-filtering setup they call their “Wanguard traffic filter setup” plus a simpler “remotely triggered black hole” (RTBH) fallback.

📄 From the source: The key DDoS symptom is a targeted server, service, or network becoming slow or unreachable because it is overburdened with unwanted traffic. Hostinger’s goal is “maximum uptime”, so they add traffic filtering to stop malicious traffic before it reaches customer services.

📄 From the source: A concrete example: **400 Mbps** of **UDP** traffic hits a VPS that only has **100 Mbps** available bandwidth. A simple Jekyll site on that VPS loads in:

- 📄 From the source: **0.08 s** before the attack
- 📄 From the source: **23.35 s** during the attack (first attempt)
- 📄 From the source: **30.86 s** during the attack (second attempt)

📄 From the source: Hostinger notes DDoS mitigation is hard because attacks often come from one or more **botnets** (many infected machines). If you try to fight that traffic “on your own” at the victim server, you usually lose, because the network link or server resources are already saturated.

📄 From the source: Hostinger uses **two mitigation approaches**:

- 📄 From the source: **RTBH**: quickly eliminates unwanted traffic *before it enters* Hostinger’s infrastructure, but it effectively drops **all** traffic to the destination. That protects Hostinger as an infrastructure provider, but it makes the customer website/VPS unreachable, so the attacker still “wins” (denial of service).
- 📄 From the source: **Traffic filtering**: “next-level” protection that drops only malicious traffic. They identify malicious traffic by inspecting packets in-flight and looking for patterns across fields like payload, source port, source IP, destination port, country, and more. Filtering happens in Hostinger’s infrastructure **before** traffic reaches customer services.

📄 From the source: Their traffic filtering design is **out-of-line** (not always in the path). They say **in-line filtering** would be inefficient in cost and practicality because they “rarely experience powerful DDoS attacks”. For very powerful attacks they rely on RTBH instead.

📄 From the source: “Simplified filtering setup topology” (diagram in the blog) described in text:

- 📄 From the source: There are dedicated **filter instances** (filter servers).
- 📄 From the source: Filter instances connect to **spine switches**. When filtering is active, diverted traffic flows through spines to the filter instance.
- 📄 From the source: Hostinger uses **sFlow** samples sent from spine devices to the filter instance to “investigate and divert traffic if needed”.
- 📄 From the source: **Clean traffic** is forwarded to **leaf switches**, while **malicious traffic** is dropped at the filter instance.
- 📄 From the source: Diversion and filtering are **fully automated**.

📄 From the source: When a destination host’s traffic spikes above thresholds:

1. 📄 From the source: Hostinger **advertises the destination IP to the spines using ExaBGP** (a BGP speaker).
2. 📄 From the source: When traffic arrives at the filter instance, they **examine packets to identify the attack pattern**.
3. 📄 From the source: After identification, they add **new firewall rules** to block malicious traffic so it can’t reach its destination.

📄 From the source: Hardware choices for a filter server after testing:

- 📄 From the source: CPU: **Intel(R) Xeon(R) Silver 4215R @ 3.2 GHz**
- 📄 From the source: NIC: **Intel XL710 (40G)**

📄 From the source: During an attack of about **1.5 Mpps** and **8 Gbps** traffic, they show CPU usage (graph in the blog).

📄 From the source: Automation matters because they have multiple filter instances across datacenters. They use **Chef** and **Ansible** for infrastructure-as-code (IaC). Changing thresholds or other settings globally is “changing a few lines of code”.

📄 From the source: Configuration highlights:

- 📄 From the source: The filter instance must route between interfaces, so **IPv4 and IPv6 forwarding** is enabled.
- 📄 From the source: They disable reverse path filtering (RPF) or set it to “loose mode” because diverted traffic arrives via interfaces that don’t have conventional routing entries. Otherwise Linux would drop it as spoofed.
- 📄 From the source: They increase **`net.core.netdev_budget` to 1000** (max packets processed per NAPI poll) and set NIC ring buffers to maximum, preferring throughput over latency.
- 📄 From the source: They have run the solution for **six months** and found these “small changes” sufficient for attacks at anticipated scales; they didn’t go deeper because defaults are reasonable and not problematic.

📄 From the source: “Actions” are triggered when an attack starts or ends. Actions include diverting traffic (route announcement via ExaBGP), informing the monitoring team (Slack message), and more.

📄 From the source: Thresholds are managed as code; a detection example is **100K UDP packets per second** aimed at a single target (but thresholds can also be for TCP, HTTP/HTTPS, etc). Protected prefixes are also managed automatically using **Chef data bags**.

📄 From the source: Results section shows Grafana graphs for a recent **8 Gbps / 1 Mpps** attack:

- 📄 From the source: There is a short burst of traffic forwarded from the filtering instance to the end device while the filter identifies the attack pattern.
- 📄 From the source: That “gap” is typically **1–10 seconds**.
- 📄 From the source: After the pattern is identified and rules applied, the service is safe again.
- 📄 From the source: Diversion speed depends on sFlow (slower than port mirroring). The time to divert traffic to the filter instance is **20–50 seconds** from attack start.
- 📄 From the source: From the victim instance’s view, there’s a short spike and then traffic returns to normal; depending on the service, you might not notice.

📄 From the source: Investigating the attack:

- 📄 From the source: Source countries appeared to be mostly India and Taiwan, but IPs could be spoofed so this is potentially inaccurate. They have source IPs and ASNs but won’t publish.
- 📄 From the source: Protocol: mostly UDP, no unusual TCP increases.
- 📄 From the source: Type: large traffic to random UDP destination ports (graph shows several ports).

📄 From the source: Summary outcome: RTBH is effective but causes downtime. After implementing traffic filtering, they drop only malicious traffic. They report RTBH usage decreased by **90–95%**, improving uptime for services and clients.

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| DDoS | Distributed denial-of-service, an attack that tries to make a service unavailable by overwhelming some resource (bandwidth, packet processing, connection state, or app capacity). |
| L3 / L4 DDoS | Attacks at network/transport layers (IP/TCP/UDP/ICMP). Typically volumetric (Gbps) or packet-rate (pps) floods that aim to overload links, routers, or kernel packet handling. |
| L7 DDoS | Attacks at the application layer (HTTP/HTTPS). Looks like “valid” requests but at a rate/cost that exhausts app workers, DB, caches, or upstream quotas. |
| Volumetric flood | A flood that saturates bandwidth (e.g., 400 Mbps into a 100 Mbps VPS). |
| Packet-rate flood | A flood that saturates packet processing (pps/Mpps), even if bandwidth is not fully saturated. |
| UDP flood | Many UDP packets, often to random ports. UDP is connectionless, so it’s easy to generate at scale and hard to attribute. |
| SYN flood | A TCP attack that sends many SYNs to exhaust server or firewall connection state by creating many half-open connections. |
| Amplification / reflection | A DDoS technique using spoofed source IPs to trick third-party servers into sending larger replies to the victim (amplifying attacker bandwidth). |
| IP spoofing | Faking the source IP address on packets. Common in UDP-based DDoS and makes “source country” attribution unreliable. |
| Botnet | A large set of compromised machines (or IoT devices) controlled by an attacker to generate traffic from many sources. |
| RTBH | Remotely triggered black hole routing: inject a route (usually via BGP) that sends traffic to a “null” destination, dropping it upstream before it hits your network. |
| Traffic filtering / scrubbing | Inspecting traffic and dropping the malicious portion while forwarding clean traffic, ideally upstream from the victim. |
| Out-of-line filtering | Scrubbing that is enabled only during attacks by diverting traffic to a filter path, rather than being permanently in the forwarding path. |
| In-line filtering | Scrubbing that is always in the forwarding path (every packet always passes through a filter device). |
| Filter instance | Hostinger’s scrubbing server that receives diverted traffic, identifies the attack pattern, drops bad packets, forwards clean ones. |
| Wanguard | 📄 From the source: Hostinger’s named traffic filtering solution (“Wanguard traffic filter setup”). 🧠 Engineering knowledge: a DDoS mitigation system that couples detection, diversion, and rule installation to scrub attacks. |
| Spine switch | Datacenter “core” switch layer connecting many leaf switches; a good place to observe traffic and steer flows. |
| Leaf switch | Datacenter “top-of-rack”/edge switching layer that connects directly to servers/hosts. |
| sFlow | A packet sampling protocol that exports sampled traffic metadata from switches/routers to collectors for visibility and detection. |
| Port mirroring | Copying all packets from a port/VLAN to a monitoring device. Faster/more complete than sampling, but more expensive and less flexible at scale. |
| Threshold | A configured limit (pps, bps, requests/sec, etc.) that triggers mitigation actions when exceeded. |
| ExaBGP | A user-space BGP speaker used to advertise/withdraw routes programmatically (used here to announce victim IPs to spines). |
| BGP | Border Gateway Protocol. Here: used inside a provider network to steer traffic (divert to scrubbing) or drop it (RTBH). |
| Host route | A very specific route for a single IP (e.g., /32 IPv4) often used to steer traffic for one target host. |
| Firewall rule | A packet filter rule (Linux firewall) that matches on headers/payload and drops or allows traffic. |
| Attack pattern identification | The brief period where the filter inspects packets to determine what to block (e.g., random UDP ports, payload markers, spoofed sources). |
| NAPI | Linux network polling mechanism. Processes packets in batches to improve throughput under load. |
| `net.core.netdev_budget` | Linux sysctl controlling max packets processed per NAPI poll cycle; higher can increase throughput but can increase latency under load. |
| Ring buffer | NIC-side queues holding received packets before the kernel processes them. Larger rings reduce drops during bursts. |
| Reverse path filtering (RPF / `rp_filter`) | Linux anti-spoofing check: drop packets if the source IP wouldn’t be reachable via the receiving interface. Needs loosening/disablement for asymmetric/diverted traffic paths. |
| IaC | Infrastructure as code. Manage server config and thresholds by code rather than manual per-host changes. |
| Chef | Config management tool. Here: pushes config, manages thresholds, and stores data like protected prefixes. |
| Chef data bag | Chef feature to store structured data (e.g., list of protected prefixes) that recipes can read. |
| Ansible | Config orchestration tool used alongside Chef in Hostinger’s automation. |
| Action (automation) | A scripted response when an attack starts/ends: announce routes, send Slack messages, update monitoring, etc. |
| Grafana | Dashboarding tool used to visualize incoming/outgoing traffic and packets/sec for attack analysis. |
| ASN | Autonomous System Number. A routing/ownership identifier; useful for attribution but misleading when sources are spoofed. |
| Mbps / Gbps | Megabits/gigabits per second, measures bandwidth consumption. |
| pps / Mpps | Packets per second / million packets per second, measures packet processing load. |

## TL;DR (5 bullets max)

- **Hostinger uses a two-layer defense**: RTBH for “drop everything fast” protection, and out-of-line traffic filtering to drop only malicious packets and keep customer services reachable.
- **Their filtering is a scrubbing detour**: detect a spike (sFlow), divert the victim IP to a filter instance (ExaBGP/BGP), identify the attack pattern, then install firewall rules to drop bad traffic and forward clean traffic.
- **Out-of-line saves cost**: filtering is only engaged during attacks; they accept a detection/diversion delay (20–50 s) and a brief pattern-identification gap (1–10 s).
- **Capacity is CPU + NIC bound**: they chose a Xeon Silver 4215R and an Intel XL710 40G NIC; they tuned Linux (NAPI budget, ring buffers, RPF).
- **Outcome**: after deploying filtering, Hostinger reports RTBH use dropped by 90–95%, improving uptime.

## 1. Prerequisites — concepts you need first

### 1.1 L3/L4 vs L7 DDoS (and why “400 Mbps to a 100 Mbps VPS” is L3/L4)

**What it is (plain words).** “L3/L4” attacks target the network and transport layers: IP, UDP, TCP. They mostly don’t care about your application logic; they care about saturating your bandwidth or packet handling. “L7” attacks target the application: HTTP requests that force expensive work.

**Why it matters here.** 📄 From the source: Hostinger’s example is **UDP** traffic (L4) and their filtering is based on packet properties (payload/ports/IP/country). Their mitigation sits in the network, before the service.

**How it works (tiny example).** If a VPS has a 100 Mbps link and receives 400 Mbps of junk UDP, the bottleneck is the link (not your app).

| Layer | Example attack | Victim bottleneck | Typical mitigation layer |
|---|---|---|---|
| L3/L4 | UDP flood, SYN flood | bandwidth, pps, conn-tracking/state | upstream filtering, RTBH, scrubbing |
| L7 | HTTP GET flood | app workers, DB/cache, expensive endpoints | WAF/rate-limit/caching at edge |

💭 Assumption / hypothetical: A 100 Mbps link can carry at most ~12.5 MB/s. If 80% of that is attack traffic, your real user traffic competes for the remaining 20%, so page loads jump from sub-second to tens of seconds (similar to the blog’s 0.08 s → 23–31 s observation).

### 1.2 SYN floods (TCP state exhaustion) — the “other” common L4 DDoS

**What it is (plain words).** A SYN flood abuses the TCP three-way handshake. The attacker sends many SYN packets. The server (or a stateful firewall) allocates state for each half-open connection, then waits for the final ACK that never arrives.

**Why it matters here.** Even though Hostinger’s shown attack is UDP, they explicitly say thresholds can be for “TCP traffic, HTTP/HTTPS requests, and so on.” SYN floods are a classic reason why providers build network-layer mitigation, not just app-layer defenses.

**How it works (tiny worked example).**

```text
Client -> Server: SYN (seq=10)
Server -> Client: SYN-ACK (seq=20, ack=11)   [server allocates state]
Client -> Server: ACK (ack=21)               [handshake completes]
```

In a SYN flood, step 3 never happens. If a device can hold, say, 💭 200k half-open connections and the attacker sends 20k SYN/s, you can fill that table in ~10 seconds. Once full, new legitimate connections fail, even if bandwidth isn’t saturated.

### 1.3 Amplification/reflection and spoofing (why “source countries” lie)

**What it is (plain words).** Reflection attacks trick third-party servers into sending replies to the victim. The attacker spoofs the victim’s IP as the source. Those servers then “reflect” replies to the victim. If the reply is larger than the request, the attacker gets amplification.

**Why it matters here.** 📄 From the source: Hostinger saw “source countries” (India/Taiwan) but warns that IPs could be spoofed. That warning is a strong hint that attribution data is low-confidence during UDP floods.

**How it works (tiny worked example).**

💭 Assumption / hypothetical (numbers illustrative): Suppose an attacker sends a 60-byte UDP request to an open resolver that replies with a 1200-byte response. That’s a 20× amplification. With spoofing, the victim receives the 1200-byte responses even though the attacker only sent 60-byte requests. This is why volumetric L3/L4 DDoS is often mitigated *upstream* (provider network) rather than at the victim host.

### 1.4 RTBH and BGP diversion (dropping vs scrubbing)

**What it is (plain words).**

- **RTBH**: announce a route that tells the network to discard traffic to a target IP/prefix (like routing to a “trash can”).
- **Diversion to a scrubber**: announce a more-specific route so traffic goes to a filtering box first, then forwarded back to the destination if it’s clean.

**Why it matters here.** 📄 From the source: Hostinger uses both. RTBH protects infrastructure but causes downtime. Traffic filtering aims to avoid downtime by scrubbing.

**How it works (tiny BGP example).**

```text
Normal:
  Spines know 203.0.113.0/24 -> leaf layer -> destination hosts

During attack (divert one host):
  Filter instance announces 203.0.113.10/32 -> next-hop: filter
  Spines prefer /32 over /24 (longest prefix match) -> send traffic to filter

During RTBH (drop one host):
  “Null” next-hop announced for 203.0.113.10/32 -> traffic discarded upstream
```

That “announce/withdraw /32” is exactly the kind of thing ExaBGP is used for.

### 1.5 sFlow vs port mirroring (detection speed tradeoff)

**What it is (plain words).** sFlow samples packets (e.g., 1 out of N) and exports summaries. Port mirroring copies all packets. Mirroring is fast and accurate but expensive to run everywhere at scale. Sampling is cheaper but introduces delays and uncertainty.

**Why it matters here.** 📄 From the source: Hostinger says diversion speed “depends on sFlows” and is “not as fast as port mirroring”, with a reported **20–50 s** diversion time.

**How it works (tiny worked example).** If a switch samples 1 out of every 💭 5000 packets and exports a sample every second, then your collector sees a “sketch” of traffic, not every packet. You can still reliably detect huge floods (like 1 Mpps) because even 1/5000 of 1,000,000 pps is 200 samples/sec, but you might miss short bursts or need extra seconds to reach confidence.

### 1.6 Why CPU + NIC (and Linux packet processing) become the bottleneck

**What it is (plain words).** Under floods, the limiting factor is often “packets processed per second”, not “bits per second”. Every packet triggers work: NIC DMA, interrupts or polling (NAPI), parsing headers, rule checks, forwarding decisions, and sometimes copying.

**Why it matters here.** 📄 From the source: Hostinger explicitly says filter server depends on **CPU and NIC**, chooses a 40G NIC, and tunes `netdev_budget` and ring buffers for throughput.

**How it works (tiny worked example with the blog’s numbers).** 📄 From the source: 8 Gbps and 1.5 Mpps.

\[
\text{avg packet size} \approx \frac{8\ \text{Gbps}}{1.5\ \text{Mpps}} = \frac{8\times 10^9}{1.5\times 10^6}\ \text{bits} \approx 5333\ \text{bits} \approx 667\ \text{bytes}
\]

So even though 8 Gbps is “only” 20% of a 40G NIC, **1.5 million packets per second** can still heavily load the CPU because per-packet overhead dominates. Increasing `netdev_budget` lets Linux process more packets per poll cycle (higher throughput), at the expense of some latency.

## 2. The problem

- **Context (provider reality).** 📄 From the source: Hostinger runs hosting/VPS infrastructure. When customers are attacked, it can impact not just the victim service but also shared network capacity and stability.
- **Functional requirement.** Keep customer services reachable during common DDoS events by dropping only malicious traffic.
- **Non-functional requirements.** High uptime, automation across multiple datacenters, cost efficiency (don’t run expensive always-on scrubbing if attacks are rare), and ability to react quickly.
- **Previous approach and why it broke.** 📄 From the source: RTBH is effective for protecting Hostinger’s network, but it drops all traffic and makes customer services unreachable (the attacker achieves denial).
- **Why a new approach is necessary.** 📄 From the source: Traffic filtering can preserve availability by letting clean traffic through, but must happen upstream of the victim host (before the 100 Mbps VPS link is saturated).

## 3. The solution at a glance

📄 From the source: Hostinger uses **out-of-line** traffic filtering with dedicated filter instances connected to spine switches. Detection uses sFlow, diversion uses ExaBGP route advertisements, filtering uses packet inspection and firewall rules. RTBH remains a “big hammer” fallback.

```mermaid
flowchart TD
  I["Internet / upstream traffic"] --> S["Spine switches"]
  S --> L["Leaf switches"]
  L --> D["Destination host, VPS / service"]

  %% Attack mode diversion (out-of-line)
  S -->|"diverted (BGP /32 via ExaBGP)"| F["Filter instance (scrubber)"]
  F -->|"clean forwarded"| L
  F -->|"malicious dropped"| X["Drop"]

  %% Control-plane signals
  S -. "sFlow samples" .-> C["Detection + automation logic"]
  C -. "announce/withdraw target IP" .-> E["ExaBGP speaker"]
  E -. "BGP updates to spines" .-> S
  C -. "install firewall rules" .-> F
  C -. "notify on start/end (Slack)" .-> N["Ops notification"]
```

One-paragraph explanation: **Normally**, traffic goes spine → leaf → destination. **During an attack**, the system detects a spike using sampled telemetry (sFlow). It then *temporarily steers* traffic for the attacked IP to a filter instance by advertising a more-specific route via ExaBGP. The filter instance inspects packets, identifies the attack pattern, installs firewall rules, forwards the clean subset to the destination via the leaf layer, and drops the rest. For extremely large attacks or when filtering isn’t desirable, RTBH can drop all traffic upstream.

## 4. How it works — step by step

### Running example (concrete)

We’ll trace a single target host, `203.0.113.10` (a VPS IP). It starts receiving a UDP flood similar to Hostinger’s reported case: 📄 **8 Gbps** / **1 Mpps** traffic, mostly UDP to random destination ports, likely with spoofed sources.

### Step-by-step flow (what happens)

1. **Baseline routing (no attack).** Spines forward `203.0.113.0/24` to the leaf layer, and leaf forwards to the VPS.
2. **Traffic spike observed.** 📄 From the source: Spine devices export **sFlow** samples; the detection logic sees the target exceed a configured threshold (e.g., 📄 100k UDP pps to one IP).
3. **Mitigation is triggered (automation action).** 📄 From the source: An “action” fires on attack start.
4. **Traffic diversion route is announced.** 📄 From the source: The system uses **ExaBGP** to advertise the victim IP to the spines (conceptually, a /32 host route pointing to the filter instance).
5. **Spines divert the traffic.** Longest-prefix match makes the new /32 route win, so traffic to `203.0.113.10` flows to the filter instance.
6. **Pattern identification window.** 📄 From the source: The filter inspects packets to determine what to block. During this period, some traffic may still pass, creating a visible gap/burst on graphs (📄 typically **1–10 seconds**).
7. **Firewall rules applied.** 📄 From the source: Once identified, the filter installs new firewall rules to drop malicious packets (e.g., the random-port UDP flood characteristics).
8. **Steady-state scrubbing.** Clean traffic is forwarded from filter → leaf → VPS; malicious traffic is dropped at the filter.
9. **Attack ends and mitigation is removed.** 📄 From the source: On “attack finished”, actions run: route withdrawal via ExaBGP and notifications.

### Sequence diagram (control + data plane)

```mermaid
sequenceDiagram
  participant U as Users and bots
  participant S as Spines
  participant C as Detection and automation
  participant E as ExaBGP
  participant F as Filter instance
  participant L as Leaf switches
  participant D as Destination VPS

  U->>S: Traffic to 203.0.113.10 (attack starts)
  S-->>C: sFlow samples show spike
  C->>E: Announce 203.0.113.10/32 to spines
  E-->>S: BGP update, next-hop filter
  S->>F: Diverted traffic to filter
  F->>F: Identify attack pattern (1 to 10 seconds)
  F->>F: Install firewall drop rules
  F->>L: Forward clean packets
  L->>D: Deliver clean traffic
  F-->>C: Mitigation active metrics
  C-->>F: Withdraw diversion and remove rules when attack ends
```

## 5. Deep dive — internals

### 5.1 Detection and thresholds (why it takes 20–50 seconds)

In simple terms: Hostinger detects attacks by watching **sampled** traffic telemetry (sFlow), then triggers an automated workflow when a host exceeds configured thresholds.

📄 From the source: Detection depends on sFlow (slower than port mirroring) and diversion takes **20–50 seconds** once an attack starts.

**What “thresholds as code” implies.** 📄 From the source: thresholds live in Chef/Ansible-managed config and can be changed across datacenters “by changing a few lines”.

Here is one way to think about a threshold rule (illustrative):

| Signal | Example threshold | Why it’s useful |
|---|---:|---|
| UDP pps to one IP | 📄 100,000 pps | catches UDP floods early (pps bound) |
| UDP bps to one IP | 💭 400 Mbps | catches volumetric floods (bandwidth bound) |
| TCP SYN rate | 💭 50,000 SYN/s | catches SYN floods (state exhaustion) |
| HTTP req/s | 💭 20,000 r/s | catches L7 floods |

**Why sFlow creates delay.** 🧠 Engineering knowledge: sFlow sampling plus export/collection windows can require multiple seconds to build confidence, then automation needs time to execute actions (announce routes, converge forwarding), especially across distributed spines. This aligns with the source’s 20–50 second diversion time.

### 5.2 Diversion with ExaBGP (what “advertise that IP to the spines” means)

In simple terms: ExaBGP is used to announce a more-specific route so spines send traffic for the attacked IP to the filter instance.

📄 From the source: “If any destination host experiences a traffic spike… we advertise that IP address to the spines using ExaBGP.”

**A concrete route example (worked).**

Suppose the DC already has:

```text
203.0.113.0/24 -> leaf layer (normal routing)
```

During mitigation, ExaBGP announces:

```text
203.0.113.10/32 -> next-hop: filter instance
```

Because `/32` is more specific than `/24`, spines forward `203.0.113.10` traffic to the filter. When the attack ends, ExaBGP withdraws the /32 and traffic returns to the normal path.

**Why this is safer than changing the whole prefix.** Steering one /32 keeps unrelated hosts on the /24 unaffected. That reduces blast radius.

```mermaid
flowchart LR
  S["Spines routing table"] -->|"203.0.113.0/24"| L["Leaf layer next-hop"]
  S -->|"203.0.113.10/32 (during attack)"| F["Filter next-hop"]
  note["Longest prefix match selects /32"] -.-> S
```

### 5.3 The filter instance data plane (identify pattern, then drop)

In simple terms: The filter instance first observes incoming packets to figure out what’s “attack-like”, then installs a rule to drop that traffic at line rate while forwarding the rest.

📄 From the source: “When the traffic arrives at a filter instance, we examine the incoming packets to identify the attack pattern. Once complete, new rules are added to the firewall.”

**What “pattern identification” likely does (without inventing internals).** 🧠 Engineering knowledge: For common floods, pattern identification is often building simple match predicates:

- protocol (UDP vs TCP)
- destination IP (the victim IP)
- destination port set (random ports vs one port)
- payload signature (if any)
- source properties (spoofed, country, ASN — but beware spoofing)

📄 From the source: This specific incident was UDP-heavy and targeted random UDP destination ports.

**Worked micro-example.**

Imagine the filter sees (simplified):

| Packet | dst IP | protocol | dst port | src IP |
|---:|---|---|---:|---|
| 1 | 203.0.113.10 | UDP | 12001 | spoofed |
| 2 | 203.0.113.10 | UDP | 49152 | spoofed |
| 3 | 203.0.113.10 | UDP | 65000 | spoofed |
| 4 | 203.0.113.10 | TCP | 443 | real user |

A first-pass mitigation might be: “For this target, drop UDP packets to random high ports, but keep TCP/443.” That won’t stop all attacks, but it illustrates the “identify → rule → drop” loop the source describes.

### 5.4 Firewall rule installation (fast path filtering)

In simple terms: Once you know what to block, you push that decision into the kernel’s filtering fast path so every packet doesn’t require expensive user-space analysis.

📄 From the source: Hostinger adds “new rules … to the firewall”.

🧠 Engineering knowledge: On Linux this is typically done using iptables or nftables. The exact tool isn’t stated in the source, so treat the following as illustrative syntax.

```text
# Illustrative only (not from the source):
DROP udp to 203.0.113.10 where dst_port in [high random range]
ALLOW tcp to 203.0.113.10:443
ALLOW established/related
```

**Why rule pushes matter.** Pattern identification might take seconds (📄 1–10 s). But once rules are installed, per-packet work is “just match and drop/forward”, which is far cheaper than deep inspection.

### 5.5 Linux and NIC tuning (forwarding, RPF, NAPI budget, ring buffers)

In simple terms: The filter instance is acting like a router (two interfaces, forward between them), and it must avoid dropping diverted packets due to anti-spoofing checks while maximizing throughput under floods.

📄 From the source: They enable IPv4/IPv6 forwarding, set reverse path filtering to “loose mode” or disabled, raise `net.core.netdev_budget` to 1000, and set ring buffers to maximum.

**Why reverse path filtering breaks diversion.** 🧠 Engineering knowledge: If traffic comes in on interface A but the kernel believes the best route back to the source IP would go out interface B, strict RPF treats that as spoofing and drops. Diversion paths can be asymmetric, so you relax RPF.

**Configuration sketch (illustrative, matches the described intent).**

```text
# IPv4/IPv6 forwarding enabled (routing between interfaces)
net.ipv4.ip_forward = 1
net.ipv6.conf.all.forwarding = 1

# Reverse path filtering relaxed for diversion interfaces
net.ipv4.conf.all.rp_filter = 2   # loose mode

# Throughput over latency under load
net.core.netdev_budget = 1000

# NIC ring buffers increased (tool-specific)
rx_ring = max
tx_ring = max
```

📄 From the source: They say these “small changes” were enough over six months and that defaults were already reasonable.

### 5.6 Hardware selection (why a 40G NIC still can be CPU-bound)

In simple terms: Even if bandwidth is below NIC capacity, the CPU can max out due to per-packet costs at high pps.

📄 From the source: CPU is Xeon Silver 4215R @ 3.2 GHz and NIC is Intel XL710 (40G). They observed CPU usage during ~1.5 Mpps / 8 Gbps attacks.

**Back-of-envelope: per-packet CPU budget.**

💭 Assumption / hypothetical: If one CPU core at 3.2 GHz can spend 2000 cycles per packet (very rough), its max is about:

\[
\frac{3.2\times 10^9\ \text{cycles/s}}{2000\ \text{cycles/packet}} = 1.6\times 10^6\ \text{pps}
\]

That’s in the same order as 📄 1.5 Mpps. Real systems use multiple cores, NIC RSS queues, and optimizations, but the point stands: **high pps is CPU expensive**.

**Example capacity table (illustrative).**

| Effective CPU cores doing packet work | Hypothetical cycles/packet | Approx max pps | What it means vs 📄 1.5 Mpps |
|---:|---:|---:|---|
| 1 | 2000 | 1.6 Mpps | borderline (one busy core) |
| 2 | 2000 | 3.2 Mpps | headroom if load spreads well |
| 4 | 2000 | 6.4 Mpps | room for heavier rule sets / bursts |
| 1 | 4000 | 0.8 Mpps | overloaded (drops likely) |

### 5.7 Automation workflow (Chef, Ansible, actions, notifications)

In simple terms: The defense works at all only if it’s automated end-to-end: detect, divert, filter, notify, and rollback.

📄 From the source: Hostinger uses Chef and Ansible for IaC. They have actions for attack start/finish: route announcement via ExaBGP, Slack message, and more. Protected prefixes come from Chef data bags.

```mermaid
flowchart TD
  T["Threshold exceeded (sFlow)"] --> A["Action: attack started"]
  A --> R["Announce /32 via ExaBGP"]
  A --> N["Notify (Slack)"]
  R --> D["Traffic diverted to filter"]
  D --> I["Identify pattern"]
  I --> F["Install firewall rules"]
  F --> S["Steady-state scrubbing"]
  S --> Z["Action: attack finished"]
  Z --> W["Withdraw /32 route"]
  Z --> C["Clean up rules and notify"]
```

## 6. Scaling & performance math

### 6.1 The two budgets: bandwidth and packets-per-second

📄 From the source: One case is 400 Mbps UDP into a 100 Mbps VPS. Another case is 8 Gbps with 1–1.5 Mpps into the filter system.

**Bandwidth saturation math (source example).**

- Victim link: 📄 100 Mbps
- Attack: 📄 400 Mbps UDP

Even if the victim CPU were infinite, the link is 4× oversubscribed, so queues fill and drops increase. TCP retransmits and application timeouts amplify user-visible latency (explaining the 0.08 s → 23–31 s site load time).

**PPS pressure math (filter server example).**

Using the prerequisite estimate, 📄 8 Gbps / 1.5 Mpps implies ~667 B packets on average. But the *per-packet* fixed overhead remains, so pushing filtering logic into kernel rules matters.

### 6.2 Where the bottleneck really is (and why Hostinger tuned NAPI/rings)

🧠 Engineering knowledge: Under flood, drops can happen in multiple places:

- NIC RX ring overflow (ring too small for burst)
- Softirq/NAPI budget exhausted (kernel can’t drain fast enough)
- CPU saturated doing parsing/rule matching/forwarding
- Memory bandwidth/cache pressure (packet metadata churn)

📄 From the source: Hostinger increases ring buffers and `netdev_budget` to prioritize throughput. That targets the “drain the RX queue fast enough” bottleneck.

### 6.3 What happens at 10× and 100× (qualitative)

💭 Assumption / hypothetical scaling:

- 10× pps (15 Mpps) often requires kernel-bypass (DPDK), eBPF/XDP early drops, or specialized hardware, because general-purpose firewall paths can’t keep up.
- 100× (150 Mpps) is typically beyond a single commodity server; you need multiple scrubbing nodes, upstream capacity, and sometimes provider-level scrubbing centers.

📄 From the source: Hostinger says they rarely see “powerful DDoS attacks” and keep RTBH for those, suggesting their filter layer is sized for common/anticipated attack scales, not worst-case Internet-scale floods.

## 7. Design decisions & alternatives

### 7.1 Why RTBH + filtering (instead of only one)

| Choice | Availability for customer | Protects provider infra | Cost | When it wins |
|---|---|---|---|---|
| RTBH (drop all) | worst (downtime) | excellent | low | extreme attacks, infrastructure protection |
| Filtering (scrub) | good | good | higher | moderate attacks where uptime matters |

📄 From the source: RTBH causes downtime; filtering preserves service by dropping only malicious traffic; RTBH use dropped by 90–95% after filtering was deployed.

### 7.2 Out-of-line vs in-line scrubbing

| Design | Pros | Cons | Why Hostinger picked it |
|---|---|---|---|
| In-line | always protected, fastest reaction | always-on cost, adds latency/complexity in steady state | 📄 They rarely see powerful attacks, so always-on was “inefficient” |
| Out-of-line | cost-efficient, steady state is simple | detection/diversion delay, brief identification gap | 📄 They accept 20–50 s diversion and 1–10 s pattern-ID gap |

### 7.3 sFlow vs port mirroring for detection

| Telemetry | Pros | Cons | Fits this case |
|---|---|---|---|
| sFlow sampling | cheaper, easier to deploy widely | slower/less precise, detection delay | 📄 Used by Hostinger; tradeoff accepted |
| Port mirroring | fast, complete packet view | expensive, operationally heavy at scale | 📄 Mentioned as faster alternative |

### 7.4 Alternatives and extensions (engineering knowledge)

- **Edge/WAF for L7 DDoS**: If the threat is HTTP floods, you often add WAF/rate-limit/caching closer to the edge (CDN). Hostinger’s described setup is best for L3/L4 floods.
- **XDP/eBPF early drops**: Move simple drop logic earlier in the kernel (before conntrack/firewall), increasing pps capacity.
- **DPDK / user-space forwarding**: Kernel bypass for very high pps, at the cost of complexity.
- **Multi-scrubber fleet**: Anycast or consistent routing to spread attack traffic across many filter instances.

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| False positive threshold triggers | sudden mitigation without clear attack | legitimate traffic detoured, possible latency | withdraw route, tune thresholds | staged thresholds, per-service baselines |
| Pattern identification misclassifies traffic | increased errors for legit users | partial outage | rollback rule set, shorten rule TTLs | canary rules, validate against samples |
| ExaBGP process down | no diversion possible | filtering can’t engage | restart ExaBGP, fail over | supervise ExaBGP, HA speakers |
| BGP route leak inside DC | wrong traffic diverted | broad impact | withdraw announcements, reset session | max-prefix limits, route filters |
| Filter CPU saturated at high pps | drops even for clean traffic | degraded service | add capacity, enable RTBH | capacity planning, XDP fast drops |
| NIC ring overflows | packet drops | intermittent loss | increase rings, add queues | tune rings, monitor drops |
| rp_filter too strict | diverted packets dropped | mitigation “does nothing” | set loose/disable | validate diversion path in tests |
| Automation config bug (Chef/Ansible) | inconsistent thresholds/rules | unpredictable mitigation | roll back config | code review, CI tests for configs |
| Slack notification failure | ops unaware | slower response | use fallback alerts | multi-channel alerting |

## 9. Critical evaluation

- **Strength: pragmatic layered defense.** 📄 From the source: RTBH remains for extreme events; filtering reduces customer downtime in common cases.
- **Strength: automation-first.** Chef/Ansible and actions mean it can scale across datacenters without manual work.
- **Weakness: diversion delay (20–50 s).** For short, intense bursts, users may still feel impact before mitigation engages.
- **Weakness: pattern-ID gap (1–10 s).** The system intentionally allows a short window of analysis, which can be unacceptable for ultra-sensitive services.
- **Hidden assumption: “rare powerful attacks”.** Out-of-line filtering works best when attacks are infrequent; if threat model changes, always-on edge defenses or larger scrubber fleets may be needed.
- **Improvement ideas (general).** Add per-service baselines, combine sFlow with faster local signals (server NIC counters), and add XDP for early dropping once patterns are known.

## 10. Interview angle (Staff / Principal)

### How to present this design

Frame it as a layered, cost-aware DDoS defense:

1. **Detect** with scalable telemetry (sFlow) and thresholds-as-code.
2. **Steer** traffic with BGP (ExaBGP) to a scrubber only when needed (out-of-line).
3. **Scrub** with fast kernel filtering rules after a brief pattern identification step.
4. **Fallback** to RTBH for extreme floods to protect the provider network.
5. **Operate** it with automation, observability (Grafana), and notifications.

### Follow-up questions (with answers)

**Q1. Why is RTBH “effective” but still bad for customers?**  
A1. RTBH drops all traffic to the target upstream, so it prevents congestion inside the provider network, but it also drops legitimate users. The service is unavailable by design, so the attacker’s goal is met.

**Q2. Why is out-of-line filtering cheaper than in-line?**  
A2. In-line requires every packet to traverse the scrubber path continuously, which adds hardware cost, latency, and operational complexity. Out-of-line only pays the cost during attacks, at the expense of detection/diversion delay.

**Q3. Why does pps matter even if Gbps is below NIC capacity?**  
A3. Each packet has fixed processing overhead (interrupt/poll, parsing, rule match). At high pps, CPU becomes the bottleneck before bandwidth does. That’s why Hostinger tuned NAPI budget and ring buffers.

**Q4. What’s the main risk of using sFlow for detection?**  
A4. Sampling and export windows introduce detection delay and uncertainty. It’s usually fine for large floods but can miss small/short attacks or react slower than full packet mirroring.

**Q5. How would you harden the ExaBGP/BGP diversion control plane?**  
A5. Use redundancy (multiple speakers), strict route filters, max-prefix limits, automated withdrawal on anomalies, and monitoring for BGP session health and unexpected route announcements.

**Q6. How do you avoid scrubbing away legitimate traffic?**  
A6. Use conservative initial rules, short TTLs, validate patterns against samples, add canarying, and ensure quick rollback. Prefer “narrow matches” (target IP + protocol + ports) over broad drops.

### Common mistakes candidates make

- Treating “DDoS” as one thing, ignoring L3/L4 vs L7 differences.
- Ignoring packet-rate bottlenecks (pps) and focusing only on bandwidth.
- Proposing only host-level mitigation (too late once links are saturated).
- Overlooking control-plane risks (route leaks/misannouncements).

## 11. Key insights & reusable patterns

- **Layered mitigation**: “scrub if you can, blackhole if you must.”
- **Detour scrubbing**: divert traffic to a scrubber using more-specific routes, then forward clean traffic back.
- **Detect at the network, act in the network**: provider-side mitigation prevents victim-link saturation.
- **Automate everything**: thresholds as code, actions on start/end, and centralized observability.
- **Tune for the real bottleneck**: in floods, pps and kernel limits matter as much as Gbps.

## 12. Common misconceptions

- **Misconception: DDoS is always about bandwidth.** Packet-rate floods can kill you without maxing Gbps.
- **Misconception: You can fix volumetric DDoS at the victim server.** If the link is saturated, you’re already too late.
- **Misconception: “source country” proves who attacked you.** Spoofing makes that data unreliable.
- **Misconception: Always-on filtering is always better.** It can be unnecessarily expensive and complex when attacks are rare.

## 13. Revision cheat sheet

- **If traffic to one IP spikes**: detect via sFlow → announce /32 via ExaBGP → spines divert to filter → identify pattern (1–10 s) → install firewall rules → forward clean/drop bad → withdraw /32 on end.
- **RTBH**: drop everything upstream, fast protection but guaranteed downtime.
- **Key tunables**: forwarding on, `rp_filter` loose/disabled, `netdev_budget` increased, ring buffers max.
- **Key metrics**: inbound/outbound bps, pps, packet drops, CPU softirq, BGP session health, diversion time.

## 14. Self-test questions

<details>
<summary>Answer</summary>
L3/L4 floods saturate links or packet processing, so you mitigate upstream with RTBH/scrubbing. L7 floods look like real HTTP traffic and often require WAF/rate-limit/caching at the edge.
</details>

1. What’s the practical difference between L3/L4 and L7 DDoS, and why does it change mitigation placement?

<details>
<summary>Answer</summary>
RTBH injects a route to drop all traffic to the target (fast, but downtime). Diversion injects a more-specific route to send traffic to a scrubber first (costlier, but can keep service up by forwarding clean traffic).
</details>

2. Explain RTBH vs diversion-to-scrubber in one paragraph.

<details>
<summary>Answer</summary>
Because ExaBGP can announce a /32 host route for the victim IP. Spines then prefer the /32 over the existing /24 (longest prefix match) and forward only that IP’s traffic to the filter instance.
</details>

3. Why is ExaBGP a good fit for steering a single attacked IP?

<details>
<summary>Answer</summary>
Because sFlow is sampled and exported in windows, so detection takes time, and then BGP convergence plus automation steps add additional seconds. That’s why Hostinger reports 20–50 seconds to divert.
</details>

4. Why does relying on sFlow tend to increase detection/diversion time?

<details>
<summary>Answer</summary>
Because it’s the analysis window where the filter examines traffic to decide what to block. Hostinger reports this is usually 1–10 seconds. After rules are installed, steady-state filtering is faster.
</details>

5. What is “attack pattern identification”, and why does it create a brief gap?

<details>
<summary>Answer</summary>
At high pps, the CPU becomes the limiter due to per-packet overhead. Increasing `netdev_budget` and ring buffers helps the kernel drain packets in batches, improving throughput and reducing drops under bursts.
</details>

6. Why can a 40G NIC still be stressed by an 8 Gbps attack?

<details>
<summary>Answer</summary>
Strict RPF expects source IPs to be reachable via the ingress interface. Diversion paths can be asymmetric, so strict RPF would drop diverted packets as spoofed. Loose/disabled RPF allows the packets through.
</details>

7. Why must reverse path filtering be loosened/disabled in a diversion-based scrubber?

## ✅ Source coverage map

| Source section / point | What it says (1 line) | Where covered in this note |
|---|---|---|
| Title | How Hostinger deals with DDoS attacks | Title + whole note |
| Recognize DDoS | DDoS overwhelms server/service/network with unwanted traffic | 📰 + Keywords (DDoS) + §2 |
| Goal | Traffic filtering solutions for maximum uptime | 📰 + TL;DR + §2–§4 |
| “Wanguard traffic filter setup” | They will detail Wanguard setup and infrastructure | 📰 + Keywords (Wanguard) + §3–§5 |
| Example definition | 400 Mbps UDP to 100 Mbps VPS | 📰 + §1.1 + §6.1 |
| Load times | 0.08 s before, 23.35 s and 30.86 s during attack | 📰 + §6.1 |
| Mitigation difficulty | Botnets make mitigation hard | 📰 + Keywords (botnet) |
| Two solutions | RTBH and traffic filtering | 📰 + TL;DR + §7.1 |
| RTBH behavior | Eliminates unwanted traffic quickly before infra, but drops all traffic | 📰 + Keywords (RTBH) + §7.1 |
| Why RTBH is bad | Websites/VPS unreachable, attackers win | 📰 + §2 + §10 Q1 |
| Filtering behavior | Only stops malicious traffic | 📰 + §3–§5 |
| What is inspected | payload, ports, source IP, country, etc | 📰 + §5.3 |
| “Before traffic reaches services” | Filtering is upstream of services | 📰 + §2–§4 |
| Out-of-line choice | In-line inefficient/costly because powerful DDoS rare | 📰 + §7.2 |
| Setup topology | Filters connect to spines, diverted traffic flows | 📰 + §3 diagram |
| sFlows | sFlows sent from spines to filter to investigate/divert | 📰 + Keywords (sFlow) + §5.1 |
| Clean vs malicious | Clean forwarded to leaf, malicious dropped at filter | 📰 + §3 diagram + §4 |
| Fully automated | Diversion and filtering are automated | 📰 + §5.7 |
| Trigger | Spike above thresholds triggers mitigation | 📰 + §5.1 |
| ExaBGP route announce | Advertise target IP to spines via ExaBGP | 📰 + Keywords (ExaBGP) + §5.2 |
| Examine packets | Identify attack pattern at filter | 📰 + §5.3 |
| Add firewall rules | Prevent malicious traffic reaching destination | 📰 + §5.4 |
| Hardware depends on CPU/NIC | CPU and NIC are main elements | 📰 + §5.6 |
| CPU model | Xeon Silver 4215R @ 3.2 GHz | 📰 + §5.6 |
| NIC model | Intel XL710 (40G) | 📰 + §5.6 |
| Attack size for CPU graph | ~1.5 Mpps and 8 Gbps | 📰 + §1.6 + §5.6 + §6 |
| Automation reason | Hard to manage multiple instances manually | 📰 + §5.7 |
| Chef & Ansible | Used for IaC | 📰 + Keywords + §5.7 |
| Forwarding enabled | IPv4 and IPv6 forwarding enabled | 📰 + §5.5 |
| Reverse path filtering | Disabled or loose mode due to diversion interfaces | 📰 + §5.5 + Self-test Q7 |
| netdev_budget | Increased to 1000 | 📰 + Keywords + §5.5 |
| Ring buffers | Set to maximum for throughput | 📰 + §5.5 |
| Six months | Running 6 months, tuning sufficient, defaults ok | 📰 + §5.5 |
| Actions | Triggered on attack start/finish, divert and Slack notify | 📰 + Keywords (Action) + §5.7 |
| Thresholds as code | Many options, UDP/TCP/HTTP, example 100K UDP pps | 📰 + §5.1 |
| Prefixes protected | Added automatically from Chef data bags | 📰 + Keywords (data bag) + §5.7 |
| Grafana view | Shows incoming/outgoing bps and pps | 📰 + Keywords (Grafana) + §8 |
| Gap during identification | Short burst, 1–10 seconds | 📰 + §4 + §5.3 |
| Detection/diversion time | Divert traffic in 20–50 seconds | 📰 + §4 + §5.1 |
| Victim perspective | Short spike, back to business | 📰 + §4 |
| Attack source countries | India/Taiwan, possibly spoofed | 📰 + §1.3 + 📰 investigation |
| Not publishing IP/ASN list | Spoofing concern | 📰 + Keywords (ASN) |
| Protocol | Mainly UDP | 📰 + §4 running example |
| Attack type | Random UDP destination ports | 📰 + §5.3 worked example |
| Summary outcome | RTBH effective but causes downtime; filtering drops malicious only | 📰 + TL;DR + §7.1 |
| RTBH reduction | RTBH usage decreased 90–95% | 📰 + TL;DR + §7.1 |

## References

- [ExaBGP docs](https://exabgp.org/)
- [sFlow overview](https://sflow.org/)

