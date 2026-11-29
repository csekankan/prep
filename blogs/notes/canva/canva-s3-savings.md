# How Canva saves millions annually in Amazon S3 costs — Explained

> **Source:** [How Canva saves millions annually in Amazon S3 costs](https://www.canva.dev/blog/engineering/optimising-s3-savings/) · Canva · May 4, 2023
> **Concept:** 08-cloud-kubernetes-and-cost
> **Related sources used:** none
> **Access notes:** Source text was provided locally at `sources/cache/canva-s3-savings.md`. Blog images (figures) were not captured, so diagrams/graphs are recreated from the written descriptions.
> **Reading time:** ~55 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

📄 From the source: Canva runs most production workloads on AWS, and stores huge volumes of user and template content in Amazon S3. Over time, user-generated content (designs and uploaded media) grows extremely large, but most of it is only accessed soon after creation.

📄 From the source: Canva reports scale context: the product has **100M+ monthly active users** and **15B+ designs** created since 2013. Canva also has a curated library of **75M+ stock photos and graphics**, but says this is small compared to total stored content because users and brands upload and generate far more.

📄 From the source: Across Canva’s production environments, they store **230+ PB** in S3, and their single largest bucket is **45 PB**.

📄 From the source: S3 offers multiple **storage classes** with different prices and access characteristics. Canva keeps frequently accessed shared libraries (templates, stock media) in **S3 Standard**. Historically, Canva stored user-generated content in **S3 Standard-Infrequent Access (Standard-IA)** because it’s cheaper per GB than Standard but still offers fast retrieval.

📄 From the source: For some uses like log archival and backups, Canva also uses **S3 Glacier Flexible Retrieval**, which has slower retrieval (minutes to hours) but low storage cost.

📄 From the source: In **November 2021**, AWS introduced **S3 Glacier Instant Retrieval (Glacier IR)**, which is meant for infrequently accessed data, provides **millisecond retrieval**, and is priced like archival storage. This led Canva to ask: how much could we save by moving infrequently accessed user content into Glacier IR, and which buckets should we migrate?

📄 From the source: Before migrating, Canva needed to understand real access patterns. They already had **lifecycle policies** that moved objects from Standard to Standard-IA after **30 days**, but they hadn’t deeply analyzed the savings or whether a different storage class would be better.

📄 From the source: Canva used a then-new AWS tool, **S3 Storage Class Analysis**, enabled per bucket, which produces graphs showing bytes stored and retrieval activity by data age.

📄 From the source (Figure 2 described): For the bucket’s data in **S3 Standard**, total bytes stored drops sharply after **30 days** (because the lifecycle policy transitions objects out of Standard). Retrieval rate also drops drastically after about **15 days**, which matches the expectation that users mostly access content soon after creation.

📄 From the source (Figure 3 described): For data in **S3 Standard-IA**, the “bytes stored vs age” chart looks odd because the time buckets widen over time (15 days, then 30, then 180, then 365). If the time periods were flattened, the shape would resemble Canva’s user growth over time. Retrieval rate for Standard-IA appears **reasonably flat across all time periods**, which indicates that although individual objects are mostly cold, the long-lived dataset still sees ongoing access (because there’s a lot of it, and some subset keeps getting touched).

📄 From the source (Figure 4 described): In one representative bucket, about **10%** of bytes were in Standard and **90%** in Standard-IA. Despite that, **60–70%** of accessed data came from Standard and **30–40%** from Standard-IA. Canva highlights this matches S3 pricing: Standard costs more to store but has low access costs, while Standard-IA (and Glacier IR) is cheaper to store but has higher access costs.

📄 From the source: With those access patterns, it’s tempting to “just add a lifecycle policy to transition everything to Glacier IR”. But Canva emphasizes it depends, because transitions cost money.

📄 From the source: When transitioning objects between S3 classes, AWS charges per request. Example: moving objects into Glacier IR costs **$0.02 per 1,000 objects**. Canva’s inventory includes **300B+ objects**, so transitioning everything without targeting would cost **$6M+** just in transition requests.

📄 From the source: That transition cost depends on the **number of objects**, while ongoing savings depend mostly on **total GB stored** in the cheaper class. Transition cost is a **one-time** hit; storage savings accrue **every month**.

📄 From the source: This leads to a bucket-by-bucket breakeven calculation: how many months of storage savings are needed to recover the one-time transition charge, which depends heavily on **average object size**. A small number of large objects pays off quickly; a huge number of tiny objects can take months.

📄 From the source (Figures 5–6 described): Canva plotted breakeven time for moving from Standard→Glacier IR and Standard-IA→Glacier IR versus average object size. The x-axis starts at **128 KB** because that is the **minimum billable object size** in Standard-IA and Glacier IR: even if an object is smaller, you’re billed as if it is 128 KB. For objects below 128 KB, the Standard-IA→Glacier IR breakeven is constant (because billing treats all of them as 128 KB).

📄 From the source: Canva notes a second important implication: below some point (they say around **20 KB**), it’s **more cost-effective** to keep small objects in Standard than in Standard-IA or Glacier IR, because IA-style classes have minimum billable size plus per-request charges.

📄 From the source: Based on this analysis, Canva targeted buckets with appropriate access patterns and an **average object size ≥ 400 KB** first, because those buckets would break even in **≤ 6 months**.

📄 From the source: The migration itself was “an engineer’s dream”: Canva applied lifecycle policies to each target bucket and migrated **~80B objects** in **~2 days**.

📄 From the source: At the time of writing, **~130 PB** of Canva’s **230 PB** total S3 data was in **Glacier IR**.

📄 From the source: Canva estimates the change saves **~$300,000/month** (about **$3.6M/year**) in S3 costs. They caution the savings required first understanding access patterns and paying a one-off **$1.6M+** to transition **~80B objects**. Even so, they say they achieved positive ROI after only **a few months**.

📄 From the source: The key lesson is not “move everything to the newest storage class”. The real key was **visibility** into data and usage patterns, then selecting buckets where the billing model made Glacier IR a good fit.

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| Amazon S3 | AWS object storage service, where data is stored as objects (bytes + metadata) in buckets and addressed by keys. |
| S3 bucket | A top-level container in S3, used for scoping names, policies, lifecycle rules, and metrics. |
| Object | A single stored item in S3 (content + metadata) identified by a key, billed by size and requests. |
| Object key | The name/path-like identifier of an S3 object within a bucket. |
| Storage class | A pricing+behavior tier in S3 that trades off storage  retrieval cost, availability, and retrieval characteristics. |
| S3 Standard | Storage class optimized for frequent access, higher $/GB-month, low per-request retrieval cost. |
| S3 Standard-Infrequent Access (Standard-IA) | Storage class for infrequent access, lower $/GB-month but higher per-request + data retrieval charges, plus minimum billable object size. |
| S3 Glacier Instant Retrieval (Glacier IR) | Archive-priced class with millisecond access; cheaper storage than IA in many cases but with retrieval charges; good for infrequently accessed data that still needs fast reads. |
| S3 Glacier Flexible Retrieval | Archive class with slower retrieval (minutes to hours), used for backups/logs; cheaper storage but not suitable for low-latency user reads. |
| Retrieval | Reading data back from S3 (GET), which may incur per-request and/or per-GB fees depending on class. |
| Millisecond retrieval | Retrieval latency similar to Standard/IA classes (i.e., no restore job delay), unlike deeper Glacier tiers. |
| Lifecycle policy | S3 bucket rule engine that can transition objects between classes based on age or expire/delete them. |
| Transition request | The S3-internal operation triggered by lifecycle rules that changes an object’s storage class, billed per 1,000 objects transitioned. |
| S3 Storage Class Analysis | AWS per-bucket analysis feature that estimates access patterns (bytes stored and retrievals) by object age for Standard/IA classes. |
| Data age | Days since object creation (used by Storage Class Analysis graphs in the source). |
| Bytes stored | Total size of objects in a class/age bucket; used to reason about storage spend. |
| Rate of retrieval | How much data is being accessed over time; used to estimate retrieval charges and user impact. |
| S3 pricing model | The combined billing of storage ($/GB-month), requests ($/1,000), and sometimes data retrieval ($/GB) that drives breakeven analysis. |
| Minimum billable object size | For IA-style classes (in the source: 128 KB), objects smaller than the minimum are billed as if they are the minimum. |
| Average object size | Mean object size in a bucket; determines how many bytes you move per transitioned object, affecting breakeven time. |
| S3 inventory | A listing/manifest of objects (and metadata like size and storage class) used to understand footprint; the source mentions Canva’s inventory size in object count. |
| Object count | Number of objects; drives per-object transition costs and request charges. |
| Petabyte (PB) | 10^15 bytes (roughly); used by the source to quantify Canva’s S3 storage footprint. |
| Return on investment (ROI) | Here, the payback period where cumulative monthly savings exceed the one-time transition cost. |
| Breakeven time | Months required for ongoing savings to cover a one-time cost. |
| Access pattern | Distribution of reads over time (e.g., heavy early reads then long tail). |
| Cold data | Data that is rarely accessed; candidate for cheaper storage classes. |
| Hot data | Frequently accessed data; should stay in Standard-like classes to avoid retrieval charges. |
| 30-day transition | Canva’s earlier lifecycle rule: move objects from Standard to Standard-IA after 30 days. |
| Target bucket | A bucket selected for migration based on access patterns + average object size + expected payback. |
| One-off spend | A one-time transition fee (the source cites $1.6M+ for ~80B objects). |
| Cost visibility | The operational ability to attribute and understand spend drivers (bytes, requests, access) well enough to safely optimize. |

## TL;DR (5 bullets max)

- **Canva stores 230+ PB in S3** and saved **~$300k/month** by moving infrequently accessed user content into **S3 Glacier Instant Retrieval**.
- **The decision was data-driven**: S3 Storage Class Analysis showed reads drop sharply after ~15 days, while bytes accumulate for months/years.
- **Transitioning has real upfront cost**: at **$0.02/1,000 objects**, migrating blindly across **300B+ objects** could cost **$6M+**.
- **Average object size decides payback**: because transition cost is per object but savings are per GB, Canva targeted buckets with ** 400 KB** average objects to break even in ** 6 months**.
- **Lifecycle policies did most of the work**: Canva migrated **~80B objects in ~2 days**, paid **$1.6M+** upfront, and hit positive ROI in **a few months**.

## 1. Prerequisites — concepts you need first

### S3 objects, buckets, and storage classes
**What it is:** S3 stores data as **objects** inside **buckets**. A **storage class** is a billing+behavior tier that changes how you pay for storage and reads.

**Why it matters here:** Canva’s savings come from moving the same bytes into a cheaper class, without breaking user reads.

**How it works (tiny example):**
- 💭 Assumption / hypothetical: Bucket has 3 objects: 10 KB, 500 KB, 5 MB.
- Storage cost scales with stored bytes (plus minimums in some classes).
- Retrieval cost scales with reads (requests + sometimes per-GB retrieval).

### Lifecycle policies (transition rules)
**What it is:** An S3 lifecycle policy is a bucket configuration that tells S3 to transition objects after N days, or delete/expire them.

**Why it matters here:** Canva migrated at massive scale by “programming S3” with lifecycle rules instead of writing a bespoke migration system.

**How it works (tiny example):**
- Rule: “After 30 days, transition objects to Standard-IA.”
- Object created day 0 in Standard.
- On day 30+, S3 transitions it (and bills a transition request).

### Storage vs request vs retrieval billing
**What it is:** S3 cost is a sum of (1) storage $/GB-month, (2) request charges ($/1,000 requests), and (3) for some classes, data retrieval charges ($/GB read).

**Why it matters here:** Glacier IR is cheaper to store, but reads can cost more. That makes “access pattern” the dominant decision input.

**How it works (tiny example):**
- 💭 Assumption / hypothetical: 1 TB stored, 10M GETs/month, 5 TB retrieved.
- If you move to a class with lower storage but higher retrieval, your bill can go up if retrieval dominates.

### Minimum billable object size (the 128 KB trap)
**What it is:** Some classes bill each object as at least a minimum size (the source: **128 KB** for Standard-IA and Glacier IR).

**Why it matters here:** Many tiny objects can cost disproportionately, and moving them may not save money.

**How it works (tiny example):**
- Object is 10 KB.
- In IA-style classes, billed size becomes 128 KB.
- Effective billed amplification is 12.8×, which can erase storage savings.

### Breakeven math for “pay once, save monthly”
**What it is:** A simple ROI model: you pay a one-time transition fee now, then save S dollars per month forever. Breakeven is when cumulative savings exceed the fee.

**Why it matters here:** Canva’s key decision lever was average object size, which controls how much GB you move per transitioned object.

**How it works (tiny example):**
- 💭 Assumption / hypothetical: Transition fee = $200k. Monthly savings = $50k.
- Breakeven months = 200/50 = 4 months.

### Measuring access patterns safely
**What it is:** Tools like Storage Class Analysis approximate how often objects of different ages are retrieved.

**Why it matters here:** If you mis-measure “coldness”, you can push hot data into a class where retrieval is expensive (and hurt latency/cost).

**How it works (tiny example):**
- A bucket’s bytes keep growing with age.
- Retrieval rate drops after day 15.
- That shape suggests a lifecycle rule like “keep young objects hot; make older objects cheap.”

## 2. The problem

📄 From the source: Canva stores enormous user-generated content volumes in S3 (230+ PB total; a 45 PB bucket). The business reality is simple: as users create more designs and upload more media, storage grows continuously. Without an optimization loop, storage cost grows continuously too.

📄 From the source: Canva had already made one common optimization: transition objects from Standard to Standard-IA after 30 days. But they hadn’t deeply validated whether their access patterns truly matched the billing model, or whether a newer class (Glacier IR) could be materially better.

The hard part is not writing code. It is decision-making under cost-model complexity:

- **Functional requirements:** user content must remain readable; shared libraries must stay fast; backups/log archives can tolerate slower retrieval.
- **Non-functional requirements:** keep retrieval latency acceptable; avoid creating surprise costs (retrieval fees, request fees, transition fees); operate safely at hundreds of billions of objects.
- **Prior architecture and why it broke:** “Standard now, IA later” is a blunt rule. If you apply it to the wrong buckets (tiny objects, frequent reads of old items), you can spend more, not less.
- **Why a new design was needed:** Glacier IR promised “archive-priced but instant retrieval”, but only makes sense for buckets where objects are mostly cold and not too tiny.

## 3. The solution at a glance

Canva’s approach is a **cost-optimization pipeline**:

1. Measure access patterns per bucket (Storage Class Analysis + inventory).
2. Compute payback (breakeven) using object count, average size, and transition fees.
3. Select buckets that are both “cold enough” and “big enough” per object.
4. Apply lifecycle transition policies to move older objects into Glacier IR.
5. Monitor outcomes (bytes by class, retrieval mix, total bill).

### High-level architecture

```mermaid
flowchart TD
  A["S3 buckets (user-generated content)"] --> B["S3 Storage Class Analysis\n(bytes + retrieval by age)"]
  A --> C["S3 inventory\n(object count, avg size, class)"]

  B --> D["Bucket scoring\n(coldness, read mix)"]
  C --> E["Breakeven model\n($/1,000 transitions vs $/GB-month savings)"]

  D --> F["Candidate bucket list"]
  E --> F

  F --> G["Lifecycle policies\n(transition to Glacier IR)"]
  G --> A

  A --> H["Cost + metrics monitoring\n(bytes-by-class, retrieval volume, bill)" نقص]
```

One paragraph explanation: Canva didn’t optimize by guessing. They made the storage class decision measurable (access by age), turned S3 pricing into a breakeven model driven by object size and count, then used lifecycle rules to execute migrations at huge scale.

## 4. How it works — step by step

We’ll trace one running example end-to-end.

### Running example (concrete data)

💭 Assumption / hypothetical (numbers chosen to mirror the blog’s reasoning, not Canva’s exact buckets):

- Bucket: `design-uploads-prod`
- Objects: 10 billion objects
- Average object size: 500 KB
- Access pattern: heavy reads for first 14 days, then a long tail of occasional reads
- Goal: move objects older than 30 days into Glacier IR

### Step-by-step flow

1. **Turn on Storage Class Analysis** for the bucket to get bytes stored and retrieval by object age.
2. **Interpret the graphs:** verify retrieval rate drops after the first days/weeks, and older data isn’t frequently read.
3. **Pull inventory stats:** object count and average size (or size histogram).
4. **Compute transition cost:**
   - 📄 From the source: $0.02 per 1,000 objects to move into Glacier IR.
   - 💭 For 10B objects: cost  (10B / 1,000) * $0.02 = $200,000.
5. **Estimate monthly savings:**
   - 💭 Compute stored bytes moved per month and multiply by (Standard-IA $/GB-month  Glacier IR $/GB-month).
   - Keep retrieval fees in mind: if old objects are read, Glacier IR’s retrieval cost can offset storage savings.
6. **Choose a cutoff (e.g. 30 days):** keep recent objects “hotter”, move older objects to Glacier IR.
7. **Apply lifecycle rule:** transition objects after the chosen age threshold.
8. **Observe results:** bytes shift to Glacier IR, bill decreases; confirm no latency regressions.

### Sequence diagram (what actually happens)

```mermaid
sequenceDiagram
  participant Eng as Engineer
  participant AWS as AWS Console/API
  participant S3 as S3 Bucket
  participant LCR as S3 Lifecycle Engine
  participant SCA as Storage Class Analysis

  Eng->>AWS: Enable Storage Class Analysis for bucket
  AWS->>SCA: Start collecting access metrics

  Eng->>AWS: Review bytes stored and retrieval by age
  AWS-->>Eng: Graphs, age buckets, retrieval rate

  Eng->>AWS: Upload lifecycle rule, transition after 30 days
  AWS->>S3: Store lifecycle configuration

  LCR->>S3: Evaluate objects by age (periodically)
  LCR->>S3: Transition eligible objects to Glacier IR
  S3-->>AWS: Update storage class and billing meters
  AWS-->>Eng: Bytes-by-class, request charges, cost impact
```

## 5. Deep dive — internals

### Interpreting Storage Class Analysis graphs

In simple terms: the graphs tell you whether older data is really “cold” and which class drives most of your reads.

📄 From the source: Canva used three graphs: Standard (bytes+retrieval by age), Standard-IA (bytes+retrieval by age), and accessed bytes split by class.

#### Recreated Figure 2 (conceptual)

💭 Assumption / hypothetical visualization based on the textual description.

```
S3 Standard: bytes stored + retrieval rate vs age (days)

Bytes stored
^    ***********
|    ***********
|    ***********
|    ****
|    **
|    *
+----------------------------> age
     0   15        30

Retrieval rate
^    ********
|    ******
|    ****
|    **
|    *
+----------------------------> age
     0   15        30

Interpretation: after ~15 days reads drop; after 30 days bytes in Standard drop because lifecycle transitions them out.
```

#### Recreated Figure 3 (conceptual)

```
S3 Standard-IA: bytes stored + retrieval rate vs age (non-uniform buckets)

Age buckets: [0-15d] [15-30d] [30-180d] [180-365d]

Bytes stored: grows across wider buckets (looks like user growth)
Retrieval rate: roughly flat across buckets

Interpretation: older dataset is large and some portion keeps being read at a steady rate.
```

#### Recreated Figure 4 (conceptual)

```text
Representative bucket (source):
- Stored bytes: ~10% Standard, ~90% Standard-IA
- Accessed bytes: ~60–70% Standard, ~30–40% Standard-IA

Interpretation: Standard stores less but serves most reads. That matches pricing: pay more to store hot data, pay more to retrieve cold data.
```

🧠 Engineering knowledge: Treat these graphs as inputs to a decision, not as the decision. You still need to validate:
- whether reads of older objects are “spiky” (rare incidents) vs “steady” (product behavior),
- whether the bucket contains mixed workloads (thumbnails vs originals), and
- whether your app’s caching masks the true access pattern.

### Why object count dominates transition cost

In simple terms: transitioning costs money per object, even if the object is tiny.

📄 From the source: Transitioning into Glacier IR costs **$0.02 per 1,000 objects**. With **300B+ objects**, migrating everything would be **$6M+** in transition request charges.

🧠 Engineering knowledge: This is a classic “per-item overhead vs per-byte savings” tradeoff.

#### Worked example (the per-object overhead)

💭 Assumption / hypothetical:

- Bucket A: 1B objects, avg 5 MB  total ~5 PB
- Bucket B: 1B objects, avg 50 KB  total ~50 TB

Transition cost is identical (same object count), but savings potential differs by 100× (PB vs TB). So Bucket A pays back much faster.

### Breakeven model (months to ROI)

In simple terms: you compare a one-time fee (transition) to recurring monthly savings (lower storage cost), adjusted for retrieval charges.

📄 From the source: Canva calculated the approximate time to break even based on **average object size**, and chose targets with ** 400 KB** average objects to get ** 6 months** payback.

#### Minimal model (what to compute)

Let:
-  = number of objects transitioned
-  = average object size in GB
-  = per-1,000-object transition fee (source gives example $0.02/1,000)
-  = monthly storage cost difference ($/GB-month saved by moving to Glacier IR)

One-time transition cost:

\[
C_{transition} = (N/1000) \cdot p
\]

Monthly storage savings (ignoring retrieval for the moment):

\[
S_{storage} = (N \cdot s) \cdot \Delta c
\]

Breakeven months:

\[
M \approx C_{transition} / S_{storage}
\]

🧠 Engineering knowledge: in real buckets, you should subtract increased retrieval charges (and include minimum storage duration rules, if any) to get net monthly savings.

### The 128 KB minimum billable size and the “20 KB” crossover

In simple terms: for IA-like classes, small objects can cost as if they were much larger, which can erase savings.

📄 From the source: Standard-IA and Glacier IR bill objects as at least **128 KB** each. Canva notes a crossover around **20 KB** where Standard becomes cheaper than Standard-IA/Glacier IR.

#### Worked example (why small objects are dangerous)

💭 Assumption / hypothetical:

- You have 1B objects of 10 KB each  actual bytes = ~10 TB.
- Billed bytes in IA-like class = 1B * 128 KB  ~128 TB.

So you pay storage on 12.8× more “billed bytes” than you actually store. If your app also reads those small objects frequently (e.g., thumbnails), retrieval fees can dominate.

### How lifecycle transitions scale to tens of billions of objects

In simple terms: lifecycle rules let S3 do the work, but you must expect asynchronous progress and billing side effects.

📄 From the source: Canva transitioned **~80B objects in ~2 days** by applying lifecycle policies.

🧠 Engineering knowledge: S3 lifecycle processing is asynchronous. You don’t get a synchronous “transition all objects now” API call; S3 evaluates and transitions in the background. Operationally, you care about:

- **Correctness:** objects older than cutoff should end up in the expected class.
- **Rate:** transitions can create a huge burst of per-object request charges.
- **Backpressure:** transitions are performed by S3; you mostly observe rather than control throughput.

#### Recreated “migration” mental model

```mermaid
flowchart LR
  A["Object created (Standard or IA)"] --> B["Age reaches cutoff"]
  B --> C["Lifecycle engine marks eligible"]
  C --> D["Transition performed"]
  D --> E["Object now billed in Glacier IR"]
  E --> F["Reads now incur Glacier IR retrieval pricing"]
```

### Why Glacier IR fit Canva’s user-generated content

In simple terms: user uploads are hot right after creation, then become mostly cold, but must still be instantly retrievable when someone revisits a design.

📄 From the source: Canva says users typically create designs, present/print them, and don’t often return to old designs. That makes user-generated content a good candidate for cheaper storage, as long as retrieval stays fast.

🧠 Engineering knowledge: Glacier IR is a sweet spot when you need:
- “cold storage” pricing,
- but **no restore delay** (unlike deeper Glacier tiers),
- and your access rate is low enough that retrieval charges don’t eat savings.

#### Worked example (why instant-but-cheap matters)

💭 Assumption / hypothetical: A single design upload is viewed heavily right after creation, then rarely. But when it *is* revisited, the user expects it to open immediately.

| Object age | Typical user behavior | Storage requirement | Best-fit class idea |
|---|---|---|---|
| 0–14 days | Frequently edited/shared | Very low latency, lots of reads | Standard (or keep hot in IA via cutoff) |
| 15–30 days | Occasional follow-up tweaks | Still needs instant open | Standard/IA depending on cost |
| 30+ days | Rarely revisited (cold) | Must still open instantly when it happens | Glacier IR (instant retrieval, cheaper storage) |

This is why Glacier Flexible Retrieval can be wrong for user content: even if reads are rare, a minutes-to-hours restore breaks the “open my old design now” expectation.

## 6. Scaling & performance math

We’ll do back-of-envelope math to show why Canva’s “understand your data first” lesson is correct.

### 6.1 Transition cost at scale

📄 From the source: Transition fee example is **$0.02 / 1,000 objects** into Glacier IR.

If you transition **80B objects** (the migration scale Canva reports):

- Cost  (80B / 1,000) * $0.02 = **$1.6M**

📄 From the source: Canva reports a one-off spend of **$1.6M+** to transition **~80B objects**, consistent with that arithmetic.

### 6.2 Why average object size changes everything

Breakeven months roughly scales like:

\[
M \propto \frac{\text{cost per object}}{\text{savings per byte}} \cdot \frac{1}{\text{bytes per object}}
\]

Meaning: bigger objects (more bytes per object) pay back faster.

📄 From the source: Canva prioritized buckets with **avg object size  400 KB** to break even in ** 6 months**.

### 6.3 Sanity-checking reported savings

📄 From the source: Canva saves **~$300k/month** (≈ **$3.6M/year**).

💭 Assumption / hypothetical cross-check:

- Suppose they moved 130 PB into Glacier IR (source reports 130 PB in IR).
- Monthly savings per GB-month needed to produce $300k/month is:

\[
300{,}000 / (130 \cdot 10^6) \approx 0.0023 \text{ dollars/GB-month}
\]

That’s ~0.23 cents per GB-month average net savings. This seems plausible as an *average* once you account for mixed buckets, minimum size effects, and retrieval charges.

(We’re not asserting AWS exact per-GB rates; this is just a consistency check.)

### 6.4 What changes at 10× / 100× scale

- **10× more objects (800B):** transition fees grow linearly; a “blind migration” mistake becomes a multi-M risk.
- **10× more bytes but same object count:** average object size increases; breakeven improves.
- **Hotter tail (more reads of old objects):** retrieval charges become the bottleneck and can flip savings to losses.

The real bottleneck is *decision quality*, not compute: you need accurate per-bucket measurement of (bytes, reads, object sizes) and governance to prevent “apply lifecycle to everything” accidents.

## 7. Design decisions & alternatives

### Storage class choice tradeoffs (for Canva’s use cases)

| Option | Pros | Cons | When to choose |
|---|---|---|---|
| S3 Standard | Simple pricing for reads, great for hot data | Highest storage $/GB-month | Frequently accessed shared libraries (templates/stock media) |
| Standard-IA | Lower storage cost than Standard, still fast retrieval | Higher retrieval/request fees, 128 KB minimum billed size | Infrequent reads, objects not too small |
| Glacier Instant Retrieval | Archive-priced storage with millisecond retrieval | Retrieval charges, transition fees, 128 KB minimum billed size | Cold user content that still needs instant reads |
| Glacier Flexible Retrieval | Very low storage cost | Restore delay (minutes-hours), not user-interactive | Backups, logs, compliance archives |
| Intelligent-Tiering | Automatic movement between frequent/infrequent tiers | Monitoring/automation costs, behavior may not match compliance needs | Mixed access patterns where you can’t predict hot vs cold |

🧠 Engineering knowledge: “Instant Retrieval” is often a product requirement disguised as a storage requirement. If users can open old designs interactively, you cannot accept multi-minute restore workflows.

### Why Canva used lifecycle policies

📄 From the source: The migration effort was minimal engineering work: apply lifecycle policies and let S3 transition objects.

Alternatives (and why they are worse here):

- **Application-level rewrite (copy+delete):** you’d pay your own request costs and risk throttling; more custom code and operational risk.
- **Batch job enumeration:** scanning billions of objects yourself is expensive and slow; S3 lifecycle already exists for this.

### Decision rule you can reuse

A practical rule (derived from the blog’s logic):

- **Only consider Glacier IR** for buckets where:
  - access drops sharply with age,
  - old data is mostly cold,
  - average object size is comfortably above the 128 KB floor,
  - and transition cost pays back within your business’s acceptable horizon (e.g., <6 months).

## 8. Failure scenarios & operations

| Failure / risk | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| Misclassified hot data moved to Glacier IR | Retrieval metrics spike for old objects; bill increases | Higher cost, possibly latency regressions | Move cutoff later, revert to Standard/IA for hot prefixes | Measure access by age and by prefix, canary a bucket first |
| Too many tiny objects ( 128 KB) in IA/Glacier IR | Inventory shows size histogram heavy <128 KB | Storage spend higher than expected | Keep tiny objects in Standard; consolidate (if app allows) | Use size-aware thresholds; treat 20 KB crossover seriously |
| Transition request bill shock | Sudden increase in lifecycle transition charges | One-time cost exceeds budget | Pause/limit transitions by narrowing rules | Model transition cost from object count before enabling |
| Mixed workloads in one bucket (thumbnails + originals) | Reads don’t drop with age; unpredictable patterns | Wrong lifecycle decisions | Split bucket/prefix rules; apply different classes | Partition by prefix or bucket by workload |
| Compliance / retention requirements | Audit policy violations | Regulatory exposure | Reconfigure policies, legal review | Encode retention rules in lifecycle configs |
| Unexpected restore expectations (using deeper Glacier) | User reports slow opens | UX degradation | Move back to instant classes | Require latency SLOs for storage decisions |
| Monitoring blind spots | No clear bytes-by-class or access metrics | Late detection of cost regressions | Add dashboards, alerts | Treat cost as a production metric with SLO-like review |

## 9. Critical evaluation

Strengths of Canva’s approach (as presented):

- **Data-driven:** they didn’t assume access patterns; they measured them.
- **Model-driven:** they mapped pricing mechanics to breakeven time and used object size as a primary lever.
- **Operationally elegant:** lifecycle policies minimized custom engineering.

Weaknesses / hidden assumptions to probe (questions a Staff/Principal should ask):

- **Are bucket access patterns homogeneous?** A single bucket may mix different object types; averages can lie.
- **How accurate is Storage Class Analysis for your scenario?** If reads are served by caches/CDNs, S3-level retrieval may under-represent user access.
- **What about request costs?** The blog centers on storage class and transition requests, but high request rates (LIST/GET) can dominate cost for small objects.
- **What about org-level governance?** The fastest way to lose savings is “one more team” creating a bucket with tiny hot objects and copying the same lifecycle policy.

Improvements you could add (general pattern):

- Automate a **bucket scoring system** that combines (size histogram, access by age, prefix segmentation, request volume) with guardrails.
- Canary migrations: apply rules to a subset of prefixes first, then expand.
- Build a cost review loop: monthly “top buckets by spend change” review with owners.

## 10. Interview angle (Staff / Principal)

### How to present this design in an interview

Frame it as a **cost-optimization system**:

- Start with the business problem: storage grows unbounded, cost must scale sublinearly.
- Define constraints: user latency, data durability, operational simplicity, governance.
- Show the model: per-object transition cost vs per-byte monthly savings.
- Show how you reduce risk: measure access patterns, pick safe buckets, use lifecycle rules, monitor.

### Follow-up questions (with model answers)

**Q1: Why can’t we just move everything to the cheapest storage class?**

A: Because cheapest storage often has expensive retrieval or restore latency. If you move hot data, retrieval charges can exceed storage savings, and slower restore breaks product latency requirements.

**Q2: What data do you need to decide whether Glacier IR makes sense?**

A: At minimum: object count, size distribution (not just average), bytes stored by age, retrieval volume by age, and a forecast of growth. Then compute net savings including transition and retrieval charges.

**Q3: Why is average object size such a big lever?**

A: Transition cost is per object, but storage savings are per GB. Bigger objects move more GB per transitioned object, so you get more monthly savings for the same one-time fee.

**Q4: How would you avoid a surprise bill from lifecycle transitions?**

A: Precompute transition request cost using inventory object counts, budget the one-time spend, canary the policy, and set alerts on lifecycle transition charges.

**Q5: What’s a common mistake teams make with IA classes?**

A: Ignoring minimum billable object size. If your bucket is dominated by tiny objects, you can pay for 128 KB per object even when data is 5–20 KB, which can make Standard cheaper.

**Q6: What would you monitor after migrating?**

A: Bytes-by-class over time, retrieval bytes and request counts by class, end-to-end user latency for reads, and total cost deltas (both storage and requests) versus forecast.

### Common mistakes

- Applying a lifecycle rule globally without bucket-level measurement.
- Using only average object size (missing a long tail of tiny objects).
- Optimizing storage $/GB while ignoring request/retrieval fees.
- Choosing a class with restore latency for user-facing reads.

## 11. Key insights & reusable patterns

- **Cost is a product of behavior.** Storage class optimization is really “match billing model to access pattern.”
- **Per-object overhead matters at scale.** Anything billed per 1,000 objects becomes huge at 10^11 objects.
- **Average size is a powerful proxy.** It compresses a complex distribution into a decision lever (but must be validated).
- **Use managed mechanisms (lifecycle) where possible.** Let the platform do bulk transitions.
- **Treat cost as an SLO.** Visibility + measurement is a prerequisite for safe optimization.

## 12. Common misconceptions

- “Glacier” always means slow restore. (Glacier IR is designed for instant access.)
- “If access drops after 15 days, everything older than 15 days is free to move.” (The long tail can still be meaningful, and retrieval fees can dominate.)
- “Average object size is enough.” (A bucket can have a bimodal distribution.)
- “Lifecycle policies are free.” (Transitions have per-object fees and can create bill spikes.)

## 13. Revision cheat sheet

- **Measure:** bytes stored and retrieval by object age per bucket.
- **Model:** one-time transition request cost  monthly net savings.
- **Watch for:** 128 KB minimum billed size; tiny-object buckets; steady old-data reads.
- **Decide:** pick buckets with cold access + big objects; set cutoff age.
- **Execute:** lifecycle transition rules.
- **Operate:** monitor bytes-by-class, retrieval charges, and total bill deltas.

## 14. Self-test questions

1) Why does object count matter more than total bytes for transition cost?

