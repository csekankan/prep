# Scaling Email Infrastructure for Medium Digest — Explained
> **Source:** [Scaling Email Infrastructure for Medium Digest (How we increased our email capacity by 3.8x)](https://medium.engineering/scaling-email-infrastructure-for-medium-digest-254223c883b8) · Medium Engineering · 2020-09-29
> **Concept:** 13-notifications
> **Related sources used:** none
> **Access notes:** direct fetches were blocked, so the text was read in a browser from the live page; images/charts not captured, diagrams recreated from text.
> **Reading time:** ~45 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

📄 From the source: Medium’s **daily digest** is a personalized email with recommended stories. Medium aims for it to arrive **between 8 a.m. and 9 a.m. in each user’s local time zone**, like a morning newspaper.
📄 From the source: Medium sends **millions** of digests per day, and digest generation is one of their heaviest periodic loads. When something in their email system bottlenecks, **digests are impacted first**.
📄 From the source: Their email infrastructure is built on **Amazon SQS**. It handled growth well, but by late 2019 they finally **hit a processing limit**. Over the following months they made a series of changes that increased digest capacity by **3.8×** (described as **282% more** digests/events than before, under their assumptions).

### Digest generation overview (the pipeline)

📄 From the source: To deliver at 8 a.m. local time, they **trigger digest generation 6 hours before** the scheduled send time for users in a time zone. Example: for Pacific Time, they start at **2 a.m. Pacific**.
📄 From the source: They decide which time zone to process **every 10 minutes**, not hourly, for two reasons:
- 📄 From the source: Time zones aren’t all 1 hour apart.
- 📄 From the source: They **randomly divide users in each time zone into six 10-minute buckets**. Each 10-minute bucket is processed separately so any failure affects fewer users.
📄 From the source: Every 10 minutes a **Jenkins** job triggers an upstream **shard event**, which fans out into **256 downstream shard events**. Each downstream shard event:
- iterates through a shard of the **user email table** for the current **time zone bucket**
- emits a **digest generation event** for each user in that shard
📄 From the source: A **generation event** does the heavy work of looking up information needed to build a digest (including personalized recommendations from **Rex**, Medium’s recommendation service used by digests).
📄 From the source: When an email is generated, it is passed to **SendGrid** (their email delivery provider) via a **send event**; SendGrid then delivers it.
📄 From the source: Initially, **all digest events were processed by a single queue**, separate from other email events, so digest work wouldn’t block other email processing.

### The problem: digests hit the processing limit

📄 From the source: In Sep–Oct 2019, digest delivery time started getting delayed and got worse daily. They found the digest queue was approaching its processing limit.
📄 From the source: The queue’s maximum processing rate was **500 events/second**. Normally there was downtime during time zones with fewer Medium users, when the queue ran below that max rate. As volume grew, the downtime disappeared.
📄 From the source: Once daily incoming event volume exceeds the daily max the queue can process, the queue becomes permanently backed up because “we add more events than we can process every day.”
📄 From the source: The “obvious” fix is increasing processing rate, but because of digest scale that would require significantly increasing resources for underlying services, which is costly. They wanted to optimize before paying for large scale-ups.

### Improvement 1: separate send events into their own queue

📄 From the source: With one queue for all digest events, when the queue backed up, a generated digest couldn’t be handed to SendGrid right away: the send event would go “to the back of the queue.” (They note SQS doesn’t guarantee FIFO, but it processes roughly in insertion order.)
📄 From the source: They put **send events on their own queue**. Send events are fast compared to most other email events, so this queue is unlikely to back up; generated emails can be handed to SendGrid without further delay.
📄 From the source: This gave “breathing room” because ~**20%** of events on the original queue were send events.
📄 From the source: But it was a Band-Aid: after user growth in early 2020, they hit the limit again by **June 2020**.

### Improvement 2: reduce how many generation events exist (active users only)

📄 From the source: Email deliverability best practice is to “sunset” inactive recipients: only send emails to users active recently. Medium sends digests only to users who **opened an email or visited Medium in the last 45 days**.
📄 From the source: Previously, they evaluated “sunsetting” inside the generation event. That meant they processed one generation event for **every user who ever signed up**, even though most were no-ops.
📄 From the source: They only sent digests to about **1/4** of all users they attempted generating for. The other **3/4** still consumed queue capacity because the queue was rate-limited in events/sec.
📄 From the source: Even if events are no-ops and finish fast, the rate limit still forces waiting. Example they give: if a batch finishes in the first **100 ms**, the worker may still wait a full **1 second** before the next batch because the limiter is per-second events.
📄 From the source: They added a `lastActiveAt` field to the user email table and updated it when the user becomes active. Then when selecting users for digest generation, they query **only users active in the last 45 days**.
📄 From the source: They put this behind a flag and started ramping up the percent of events processed using the new strategy.

### New bottleneck: Rex errors due to bursty traffic

📄 From the source: As they ramped to **50%**, they saw a significant increase in errors from **Rex** (the recommendations service digests rely on).
📄 From the source: The request pattern from their offline-processing service to Rex became **bursty**, with short peaks every **10 minutes**, causing Rex to **thrash** as it scaled up and down within each interval.
📄 From the source: The surprising reason: the old no-op generation events for sunsetted users acted like a buffer that smoothed traffic. With active-only generation, every generation event made a real request to Rex, and Rex struggled with the spiky pattern.

### Improvement 3: spread generation events across the 10-minute interval

📄 From the source: They spread generation events so Rex traffic became more even (reducing autoscaling thrash).
📄 From the source: They used two changes:

1) **Randomized delays**:
- 📄 From the source: SQS lets each event be delayed up to **15 minutes**.
- 📄 From the source: In the shard event handler, for each user, they emitted a generation event with a randomized delay within the **next 10 minutes** (naively assuming shard events are processed every 10 minutes).
2) **Process shard events promptly by isolating them**:
- 📄 From the source: Random delays alone didn’t smooth traffic enough because shard events weren’t processed exactly every 10 minutes; when the queue was backed up, shard events were processed “in bunches.”
- 📄 From the source: They separated shard events into a **dedicated queue**, so shard events were processed promptly, which made the arrival of generation events steadier over time.

