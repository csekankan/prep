# Taming Post Claps — Explained

> **Source:** [Taming Post Claps](https://medium.engineering/taming-post-claps-273d97ce1ced) · Medium Engineering · 2024-10-01
> **Concept:** 05-databases-storage-and-caching
> **Related sources used:** none
> **Access notes:** The original post is `https://medium.engineering/taming-post-claps-273d97ce1ced`, but web access is blocked in this environment. This note was written from a local cached copy whose first line cites the Freedium mirror `https://freedium-mirror.cfd/https://medium.engineering/taming-post-claps-273d97ce1ced`. Images were not captured, so diagrams are recreated from the text.
> **Reading time:** ~45 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

📄 From the source: Medium found and fixed a bug where a user could exploit a **race condition** (multiple requests updating the same record concurrently) to manipulate a post’s **clap count**.

📄 From the source: The intended product rule is simple: for any given post, a given user can clap **between 0 and 50 times**.

📄 From the source: A user reported the issue with an extremely detailed write-up and a “roundabout” method to manipulate claps. Medium thanked them for reporting it.

📄 From the source: Medium clarified two misunderstandings in the report:

- 📄 From the source: **Partner Program payouts (V4) do not depend on the total number of claps.** They depend on the **number of people that clapped** (unique clappers), not the raw clap total. They note that, all else equal, “10 unique clappers with 10 claps” earns more than “5 unique clappers with 50 claps”.
- 📄 From the source: Their **recommendation algorithms** also depend on the number of clappers, not the number of claps.

📄 From the source: The report claimed the bug could “zero future likes indefinitely”. Medium clarified what actually happens:

- 📄 From the source: The hack can make the backend clap count negative (they give an example of **-200**).
- 📄 From the source: If 3 other users later clap 50 times each, the backend count becomes **-50**.
- 📄 From the source: In the UI, **negative counts display as 0**.
- 📄 From the source: Importantly, the users who clapped are not “lost” (the unique clappers still count), which is why Medium calls this “a UI-only bug” (i.e., it affects what’s displayed, not earnings/recs).

📄 From the source: Medium discussed severity. The reporting user considered it significant; Medium “didn’t quite agree” because it didn’t affect earnings or recommendations. Medium still acknowledged real user impact:

- 📄 From the source: Readers may be less inclined to clap posts that show 0 claps.
- 📄 From the source: Writers might notice discrepancies, like “0 claps” shown on the post while the stats page shows “>1 clappers”.
- 📄 From the source: A normal user couldn’t reproduce the issue in the UI; it required scripting.

📄 From the source: Medium then explained their clap endpoint’s behavior:

1. 📄 From the source: When the clap endpoint is hit, the backend checks whether the user clapped the post before.
   - If yes, it adds existing claps + incoming claps, capped at 50.
   - If no, it starts from a clean slate.
2. 📄 From the source: It then updates the database record to `existing_clap_count + incoming_clap_count`.

📄 From the source: The bug lived in step 2. Medium described it as an “unconditional write” / read-modify-write update that is vulnerable to races.

📄 From the source: Their illustrative race:

- A user has already clapped a post **30** times.
- There is a burst of **10** requests, each trying to add **20** claps.
- Some of those requests (their example: 5) may read the “30 claps” value before any writes land.
- Each of those 5 sees “30 + 20 is valid” and writes a new value.
- The outcome can exceed the cap: Medium’s example ends with the user having clapped **130** times.

📄 From the source: The remaining concurrent requests may arrive later, see “130”, realize it’s invalid (>50), and do nothing.

📄 From the source: The fix uses two DynamoDB features:

- **Condition expressions** for conditional writes, so an update succeeds only if the record is still in the expected state.
- **Strongly consistent reads**, so the value used to compute “expected state” isn’t stale.

📄 From the source: Their fixed flow for each request:

1. Read the existing clap count from DynamoDB using a strongly consistent read.
2. Write the updated clap count using a conditional expression that asserts the stored clap count still equals what was read.

📄 From the source: In the earlier 10-request burst example, all 5 fast requests read “30”, but only the fastest update succeeds. It sets the value to 50. The other 4 conditional writes fail because the record is now “50”, not “30”.

📄 From the source: Medium also needed to clean up posts already impacted by the bug. They ran a backfill (“rectification”) script that:

- Identified database records with clap counts outside the **[0, 50]** bound.
- Cleaned them up.

📄 From the source: They noted a pipeline constraint: changes only reflect when a “new event” happens on a post (a read, view, or clap). They estimated the cleanup would affect claps on about **14k users’ stories**, either increasing or decreasing them.

📄 From the source: After deploying the conditional-write fix, they saw an uptick in a specific error in their logs:

```
(ConditionalError): The conditional request failed
```

📄 From the source: Medium interpreted this as evidence that the condition expressions were now doing their job.

📄 From the source: They cautioned: the increase in conditional failures doesn’t imply “hackers everywhere”. Medium runs a distributed platform with network failures and retries, so many conditional failures are likely from benign concurrency and retries. They still value catching these errors because even innocent races can lead to inaccurate data.

📄 From the source: The historical cleanup also fixed extreme cases; they mention an internal “6 views, 8 reads, and 2B+ claps” story as a memorable example.

📄 From the source: They closed by saying this incident motivated them to reconsider “What should claps be?” and reassured writers that Partner Program earnings would not be affected by cleanup.

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| Clap | A per-user action on a post, where a user can clap multiple times (capped per user per post). |
| Clapper | A unique user who clapped at least once, distinct from the total clap count. |
| Clap cap (0–50) | Medium’s rule: a user’s claps for a post are bounded to the interval 
\([0, 50]\). |
| Race condition | A bug where outcomes depend on timing of concurrent operations (e.g., overlapping updates). |
| Concurrency | Multiple requests/threads/processes operating “at the same time” on the same logical record. |
| Read-modify-write | A pattern: read a value, compute a new value, write it back, which can lose updates under concurrency. |
| Lost update | A specific race where two writers both read the same old value and one write overwrites the other’s intent. |
| Unconditional write | A write that does not validate the item’s current state before updating, allowing conflicting concurrent updates. |
| DynamoDB | AWS managed key-value/document database Medium uses here to store clap counts. |
| Item | A single record in DynamoDB (here, a user’s clap-count record for a post). |
| Strongly consistent read | A DynamoDB read that returns the latest acknowledged write for that item (as opposed to a potentially stale replica). |
| Eventually consistent read | A read that may be stale briefly after a write; often lower latency/cost than strongly consistent reads. |
| Conditional write | A DynamoDB write that only succeeds if a condition expression evaluates to true at write time. |
| Condition expression | A predicate attached to a DynamoDB write (e.g., “only update if `clap_count` is still 30”). |
| Optimistic concurrency control (OCC) | Concurrency control that assumes conflicts are rare and detects them via version/expected-value checks. |
| Compare-and-swap (CAS) | The idea behind OCC: “set X to new value only if X currently equals expected value”. |
| Conditional failure | When a conditional write fails because the item has changed since you last observed it. |
| Retry | Re-attempting an operation after failure; must be done carefully to avoid duplicating side effects. |
| Idempotency | A property where repeating an operation has the same effect as doing it once; crucial when retries happen. |
| Invariant | A rule that must always hold (here, claps per user per post must stay within 
\([0, 50]\)). |
| Negative clap count | An invalid stored value < 0 that the UI clamps to 0 per the post. |
| UI clamping | Display logic that maps any negative backend value to 0 claps in the interface. |
| Partner Program (V4) | Medium’s writer monetization program, described here as depending on unique clappers rather than clap totals. |
| Recommendation algorithms | Systems that rank/suggest posts; per the post, they depend on unique clappers, not claps. |
| Rectification / cleanup | A bulk repair job that finds and fixes historically corrupted data. |
| Backfill script | A one-off or periodic bulk job used to repair data across many records. |
| Pipeline system | Medium’s propagation mechanism where some changes only become visible after downstream processing is triggered by new events. |
| Trigger event | A post interaction (read/view/clap) that causes pipeline processing and refresh of derived outputs. |
| ConditionalError log | Medium’s log message indicating a conditional request failed (used to observe conflict rate). |

## TL;DR (5 bullets max)

- **The bug was a lost-update race** in a read-modify-write update for per-user clap counts, letting concurrent requests push counts outside 
\([0, 50]\), including negative values.
- Medium fixed it using **DynamoDB conditional writes + strongly consistent reads**, an optimistic concurrency control pattern.
- Conditional failures are expected in distributed systems; they can be triggered by **innocent retries and concurrency**, not only abuse.
- Medium ran a **historical cleanup backfill** for already-corrupted records, estimating impact on about **14k users’ stories**.
- The incident didn’t affect Partner Program earnings or recommendations (which depend on **unique clappers**, not total claps), but it did affect user-visible UI counts.

## 1. Prerequisites — concepts you need first

### Race conditions in read-modify-write updates

**What it is:** If two requests both do “read X, compute X+delta, write”, they can both base their computation on the same old value.

**Why it matters here:** Medium’s clap logic capped to 50 *after reading*. Under concurrency, multiple requests can each decide “this increment is valid” and then collectively overshoot.

**How it works (tiny example):**

- Start: `clap_count = 30`.
- Request A reads 30, wants +20, computes 50.
- Request B reads 30, wants +20, computes 50.
- Both write 50, but you processed two increments while only reflecting one (or, with different code paths, you can overshoot in other directions).

The exact end state depends on timing, which is the signature of a race condition.

### DynamoDB conditional writes (condition expressions)

**What it is:** A write that only succeeds if a condition expression is true on the item *at the moment of the write*.

**Why it matters here:** It turns “read-modify-write” into optimistic concurrency control: if anything changed since you read, the write fails instead of silently corrupting data.

**How it works (tiny example):**

- You read `clap_count = 30`.
- You attempt: “set `clap_count = 50` **only if** `clap_count` is still 30”.
- If another request already updated it, your write fails and you must re-read and recompute.

### Strongly consistent vs eventually consistent reads

**What it is:** DynamoDB offers two consistency options on reads of an item: strongly consistent (fresh) or eventually consistent (may be briefly stale).

**Why it matters here:** If you read a stale value (e.g., 30 when it was already updated to 50), your “expected value” in the condition expression becomes wrong, increasing conflicts and/or pushing you into wrong retry behavior.

**How it works (tiny example):**

- Time 0: `clap_count = 30`.
- Time 1: some request updates it to 50.
- Time 2: an eventually consistent read might still return 30 for a short window.
- A strongly consistent read returns 50 once the write is acknowledged.

### Optimistic concurrency control (OCC)

**What it is:** Concurrency control that detects conflicts at commit time via version checks, rather than taking locks up front.

**Why it matters here:** Medium’s fix is exactly OCC: “write only if the item still equals what you read.” It avoids distributed locks and works well when conflicts are rare.

**How it works (tiny example):** Keep an expected value (or version). If mismatch, abort and retry with new state.

### Retrying safely (idempotency vs duplicate side effects)

**What it is:** Distributed systems retry requests because networks fail. Retrying an operation that *adds* claps can accidentally double-add if you don’t design for it.

**Why it matters here:** Medium explicitly notes many conditional failures are probably from benign retries. Correctness requires that retries don’t create extra claps.

**How it works (tiny example):** If a client retries “+20 claps” after a timeout, you must ensure you either (a) detect and ignore duplicates, or (b) make the operation idempotent in some other way (e.g., “set to absolute target value” rather than “add delta”).

### Backfills / rectification jobs

**What it is:** A bulk script that scans for invalid records and repairs them.

**Why it matters here:** Medium had to fix old corrupted clap counts, not just prevent new ones.

**How it works (tiny example):** Identify items where `clap_count < 0 OR clap_count > 50`, then set them to a valid value (based on policy) and ensure downstream systems refresh.

## 2. The problem

### Context and requirements

📄 From the source: The clap system has a hard per-user-per-post cap: claps must stay in 
\([0, 50]\).

📄 From the source: The system must tolerate real-world distributed behavior:

- Concurrency (multiple clap requests at nearly the same time).
- Network failures and retries.

🧠 Engineering knowledge: This implies additional non-functional requirements:

- Maintain the invariant under high concurrency.
- Provide a deterministic “what to do on conflict” behavior (fail/retry).
- Provide a way to remediate historic corruption.

### Previous architecture and why it broke

📄 From the source: Medium’s write path used an “unconditional write” approach:

- Read current clap count.
- Add incoming claps, cap at 50.
- Write the result.

📄 From the source: Under concurrency, multiple requests can read the same old value and each decide the increment is valid.

🧠 Engineering knowledge: The central failure mode is **lost updates** (a classic read-modify-write bug). Any time you do a non-atomic read + compute + write without concurrency control, you risk invariant violation.

### Why the new design is needed

📄 From the source: Without conditional writes, there is no guardrail preventing multiple concurrent requests from updating based on stale reads.

📄 From the source: Without a cleanup, old corrupted counts (including massive overcounts) persist in the backend.

## 3. The solution at a glance

```mermaid
flowchart LR
  Client["Client script or UI"] -->|"POST /clap"| API["Clap API"]

  API -->|"GetItem (ConsistentRead=true)"| DDB[("DynamoDB item")]
  API -->|"UpdateItem + ConditionExpression"| DDB

  subgraph Item["One DynamoDB item (conceptual)"]
    K["Key: (post_id,user_id)"]
    C["clap_count"]
  end

  DDB --- Item

  API --> Logs["Logs: conditional failures"]
  Cleanup["Cleanup/backfill script"] -->|"scan for out-of-bounds"| DDB
```

In one paragraph: Medium replaced an unsafe read-modify-write update with an **optimistic concurrency control** update in DynamoDB: read the latest value with a strongly consistent read, then write only if the item hasn’t changed. For already-corrupted items, they ran a bulk cleanup to bring stored values back within 
\([0, 50]\).

## 4. How it works — step by step

We’ll trace one concrete running example: user `u1` clapping on post `p1`.

### Running example data

💭 Assumption / hypothetical: There is one DynamoDB item per (post, user) storing that user’s `clap_count` for that post. (The post only describes “the record” containing clap count; it doesn’t publish the exact key schema.)

Initial state:

- `clap_count = 30`
- The user sends 10 requests quickly.
- Each request asks to add `incoming_claps = 20`.

### What the buggy path did (unconditional read-modify-write)

📄 From the source: Multiple requests can read the same starting value (30) and each update it as if they were the only writer.

A simplified step-by-step for two of those 10 requests:

1) Request A reads 30.
2) Request B reads 30.
3) A computes new value = min(30 + 20, 50) = 50 and writes 50.
4) B computes new value = min(30 + 20, 50) = 50 and writes 50.