<details><summary>Answer</summary>
Transition fees are billed per transitioned object (e.g., $0.02 per 1,000 objects). Two buckets with the same object count have similar transition cost even if one is 100× larger in bytes. Savings, however, scale with bytes moved.
</details>

2) What’s the intuition behind “bigger average objects pay back faster”?

<details><summary>Answer</summary>
You pay the same transition fee per object, but bigger objects move more GB into the cheaper class per transitioned object, producing more monthly savings for the same one-time cost.
</details>

3) Why can Standard be cheaper than Standard-IA for small objects?

<details><summary>Answer</summary>
IA-like classes have a minimum billable size (128 KB in the source) and higher request/retrieval charges. If objects are very small (around 20 KB per the source), the billed amplification plus retrieval costs can exceed Standard’s higher storage price.
</details>

4) What two graphs from Storage Class Analysis are most useful for this decision?

<details><summary>Answer</summary>
Bytes stored by object age (to see where the data volume is) and retrieval rate by object age (to see how quickly data becomes cold). Together they tell you whether older data is a good candidate for cheaper classes.
</details>

5) What would make Glacier Flexible Retrieval a bad choice for user-generated designs?

<details><summary>Answer</summary>
It can require minutes-to-hours retrieval/restore time. If users expect to open old designs interactively, that delay breaks product latency requirements.
</details>