### Improvement 4: help Rex scale and reduce peak rate

📄 From the source: Even after smoothing, they still saw Rex errors when moving between time zones with few users to neighboring time zones with many users: traffic still jumps from “almost no generation events” to “maximum rate.”
📄 From the source: Without the no-op buffer, they were sending Rex more requests/sec; they were effectively **tripling** the number of requests to Rex, and Rex couldn’t scale up fast enough.
📄 From the source: To alleviate this:
- they lowered the max processing rate from **500 → 250** (because they no longer had to process at 500 after reducing events)
- they gave Rex more resources and tuned auto-scaling configuration to handle the new request pattern

### Result: healthy again (and +3.8× headroom)

📄 From the source: With these changes, they fully ramped to generating digests for active users only and reduced generation events by **70%**.
📄 From the source: Even then, about **22.5%** of generation events are still no-ops (likely because email settings were off or accounts were deleted/suspended).
📄 From the source: Comparing the send volume when they hit the limit vs the projected maximum under the improved infrastructure (assuming **22.5%** no-op continues), they can now process **282% more events** than before (≈ **3.8×**). They don’t expect to hit the limit again for at least “another few years.”

### Takeaways and future work

📄 From the source: Key lessons:
- **Separation of concerns with queues**: split queues when there is a concrete need, but avoid overengineering.
- **Predictable, even traffic** makes autoscaling dependencies easier; also, predictability of when events arrive helps decide how to reshape traffic.
- **Scaling dependencies can be tricky**, especially when you don’t own the service (they didn’t own Rex). Working directly with the owning team was the best way to scale it safely.
📄 From the source: Future considerations:
- Optimize remaining **22.5%** no-ops by storing email settings and user status directly on the user email table.
- If limits are hit again, raise processing rate back to **500** (or higher), ensuring Rex can handle it.
- Improve digest-to-Rex stability: avoid sudden jumps by gradually ramping rate (e.g., **10 → 20 → 40 → 80 → … → 500** over minutes), or make digest requests **safely retryable** (idempotent) so failures can be retried without breaking correctness.

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| Medium digest | Daily personalized email containing recommended stories, intended for 8–9 a.m. local delivery. |
| Digest generation | The backend pipeline that computes which stories to include and produces an email payload. |
| Time zone bucket | One of six randomized 10-minute slices per time zone used to spread work and reduce blast radius on failures. |
| Jenkins job | Scheduler job that triggers the upstream shard event every 10 minutes. |
| Shard event | Periodic event that starts digest generation for one time zone bucket. |
| Downstream shard event | One of **256** shard tasks that scans part of the user email table and emits per-user generation events. |
| User email table | The data source the pipeline iterates over to find users to generate digests for. |
| Generation event | Per-user work item that gathers data (including recommendations) and builds a digest. |
| Send event | Work item that hands a generated email off to SendGrid for delivery. |
| SendGrid | Third-party email delivery service used by Medium to actually deliver email to inboxes. |
| Amazon SQS | Managed message queue used to enqueue and process digest-related work items. |
| Single queue (initial design) | Design where shard/generation/send digest events were all processed from one digest queue. |
| Processing rate / throughput | How many events per second workers will process from a queue; Medium had a cap of **500 events/sec** (later **250**). |
| Rate limiting by events/sec | Limiting dispatch by count of events per second, not by CPU time; even cheap no-ops consume quota. |
| Backlog / backed up queue | When event arrival rate exceeds processing, messages accumulate and delivery becomes delayed. |
| No-op generation event | A generation event that quickly decides not to send (inactive user, settings off, etc.) and does little work. |
| Sunset (inactive recipient) | Deliverability practice: stop emailing users who have been inactive recently. |
| 45 days | Medium’s active window: send digest only if user opened an email or visited Medium in the last 45 days. |
| `lastActiveAt` | Field added to the user email table to record when a user was last active, enabling pre-filtering at query time. |
| Feature flag / ramp | Deploying a change behind a switch and gradually increasing the percentage of traffic it affects (they mention a **50%** ramp point). |
| Rex | Medium’s recommendations service used to personalize which stories appear in the digest. |
| Bursty traffic | Request pattern with spikes (here, peaks every 10 minutes) that can overload or destabilize dependencies. |
| Autoscaling thrash | When a service rapidly scales up and down due to spiky load, often causing instability and errors. |
| Dedicated queue for shard events | Separate shard events so they are processed promptly and generation-event production becomes predictable. |
| Gradual ramping of throughput | Increasing allowed processing rate in steps (10→20→40→…→500) to let dependencies scale smoothly. |
| Safe retries / idempotency | Designing operations so repeating them (after timeouts/failures) doesn’t cause duplicates or corruption. |

## TL;DR (5 bullets max)