This particular simplified two-request example ends at 50, but the blog’s broader point is: **the system made decisions based on stale values**, so under different timings and code shapes you can overshoot and corrupt the record.

📄 From the source: In their illustrative 10-request burst, some requests wrote values that collectively let the user reach **130** claps.

### What the fixed path does (consistent read + conditional write)

📄 From the source: Each request does:

1) Read `clap_count` using a strongly consistent read.
2) Attempt a conditional write: only update if the stored `clap_count` still equals what you read.

Effect on the burst:

- The fastest request wins and sets the value to 50.
- The others fail the condition and do not overwrite.

### Sequence diagram: the race and the fix

#### Race without a condition

```mermaid
sequenceDiagram
  participant A as Request A
  participant B as Request B
  participant D as DynamoDB

  A->>D: Read clap_count (returns 30)
  B->>D: Read clap_count (returns 30)
  A->>D: Write clap_count=50 (unconditional)
  B->>D: Write clap_count=50 (unconditional)
```

#### Fix with a condition expression (OCC)

```mermaid
sequenceDiagram
  participant A as Request A
  participant B as Request B
  participant D as DynamoDB

  A->>D: Strong read clap_count (returns 30)
  B->>D: Strong read clap_count (returns 30)
  A->>D: Update to 50 if clap_count==30
  B->>D: Update to 50 if clap_count==30
  Note over B,D: Second update fails, item is now 50
```