6) What is one operational guardrail you would add before enabling lifecycle transitions on a bucket?

<details><summary>Answer</summary>
Compute and approve the one-time transition cost from object count (inventory) and set alerts on transition charges, then canary the rule on a subset of objects/prefixes.
</details>

## ✅ Source coverage map

| Source section / point | What it says (1 line) | Where covered in this note |
|---|---|---|
| Intro | Canva runs production on AWS services (S3, ECS, RDS, DynamoDB) | 0, 1 |
| Intro | Scale: 100M+ MAU, 15B+ designs, 190 countries, 100 languages | 📰 intro + numbers |
| Intro | Curated library 75M stock assets; user-generated content dominates storage | 📰 intro |
| S3 overview | S3 is durable, has multiple storage classes | 📰 + 1 prerequisites |
| Storage footprint | 230+ PB total S3, 45 PB largest bucket | 📰 intro |
| Goal | Visibility + moving data to Glacier IR saved millions | 📰 + TL;DR |
| Figure 1 | Diagram of S3 storage classes | 3 + 7 table |
| Storage class choice | Templates/stock in Standard; UGC in Standard-IA historically | 📰 + 7 |
| Glacier Flexible Retrieval | Used for log archival/backups; minutes-hours retrieval | 📰 + 7 |
| Glacier IR launch | Introduced Nov 2021; instant retrieval + archive storage | 📰 |
| Understanding data | Needed breakdown of access patterns; had 30-day lifecycle to IA | 📰 + 2 |
| Storage Class Analysis tool | Enabled per-bucket; provides graphs | 📰 + 5.1 |
| Figure 2 | Standard bytes drop after 30 days; retrieval drops after 15 days | 📰 + 5.1 |
| Figure 3 | Standard-IA bytes reflect growth; retrieval flat across age buckets | 📰 + 5.1 |
| Figure 4 | 10% bytes Standard vs 90% IA; 60–70% accessed from Standard | 📰 + 5.1 |
| Pricing interpretation | Standard higher storage lower access; IA/Glacier lower storage higher access | 📰 + 2, 7 |
| Cost to transition | Transitions billed per request; Glacier IR $0.02/1,000 objects | 📰 + 5.2, 6.1 |
| Inventory size | Canva inventory has 300B+ objects; naive transition costs $6M+ | 📰 + 5.2 |
| One-time vs ongoing | Transition is one-time; savings ongoing, tied to bytes | 📰 + 5.3 |
| Breakeven logic | Breakeven months depends on average object size | 📰 + 5.3 |
| Figure 5 | Breakeven months plotted vs object size | 5.3 explanation |
| Figure 6 | X-axis starts at 128 KB minimum billed size; constant breakeven below 128 KB | 📰 + 5.4 |
| 20 KB crossover | Around 20 KB, Standard cheaper than IA/Glacier IR | 📰 + 5.4 |
| Targeting rule | Target buckets with avg object size ≥ 400 KB for ≤6 month ROI | 📰 + 5.3, 6 |
| Migration effort | Lifecycle policies migrated ~80B objects in ~2 days | 📰 + 5.5 |
| Post-migration state | ~130 PB of 230 PB in Glacier IR | 📰 + 6.3 |
| Savings | ~$300k/month ($3.6M/year) saved | 📰 + TL;DR + 6.3 |
| One-off spend | $1.6M+ to transition ~80B objects | 📰 + 6.1 |
| ROI | Positive ROI after a few months | 📰 + TL;DR |
| Key lesson | Understanding usage patterns is the real key | 📰 + Key insights |

## References

- AWS documentation: Amazon S3 storage classes: `https://docs.aws.amazon.com/AmazonS3/latest/userguide/storage-class-intro.html`
- AWS documentation: Managing your storage lifecycle: `https://docs.aws.amazon.com/AmazonS3/latest/userguide/object-lifecycle-mgmt.html`
- AWS documentation: Storage Class Analysis: `https://docs.aws.amazon.com/AmazonS3/latest/userguide/analytics-storage-class.html`