- **Medium hit a hard cap of 500 digest events/sec**, causing growing backlogs and late digests as volume increased.
- **Splitting send events into their own queue** removed ~**20%** of work from the main digest queue and reduced latency to SendGrid.
- **Pre-filtering to active users only (45 days)** cut generation-event volume by **70%**, but removed “no-op buffering” and made Rex traffic spiky.
- **Random SQS delays + a dedicated shard-events queue** smoothed generation across each **10-minute** window, reducing Rex autoscaling thrash.
- Net result: **282% more capacity (~3.8×)** under the improved design (still with **22.5%** no-ops), plus future work on gradual ramping and safe retries.

## 1. Prerequisites — concepts you need first

### 1.1 Queue throughput vs backlog (why “500 events/sec” is a cliff)

**What it is:** A queue consumer has a max sustainable processing rate \( \mu \) (events/sec) while producers add work at rate \( \lambda \). If \( \lambda > \mu \), backlog grows without bound.  
**Why it matters here:** 📄 From the source: the digest queue was capped at **500 events/sec**.  
**How it works (worked example):** 💭 If capacity is \(500 \times 86400 = 43.2\)M events/day but arrivals are 44.0M/day, backlog grows by 0.8M/day and lateness worsens daily.

### 1.2 Rate limiting by events/sec (why no-ops still hurt)

**What it is:** A limiter that says “process at most N events each second,” regardless of how cheap each event is.  
**Why it matters here:** 📄 From the source: even no-ops consume capacity under an events/sec limiter.  
**How it works (worked example):** If limited to 100 events/sec, 100 no-ops that finish in 100 ms can still force ~900 ms waiting before pulling the next batch.

### 1.3 Fan-out + sharded scans (why “256 downstream shard events” exists)

**What it is:** One scheduled trigger fans out into parallel tasks; each scans a shard of the user email table and emits per-user generation work.  
**Why it matters here:** 📄 From the source: they fan out into **256** downstream shard events, enabling parallel scans and controllable generation emission.
**How it works (worked example):** 💭 Suppose a time-zone bucket has 128,000 eligible users. With 256 downstream shard events, each scans ~500 users. If shard handlers emit each user’s generation event with random delay over 600 seconds, expected visibility is \(\approx 128000/600 \approx 213\) generation events/sec spread across the interval, instead of a spike at the bucket boundary.

### 1.4 SQS delayed messages (basic idea)

**What it is:** 📄 From the source: SQS can delay each event up to **15 minutes**, controlling when it becomes visible.  
**Why it matters here:** They used random delays to spread generation events across a **10-minute** window.  
**How it works (worked example):** Emit each generation event with delay uniformly in \([0, 600]\) seconds to reduce spikes at the top of the interval.

### 1.5 Autoscaling lag + thrash (why Rex failed)

**What it is:** Autoscaling reacts to load signals, but adding capacity takes time; spikes can produce errors before scale-out completes.  
**Why it matters here:** 📄 From the source: Rex thrashed scaling up/down due to 10-minute spikes after removing no-op buffering.  
**How it works (worked example):** 💭 If scaling takes 2 minutes but spikes last 30 seconds, the system oscillates; smoothing makes QPS more predictable.

### 1.6 Idempotency for safe retries (future work)

**What it is:** Repeating an operation yields the same final state (e.g., upsert by a deterministic key).  
**Why it matters here:** 📄 From the source: they suggest allowing digest requests to be retried safely.  
**How it works (worked example):** Use `digest:{userId}:{date}` as an idempotency key and store generation/sent state against it so retries don’t double-send.

## 2. The problem

- **Context & requirements**
  - 📄 From the source: The digest should arrive **8–9 a.m. local time**.
  - 📄 From the source: Scale is “millions of digests every day.”
  - 🧠 Engineering knowledge: The system must handle periodic, clock-aligned load while keeping tail latency low (late digests are user-visible).

- **Previous architecture**
  - 📄 From the source: A Jenkins scheduler triggers digest generation every **10 minutes**.
  - 📄 From the source: One upstream shard event fans out into **256** downstream shard events; they scan the user email table shard for the current time zone bucket and emit per-user generation events.
  - 📄 From the source: Generation events do heavy work and (after generation) a send event hands off to SendGrid.
  - 📄 From the source: All digest events (shard, generation, send) were processed on a **single digest queue** (separate from other email queues).

- **Why it broke**
  - 📄 From the source: The digest queue hit a processing cap of **500 events/sec**; “downtime” disappeared, and eventually the system was producing more events/day than it could process/day.
  - 📄 From the source: Increasing throughput was expensive because upstream services (especially Rex) would also need more capacity.

- **Why a new design was necessary**
  - 📄 From the source: If backlog grows, digests become late, and because it’s daily/clock-aligned, the queue can stay “backed up forever.”
  - 🧠 Engineering knowledge: With periodic workloads, you need both enough peak throughput and enough predictability/smoothing so dependencies can autoscale without instability.
## 3. The solution at a glance
```mermaid
flowchart LR
  J["Jenkins (every 10 min)"] --> U["Upstream shard event"]
  U -->|fan-out 256| D["Downstream shard events (256)"]

  subgraph Q1["Digest system queues"]
    QS["Shard queue (dedicated)"]
    QG["Generation queue"]
    QSend["Send queue (dedicated)"]
  end

  D --> QS
  QS --> H["ShardEventHandler"]
  H -->|"emit generation events\nwith random delay (0-10 min)"| QG

  QG --> G["Generation worker"]
  G --> Rex["Rex (recommendations service)"]
  G -->|"email payload"| QSend

  QSend --> S["Send worker"]
  S --> SG["SendGrid"]
```