## 5. Deep dive — internals

### Where the invariant is enforced (and where it wasn’t)

In simple terms: the invariant “claps stay within 
\([0, 50]\)” was enforced in application code, but not enforced atomically with the database update.

📄 From the source: The backend logic caps claps at 50.

🧠 Engineering knowledge: Capping in application code is not enough when you have concurrency. You must enforce the cap in the same atomic action that updates the value, or enforce it via an OCC check that makes races fail safely.

Worked example (numbers):

- Suppose 5 requests all read 30 and all pass “30 + 20 is <= 50” checks locally.
- Those checks were correct in isolation.
- But only one of those requests can be correct globally, because the cap is a global constraint on the stored value.

This mismatch between local reasoning and global invariants is why OCC exists.

### DynamoDB conditional writes as optimistic concurrency control

In simple terms: a conditional write is DynamoDB’s way of doing compare-and-swap on an item.

📄 From the source: Medium used condition expressions to ensure “no other process has manipulated the data in between this request’s read and write”.

🧠 Engineering knowledge: A typical implementation looks like this:

- Read current `clap_count` (expected = 30).
- Compute new value (new = 50).
- Try `UpdateItem` with `ConditionExpression: clap_count = :expected`.

If the condition fails, DynamoDB rejects the update and returns a conditional failure.

