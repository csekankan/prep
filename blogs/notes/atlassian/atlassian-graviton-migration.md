# Migrating Jira and Confluence to AWS Graviton (Arm) — Explained

> **Source:** [Migrating the Jira and Confluence applications to AWS Graviton](https://www.atlassian.com/blog/how-we-build/migrating-the-jira-and-confluence-applications-to-aws-graviton) · Atlassian (Inside Atlassian) · November 4, 2025  
> **Related sources used:**  
> - AWS Graviton4 / C8g: [Amazon EC2 C8g instances](https://aws.amazon.com/ec2/instance-types/c8g/)  
> - Multi-arch container images: [Docker multi-platform builds](https://docs.docker.com/build/building/multi-platform)  
> - Mixed-arch Auto Scaling fallback: [EC2 Auto Scaling, use multiple launch templates](https://docs.aws.amazon.com/autoscaling/ec2/userguide/ec2-auto-scaling-mixed-instances-groups-launch-template-overrides.html)  
> - Transparent Huge Pages (THP): [Linux kernel docs, Transparent Hugepage support](https://docs.kernel.org/admin-guide/mm/transhuge.html)  
> - JVM code cache + tiered compilation flags (background reference): [Oracle, Java HotSpot VM performance enhancements](https://docs.oracle.com/en/java/javase/26/vm/java-hotspot-virtual-machine-performance-enhancements.html)  
> **Access notes:** Fully accessible via the source URL above.  
> **Reading time:** ~70 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

Atlassian migrated Jira and Confluence’s production fleets—**more than 3,000 EC2 instances**—from x86 (Intel/AMD) to **AWS Graviton** (Arm64) with “minimal to no impact on users.” The blog is written from an SRE/performance perspective: the hardest part wasn’t “does Java run on Arm?” but “how do we prove, at scale, that this is faster/cheaper, and how do we roll out safely when AWS capacity is unreliable at our scale?”

### Why they wanted Graviton (and why they previously said “no”)

**📄 From the source:** Engineers adopt a new platform either because it’s faster or cheaper; Graviton promised both via **better performance-per-dollar** (Arm’s power efficiency lowers AWS’s cost, which is passed to customers).

But Atlassian had tried earlier Graviton generations (Graviton2/3) and repeatedly saw **worse high-percentile latency** (p90/p99) on key URLs, and inconsistent runtime behavior. Multiple engineers ran multiple investigations and couldn’t agree on a root cause; the SRE org sentiment became: *Graviton is off-limits unless we can produce unquestionable, reproducible evidence of what was slow and how to fix it.*

### What changed: Graviton4 + a better investigation method

In late Sept 2024, AWS released **Graviton4 compute-optimized instances** (later used as **c8g**). Atlassian re-ran the investigation, but changed three things:

1. **No early micro-benchmarking rabbit holes**
   - **📄:** Micro-benchmarks (tiny code pieces) didn’t help in their large codebases; earlier attempts started profiling too early and got lost.
   - **New approach:** start with system bottlenecks at a high level, then zoom in, micro-benchmark only when you know it matters.

2. **No passive benchmarking**
   - **📄:** “Deploy and compare latencies” isn’t decisive: if it’s slightly better, you doubt realism; if it’s slightly worse, you don’t know where to look.
   - **New approach:** pick one endpoint that exercises “vital operations” and focus.
   - **They define a methodology line in the sand:** **“Throughput at breaking latency.”**
     - Breaking latency = the point where adding throughput causes latency to rise exponentially (system saturated).

3. **Gather low-level hardware metrics**
   - **📄:** CPU vendors hide tradeoffs; you need evidence.
   - They used CPU **Performance Monitoring Units (PMUs)** to look at:
     - instructions retired,
     - cache misses,
     - branch mispredictions,
     - cycles stalled.

### Findings: the “Graviton is slower” symptoms were memory/hardware effects + JVM tuning

The key diagnosis was not “Graviton has less horsepower,” but specific low-level behaviors that changed across generations.

#### Finding 1: Higher L3 cache miss-prediction / thrashing on Graviton3

**📄 From the source:**

- CPU caches are layered: L1 (tiny/fast), L2, L3 (bigger/slower, often shared).
- If you miss L3, you go to RAM (slow). If you keep evicting and re-fetching, you get **cache thrashing**.
- They observed higher **L3 miss-prediction per thousand instructions (l3-mpki)** on Graviton3 vs Intel (**~25% more**), suggesting more thrashing.

They then used two JVM levers to reduce cache pressure:

- **Tune JVM code cache size**:
  - **📄:** Constrain JIT compilation space with `-XX:InitialCodeCacheSize` and `-XX:ReservedCodeCacheSize`.
  - Counterintuitive point: “more code cache” can be worse, because JIT may compile/optimize too much and blow cache locality; for their cases, they state **64–128 MiB** often works well “in 90% of cases.” (This is presented as a heuristic, not a universal law.)

- **Enable JVM tiered compilation**:
  - **📄:** Tiered compilation combines a fast compiler (C1) and optimizing compiler (C2), trying to avoid spending more CPU compiling than executing. They cite `-XX:+TieredCompilation`.

#### Finding 2: Higher TLB tablewalk on older Graviton generations → use THP

**📄 From the source:**

- They saw higher **TLB tablewalk per kilo instructions** on older Gravitons.
- TLB caches virtual→physical page translations; on a miss, the MMU walks page tables (extra memory accesses).

Their mitigation: enable **Transparent Huge Pages (THP)** to reduce TLB pressure:

- **📄:** Configure THP via sysfs (they show enabling 16 KiB, 64 KiB, or 2 MiB pages via `/sys/kernel/mm/transparent_hugepage/...`).
- **📄:** For Java, enable THP usage with `-XX:+UseTransparentHugePages` (when THP is at least `madvise`).

**📄 Related reference:** The Linux kernel docs describe THP modes `always`, `madvise`, and `never`. ([THP docs](https://docs.kernel.org/admin-guide/mm/transhuge.html))

### Results: performance improvements, then the “scale reality” problem (capacity)

After tuning code cache size, enabling THP, and optimizing JVM parameters, they got “significant” improvements (the blog shows a results section but doesn’t provide all exact benchmark numbers there).

Then the real systems problem hit: **capacity errors**.

#### ICE (Insufficient Capacity Errors) at Atlassian scale

**📄 From the source:**

- When you launch an instance type that isn’t available in the requested AZ, you get **ICE**.
- Atlassian sees ICE errors **10,000–15,000 times per hour worldwide** (CloudTrail events).
- New instance types (like c8g early on) are especially capacity constrained: fewer servers available + higher customer demand.

Atlassian normally mitigates ICE using:

- **Attribute-Based Instance Type Selection**, or
- **EC2 Auto Scaling MixedInstancesPolicy**: if one type fails, fall back to similar types.

But there’s a twist: when architectures differ (Arm vs x86), you often need different AMIs and/or container images, so naive fallback breaks.

#### Their rollout strategy: split the problem into two independent wins

1. **Not all instances are latency sensitive**
   - **📄:** Separate **synchronous, user-facing workloads** (latency sensitive) from **asynchronous workloads** (throughput oriented).
   - They discovered async workloads could run on older Graviton generations “without impact,” which reduces demand on Graviton4 capacity and saves cost.

2. **Make the application support fallback to x86**
   - **📄:** They wanted reliability if acceptable Graviton capacity is exhausted.
   - They configured Auto Scaling so that the ASG can use **multiple launch templates**, allowing the ASG to choose an AMI appropriate for the chosen architecture.

**📄 Related reference:** EC2 Auto Scaling supports using multiple launch templates inside a MixedInstancesPolicy to handle cases like “x86 AMI for C5/C6i, Arm AMI for C6g/C7g/C8g.” ([multiple launch templates](https://docs.aws.amazon.com/autoscaling/ec2/userguide/ec2-auto-scaling-mixed-instances-groups-launch-template-overrides.html))

### Production rollout and reported outcomes

They start with one production site: **Atlassian’s own Jira**.

**📄 From the source (Jira):**

- Instance counts dropped by ~**30%** after deploying **c8g**.
- Per-instance throughput improved by **>30%**, while **P90 latency decreased by >12%**.

They then rolled out to a pilot cohort; it confirmed throughput improvements and no regression:

- **📄:** Pilot cohort request throughput improved by **20–30%**.

Then they migrated Confluence. They suspected Confluence might be fine on c7g (workload dependent), and early tests looked good, but production showed unacceptable latency regressions:

- **📄 (Confluence on c7g):**
  - p50: **19 ms → 22 ms**
  - p90: **51 ms → 61 ms**
  - p99: **262 ms → 347 ms**

So they pivoted Confluence to **c8g** too.

Finally they performed full-scale rollout. They are not at 100% Graviton because c8g isn’t GA in some regions and capacity constraints still cause fallbacks.

**📄 From the source (overall):**

- Around **9.8% savings across the board** currently, while also improving latency.
- Some busy shards show **upwards of 25% savings** after migration, but traffic distribution needs work to get those savings everywhere.

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| **x86** | The dominant server CPU instruction set architecture (ISA) used by Intel/AMD instances; also called amd64. |
| **Arm64** | 64-bit Arm ISA (also called aarch64); AWS Graviton processors use Arm64. |
| **AWS Graviton** | AWS-designed Arm-based CPUs used in EC2; the blog contrasts Graviton2/3 vs Graviton4. |
| **Graviton4 / C8g** | AWS Graviton4-based compute-optimized EC2 family (c8g) used by Atlassian for their migration. |
| **Performance per dollar** | Metric that combines speed and cost; “faster and cheaper” is the motivating claim for Graviton. |
| **p50 / p90 / p99** | Latency percentiles; p99 is a common “tail latency” indicator. |
| **Breaking latency** | Benchmark concept used in the blog: the throughput level where latency begins increasing exponentially (saturation knee). |
| **Micro-benchmarking** | Testing tiny isolated code pieces; can be misleading if the real bottleneck is system-wide behavior. |
| **Passive benchmarking** | “Deploy and compare metrics” without a clear hypothesis/acceptance criteria; hard to draw conclusions from. |
| **PMU (Performance Monitoring Unit)** | CPU hardware counters providing low-level metrics (cache misses, stalls, branch mispredicts, etc.). |
| **Instructions retired** | Count of completed CPU instructions; helps compare “work done” across runs. |
| **Cache miss / cache thrashing** | CPU failing to find data in caches, forcing slower RAM access; thrashing implies repeated eviction and re-fetch. |
| **L1 / L2 / L3 cache** | Cache hierarchy: L1 smallest/fastest (per core), L3 larger/slower (often shared). |
| **l3-mpki** | L3 miss-prediction per thousand instructions; the blog uses this as evidence of L3 thrash. |
| **JVM** | Java Virtual Machine; Jira/Confluence are Java apps whose performance depends on JVM flags and runtime behavior. |
| **JIT compiler** | Just-In-Time compiler in the JVM; compiles hot bytecode to machine code (affects code cache footprint). |
| **JVM code cache** | Memory region storing JIT-compiled machine code; too large can hurt locality; too small can cause deopts/recompiles. |
| **`-XX:ReservedCodeCacheSize`** | JVM flag limiting max code cache size; used to constrain JIT output (blog recommends 64–128 MiB often). |
| **TieredCompilation (C1/C2)** | JVM strategy: compile quickly first (C1), optimize later (C2) for hot methods. |
| **TLB** | Translation Lookaside Buffer; caches virtual→physical memory translations. |
| **TLB tablewalk** | Expensive page-table walk that happens on TLB miss; increases memory traffic and stalls. |
| **THP (Transparent Huge Pages)** | Linux feature that uses larger pages to reduce TLB pressure; used by Atlassian to reduce tablewalks. |
| **ICE (Insufficient Capacity Error)** | EC2 failure when requested instance type isn’t available in the AZ at that time. |
| **MixedInstancesPolicy** | EC2 Auto Scaling feature allowing an ASG to use multiple instance types and selection strategies for resilience/cost. |
| **Launch template** | EC2 configuration bundle (AMI, instance settings, user-data); different architectures often need different templates/AMIs. |
| **Multi-arch images** | Container images that include both amd64 and arm64 variants under one tag via a manifest list. |

## TL;DR (5 bullets max)

- **📄 Atlassian migrated >3,000 EC2 instances** of Jira + Confluence to **AWS Graviton**, targeting “faster and cheaper” at cloud scale.
- **📄 The key technical unlock was evidence-driven tuning:** PMU counters pointed to **L3 cache thrash (l3-mpki)** and **TLB tablewalk**, leading to **JVM code cache sizing**, **tiered compilation**, and **Transparent Huge Pages**.
- **📄 Scale, not code, was the hard part:** Atlassian sees **10k–15k ICE errors/hour** worldwide, so they engineered rollouts around capacity volatility and built **fallback to x86**.
- **📄 Reported Jira results on c8g:** ~**30% fewer instances**, **>30%** per-instance throughput improvement, and **>12%** lower P90 latency.
- **📄 Reported overall savings:** ~**9.8%** fleet-wide so far, with some shards seeing **up to ~25%** savings.

## 1. Prerequisites — concepts you need first

- **Arm vs x86 (ISA + ecosystem)**
  - **🧠 Engineering knowledge:** “Arm64 vs amd64” is not just CPU speed. It changes AMIs, container images, native libraries, JVM builds, performance counters, and failure modes (e.g., mixed-arch fleets).

- **Tail latency percentiles**
  - **🧠:** p99 tells you what happens during worst 1% requests. Cloud migrations often “look fine on average” but fail on p90/p99.

- **CPU caching and memory hierarchy**
  - **🧠:** Modern servers are frequently memory-bound. Cache misses and TLB misses can dominate even when CPU utilization looks fine.

- **Auto Scaling fallback**
  - **🧠:** “Fallback to another instance type” is easy within one architecture; it’s harder across architectures because the AMI must match the CPU.

## 2. The problem

- **Context and requirements (functional + non-functional)**
  - **📄 From the source:** Migrate Jira + Confluence fleets to Graviton with minimal/no user impact.
  - **📄:** Prove the change improves performance and cost, not just “it runs.”
  - **📄:** Handle AWS capacity volatility (ICE) at Atlassian’s scale.

- **Previous architecture and why it broke**
  - **📄:** Prior Graviton2/3 attempts showed higher p90/p99 latency on key URLs and inconsistent runtimes; multiple investigations stalled without consensus.
  - **📄:** Passive comparisons and early micro-benchmarking led to confusion rather than root cause.

- **Why the new solution is necessary**
  - **📄:** Graviton4 promised better price-performance, but Atlassian needed repeatable evidence and a safe rollout method for mixed-arch fleets.

## 3. The solution at a glance

```mermaid
flowchart TD
  A["Benchmark goal: Throughput at breaking latency"] --> B["Pick one endpoint that exercises vital operations"]
  B --> C["Run load tests (Intel vs Graviton3 vs Graviton4)"]
  C --> D["Collect PMU + OS metrics\n(cache miss, stalls, TLB tablewalk)"]
  D --> E["Hypothesize bottleneck\n(L3 thrash, TLB pressure)"]
  E --> F["Tune JVM + OS\n(code cache, tiered JIT, THP)"]
  F --> G["Re-test, confirm improvements"]
  G --> H["Design safe rollout\n(latency-sensitive vs async)\n+ x86 fallback"]
  H --> I["Gradual production rollout + monitoring"]
```

**One-paragraph explanation:** Atlassian treated “move to Arm” as a performance engineering project, not a hardware swap. They defined a crisp benchmark metric (throughput at the saturation knee), used PMU counters to identify memory-related bottlenecks, tuned the JVM/OS to fit Arm cache/TLB characteristics, then engineered rollout safety by separating latency-sensitive vs async fleets and building mixed-arch Auto Scaling fallback (Arm when available, x86 when capacity is tight).

## 4. How it works — step by step

### Running example: “One request path, saturate it, then roll it out”

We’ll trace the process Atlassian describes:

1. Choose one endpoint that exercises a large portion of Jira/Confluence’s critical execution path.
2. Increase load until latency “breaks” (knee), and compare Intel vs Graviton variants.
3. Use PMU counters to determine whether you’re compute-bound or memory-bound and why.
4. Apply a targeted JVM/OS change and re-run tests.
5. When the performance story is solid, roll out in production with safe fallback to x86 under ICE.

```mermaid
sequenceDiagram
  autonumber
  participant LT as Load test harness
  participant S as Service (Jira/Confluence)
  participant PMU as PMU counters
  participant JVM as JVM flags
  participant OS as Linux (THP)
  participant ASG as EC2 Auto Scaling

  LT->>S: Ramp throughput until breaking latency
  S->>PMU: Record cache, TLB, stall metrics
  PMU-->>LT: l3-mpki, TLB tablewalk, stalls
  LT->>JVM: Adjust code cache size + tiered compilation
  LT->>OS: Enable THP to reduce TLB pressure
  LT->>S: Re-run benchmark, confirm knee shifts right
  LT->>ASG: Rollout c8g gradually
  ASG-->>ASG: If ICE on Arm, fall back to x86 template
```

## 5. Deep dive — internals

### 5.1 Why “throughput at breaking latency” is a strong metric

**📄 From the source:** They wanted to avoid “slightly better/slightly worse” ambiguity. Instead, they measure how much throughput a node can handle before latency rises exponentially.

**🧠 Engineering knowledge:** This focuses on the saturation limit. If Graviton shifts the knee to the right (more throughput for same latency), you can serve the same traffic with fewer instances.

### 5.2 PMU counters: turning “it’s slower” into a reproducible cause

**📄 From the source:** They used PMU counters like cache misses and cycles stalled to understand what is happening at the hardware level.

**🧠 Practical reading of PMU data**

- Higher L3 misses / MPKI often implies poorer locality (data/code footprint doesn’t fit L3).
- Higher stalled cycles often means waiting on memory rather than executing instructions.
- Higher TLB tablewalk means more page-walk memory traffic; huge pages can help.

### 5.3 JVM code cache sizing: why “smaller can be faster”

**📄 From the source:** Constraining the code cache can cause the JIT to be more selective, improving locality. They cite typical effective ranges around 64–128 MiB for many workloads.

**🧠 Engineering knowledge:** The code cache is part of the CPU’s “instruction working set.” If your hot code footprint grows beyond cache capacity, you can increase I-cache/L2/L3 misses and lose performance.

### 5.4 Tiered compilation (C1 + C2): spend optimization effort where it matters

**📄 From the source:** Tiered compilation combines C1 (fast compile) and C2 (more optimized) and avoids over-investing compilation time on cold methods.

**🧠:** For large services, tiering can improve warmup and steady-state throughput by shaping compilation workload.

### 5.5 THP: reducing TLB misses and tablewalk overhead

**📄 From the source:** They enabled THP and `-XX:+UseTransparentHugePages` to reduce TLB pressure.

**📄 Related reference:** Linux kernel docs describe THP modes `always` and `madvise` and the sysfs knobs under `/sys/kernel/mm/transparent_hugepage/`. ([THP docs](https://docs.kernel.org/admin-guide/mm/transhuge.html))

### 5.6 Capacity engineering: why mixed-arch fallback is mandatory

**📄 From the source:** ICE errors happen 10k–15k times per hour worldwide for Atlassian. New instance types have worse capacity.

At a smaller scale, you can treat ICE as a rare exception. At Atlassian scale, ICE is normal behavior, so you need “fallback by design.”

**MixedInstancesPolicy + multiple launch templates.**

- **📄:** Attribute-based instance selection tends to pick a single AMI, which is architecture dependent.
- **📄:** They tweaked config so an ASG can use multiple launch templates, selecting an AMI that matches the architecture of the selected instance type.
- **📄 Related reference:** AWS documents this exact pattern (x86 template for x86 types, Arm template for Graviton types). ([multiple launch templates](https://docs.aws.amazon.com/autoscaling/ec2/userguide/ec2-auto-scaling-mixed-instances-groups-launch-template-overrides.html))

### 5.7 Multi-arch images (why they matter even if the blog doesn’t focus on them)

**🧠 Engineering knowledge (relevant gap-filler):** Many Java services still rely on native libraries (compression, crypto, observability agents). Mixed-arch fleets are much easier if your containers are published as a single tag that includes both amd64 and arm64 variants.

**📄 Related reference:** Docker Buildx can build and push multi-platform images under one manifest list so the right architecture is pulled automatically. ([Docker multi-platform builds](https://docs.docker.com/build/building/multi-platform))

## 6. Scaling & performance math

### 6.1 Interpreting “30% fewer instances” as cost and capacity headroom

**📄 From the source:** After deploying c8g for Jira, instance counts dropped ~30%.

**🧠 Interpretation:** If workload is mostly CPU-bound and Graviton increases per-instance throughput, you can meet the same QPS with fewer instances. Fewer instances reduces:

- compute spend,
- autoscaling churn,
- and potentially failure surface area.

### 6.2 Simple price-performance math (clearly labeled)

**💭 Assumption / hypothetical:** Suppose a shard previously needed 1,000 x86 instances at $1/hour each → $1,000/hour.

If Graviton lets you run with 30% fewer instances (700 instances) at the same hourly price (or even a lower one), the new spend is ~$700/hour.

- Savings = \( (1000 - 700) / 1000 = 30\% \)

**📄 But what Atlassian actually reports:** they report **~9.8%** savings “across the board” so far, and **up to ~25%** on some busy shards—indicating real-world constraints (traffic distribution, partial coverage, capacity fallbacks) limit the theoretical savings.

### 6.3 Why capacity (ICE) can erase price-performance gains

**🧠:** If Arm capacity is frequently unavailable, you either:

- fail to scale out during spikes (reliability incident), or
- keep extra headroom (costly), or
- fall back to x86 (reduces savings).

Atlassian chooses fallback to preserve reliability.

## 7. Design decisions & alternatives

### 7.1 Benchmark method: passive comparison vs saturation knee metric

| Approach | Pros | Cons |
|---|---|---|
| Passive benchmark (“deploy and compare p99”) | Easy | Ambiguous, hard to attribute, can mislead |
| Throughput at breaking latency (**📄**) | Directly measures capacity, clearer acceptance criteria | Requires careful load generation + monitoring; still needs attribution work |

### 7.2 Rollout plan: “all-in on c8g” vs split workloads

| Strategy | Pros | Cons |
|---|---|---|
| Move everything to latest Arm | Max potential savings | High ICE risk, hard to secure capacity |
| Split sync vs async fleets (**📄**) | Reduces capacity pressure for latency-sensitive tier; safer rollout | Operational complexity; two fleets to manage |

### 7.3 Mixed-arch fallback: single AMI vs multiple templates

| Strategy | Pros | Cons |
|---|---|---|
| Single AMI / single template | Simple | Breaks when instance type changes architecture |
| Multiple templates in MixedInstancesPolicy (**📄**) | Safe x86 fallback, preserves scaling reliability | More configuration and testing burden |

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| Arm ICE capacity exhaustion | ICE rate spikes; scaling failures | Can’t add capacity; latency/outage risk | Fall back to x86 templates | MixedInstancesPolicy + multi-template; pre-warming |
| Hidden native dependency not available on arm64 | Crashloops; startup failures | Service outage on Arm nodes | Roll back cohort; pin to x86 | Multi-arch images; CI tests on arm64 |
| JVM flag regression (code cache too small/large) | Throughput drop; CPU spikes; compilation failures | Lower capacity, higher tail latency | Revert flags; adjust gradually | Benchmark methodology + canaries |
| THP side effects (memory bloat/latency variance) | RSS increases; latency variance | Node instability | Switch THP mode; scope to madvise regions | Use madvise; monitor memory fragmentation |
| Performance differs by workload (Confluence c7g case) | Percentile regressions in prod | SLA/SLO breach | Pivot to newer gen (c8g) | Treat each product separately; production canaries |

## 9. Critical evaluation

- **Strengths**
  - **📄** Clear methodology shift: define acceptance criteria (breaking latency throughput) + use PMU counters to attribute.
  - **📄** Treat capacity as a first-class constraint; build fallback rather than hoping AWS capacity “just works.”

- **Weaknesses / questions to ask**
  - **🧠** The blog gives a strong qualitative story but doesn’t fully quantify “before/after” for each tuning change; in practice you’d want a timeline: “change → metric delta.”
  - **🧠** THP can have tradeoffs (memory overhead, compaction stalls). The blog frames it as a win; you’d want operational guardrails.

- **Improvements worth exploring**
  - **🧠** Use per-AZ capacity forecasting and “diversity constraints” (more instance families) to reduce ICE dependence on one family.
  - **🧠** Consider arm64 perf regression tests in CI (smoke + micro + macro) to avoid drifting back into ambiguity.

## 10. Interview angle (Staff / Principal)

### How to present this migration in an interview

Explain it as a combination of **performance engineering** and **capacity-aware rollout engineering**:

- Benchmark the right thing (saturation knee, not just p99 at fixed load).
- Use low-level metrics to attribute cause (cache/TLB behavior).
- Apply targeted runtime/OS tuning (JVM code cache, tiering, THP).
- Roll out safely with mixed-arch fallback in Auto Scaling.

### Follow-up questions with model answers

- **Q: Why can code cache sizing affect CPU cache thrash?**  
  **A:** Because it changes the instruction working set. If too much compiled code is resident, you increase instruction cache/L2/L3 misses, which can degrade throughput even if “more optimization” sounds good.

- **Q: Why is mixed-arch fallback harder than same-arch fallback?**  
  **A:** AMIs and container images must match the ISA. If your fallback policy chooses an x86 instance but you only have an Arm AMI, scaling fails. You need multiple templates or multi-arch artifacts.

- **Q: What’s the risk of THP?**  
  **A:** THP can increase memory usage and cause stalls due to page compaction/defrag. Many teams prefer `madvise` to scope it to regions that benefit.

### Common mistakes

- Calling “average latency improved” a win while p99 regresses.
- Benchmarking without agreement on acceptance criteria.
- Ignoring capacity/ICE until the first production scaling incident.

## 11. Key insights & reusable patterns

- Define a benchmark metric that maps directly to business outcomes (capacity → instance count → cost).
- Use PMU/hardware counters to break attribution deadlocks in performance work.
- Runtime tuning (JVM) and OS tuning (THP) can be decisive when migrating architectures.
- At large scale, **capacity volatility is normal**; you need mixed-arch fallback as a reliability feature.

## 12. Common misconceptions

- “Java is portable, so CPU architecture doesn’t matter.”  
  **🧠:** The JVM and workload interact with CPU cache/TLB characteristics; portability doesn’t imply equal performance.

- “If Graviton is cheaper, we’ll instantly save 30%.”  
  **🧠:** Real savings are limited by partial adoption, fallbacks, workload differences, and traffic distribution. Atlassian reports ~9.8% overall so far.

- “ICE is rare.”  
  **📄:** At Atlassian scale, ICE happens 10k–15k times per hour worldwide.

## 13. Revision cheat sheet

- **Goal:** migrate Jira/Confluence fleets to Graviton for better price-performance.  
- **Method:** throughput at breaking latency + PMU counters.  
- **Findings:** higher l3-mpki (thrash) + higher TLB tablewalk → tune JVM code cache + tiered compilation + THP.  
- **Scale constraint:** ICE 10k–15k/hour → split sync vs async, and add x86 fallback via multi-template ASGs.  
- **Reported outcomes:** Jira c8g: ~30% fewer instances, >30% throughput uplift, >12% P90 latency reduction; overall ~9.8% savings, up to ~25% on busy shards.

## 14. Self-test questions

Q1: Why is “throughput at breaking latency” useful for infrastructure migrations?
<details><summary>Answer</summary>
It measures the saturation knee (capacity) directly, which maps to how many instances you need. It’s less ambiguous than “p99 at one load point,” and it helps you see whether a platform shift increases per-node capacity.
</details>

Q2: What does higher l3-mpki usually imply, and why might JVM code cache sizing help?
<details><summary>Answer</summary>
Higher l3-mpki often means poor cache locality or thrashing. JVM code cache sizing can reduce the instruction working set by preventing over-compilation, improving locality and reducing L3 misses.
</details>

Q3: Why do huge pages reduce TLB tablewalk?
<details><summary>Answer</summary>
A huge page maps a larger virtual memory region per TLB entry, so fewer translations are needed. That reduces TLB misses and therefore reduces page-table walks.
</details>

Q4: Why is mixed-arch Auto Scaling fallback more complicated than same-arch fallback?
<details><summary>Answer</summary>
Because the boot artifact (AMI) and often container layers must match the CPU architecture. If the ASG falls back to x86 but only has an arm64 AMI, scaling fails. You need policies/templates that select the right AMI per instance type.
</details>

## References

- Atlassian: [Migrating the Jira and Confluence applications to AWS Graviton](https://www.atlassian.com/blog/how-we-build/migrating-the-jira-and-confluence-applications-to-aws-graviton)  
- AWS: [Amazon EC2 C8g instances (Graviton4)](https://aws.amazon.com/ec2/instance-types/c8g/)  
- Docker: [Multi-platform builds (manifest lists)](https://docs.docker.com/build/building/multi-platform)  
- AWS: [EC2 Auto Scaling, use multiple launch templates (mixed instances, mixed arch)](https://docs.aws.amazon.com/autoscaling/ec2/userguide/ec2-auto-scaling-mixed-instances-groups-launch-template-overrides.html)  
- Linux kernel: [Transparent Hugepage support](https://docs.kernel.org/admin-guide/mm/transhuge.html)  
- Oracle: [Java HotSpot VM performance enhancements](https://docs.oracle.com/en/java/javase/26/vm/java-hotspot-virtual-machine-performance-enhancements.html)  