📄 From the source: The final shape of the fix is “separation + smoothing”: split **send events** and **shard events** into dedicated queues, then use **random delays** for generation messages so Rex sees a steadier request stream, while also lowering the max processing rate (**500 → 250**) and coordinating with the Recommendations team to scale Rex.

## 4. How it works — step by step (one running example)
We’ll trace one user’s digest from schedule → send, focusing on where load shaping happens.
💭 Assumption / hypothetical: User “Asha” lives in **Pacific time** and is eligible (active within 45 days and digest setting on). Today’s digest date is 2020-10-01.
### Step-by-step flow

1. 📄 From the source: At **02:00 Pacific** (6 hours before the 08:00 send window), the system begins generating digests for the Pacific time zone.
2. 📄 From the source: The scheduler checks **every 10 minutes**. Asha’s time zone is split into **six 10-minute buckets**; assume Asha falls into the bucket covering **02:10–02:20**.
3. 📄 From the source: At 02:10, Jenkins emits one **upstream shard event**, which fans out into **256 downstream shard events**.
4. 📄 From the source: Each downstream shard event scans its shard of the user email table for users in the current time zone bucket **and** (after the improvement) filters by `lastActiveAt` within **45 days**.
5. 📄 From the source: The downstream shard event that “owns” Asha emits a **generation event** for her.
6. 📄 From the source: To avoid 10-minute spikes, the shard handler assigns a random delay to Asha’s generation event, uniformly distributed in the next **10 minutes** (e.g., +7m23s).
7. 📄 From the source: A generation worker picks up Asha’s generation event when it becomes visible, then calls **Rex** to fetch personalized story recommendations.
8. 📄 From the source: After generating the email payload, it emits a **send event** into the dedicated send queue.
9. 📄 From the source: A send worker quickly hands the payload to **SendGrid**, which performs actual delivery.

### Sequence diagram (what calls what)

```mermaid
sequenceDiagram
  participant J as Jenkins scheduler
  participant SQ as Shard queue
  participant SH as ShardEventHandler
  participant GQ as Generation queue
  participant GW as Generation worker
  participant RX as Rex service
  participant SendQ as Send queue
  participant SW as Send worker
  participant SG as SendGrid

  J->>SQ: Enqueue shard event (every 10 min)
  SQ->>SH: Deliver shard event
  SH->>SH: Fan-out 256 downstream shard events
  SH->>GQ: Enqueue generation event with random delay (0-10 min)
  GQ->>GW: Deliver generation event when visible
  GW->>RX: Fetch personalized stories
  RX-->>GW: Recommendations response
  GW->>SendQ: Enqueue send event with email payload
  SendQ->>SW: Deliver send event
  SW->>SG: Submit email for delivery
  SG-->>SW: Accepted
```
## 5. Deep dive — internals
### 5.1 Time-zone scheduling + 10-minute bucketing

In simple terms: Medium turns “deliver at 8 a.m. local time” into a rolling, time-zone-based batch job, chopped into **10-minute buckets** to spread risk and load.

📄 From the source: They start digest generation **6 hours** before the intended send time for a time zone (Pacific: **2 a.m.**).

📄 From the source: They check which time zone bucket to process **every 10 minutes** and randomize users into **six** 10-minute buckets per time zone.

Why this is a smart reliability move (even before performance):
- 🧠 Engineering knowledge: If a bucket fails to start, you lose only that bucket’s digests, not the whole time zone. Smaller batches reduce blast radius.
- 🧠 Engineering knowledge: Buckets also create natural “control points” for traffic shaping. If every bucket starts by emitting messages, you can shape when those messages become visible.

Worked example: bucket selection
- 💭 Assumption / hypothetical: A time zone has 600,000 eligible users for that day.
- With 6 buckets, each bucket averages 100,000 users (randomly distributed).
- If bucket 4 fails, you lose ~1/6 of that time zone rather than all of it.

### 5.2 Shard events and the 256-way fan-out

In simple terms: They parallelize scanning the user email table by slicing it into 256 shards, then having each shard emit per-user generation tasks.

📄 From the source: Every 10 minutes, Jenkins triggers an upstream shard event that fans out into **256 downstream shard events**.

One way to visualize what “downstream shard event” does:

```text
DownstreamShardEvent(timezone_bucket=X, shardId=42):
  for user in UserEmailTable.shard(42).where(timezone_bucket=X):
      emit GenerationEvent(userId)
```

🧠 Engineering knowledge: This is “map” in MapReduce terms. The expensive part (generation + Rex calls) becomes the per-user tasks; the shard scan is mostly I/O and serialization.

### 5.3 Event types and why “send events” needed their own queue

In simple terms: The pipeline had mixed “slow/heavy” and “fast” events in one queue, so backlog in heavy work also delayed the fast work (sending).

📄 From the source: When everything shared one digest queue, a send event for a ready-to-send email would be stuck behind many other digest events during backlog. Even though SQS isn’t FIFO, it’s “roughly ordered,” so latency still inflates badly.

📄 From the source: Splitting send events into their own queue helped because send events are fast; this queue is unlikely to back up.

Key number:
- 📄 From the source: ~**20%** of events were send events, so moving them out created immediate headroom on the main digest queue.

Tradeoff:
- 🧠 Engineering knowledge: Multiple queues add operational overhead (metrics, alarms, tuning). But separating by latency sensitivity (send vs generate) is usually worth it once there’s evidence of harm.

Visual (queue coupling before vs after):