Concrete pseudo-API (illustrative):

```text
GetItem(
  Key=(post_id=p1,user_id=u1),
  ConsistentRead=true
) => clap_count=30

UpdateItem(
  Key=(post_id=p1,user_id=u1),
  UpdateExpression="SET clap_count = :new",
  ConditionExpression="clap_count = :expected",
  ExpressionAttributeValues={:new=50, :expected=30}
)
```

Why this blocks the race:

- Only one request can observe “clap_count is still 30” at the moment of update.
- After the first update, the item is 50 and all later updates with expected=30 fail.

### Why Medium also used strongly consistent reads

In simple terms: strongly consistent reads reduce “false confidence” from reading a stale replica.

📄 From the source: Medium explicitly says they used strongly consistent reads to ensure the record is not stale.

🧠 Engineering knowledge: In an OCC loop, stale reads cause two kinds of pain:

- You compute the wrong expected value and experience more conditional failures.
- Worse, you may compute the wrong next action (e.g., deciding “no-op because it’s already invalid”) based on stale data.

Worked example:

- True current value is 50.
- An eventually consistent read returns 30.
- You attempt “set to 50 if equals 30”. It fails.
- You retry, potentially several times, until your read becomes fresh.

Strong reads make the system converge more quickly and make “cap enforcement” decisions based on the real latest state.

### Handling conditional failures: what should the API do?

In simple terms: once you introduce conditional writes, you must define conflict behavior: fail fast or retry.

📄 From the source: Medium observed more “conditional request failed” errors after the change, and notes many are likely from retries and network issues.

🧠 Engineering knowledge: A safe pattern for this endpoint is:

1) Attempt the conditional update.
2) If it fails, re-read the item and recompute.
3) If you’re already at 50, return success with “no more claps possible”.
4) If not, retry the conditional update with the new expected value.

A minimal retry loop (illustrative pseudocode):

```text
for attempt in 1..K:
  cur = strong_read()
  target = min(cur + incoming, 50)
  if target == cur:
    return OK
  if conditional_write(expected=cur, new=target) succeeds:
    return OK
  else:
    continue
return 409 Conflict (or 500 with retryable flag)
```

Important: you should cap retries (K) and add jittered backoff to avoid thundering herds under contention.

### Preventing negative clap counts: integrity checks and repair policy

In simple terms: values < 0 are invalid, but the UI masked them by displaying 0.

📄 From the source: Medium says the hack can yield values like **-200**, and that negative values display as 0.

🧠 Engineering knowledge: There are two aspects to “negative counts” in systems like this:

- **Integrity:** how did a negative get stored at all?
- **Policy:** once it exists, what is the correct repair action?

The post doesn’t publish the exact exploit, but it implies the system allowed out-of-bounds writes under races.

💭 Assumption / hypothetical: If the endpoint accepts “incoming claps” as an integer and doesn’t validate it strictly (e.g., allowing negative deltas), then a race plus retries could push counts negative. Another possibility is that multiple code paths (add claps, remove claps) raced.

Regardless of the origin, the repair job’s detection criterion is explicit in the post: **find values outside 
\([0, 50]\)**.

Worked example (reproducing the post’s “UI clamping” idea with concrete numbers):

| Stored backend value | UI displays | Why |
|---:|---:|---|
| -200 | 0 | 📄 From the source: negative values display as 0 |
| -50 | 0 | Still negative, so still clamped |
| 0 | 0 | Valid lower bound |
| 17 | 17 | Normal in-range value |

🧠 Engineering knowledge: Once you detect an out-of-bounds value, you need an explicit repair policy. Common options:

| Repair option | When it makes sense | Risk |
|---|---|---|
| Clamp to bounds (set <0→0, >50→50) | If `clap_count` is meant to be authoritative and the goal is “make it valid now” | You may erase information that would matter for auditing “what actually happened” |
| Recompute from an append-only ledger | If you store individual clap events elsewhere | Requires a reliable event log and a replay path |
| Mark-and-reconcile later | If you want more careful reconciliation | More operational complexity |

### Historical clap cleanup: why it can be “eventually consistent”

In simple terms: fixing the stored value doesn’t always immediately update every derived view in a distributed system.

📄 From the source: Medium says their pipeline only reflects changes when a new event occurs on a post, like a read/view/clap.

🧠 Engineering knowledge: This implies there is downstream derived state, such as:

- Cached aggregates,
- Precomputed metrics,
- Search/recommendation indices,
- Analytics counters.

If downstream refresh triggers on events, then “data repair writes” might not propagate immediately.

A common pattern (conceptual):

```mermaid
flowchart LR
  DDB[("DynamoDB clap record")] --> Pipe["Async pipeline"] --> Views["Derived views, caches, metrics"]
  Event["New post event: read/view/clap"] --> Pipe
```

📄 From the source: Medium estimated this cleanup affects about **14k users’ stories**, with counts moving up or down.

### Observability: why the error spike is a good sign

In simple terms: conditional failures indicate your conflict detector is actually catching concurrent writes.

📄 From the source: Medium saw increased `(ConditionalError): The conditional request failed` and said “our condition expressions are working”.

🧠 Engineering knowledge: You can treat conditional failures as a **conflict metric**:

- Too low can mean you never have concurrency (unlikely) or you aren’t checking.
- Too high can indicate hot items, retries, or too much contention.

A practical dashboard around this endpoint often includes:

- Conditional failures / second
- Successful updates / second
- Median and p99 request latency
- Retry rate (client + server)
- Distribution of clap_count values (should be within 
\([0, 50]\))

Worked example (turning conditional failures into a conflict signal):

| Scenario | Total update attempts | Conditional failures | Interpretation |
|---|---:|---:|---|
| Burst on one item (like the post’s 10-request story) | 10 | 9 | High contention is expected, only one writer can win per observed state |
| Normal traffic spread across many items | 10,000 | 20 | Low conflict rate, likely benign concurrency/retries |

🧠 Engineering knowledge: What matters is often the ratio \(\n\\text{conflict\\_rate} = \\frac{\\text{conditional\\_failures}}{\\text{total\\_attempts}}\\),\ntracked over time and broken down by endpoint, route, and hot key patterns.

## 6. Scaling & performance math

📄 From the source: The motivating concurrency example was **10 requests** landing almost simultaneously.

💭 Assumption / hypothetical: Suppose a “bursty” client script can send 10 requests within 200 ms, and the backend processes each request with a read+write round-trip to DynamoDB.

### How many conditional failures should you expect?