```text
BEFORE (single digest queue)
  [shard events] + [generation events] + [send events]
                     all wait behind each other

AFTER (split send queue)
  [shard + generation queue] ----> produces ----> [send queue] ----> SendGrid
     (can be backed up)                  (fast, stays mostly empty)
```

### 5.4 Active-user filtering with `lastActiveAt` (removing no-op load)

In simple terms: They moved the “should we even try?” decision earlier — from inside generation to the shard scan query — so they stop generating work for ineligible users.

📄 From the source: Medium only sends digests to users active within **45 days** (opened email or visited Medium).

📄 From the source: Previously, they created one generation event per signed-up user, but only ~**1/4** became actual send events.

📄 From the source: They added `lastActiveAt` to the user email table and query only users active in the last 45 days when emitting generation events.

Why the queue limit made this critical:
- 📄 From the source: Events are rate limited by count per second. No-ops still burn the budget.
- 🧠 Engineering knowledge: A system can be “throughput bound” by an artificial limiter even if CPU is fine.

Worked example: event-count savings (no Medium numbers invented)
- Let total users be \(U\). Previously: ~\(U\) generation events were created.
- From the source, sends were \(\approx U/4\). So 3/4 were no-ops.
- After filtering, generation-event creation becomes closer to “active users,” so the queue’s event budget is spent on real work.

### 5.5 Why Rex got worse when the queue got “more efficient”

In simple terms: Removing no-ops increased the fraction of generation events that make real calls to Rex, turning a smoothed workload into sharp spikes.

📄 From the source: At **50% ramp**, Rex errors rose significantly because digest-to-Rex traffic became more bursty with peaks every **10 minutes**, causing Rex to thrash scaling up and down in each interval.

📄 From the source: No-op events used to buffer and smooth the request pattern. When those were removed, “every generation event resulted in an actual request to Rex.”
🧠 Engineering knowledge: This is a classic “hidden coupling” failure:
- optimizing one subsystem changes downstream load shape
- autoscaling systems are sensitive to variance, not just average rate

Worked example (why no-ops “smoothed” Rex):
- 📄 From the source: Previously, only about **1/4** of generation events became send events.
- 💭 Assumption / hypothetical: Suppose in a 10-minute bucket you process 40,000 generation events.
  - Old world: only ~10,000 (1/4) actually call Rex; the other ~30,000 are no-ops that still consume queue slots and time, spreading Rex calls out.
  - Active-only world: a much larger fraction of those 40,000 events now call Rex, so Rex sees a sharper burst unless you add explicit smoothing.

Visual (10-minute spikes vs smoothed traffic):
```text
Time (minutes):   0    2    4    6    8   10
Before (spiky):  ######           ######
After (smooth):  ## ## ## ## ## ## ## ## ##
                 (more even Rex QPS)
```

### 5.6 Smoothing within each 10-minute interval (random delays)

In simple terms: They keep the same total work per 10 minutes, but distribute it evenly across those 10 minutes so Rex sees a steadier stream.

📄 From the source: SQS supports delaying each event up to **15 minutes**. They used that to assign a random delay within the next **10 minutes** for each generation event.

The core idea (re-stated as pseudocode from the source):
```text
Function ShardEventHandler:
  For each user in shard:
    emit generation event with randomized delay within the next ten minutes
```

🧠 Engineering knowledge: Random delay is a form of “jitter.” It reduces synchronized spikes (thundering herds) by decorrelating when many workers hit a dependency.

Worked example: expected smoothing
- 💭 Assumption / hypothetical: Suppose 60,000 generation events must run in a 10-minute window.
- If emitted with random delay in 0–600 seconds, expected arrival rate is ~100 events/sec, rather than a burst at t=0.
- The variance shrinks as the number of events grows (law of large numbers), making downstream QPS steadier.

### 5.7 Why random delays alone didn’t work (shard events weren’t prompt)

In simple terms: Random delays assumed shard events were processed every 10 minutes; but during backlog, shard events were processed in bunches, so “randomized within 10 minutes” became “randomized within the same late clump.”

📄 From the source: They deployed random delays and still saw uneven patterns because shard events get processed “in bunches when the queue is backed up.”

📄 From the source: The fix was to separate shard events into their own queue so they can be processed promptly.

This is the key mechanism: make “producer timing” predictable.
- 🧠 Engineering knowledge: If you want a predictable stream, you must first ensure the producer itself isn’t batched by backlog. Isolating shard events removes them from interference by heavy generation work.

Worked example (how bunching defeats “random within 10 minutes”):
- 💭 Assumption / hypothetical: Jenkins schedules shard events at 02:00, 02:10, 02:20.
- But the single digest queue is backed up, so all three shard events are actually processed at ~02:45 in one clump.
- Each shard event then emits generation messages “randomly in the next 10 minutes,” so all the delayed generation becomes visible in ~02:45–02:55 — still a burst.
```text
Scheduled shard times:  02:00   02:10   02:20
Actual processing time: 02:45   02:45   02:45   (bunched)
Gen visibility window:  02:45–02:55      (still clustered)
Fix: dedicate shard queue so shard events run at 02:00/02:10/02:20 as intended
```

### 5.8 Rex scaling: lowering peak rate and coordinating with the owning team

In simple terms: Even with smoothing, there are still step-changes across time zones; Rex needed both more capacity and gentler ramps.

📄 From the source: They still saw errors when moving between time zones with few users and neighboring time zones with many users. Without no-op buffering, they were sending Rex a higher number of requests/sec.

📄 From the source: They were “effectively tripling” requests to Rex, and Rex couldn’t scale up fast enough.