If 10 requests all race on the same item, and only 1 can succeed on the first try, then:

- Successes on first attempt: 1
- Conditional failures on first attempt: 9

This matches the blog’s expectation that the conditional error count goes up: you introduced a correctness check that converts silent corruption into explicit failures.

### Throughput tradeoff: extra read + conditional write

📄 From the source: Medium performs a read first (strongly consistent), then a conditional write.

💭 Assumption / hypothetical: Let one request cost roughly:

- 1 strongly consistent read
- 1 conditional write

That doubles the per-request DynamoDB operations compared to a naive “write-only” design, but correctness dominates in this case.

The real bottleneck depends on which resource saturates first:

- DynamoDB read capacity (strong reads consume more capacity than eventual reads).
- DynamoDB write capacity.
- Hot key contention (many requests for the same (post,user)).
- Client retries amplifying load.

At 10x/100x concurrency on the same item:

- Conditional failures rise roughly linearly with contenders.
- Latency rises due to retries/backoff.
- A naive “retry immediately” policy can melt the hot item (thundering herd).

## 7. Design decisions & alternatives

### Why optimistic concurrency control (conditional writes) is a good fit

In simple terms: it enforces “no hidden races” without locks.

📄 From the source: Medium used a conditional update “only if the clap count is equal to what was read”.

🧠 Engineering knowledge: Benefits:

- No explicit locks.
- Conflicts are detected deterministically.
- The invariant 
\([0, 50]\) can be preserved under concurrency.

Costs:

- More conditional failures under contention.
- Requires a well-defined retry behavior.
- Requires careful handling of idempotent retries.

### Alternative 1: single UpdateItem with an atomic increment + bound check

In simple terms: avoid the explicit read by doing an atomic update with a condition.

🧠 Engineering knowledge: A design could be:

- Condition: `clap_count <= 50 - incoming_claps`
- Update: `SET clap_count = clap_count + incoming_claps`

This is still a conditional write, just without the explicit read, and it can also prevent overshooting.

Tradeoffs:

- Works cleanly when increments are always positive and well-validated.
- More complex if you need to clamp rather than fail.
- Still needs a policy for retries and for “already at cap”.

### Alternative 2: DynamoDB transactions

In simple terms: use `TransactWriteItems` to make multi-item updates atomic.

🧠 Engineering knowledge: If claps required updating multiple items (e.g., a per-user counter and a per-post aggregate), transactions could help. The blog only discusses one record, so this may be unnecessary overhead.

### Alternative 3: server-generated idempotency key per clap batch

In simple terms: make retries safe by deduplicating.

🧠 Engineering knowledge: If the API accepts “clap batch id”, then repeated submissions of the same batch can be ignored.

Tradeoffs:

- Requires storing dedup state (extra writes/reads).
- Requires a client that can generate stable IDs.

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| Lost-update race (original bug) | Out-of-bounds distribution of `clap_count`, user reports, anomaly detection | Incorrect UI claps, corrupted stored values | Ship OCC fix, run rectification backfill | Conditional writes, invariant checks, load tests with concurrency |
| Conditional failures spike | Log-based metrics on conditional failures | Higher error rates or retries, possible latency regressions | Tune retry/backoff, return safe “already at cap” responses | Add jittered retries, avoid immediate client retry loops |
| Eventual consistency in downstream views | UI vs backend discrepancies, delayed corrections | Fix may not show until a read/view/clap event | Trigger recompute or accept eventual refresh | Design pipeline to react to repair events, not only user traffic |
| Duplicate retries of clap requests | Increased conditional failures, unexpected increments if non-idempotent | Overcount if dedup/idempotency is missing | Add idempotency keys or switch to “set absolute target” APIs | Explicit idempotency, request IDs, client-side throttling |
| Hot-key contention (same post+user item) | DynamoDB throttling, high p99 latency, many conditional failures | Poor UX, expensive retries | Backoff and rate limit, collapse concurrent requests | Per-user throttles, server-side coalescing, batching |
| Bug in cleanup script | Post-cleanup anomalies, audit mismatches | Legit claps lost or invalid values persist | Re-run with corrected logic, restore from backups (if available) | Dry runs, sampling, guardrails, logging of changed items |

## 9. Critical evaluation

### Strengths

- 📄 From the source: The fix uses well-known primitives (conditional writes + strong reads) and directly targets the read/write race.
- 📄 From the source: Medium acknowledged distributed retries and treated conditional failures as a useful correctness signal.
- 📄 From the source: They didn’t stop at prevention; they also cleaned up historical corruption.

### Weaknesses / hidden assumptions

- 🧠 Engineering knowledge: A read-then-write OCC approach increases read load and can become expensive if clap traffic is high.
- 🧠 Engineering knowledge: The post doesn’t specify the retry/idempotency strategy. Without careful design, retries can either undercount (if you fail and drop) or overload (if you retry too aggressively).
- 🧠 Engineering knowledge: If the API accepts negative deltas (or has a “remove claps” feature), the bounding logic becomes more complex and must be enforced symmetrically.

### Improvements (practical)

- 🧠 Engineering knowledge: Add a first-class invariant check in the write path (e.g., a condition that the resulting value is within 
\([0, 50]\)) so the bound is enforced by DynamoDB.
- 🧠 Engineering knowledge: Introduce per-(post,user) request coalescing on the server (merge multiple rapid requests into one update) to reduce contention and conditional failures.
- 🧠 Engineering knowledge: Have the cleanup emit a “repair event” into the pipeline so downstream views refresh promptly, rather than waiting for organic traffic.

## 10. Interview angle (Staff / Principal)

### How to present this design in an interview

Tell it as a correctness story:

- A business invariant (
\([0, 50]\) claps per user per post).
- A concurrency bug (read-modify-write race).
- A database-level guard (DynamoDB condition expressions + consistent reads).
- An operations story (monitor conditional failures; clean up historical corruption; accept eventual propagation).

### Follow-up questions (with answers)

**Q1: What is the root cause of this bug?**
<details><summary>Answer</summary>
📄 From the source: An unconditional read-modify-write update allowed concurrent requests to update based on the same old clap count, violating the 
\([0, 50]\) bound.
</details>

**Q2: Why use DynamoDB condition expressions instead of a lock?**
<details><summary>Answer</summary>
🧠 Engineering knowledge: Distributed locks add complexity and can become a single point of failure. OCC via conditional writes is simpler and commonly used for per-item concurrency in DynamoDB.
</details>

**Q3: Why do strongly consistent reads matter for OCC?**
<details><summary>Answer</summary>
📄 From the source: Medium used strong reads “to ensure the record is not stale.” 
🧠 Engineering knowledge: Stale reads increase conflicts and can lead to incorrect decisions under retries.
</details>

**Q4: How do you handle conditional failures in the API?**
<details><summary>Answer</summary>
🧠 Engineering knowledge: Re-read, recompute, retry with backoff, and return a safe result like “already at cap” when applicable. Cap retry attempts to avoid overload.
</details>

**Q5: Why is the cleanup described as eventually consistent?**
<details><summary>Answer</summary>
📄 From the source: Their pipeline only reflects changes after a new event (read/view/clap). 
🧠 Engineering knowledge: Many systems update derived views asynchronously and need a trigger to recompute.
</details>

**Q6: What metrics would you add after shipping this fix?**
<details><summary>Answer</summary>
🧠 Engineering knowledge: Conditional failures rate, retries, p95/p99 latency, DynamoDB throttles, and a histogram of stored `clap_count` values to ensure all values stay within 
\([0, 50]\).
</details>

### Common mistakes

- Treating conditional failures as purely malicious behavior instead of a normal outcome of retries/concurrency.
- Retrying without jitter/backoff, causing overload on hot items.
- Relying on UI clamping (“negative shows as 0”) instead of fixing stored correctness.
- Not backfilling historical corruption, leaving bad data behind.

## 11. Key insights & reusable patterns

- **Enforce invariants at the storage layer** (or via OCC) when concurrency exists.
- **Convert silent corruption into explicit conflicts** (conditional failures) and monitor them.
- **Fix the past, not just the future**: prevention + cleanup.
- **Expect retries** and plan idempotency and backoff in APIs.

## 12. Common misconceptions

- “If the UI shows 0, the backend must be 0.”
  📄 From the source: Negative backend values display as 0.

- “Conditional failures mean attackers.”
  📄 From the source: Medium notes most are likely from network failures and retries.

- “A cap check in code is enough.”
  🧠 Engineering knowledge: Not under concurrency; you need atomic enforcement or OCC.

## 13. Revision cheat sheet

- **Invariant:** per user per post, claps must stay within 
\([0, 50]\).
- **Bug mechanism:** unconditional read-modify-write under concurrency.
- **Fix:** strong read + conditional update (OCC / compare-and-swap).
- **Operational signal:** conditional failures should rise (now you’re catching conflicts).
- **Cleanup:** backfill invalid values; downstream propagation may be event-triggered.

## 14. Self-test questions

1) What is a lost update, and how does it relate to claps?
<details><summary>Answer</summary>
A lost update happens when two writers read the same old value and write back updates without detecting the conflict. In this incident, concurrent clap requests could update based on the same prior clap count, pushing values outside 
\([0, 50]\).
</details>

2) What does a DynamoDB condition expression do for this bug?
<details><summary>Answer</summary>
It turns the write into “only succeed if the record is still what I read,” which blocks concurrent updates from silently overwriting each other.
</details>

3) Why might conditional failures increase after deploying the fix?
<details><summary>Answer</summary>
Because races that previously caused silent data corruption now show up as explicit conditional rejections, especially under retries and concurrency.
</details>