📄 From the source: They lowered the max processing rate from **500 → 250** and gave Rex more resources / tuned autoscaling.

📄 From the source: Importantly, they didn’t own Rex. Their attempts to scale it themselves didn’t go well because they weren’t familiar with it. They worked closely with the Recommendations team, which helped them scale Rex safely.

🧠 Engineering knowledge: Ownership boundaries matter in incident response:
- oncall visibility, dashboards, and scaling levers differ across services
- the fastest path is often “add context and partner with the owning team,” not blind tuning
Visual (step change vs gradual ramp, matching their future idea):
```text
Rex load (QPS)
Step:        |          _________500
             |_________|
Time:        t0        t0+1m
Gradual ramp: t0 10 -> 20 -> 40 -> 80 -> ... -> 500 (over a few minutes)
```

Worked example (why ramping helps autoscaling lag):
- 💭 Assumption / hypothetical: If Rex takes ~2 minutes to add enough capacity, then jumping from “almost none” to a high rate in 1 minute can produce errors.
- 📄 From the source: A gentler ramp (e.g., **10 → 20 → 40 → 80 → … → 500**) gives Rex time to scale up between steps, reducing thrash and errors at time-zone boundaries.

## 6. Scaling & performance math

This section uses only numbers from the blog plus clearly labeled math.

### 6.1 The “permanent backlog” condition

📄 From the source: The digest queue had a max processing rate of **500 events/sec**.
🧠 Engineering knowledge: Over a day, the total processable events is bounded by:
\[
500 \text{ events/sec} \times 86400 \text{ sec/day} = 43.2 \text{ million events/day}
\]
If daily arrivals exceed daily capacity, backlog grows forever:
\[
\text{Backlog}(d+1) = \text{Backlog}(d) + (\text{arrivals/day} - \text{capacity/day})
\]
📄 From the source: This matches their observation: by end of Oct 2019 they went beyond the limit and the queue would stay backed up because “we add more events than we can process every day.”

### 6.2 Why reducing event count beats increasing throughput

📄 From the source: Raising throughput would require scaling underlying services, which is costly.
🧠 Engineering knowledge: If you can reduce events/sec needed by eliminating no-ops and moving fast work elsewhere, you can often stay under the same cap while keeping dependencies stable.

In Medium’s changes, the big levers were:
- 📄 From the source: Move ~**20%** send events to a separate queue.
- 📄 From the source: Reduce generation events by **70%** by filtering to active users.
These reduce required capacity without increasing the 500 cap (and they even lowered it later).

### 6.3 Reconciling “282% more” and “3.8×”

📄 From the source: They report they can process **282% more events than before** under the improved system (projected max vs when they hit the limit), assuming **22.5%** of generation events remain no-op.

🧠 Engineering knowledge: “282% more” means:
\[
\text{new} = \text{old} \times (1 + 2.82) = 3.82 \times \text{old}
\]
Rounded, that is **~3.8×**, matching the subtitle.

### 6.4 Why they lowered max rate from 500 to 250

📄 From the source: They lowered the max processing rate from **500 → 250** because they no longer had to process at 500 after reducing events.

🧠 Engineering knowledge: Lowering throughput can be a stability move:
- it reduces peak load on dependencies like Rex
- it may increase queue latency, but if event count is down enough, end-to-end latency still improves

💭 Assumption / hypothetical: If you cut event count by 70%, you can often cut rate as well and still finish before deadlines.

## 7. Design decisions & alternatives

### 7.1 Why split queues (send vs generation vs shard)

📄 From the source: Splitting send events gave immediate relief and improved latency to SendGrid. Splitting shard events made event arrival predictable and enabled effective smoothing.

Comparison table:

| Option | Pros | Cons | When to choose |
|---|---|---|---|
| Single digest queue | Simple ops surface | Backlog in heavy work delays fast work, producers get batched, harder traffic shaping | Early stages; low volume; stable dependencies |
| Split send queue (their change) | Removes latency coupling, reduces main-queue load (~20%) | More queues to monitor | When send latency matters and send work is distinct/fast |
| Split shard queue (their change) | Producers stay prompt even if generation backs up; smoothing works | More moving parts; requires careful sequencing | When you need predictable event arrival timing |

### 7.2 Alternative traffic shaping techniques (beyond random delay)

🧠 Engineering knowledge: Random delay is simple and robust, but there are other approaches:

| Technique | How it works | Tradeoffs |
|---|---|---|
| Deterministic pacing | Emit events at a fixed rate (token bucket / leaky bucket) | More code/state, but tighter control than pure randomness |
| Central scheduler | Store per-user schedule and dispatch continuously | Strong control but complex; risk of single bottleneck |
| Work stealing + dynamic shards | Adjust shard sizes based on backlog | Helps utilization but doesn’t inherently smooth dependency QPS |
| Backpressure from Rex | Stop or slow generation when Rex errors climb | Protects Rex but can delay digests if not managed carefully |

📄 From the source: Their future consideration “gradual ramp 10→20→…→500” is essentially deterministic pacing applied to throughput.

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| Queue backlog grows daily (arrivals > capacity) | Queue depth rising day over day; increasing digest lateness | Digests arrive late; backlog may never clear | Reduce events; split queues; temporarily raise processing rate | Capacity modeling; alarms on slope (not just absolute depth) |
| Shard events processed in bunches | Burst of generation enqueue; uneven Rex traffic | Rex errors; digest delays | Isolate shard queue (as Medium did) | Separate producers; prioritize scheduling events |
| Rex autoscaling thrash | Error rate spikes at 10-min peaks; oscillating instance counts | Missing/failed digest personalization, generation failures | Smooth traffic; lower processing rate; scale Rex with owning team | Load tests with realistic periodic patterns; ramp gradually |
| Time-zone boundary jump (low → high) | Errors during boundary windows | Short periods of elevated failures | Gradual ramp of throughput; pre-scale Rex | Predictive scaling; “warm-up” before big zones |
| Duplicate generation due to retries | Two digests for same user/day (worst case) | User annoyance; deliverability harm | Deduplicate by idempotency keys; store generation state | Design idempotent generation + send; exactly-once not required if idempotent |
| Send queue backs up | Send latency increases; digests generated but not delivered | Late digests | Scale send workers; check SendGrid API limits | Separate queue + fast processing; rate limit SendGrid calls |

📄 From the source: Medium also highlights organizational operations: when you don’t own a dependency (Rex), scaling it safely requires collaboration with the owning team and shared context during ramp-up.

## 9. Critical evaluation

- **Strengths**
  - 📄 From the source: They used concrete levers (queue splitting, event-count reduction, smoothing) instead of only “scale everything.”
  - 🧠 Engineering knowledge: The approach addresses both throughput and load shape, which is often the real issue for autoscaling services.

- **Weaknesses / hidden assumptions**
  - 📄 From the source: Their capacity projection assumes **22.5%** no-op continues; if that changes (e.g., settings schema changes), capacity changes.
  - 🧠 Engineering knowledge: Random delay produces a distribution, not a guarantee. If shard events are late (or clocks drift), you can still see clusters.
  - 🧠 Engineering knowledge: Time-zone boundary step changes remain; smoothing within 10 minutes doesn’t eliminate inter-zone jumps.

- **Potential improvements (aligned with their future work)**
  - 📄 From the source: Record email settings and user status on the user email table to remove remaining **22.5%** no-ops.
  - 📄 From the source: Gradually ramp throughput **10 → 20 → 40 → … → 500** to avoid sudden spikes.
  - 🧠 Engineering knowledge: Add explicit idempotency keys and a digest “state machine” so retries are safe and observable (Generated, Sent, Skipped, Failed).

## 10. Interview angle (Staff / Principal)

### How to present this design in an interview

Explain it as: “We had a periodic notification system with a hard throughput cap and an unstable dependency. We improved it by (1) separating queues by latency sensitivity, (2) reducing wasted work upstream, and (3) shaping load to match autoscaling dynamics — while coordinating across team boundaries.”

### Follow-up questions (with answers)

1) **Why did splitting the send queue help if SQS isn’t FIFO?**
<details><summary>Answer</summary>
📄 From the source: Even though SQS isn’t FIFO, it processes roughly in insertion order, so backlog still delays later messages. Splitting send events isolates them from generation backlog, so generated digests can be handed to SendGrid quickly.
</details>
2) **Why can removing no-ops make reliability worse?**
<details><summary>Answer</summary>
📄 From the source: No-op events had been smoothing digest-to-Rex traffic. After filtering to active users, almost every generation event produced a Rex request, creating 10-minute spikes and autoscaling thrash. Efficiency changes can alter load shape, not just average load.
</details>

3) **Why did they need a dedicated shard queue in addition to random delays?**
<details><summary>Answer</summary>
📄 From the source: Random delay assumed shard batches were produced on schedule. When shard events were processed in bunches due to backlog, the “random within 10 minutes” delays still produced clumps. Dedicated shard queue made shard processing prompt and event arrival predictable.
</details>

4) **How would you implement “safe retries” for digest generation?**
<details><summary>Answer</summary>
🧠 Engineering knowledge: Use an idempotency key like `userId + digestDate`. Store generation output under that key and ensure send is either deduplicated or guarded by a “sent” flag. Then retries can safely re-run generation and at-most-once sending is enforced by the state record.
</details>

### Common mistakes to call out

- Treating throughput as the only issue and ignoring load shape (variance) and autoscaling lag.
- Not separating producer scheduling from consumer backlog (smoothing won’t work if the producer is clumped).
- Optimizing without coordinating with dependency owners (especially for services like Rex).

## 11. Key insights & reusable patterns

- **Separate by latency sensitivity**: fast “handoff” events should not sit behind heavy computation in the same queue.
- **Move eligibility checks upstream**: filter at data selection time (scan/query) rather than in per-user work items.
- **Stabilize the producer before smoothing**: if the thing creating work is delayed/clumped, downstream smoothing features won’t help.
- **Design for downstream autoscaling dynamics**: reduce burstiness with jitter/delays and gradual ramping.
- **Cross-team dependencies require cross-team execution**: scaling a service you don’t own is as much communication as engineering.

## 12. Common misconceptions

- **Misconception:** “No-op work is free.”  
  **Reality:** 📄 From the source: With event-per-second limits, no-ops consume capacity even if they finish in 100 ms.

- **Misconception:** “Random delay always smooths traffic.”  
  **Reality:** 📄 From the source: If shard events are processed in bunches, delays are applied to a clump and traffic remains uneven.

- **Misconception:** “If average QPS is fine, autoscaling will handle spikes.”  
  **Reality:** 📄 From the source: Rex thrashed scaling up/down within 10-minute intervals; spikes can dominate behavior.

## 13. Revision cheat sheet