4) Why did Medium say the bug only affected the UI?
<details><summary>Answer</summary>
📄 From the source: Partner Program earnings and recommendations depend on unique clappers, not clap totals. Negative counts show as 0 in UI, but unique clappers aren’t lost.
</details>

5) What’s the risk of repairing stored values without triggering downstream recomputation?
<details><summary>Answer</summary>
Derived views and caches may not refresh immediately, so the UI can remain inconsistent until an event triggers the pipeline.
</details>

6) How would you prevent a thundering herd when many requests contend on one item?
<details><summary>Answer</summary>
Use capped retries with exponential backoff and jitter, rate limit per key, and consider request coalescing/batching.
</details>

7) What does the blog’s “2B+ claps” example illustrate?
<details><summary>Answer</summary>
It shows the historical data could be wildly corrupted, motivating a cleanup script in addition to the forward-looking fix.
</details>

## ✅ Source coverage map

| Source section / point | What it says (1 line) | Where covered in this note |
|---|---|---|
| Title / theme | Post claps were tamed after a bug | 📰 intro, TL;DR |
| “Two Billion Claps Bug” | Extreme overcount example existed | 📰 cleanup results, Self-test Q7 |
| TL;DR bounds | Users should only clap 0–50 times per post, exploit allowed outside bounds | 📰 intro, TL;DR, §2 |
| TL;DR fix summary | Fix uses DynamoDB condition expressions and strong reads | 📰 fix section, §4, §5 |
| TL;DR cleanup summary | Eventually consistent rectification for affected posts | 📰 cleanup section, §5 cleanup |
| Catching the bug | User reported with detailed writeup | 📰 “Catching the Bug” |
| Clarification: Partner Program | V4 depends on number of clappers, not claps | 📰 clarifications, Keywords, TL;DR |
| Clarification: recommendations | Recs depend on clappers, not claps | 📰 clarifications, Keywords |
| Clarification: negative claps | Hack can make backend show -200, UI shows 0 | 📰 clarifications, Keywords, §5 negative |
| Clarification: future claps | 3 users * 50 claps each can still leave backend at -50 | 📰 clarifications |
| Clarification: “UI-only bug” | Clappers not lost, earnings unchanged | 📰 clarifications, TL;DR |
| Severity discussion | Medium disagrees it affects earnings/recs, but UI trust matters | 📰 severity section, §9 |
| Severity: reproducibility | Not reproducible in UI, required scripting | 📰 severity section |
| Endpoint step 1 | Check if user clapped before, add + cap at 50 | 📰 endpoint behavior |
| Endpoint step 2 | Update DB record to existing + incoming (problem area) | 📰 endpoint behavior, §2 |
| Unconditional writes concept | Concurrent updates can overwrite unpredictably | §1 prerequisite, §4 sequence |
| Alice/Bob price analogy | Timing determines winner in unconditional writes | §4 sequence diagrams (recreated) |
| Burst example numbers | Existing=30, 10 requests, incoming=20, result can be 130 | 📰 race example, §4 |
| Fix question | Need update only if record has expected value | §5 OCC explanation |
| Conditional write analogy | Update only if price==10 prevents race | §5 OCC section |
| Fix step 1 | Strong read to ensure record isn’t stale | 📰 fix flow, §5 strong reads |
| Fix step 2 | Conditional write that checks expected clap count | 📰 fix flow, §4, §5 |
| Winner behavior | Fastest request sets to 50, others fail condition (expected 30) | 📰 fix result, §4 |
| Cleanup need | Some posts already affected, need backfill | 📰 cleanup section, §5 cleanup |
| Cleanup approach | Identify out-of-bounds [0,50] and clean up | 📰 cleanup section, §1 backfills |
| Pipeline behavior | Changes reflect only when new event occurs (read/view/clap) | 📰 cleanup section, §5 cleanup |
| Impact estimate | Cleanup affects ~14k users’ stories | 📰 cleanup section, TL;DR |
| Results: conditional errors | Logs show conditional request failed more often | 📰 results, §5 observability |
| Error string | “(ConditionalError): The conditional request failed” | 📰 results, §5 observability |
| Results interpretation | Condition expressions working | 📰 results, §5 observability |
| Distributed reality | Network failures and retries cause innocent conditional errors | 📰 results, §1 retries, §5 handling |
| Extreme historical case | 6 views, 8 reads, 2B+ claps fixed by cleanup | 📰 results, Self-test Q7 |
| Looking forward | Reconsider what claps should be | 📰 closing, §11 |
| Earnings reassurance | Partner earnings unaffected by updates | 📰 closing |

## References

- [Taming Post Claps](https://medium.engineering/taming-post-claps-273d97ce1ced) (Medium Engineering, 2024-10-01)
- [Counting Your Followers at Medium — Explained](medium-counting-followers.md) (related internal note in this repo)