- **Goal:** Deliver digest at **8–9 a.m. local time** at “millions/day” scale without late backlogs.
- **Schedule:** Start per time zone **6 hours early**; check every **10 minutes**; users split into **six 10-minute buckets**.
- **Work graph:** Jenkins → upstream shard event → **256** downstream shard events → per-user generation → send to SendGrid.
- **Limit hit:** Digest queue max **500 events/sec**; backlog became permanent by Oct 2019.
- **Fixes:**
  - Split **send events** to their own queue (removed ~**20%** from main queue).
  - Filter to active users only (**45 days**) using `lastActiveAt` (cut generation events by **70%**).
  - Smooth generation: random SQS delays (0–10 min) + dedicated **shard queue** (prompt production).
  - Protect Rex: lower max rate **500 → 250** and scale Rex with owning team.
- **Result:** **282% more capacity (~3.8×)** under assumptions; remaining **22.5%** no-ops.
- **Future:** optimize remaining no-ops; gradual ramp **10→20→40→…→500**; safe retries/idempotency.

## 14. Self-test questions

1) Why does “checking time zones every 10 minutes” help beyond time zones not being 1 hour apart?
<details><summary>Answer</summary>
📄 From the source: It supports six randomized 10-minute buckets per time zone, reducing users per bucket and reducing how many digests are lost if a bucket fails.
</details>
2) What was the practical harm of having send events in the same queue as generation events?
<details><summary>Answer</summary>
📄 From the source: When the queue backed up, send events were processed later, so generated digests couldn’t be handed to SendGrid promptly, delaying delivery.
</details>
3) Why do no-op generation events still contribute to “processing limit” pain?
<details><summary>Answer</summary>
📄 From the source: The queue is rate-limited by number of events per second. Even fast no-ops consume event slots and can force waiting until the next second.
</details>
4) What changed in the system when they filtered to active users only?
<details><summary>Answer</summary>
📄 From the source: They added `lastActiveAt` to the user email table and only queried users active in the last 45 days, greatly reducing generation events (reported 70% reduction later).
</details>
5) Why did Rex start failing more at 50% ramp?
<details><summary>Answer</summary>
📄 From the source: Removing no-op events made digest-to-Rex traffic bursty with peaks every 10 minutes, causing autoscaling thrash and increased errors.
</details>

## ✅ Source coverage map
| Source section / point | What it says (1 line) | Where covered in this note |
|---|---|---|
| Title + subtitle | Digest email infra scaling, **3.8×** claim | 📰 Result; §6.3 |
| Intro (goal + stakes) | Deliver **8–9 a.m. local**, digests “millions/day,” digests hit first when bottlenecked | 📰 Intro; §2 |
| Triggering policy | Start **6 hours** before (Pacific **2 a.m.**) | 📰 Overview; §4; §5.1 |
| 10-minute cadence + buckets | Check every **10 minutes**; users randomized into **six 10-min buckets** (time zones not always 1h apart) | 📰 Overview; §5.1 |
| Sharding mechanics | Jenkins shard event every 10 min → **256** downstream shard events scanning user email table for that bucket | 📰 Overview; §5.2 |
| Event types | Generation does heavy work, send hands off to SendGrid | 📰 Overview; §4; §5.3 |
| Baseline queueing | All digest events on one queue (separate from other email events) | 📰 Overview; §2 |
| Limit symptoms | Sep–Oct 2019 delays worsen daily; queue nears max **500 events/sec**; downtime disappears | 📰 Problem; §6.1 |
| “Forever backlog” insight | If arrivals/day > capacity/day, backlog never clears | 📰 Problem; §6.1 |
| Cost constraint | Raising throughput would require costly scaling of dependencies | 📰 Problem; §6.2 |
| Fix 1 | Split send events to own queue, ~**20%** of original events | 📰 Improvement 1; §5.3 |
| Still near limit | Hit limit again by **June 2020** after growth | 📰 Improvement 1 |
| Deliverability rule | Only send if active within **45 days** (opened email or visited) | 📰 Improvement 2; §5.4 |
| Wasted work before | One generation per signup; only **1/4** became sends; no-ops still consume events/sec budget (100 ms vs 1 sec example) | 📰 Improvement 2; §1.2; §5.4 |
| Fix 2 | Add `lastActiveAt`, query only active users; ramp behind a flag (Rex errors at **50%**) | 📰 Improvement 2; §5.4; §5.5 |
| Rex coupling | Active-only made Rex traffic bursty (10-minute peaks), Rex thrash; no-ops had smoothed traffic | 📰 Rex bottleneck; §5.5 |
| Fix 3 | Smooth within interval: SQS delay up to **15 min**, random within next **10 min** | 📰 Improvement 3; §5.6 |
| Fix 3 (part 2) | Random delays failed if shard events bunched, so shard events moved to dedicated queue | 📰 Improvement 3; §5.7 |
| Fix 4 | Remaining boundary spikes: “tripling” Rex requests; lower max rate **500→250**; scale Rex with owning team | 📰 Improvement 4; §5.8; §6.4 |
| Outcome | Reduce generation events by **70%**; still **22.5%** no-op; projected max is **282%** more events (~**3.8×**); “few years” headroom | 📰 Result; §6.3 |
| Takeaways | Split queues when needed, shape traffic for predictability, scaling deps hard esp. when not owned | 📰 Takeaways; §7; §9 |
| Future work | Optimize remaining **22.5%**; possibly raise rate back to **500+**; gradual ramp **10→20→40→…→500**; safe retries | 📰 Future; §1.6; §6.4; §9 |

## References
- 📄 From the source: Penny Shen, “Scaling Email Infrastructure for Medium Digest,” Medium Engineering (Sep 29, 2020). (Source link at top.)
