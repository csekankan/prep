# Counting Your Followers at Medium — Explained

> **Source:** [How Medium counts your followers, and the backfills that disrupted it](https://medium.engineering/counting-your-followers-facbfafe45d9) · Medium Engineering · 2020-11-24
> **Concept:** 05-databases-storage-and-caching
> **Related sources used:** none
> **Access notes:** Medium returned 403, fetched via `https://r.jina.ai/https://medium.engineering/counting-your-followers-facbfafe45d9`
> **Reading time:** ~55 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

📄 From the source: Medium saw a wave of users reporting that their follower counts jumped (sometimes by thousands) and then weeks later dropped back down. People worried their accounts were hacked or that many users followed then unfollowed them. Medium’s answer was simpler: **it was a data problem** caused by a backfill.

📄 From the source: The incident started while Medium was “shifting toward more relational content” and building a new interface that relied heavily on a particular column, `latest_followed_at`, used to decide whether a user is currently following another user. Medium noticed that **“Latest From Following”** (a feed that shows recently publishing authors/collections you follow) was missing authors or showing authors that shouldn’t be there. The bug was not universal, which suggested bad or incomplete data for some relationships.

📄 From the source: Medium stores following data in **two DynamoDB tables**:
- A **user relationship table** that stores *pairwise relationships* (user \(A\) follows author \(B\)), including timestamps for follows that came from different sources (Twitter import, Facebook import, Medium-native follow) and unfollow timestamps.
- A **user stats table** that stores *precomputed counters* for each user: follower and following counts.

📄 From the source: When you press **Follow**, three things happen:
- A relationship record is created or updated (the “Medium relationship” between follower and author).
- The follower’s count of “how many people I follow” increments by 1.
- The author’s follower count increments by 1.

📄 From the source: When you press **Unfollow**, the relationship record is updated to reflect the unfollow, and the counters decrement by 1.

📄 From the source: Historically (before 2016) Medium let users import follows from Twitter/Facebook. Relationships were considered “active” by **computing the max** of the follow timestamps (`twitter_followed_at`, `facebook_followed_at`, `medium_followed_at`) and checking that it was **later** than `medium_unfollowed_at`.

📄 From the source: Around 2016, after removing Twitter/Facebook imports, Medium added a new column `latest_followed_at` as a faster “source of truth” to decide if a relationship exists. A backfill was run to populate it, but years later Medium found it wasn’t consistently correct: some relationships never had their timestamp “ported over” into `latest_followed_at`, and some unfollows weren’t reflected.

📄 From the source: To fix `latest_followed_at`, Medium ran a backfill:
- They couldn’t efficiently query DynamoDB for “all broken relationships” because this requires scanning *millions of items* and filtering on **non-indexed columns**.
- Instead, they used hourly batch jobs that copy DynamoDB tables into **Snowflake** (their data warehouse), where large analytical queries are feasible.
- They wrote Snowflake queries to find bad relationships, producing datasets of (`user_id`, `target_user_id`) pairs.

📄 From the source: Their Snowflake queries returned **more than 180 million rows** (combined across “needs a follow timestamp in `latest_followed_at`” and “needs `latest_followed_at` zeroed because it’s actually unfollowed”). They exported those pairs to **S3 as CSV** files.

📄 From the source: Backfill workflow:
- Each CSV row became an **SQS message**.
- “Event processors” consumed those messages.
- For each (`user_id`, `target_user_id`) pair, a processor read the relationship from DynamoDB, recomputed what `latest_followed_at` should be, and then called an existing application function (`putUserRelationship`) to write the update.

📄 From the source: That’s where the incident happened. The application function they reused did two things:
1) Update the relationship table
2) Then call a callback that updates counts in the user stats table (`_updateUserCounts`)

📄 From the source: So, while the backfill correctly repaired the relationship items, it also **accidentally incremented/decremented the follower/followee counters** for every updated relationship. In other words, for the 180M relationships they touched, they also updated counts 180M times. Medium describes this as “we had flipped the tables”: they fixed the relationship table but broke the stats table, even though the stats table had originally been correct.

📄 From the source: To fix the now-wrong follower/following counts, Medium ran a second backfill. But there was a twist: Snowflake only had an hourly copy of DynamoDB, and “it had been a couple weeks” since the first backfill. They no longer had the exact list of the 180M relationships that were updated earlier.

📄 From the source: They decided **not** to simply recompute counts from the relationship table and overwrite the stats table, because the relationship table can be “ephemeral” relative to warehouse lag: follows/unfollows can happen between the Snowflake snapshot time and the moment you write to DynamoDB. Instead, they computed **a delta**:
- Compute “true counts” from the relationship table using `latest_followed_at > 0`.
- Subtract the existing stats-table counts.
- Apply the difference to the stats table, using a processor that updates by delta.

📄 From the source: Example: for a user with inflated follower count, the delta could look like:
- `diff_followers = -10324` meaning “decrement followers by 10,324”

📄 From the source: Their takeaways:
- Thoroughly read your code and verify the behavior matches intent (watch out for callbacks).
- Save pre-backfill datasets for comparison and recovery.
- Double-check that the backfill actually completed/fixed data as intended (because earlier backfills were incomplete).

🧠 Engineering knowledge: This is a classic failure mode when you have **denormalized counters** and you reuse production “business logic” functions inside a bulk repair job. Backfills are write-heavy, and production logic often has side effects (counters, notifications, caches, events) that you do *not* want to trigger at backfill scale.

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| Medium relationship | A “follows” relation between two users, regardless of where the follow action came from (Twitter import, Facebook import, or on Medium). |
| Follow | A user action that creates or reactivates a relationship and increments counters. |
| Unfollow | A user action that deactivates a relationship and decrements counters. |
| AWS DynamoDB | A managed NoSQL key-value/document store used here to store relationships and counters. |
| Item | A single record in DynamoDB (one relationship row or one stats row). |
| Partition key | The primary lookup key in DynamoDB; queries and updates are efficient only by key or index. |
| Secondary index | A DynamoDB index that allows querying by attributes other than the primary key (not used for the needed backfill queries per the source). |
| Scan | Reading most or all items in a DynamoDB table; expensive and slow at scale. |
| Query | Efficient DynamoDB access pattern using a key condition; does not mean “SQL query”. |
| User relationship table | DynamoDB table storing pairwise follows, including timestamps per follow source and unfollow times. |
| `user_id` | The follower (the user doing the following) in relationship records. |
| `target_user_id` | The followed author (the user being followed) in relationship records. |
| `twitter_followed_at` | Timestamp when the relationship came from Twitter import. |
| `facebook_followed_at` | Timestamp when the relationship came from Facebook import. |
| `medium_followed_at` | Timestamp when the follow happened on Medium. |
| `medium_unfollowed_at` | Timestamp when the unfollow happened on Medium. |
| `latest_followed_at` | A denormalized “current followed time” used as a fast source-of-truth indicator for an active follow. |
| Backfill | A bulk job that repairs or populates data after a schema or logic change. |
| Data discrepancy | The same conceptual fact (“A follows B”) having inconsistent representations across fields/tables. |
| Relational content | Medium product direction where relationships (who follows whom) drive more of the experience. |
| “Latest From Following” | A Medium UI feed that depends on correct follow relationships. |
| User stats table | DynamoDB table storing per-user counters (followers and followees). |
| Denormalized counter | A precomputed count stored as a field to avoid counting relationships on every read. |
| Increment / decrement | Counter updates applied when a follow/unfollow is processed. |
| Epoch timestamp | A numeric representation of time as seconds since 1970-01-01 UTC (as described in the source). |
| UTC | Coordinated Universal Time, used as the reference time zone. |
| Snowflake | Medium’s data warehouse used for large-scale analytical queries. |
| Data warehouse | A system optimized for large scans/aggregations rather than per-key point reads. |
| Batch job | A periodic job (hourly in the source) that copies operational data to the warehouse. |
| ETL | Extract-transform-load pipeline; here, copying DynamoDB to Snowflake. |
| S3 | Object storage used here to store exported CSV files for the backfill. |
| CSV | Comma-separated values file storing rows like (`user_id`, `target_user_id`). |
| SQS | Managed message queue used to distribute backfill work as messages. |
| Message | One unit of work for the backfill processors (one relationship pair or one user’s delta). |
| Event processor | A consumer service that reads messages and applies updates to DynamoDB. |
| Callback | A chained follow-up function call; here, `_updateUserCounts` executed after relationship updates. |
| Side effect | An extra action triggered by a function beyond the intended update (like updating counters during a backfill). |
| Idempotency | Property of applying an operation multiple times but getting the same final result; critical for message retries. |
| Warehouse lag | Delay between live DynamoDB state and Snowflake snapshot state. |
| Delta update | Applying “difference” values (like \(-10324\)) rather than overwriting counts. |
| `GREATEST` | SQL function used in the source’s Snowflake query to take the max of timestamps. |
| `abs()` | SQL function used to filter on non-zero deltas in the second backfill query. |
| “Ephemeral” | In the source, meaning “changing while you compute”, so warehouse snapshots may be stale. |

## TL;DR (5 bullets max)

- **Medium stores follow edges and follower counts separately**: a relationship table for the edges and a stats table for denormalized counters.
- A new “source of truth” column (`latest_followed_at`) was inconsistent, so Medium backfilled it using Snowflake queries and an SQS-driven processor pipeline.
- The first backfill reused a production function that also updates counters, accidentally changing follower/followee counts for **180M+** processed relationships.
- The fix was a second backfill that computed **deltas** between relationship-derived counts and stats-table counts, then applied only the differences.
- Main lesson: **backfills must avoid unintended side effects**, and you need reproducible pre-backfill datasets to validate and recover.

## 1. Prerequisites — concepts you need first

### DynamoDB access patterns (keyed lookups, not arbitrary queries)

**What it is:** DynamoDB is fast when you read/write items by key. It is slow/expensive when you “scan” and filter.

**Why it matters here:** Medium needed “all relationships where `latest_followed_at` is wrong”. If those attributes are not indexed, DynamoDB can’t efficiently answer that question.

**How it works (tiny example):**
- You can fetch one relationship by key: `getItem(pk=user_id, sk=target_user_id)`.
- But to find “all rows where `latest_followed_at = 0` and `facebook_followed_at > medium_unfollowed_at`”, you’d need to inspect many items.

🧠 Engineering knowledge: This is why teams often push “offline correctness sweeps” into a warehouse.

### Denormalized counters (stats tables)

**What it is:** Instead of counting edges at read time, you store counts (followers/followees) in a dedicated record and update them on writes.

**Why it matters here:** Medium’s UI uses stats-table counters for the *number* shown on profile, even though it uses the relationship table for the *list* of followers.

**How it works (tiny example):**
- Relationship table has 3 edges where `target_user_id = bob`.
- Stats table stores `bob.followers = 3`.
- When Alice follows Bob, you add one edge **and** increment `bob.followers` to 4.

The tradeoff is correctness: counters can drift if any write path is wrong.

### “Active relationship” derived from timestamps

**What it is:** A follow edge is active if the latest follow timestamp is after the unfollow timestamp (or unfollow never happened).

**Why it matters here:** `latest_followed_at` exists specifically to encode “active follow” quickly.

**How it works (tiny example):**
- `medium_followed_at = 100`, `medium_unfollowed_at = 0` → active.
- `medium_followed_at = 100`, `medium_unfollowed_at = 120` → inactive.
- Multiple sources: take max of follow timestamps, compare to unfollow.

### Backfills (bulk data repair) vs normal writes

**What it is:** A backfill is a batch job that modifies many rows to make data consistent after schema or logic changes.

**Why it matters here:** The incident was caused by calling production “follow logic” at massive scale.

**How it works (tiny example):**
- Normal writes: 1 follow click → 1 relationship update + 2 counter updates.
- Backfill: 180,000,000 relationship updates → if you also do counter updates, you change user-visible metrics at enormous scale.

### Warehouse snapshots and lag

**What it is:** A warehouse copy reflects the operational DB with some delay (hourly in the source).

**Why it matters here:** Medium avoided overwriting counts from the relationship table because warehouse-derived counts could be stale relative to live follow/unfollow activity.

**How it works (tiny example):**
- 10:00 snapshot says Bob has 100 followers.
- At 10:30, Bob gets 5 new followers.
- A job at 10:45 that “sets Bob.followers = 100” would erase those legitimate new followers.

### Message queues and retries (SQS semantics)

**What it is:** A queue breaks a huge job into many messages. Consumers process messages, but duplicates/retries can happen.

**Why it matters here:** Backfill processors must be careful that “processing the same row twice” doesn’t double-apply changes.

**How it works (tiny example):**
- Message: (`user_id=a`, `target=b`) to fix `latest_followed_at`.
- If the consumer crashes after writing but before acknowledging, the message can be delivered again.
- You need **idempotent updates** (or deduplication) to avoid double effects.

## 2. The problem

📄 From the source: Medium observed:
- “Latest From Following” missing authors or showing authors that shouldn’t be there.
- A discrepancy around `latest_followed_at`, a column that “the rest of Medium does not” rely on as heavily.
- After a backfill to fix it, users reported a sudden increase in followers/followees, followed by a later correction downward.

### Requirements (functional + non-functional)

📄 From the source:
- **Functional:** Correctly represent whether a user follows another user for use in “Latest From Following”.
- **Functional:** Keep profile follower counts accurate.
- **Non-functional:** Fix data across millions of relationships efficiently (no massive DynamoDB scans).

🧠 Engineering knowledge:
- Backfills must be safe under retries (idempotent).
- Backfills should minimize user-visible impact and avoid side effects.
- You need observability and validation to know whether the job completed as intended.

### Previous architecture and why it broke

📄 From the source:
- Relationship existence used to be computed dynamically as `max(followed_at timestamps) > medium_unfollowed_at`.
- A new denormalized column `latest_followed_at` was intended to become the “source of truth”.
- The backfill to populate `latest_followed_at` was incomplete or inconsistent (possible causes suggested in the post: incomplete backfill, migration timing, backend code hiccup around unfollows).

The result: different parts of the product relied on different representations of “following”, so user experiences diverged.

### Why the new design is needed

📄 From the source: Medium needed `latest_followed_at` to be correct because the new relational features depended on it. Fixing it required a bulk backfill that could target only the broken relationships.

## 3. The solution at a glance

```mermaid
flowchart LR
  subgraph Online["Online path (normal follow/unfollow)"]
    U["User clicks Follow/Unfollow"] --> API["Follow API"]
    API --> Rel["DynamoDB user_relationships item"]
    API --> Stats["DynamoDB user_stats item (counters)"]
  end

  subgraph Offline["Offline path (backfill)"]
    Rel --> ETL["Hourly export to Snowflake"]
    Stats --> ETL
    ETL --> SF["Snowflake tables"]
    SF --> Q1["SQL: find broken relationships"]
    Q1 --> S3["S3 CSV files"]
    S3 --> SQS["SQS messages"]
    SQS --> Proc["Backfill processors"]
    Proc --> Rel
    Proc --> Stats
  end
```

In one sentence: Medium used Snowflake to *find* which relationships were inconsistent, then used an SQS + processor pipeline to *apply* DynamoDB fixes at scale, and later used a second delta-based backfill to repair counters without clobbering legitimate new activity.

## 4. How it works — step by step

We’ll trace one running example end-to-end.

### Running example data

💭 Assumption / hypothetical: Users are `alice` (follower) and `bob` (author).

Relationship item key: (`user_id=alice`, `target_user_id=bob`)

#### Relationship table row (conceptual)

| field | value |
|---|---|
| `twitter_followed_at` | 0 |
| `facebook_followed_at` | 0 |
| `medium_followed_at` | 1700000000 |
| `medium_unfollowed_at` | 0 |
| `latest_followed_at` | 1700000000 |

#### Stats table rows (conceptual)

| user_id | followers | followees |
|---|---:|---:|
| `alice` | (people following alice) | 1 |
| `bob` | 1 | (people bob follows) |

### Normal follow flow (online)

1) Alice clicks **Follow** on Bob.
2) The system creates/updates (`alice`, `bob`) in the relationship table:
   - `medium_followed_at = now`
   - `latest_followed_at = now`
3) The system updates counters:
   - `alice.followees += 1`
   - `bob.followers += 1`

📄 From the source: This is exactly what Medium describes.

### Backfill flow (offline)

📄 From the source: Medium needed to fix relationships where `latest_followed_at` did not match what you’d compute from the other timestamps and unfollow state.

1) Hourly, copy DynamoDB tables to Snowflake.
2) Run Snowflake query to find inconsistent items.
3) Export resulting keys to CSV in S3.
4) For each CSV row, enqueue an SQS message.
5) Processor consumes message, reads the relationship row from DynamoDB, recomputes `latest_followed_at`, and writes the fix.

This *should* only modify the relationship table.

### Sequence diagram (what the backfill intended)

```mermaid
sequenceDiagram
  participant SF as Snowflake
  participant S3 as S3 CSV
  participant Q as SQS
  participant P as Backfill processor
  participant Rel as DynamoDB relationships

  SF->>S3: Export keys needing fix
  S3->>Q: Enqueue one message per key
  Q->>P: Deliver message (user_id,target_user_id)
  P->>Rel: Read relationship item
  P->>Rel: Write corrected latest_followed_at
```

📄 From the source: The surprise was that their processor used `putUserRelationship`, which also updated stats as a callback.

## 5. Deep dive — internals

### The data model: two DynamoDB tables

In simple terms: Medium splits “who follows whom” (edges) from “how many followers do you have” (counts), because counts are expensive to compute from edges on every read.

📄 From the source: Relationship table columns:
- `user_id`
- `target_user_id`
- `twitter_followed_at`
- `facebook_followed_at`
- `medium_followed_at`
- `medium_unfollowed_at`
- `latest_followed_at`

📄 From the source: Stats table columns:
- `user_id`
- `followers`
- `followees`

```mermaid
flowchart TD
  UI["User-facing surfaces"] -->|"render follower list"| Rel["DynamoDB user_relationships (edges)"]
  UI -->|"render follower count"| Stats["DynamoDB user_stats (counters)"]
  Feed["Latest From Following"] -->|"filter by latest_followed_at"| Rel
```

Worked example (conceptual records for one follow):

| Table | Key | What’s stored |
|---|---|---|
| `user_relationships` | (`user_id=alice`, `target_user_id=bob`) | timestamps + `latest_followed_at` to decide if Alice follows Bob |
| `user_stats` | (`user_id=bob`) | `followers = 123` shown on Bob’s profile |

🧠 Engineering knowledge: This is a classic **normalized edges + denormalized counters** pattern:
- Edges are needed to render lists (followers list, following list, mutuals).
- Counters are needed to render numbers quickly and to sort/rank (e.g., “most followed”).

### The “is following” rule (old logic)

In simple terms: A relationship is “active” if the most recent follow time is after the unfollow time.

📄 From the source: Their legacy aggregation logic (simplified here) is:

```js
isFollowingRelation(relation) {
  const followedAt = Math.max(
    relation.medium_followed_at,
    relation.twitter_followed_at,
    relation.facebook_followed_at
  ) || 0
  return !relation.medium_followed_at ||
    followedAt > relation.medium_unfollowed_at
}
```

🧠 Engineering knowledge (worked example):
- If `followedAt = 200` and `unfollowedAt = 150`, then \(200 > 150\) → active.
- If `followedAt = 120` and `unfollowedAt = 150`, then \(120 \le 150\) → inactive.

📄 From the source: Medium still uses this style of aggregation to determine relationships shown on follow pages, and the count shown on top is from the stats table while the list comes from the relationship table.

### Why `latest_followed_at` exists (new logic)

In simple terms: Instead of recomputing “max(timestamp)” on every read, Medium wanted one field that already stores the answer.

📄 From the source: `latest_followed_at` is intended to be:
- The max of follow timestamps (`twitter_followed_at`, `facebook_followed_at`, `medium_followed_at`) **or zero**.
- Zero if the max follow timestamp is less than `medium_unfollowed_at`.

📄 From the source: Examples given:
- Twitter import at time T → `latest_followed_at = T`.
- Follow then unfollow, where unfollow is later → `latest_followed_at = 0`.
- Follow from Twitter, unfollow, then refollow on Medium later → `latest_followed_at = medium_followed_at`.

🧠 Engineering knowledge (worked example, tiny numbers):

Rule of thumb:

```text
candidate = max(twitter_followed_at, facebook_followed_at, medium_followed_at)
latest_followed_at = 0 if candidate <= medium_unfollowed_at else candidate
```

Example relationship item:

| field | value |
|---|---:|
| `twitter_followed_at` | 100 |
| `facebook_followed_at` | 0 |
| `medium_followed_at` | 0 |
| `medium_unfollowed_at` | 120 |
| computed `latest_followed_at` | 0 |

Because the latest follow time (100) is not after the unfollow time (120).

🧠 Engineering knowledge: This turns a multi-field state machine into a **single derived field**. It’s faster, but only safe if you keep it consistent on every write path and if all backfills complete successfully.

### What went wrong: incomplete or inconsistent `latest_followed_at`

In simple terms: some relationship items had timestamp fields set, but `latest_followed_at` didn’t reflect them, so downstream features got a wrong “is following” answer.

📄 From the source: Medium saw cases like:
- `latest_followed_at = 0` even though some follow timestamp exists after `medium_unfollowed_at`.
- `latest_followed_at > 0` even though the user had unfollowed (unfollow time was greater).

🧠 Engineering knowledge (two minimal inconsistency examples):

Case A, `latest_followed_at` accidentally left at 0 (user is actually following):

| field | value |
|---|---:|
| `medium_followed_at` | 200 |
| `medium_unfollowed_at` | 0 |
| stored `latest_followed_at` | 0 |
| correct `latest_followed_at` | 200 |

Case B, `latest_followed_at` not cleared on unfollow (user is actually not following):

| field | value |
|---|---:|
| `medium_followed_at` | 200 |
| `medium_unfollowed_at` | 250 |
| stored `latest_followed_at` | 200 |
| correct `latest_followed_at` | 0 |

🧠 Engineering knowledge: These inconsistencies often come from:
- Partial migrations (job interrupted, not resumed).
- Multiple write paths (import job vs user follow vs cleanup job) not updating derived fields consistently.
- Bugs on “unfollow” paths (forgetting to clear derived fields).

Medium explicitly lists plausible causes and concludes “regardless, a backfill was in order”.

### The backfill plan: warehouse query + message-driven repair

In simple terms: use Snowflake to find the broken keys, then use SQS to distribute fixes to many workers.

📄 From the source: Reason for Snowflake:
- “Querying millions of entries on nonindexed columns is next to impossible” in DynamoDB.
- They already had hourly batch jobs to port DynamoDB to Snowflake.

📄 From the source: Query 1 finds relationships where `latest_followed_at = 0` but should be non-zero:

```sql
with new_follow_updates as (
  select
    user_id,
    target_user_id,
    medium_unfollowed_at,
    GREATEST(
      twitter_followed_at,
      facebook_followed_at,
      medium_followed_at
    ) as followed_at
  from user_relations
  where latest_followed_at = 0
  and followed_at > 0
)
select user_id, target_user_id
from new_follow_updates
where followed_at > medium_unfollowed_at;
```

📄 From the source: Query 2 finds relationships where unfollow should force `latest_followed_at = 0`:

```sql
select
  user_id,
  target_user_id
from user_relations
where
  medium_unfollowed_at > 0
  and latest_followed_at > 0
  and medium_unfollowed_at > latest_followed_at;
```

📄 From the source: Together, these returned **more than 180M rows**, exported to S3 as CSV.

📄 From the source: Each CSV row became an SQS message, consumed by processors that:
- Read the relationship in DynamoDB.
- Recompute `latest_followed_at`.
- Call `putUserRelationship` to update the relationship item.

### The bug: reusing `putUserRelationship` triggered counter updates

In simple terms: the backfill called a function that was written for user actions, and that function updates follower/following counters as a side effect.

📄 From the source: `putUserRelationship` accepts:
- `source_user_id`, `target_user_id`, `social_type`, `created_at` (epoch time)
and writes to relationship table, then updates stats table.

📄 From the source: The dangerous line in the backfill call chain was:

```js
return this._userSocialData
  .putUserRelationships(relationships)
  .thenBound(this._updateUserCounts, this) // Problem call
  .then((): boolean => true)
```

📄 From the source: Effect:
- For the **180M** relationships updated by the backfill, Medium also updated user counters **180M times**, even though stats were correct before the backfill.
- Result: users saw follower/followee counts inflate and then later deflate after the fix.

🧠 Engineering knowledge: There are two distinct classes of “write”:
- **Semantic writes** (user clicked follow): must update both edges and counters.
- **Corrective writes** (repair derived fields): must update edges/derived fields without changing semantic meaning.

The safest approach is separate code paths with explicit “side effects off” behavior, not reusing a function that chains callbacks.

### The second backfill: delta-correcting the stats table

In simple terms: Medium couldn’t replay “undo exactly the 180M counter updates” because they lost the original list, so they computed how wrong each user’s counters were and applied only the difference.

📄 From the source: Constraints:
- Snowflake mirrors DynamoDB hourly.
- “A couple weeks” passed since the first backfill.
- They didn’t want to “take the number of followers and followees from the user relationship table at face value” because of warehouse lag and ongoing live changes.

📄 From the source: Their approach:
- Compute counts from relationship table using `latest_followed_at > 0`.
- Compute diffs: `relationship_count - stats_count` (or equivalently `stats - relationship`, depending on sign convention).
- Send messages containing `(user_id, diff_followers, diff_followees)`.
- Processor updates stats by delta, ensuring there are no follow-up callbacks this time.

📄 From the source: Pseudocode shape:

```text
followees_diff = user_stats_followees - user_relationships_followees
followers_diff = user_stats_followers - user_relationships_followers
final_followers = user_stats_followers + followers_diff
final_followees = user_stats_followees + followees_diff
```

📄 From the source: Their Snowflake query (abridged) computed:
- followees per user by counting relationships with `latest_followed_at > 0`
- followers per user similarly (grouping by `target_user_id`)
- diffs vs stats table
- filter where diffs are non-zero

Worked example (from the source’s sample output):

| user_id | diff_followers | diff_followees |
|---|---:|---:|
| `abcde123` | -10324 | 0 |

Meaning: decrement that user’s follower count by 10,324.

🧠 Engineering knowledge: The delta strategy is a pragmatic way to avoid clobbering legitimate recent changes. It still relies on the relationship table being the “ground truth” for counts, and it relies on applying deltas idempotently.

### Idempotency and correctness in a message-driven backfill

In simple terms: if a processor applies the same delta twice due to retries, you will reintroduce wrong counts.

🧠 Engineering knowledge: SQS is commonly used with **at-least-once delivery** semantics, so duplicates can happen. To make the second backfill safe, you typically need one of:

- **Deduplication key stored in DynamoDB** (e.g., `backfill_run_id` + conditional update so you apply delta once per run)
- **Idempotent update formula** (hard here if your operation is “add delta”, because adding twice is wrong)
- **Exactly-once processing** infrastructure (expensive and uncommon)

💭 Assumption / hypothetical: A robust DynamoDB pattern is:
- Write a “backfill marker” item per `user_id` with `run_id`
- Or update stats row with a `last_applied_run_id` attribute using a conditional expression

The blog does not specify this, but it’s a key production concern for this architecture.

```mermaid
sequenceDiagram
  participant Q as SQS
  participant P as Processor
  participant Stats as DynamoDB user_stats

  Q->>P: Deliver message (user_id=bob, diff_followers=-3)
  P->>Stats: Apply followers += (-3)
  Note over P: Crash before ack
  Q->>P: Redeliver same message
  P->>Stats: Apply followers += (-3) again
```

Worked example (why “add delta” is not inherently idempotent):

| Starting `followers` | Delta | After once | After twice (wrong) |
|---:|---:|---:|---:|
| 100 | -3 | 97 | 94 |

### Why not just recompute and overwrite stats?

In simple terms: overwriting with a stale snapshot can erase real new follows/unfollows.

📄 From the source: Medium explicitly avoided taking relationship-derived counts “at face value” because the relationship table in Snowflake is updated hourly and changes can happen between snapshot and backfill execution.

🧠 Engineering knowledge (stale snapshot overwrite example):

| Time | Reality in DynamoDB | What Snowflake snapshot says | If you overwrite stats with snapshot |
|---|---:|---:|---:|
| 10:00 | Bob has 100 followers | 100 | OK |
| 10:30 | Bob gets +5 new followers | still 100 until next export | Snapshot is stale |
| 10:45 | You run a job that sets `followers = 100` | 100 | You erase the legitimate +5 |

🧠 Engineering knowledge: This is a common warehouse-backfill trap:
- A warehouse is great for “find candidates” and “compute aggregates”.
- It is not a transactional mirror of your online database.

## 6. Scaling & performance math

📄 From the source: The job size was **180M+ relationship keys**.

💭 Assumption / hypothetical: Suppose you run processors that can each do:
- 50 relationship fixes per second end-to-end (read + compute + write) including network latency

Then:
- Total work \(= 180,000,000\) messages
- Throughput with \(N\) workers \(= 50N\) messages/sec
- Time \(= 180,000,000 / (50N)\) seconds

Examples:
- If \(N = 100\): throughput 5,000 msg/s → ~36,000 sec → **~10 hours**
- If \(N = 20\): throughput 1,000 msg/s → **~50 hours**

🧠 Engineering knowledge: Real bottlenecks in this shape are usually:
- **DynamoDB write capacity** (you’re doing many writes to hot partitions if keys aren’t evenly distributed)
- **Network latency** (point reads/writes dominate)
- **Downstream side effects** (exactly the bug here: doing counter updates doubles write load)

How the design addresses bottlenecks:
- Snowflake does the heavy scan/aggregation work offline.
- SQS allows horizontal scaling of processors and backpressure control.
- The intended per-message DynamoDB update is a small point write, not a table scan.

At 10x / 100x scale:
- 10x relationships (1.8B) makes “accidental side effects” catastrophic, not just annoying.
- 100x makes it impossible without careful throttling, idempotency, and perhaps a redesigned data model (e.g., per-user partitioning or streaming maintenance of derived fields).

## 7. Design decisions & alternatives

### Why keep both an edge table and a stats table?

In simple terms: lists need edges, UIs need counts, and you don’t want to count edges on every page view.

Comparison:

| Approach | Pros | Cons | When to choose |
|---|---|---|---|
| Edge table + stats counters (Medium) | Fast reads for counts, supports follower lists | Counter drift risk, backfills are risky | High read traffic UIs, acceptable eventual consistency |
| Count on read from edges | Always correct counts | Expensive, slow, complex at scale | Small scale systems, or where correctness beats latency |
| Maintain counts via stream processing | Can be consistent and auditable | More infra and operational complexity | When you already have event streams and need strong observability |

### Alternative: avoid derived-field backfills by computing `latest_followed_at` on write

In simple terms: if every write path updates `latest_followed_at` correctly, you don’t need periodic backfills.

🧠 Engineering knowledge: In practice, multiple historical write paths (imports, migrations) create gaps, so you still need “data hygiene” jobs.

### Alternative: make `putUserRelationship` configurable to disable side effects

In simple terms: add an explicit flag like `updateCounts=false` for backfills.

Pros:
- Reduces risk of reusing the wrong function

Cons:
- Flags can be misused; you still need tests and review.

### Alternative: recompute stats from edges using a stronger snapshot

In simple terms: take a consistent snapshot of edges, compute counts, then overwrite stats.

🧠 Engineering knowledge: This requires either:
- A strongly consistent snapshot mechanism (hard in DynamoDB without careful design), or
- Temporarily pausing writes (unacceptable for many consumer products).

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| Backfill calls production logic with side effects | User reports, anomalous counter metrics, audit diffs | Wrong follower counts at large scale | Run a corrective backfill (as Medium did) | Separate “repair” code paths, code review checklists, backfill dry-runs |
| Duplicate SQS messages | Mismatch between expected and actual deltas, repeated updates | Counters drift again, double-applied deltas | Recompute diffs and reapply carefully | Idempotency keys, conditional updates, dedup store |
| Warehouse lag / stale snapshot | Post-backfill drift, unexpected deltas | Overwrites or incorrect diffs | Prefer delta approach, rerun with fresher snapshot | Shorter lag, watermarking, annotate snapshot times |
| Processor overload / throttling | SQS backlog, DynamoDB throttling metrics | Backfill takes too long, partial completion | Scale workers, throttle, resume | Capacity planning, adaptive rate limiting |
| Partial backfill (job stops mid-run) | Remaining mismatches, incomplete coverage | Some users still see wrong relationships | Resume from saved keyset | Save datasets, checkpointing, run-id tracking |
| Hot partitions in DynamoDB | Elevated latency/throttles for specific keys | Slower backfill and degraded online traffic | Backoff and repartition if needed | Better partition key design, spread work, adaptive batching |
| Incorrect diff computation | Large unexpected diff distributions | Over-correction of counts | Roll back using saved pre-backfill data | Validate on samples, invariants, canaries |

📄 From the source: Medium explicitly recommends saving pre-backfill data “as a keepsake” for comparison and “in case anything goes awry”.

## 9. Critical evaluation

### Strengths

- 📄 From the source: Using Snowflake to identify broken rows avoids DynamoDB scans.
- 📄 From the source: Message-driven processors scale horizontally and make a 180M-row repair feasible.
- 📄 From the source: The second backfill’s **delta strategy** reduces risk of clobbering legitimate recent changes.

### Weaknesses / hidden assumptions

- 🧠 Engineering knowledge: Reusing production logic for backfills is risky because “business logic” often includes side effects (counters, cache invalidation, analytics events).
- 🧠 Engineering knowledge: The delta approach assumes relationship-derived counts are closer to truth, and that applying diffs is safe under retries (idempotency must be designed).
- 🧠 Engineering knowledge: Hourly snapshots imply a moving target. Even if you don’t overwrite, diffs computed from a snapshot can become stale before you apply them.

### Improvements (practical)

- 🧠 Engineering knowledge: Create dedicated backfill APIs that do **one thing** (e.g., “set `latest_followed_at` to computed value”) and do not trigger counters.
- 🧠 Engineering knowledge: Add invariants and validations:
  - After backfill, sample-check that `latest_followed_at` matches `max(followed_at)` and unfollow rule.
  - Compare follower counts against relationship-derived counts within a tolerance.
- 🧠 Engineering knowledge: Add run IDs + idempotency guards to delta backfills.
- 🧠 Engineering knowledge: Keep “pre-image” datasets (the source’s advice) and also keep “post-image” datasets so you can diff and audit completion.

## 10. Interview angle (Staff / Principal)

### How to present this design in an interview

Explain it as a story of:
- A **denormalized data model** (edges + counters + derived field)
- A **data correctness incident** caused by a backfill
- A scalable **warehouse + queue + worker** repair system
- Lessons about **side effects**, **idempotency**, and **validation**

### Follow-up questions (with answers)

**Q1: Why not query DynamoDB directly to find broken rows?**  
📄 From the source: The needed filters are on non-indexed columns, so querying would require expensive scans.  
🧠 Engineering knowledge: Warehouses are designed for scans and aggregations, operational DBs are designed for keyed access.

**Q2: What’s the core bug in the first backfill?**  
📄 From the source: The backfill called `putUserRelationship`, which chained a callback to `_updateUserCounts`, causing unintended counter updates.

**Q3: Why is updating counters during a backfill so dangerous?**  
🧠 Engineering knowledge: Because backfills touch huge numbers of rows, any side effect becomes amplified. Also, counters represent semantics (“a user followed someone”), not just derived state.

**Q4: Why did Medium avoid overwriting stats from relationship-derived counts?**  
📄 From the source: Relationship snapshots in Snowflake are hourly and live follows/unfollows can happen between snapshot and backfill execution, so overwriting could introduce new errors.

**Q5: How would you make the second delta backfill safe under retries?**  
🧠 Engineering knowledge: Add idempotency keys and conditional updates (e.g., apply each user’s delta once per `run_id`), or store per-user “applied” markers.

**Q6: What tests or validations would you require before running a 180M-row backfill?**  
🧠 Engineering knowledge:
- Run on a small canary cohort first.
- Validate invariants on sampled rows.
- Ensure side effects are disabled.
- Ensure you can roll back (saved datasets, run IDs).

### Common mistakes

- Treating “backfill” as “just run prod code in a loop”.
- Not saving the input dataset, so you can’t reproduce or audit.
- Not designing for retries and duplicates in the queue.
- Overwriting live counters from a stale snapshot.

## 11. Key insights & reusable patterns

- **Separate semantic writes from corrective writes.**
- **Use warehouses to find anomalies,** not operational DB scans.
- **Distribute bulk repair through a queue** with throttling and backpressure.
- **Expect backfills to fail** and design resumability and auditability up front.
- **Denormalized counters are a correctness liability** unless you invest in invariants and validation.

## 12. Common misconceptions

- “Backfills don’t change meaning, they only fix data.”  
  Backfills can absolutely change user-visible meaning if they trigger side effects (as in this incident).

- “If the warehouse has the data, it’s safe to overwrite production state.”  
  Warehouse data often lags and is not transactionally consistent with the online DB.

- “Using an existing function is safer than writing new backfill code.”  
  Reuse is good only if the function’s side effects match the backfill’s intent. Callbacks can surprise you at scale.

## 13. Revision cheat sheet

- **Edges vs counters:** relationship table lists are ground truth; stats table counts are cached/denormalized.
- **`latest_followed_at`:** derived field intended to encode “active follow”.
- **Root cause:** backfill reused `putUserRelationship` which also updated stats via `_updateUserCounts`.
- **Blast radius:** >180M relationships processed, counters changed at that scale.
- **Fix:** compute per-user diffs and apply delta updates, avoiding callbacks.
- **Rule of thumb:** backfill code must be idempotent and side-effect-free unless explicitly intended.

## 14. Self-test questions

1) Why was Snowflake used instead of DynamoDB queries to find broken relationships?
<details><summary>Answer</summary>
📄 From the source: DynamoDB queries on non-indexed columns are impractical at scale, so they used hourly exports to Snowflake and queried there.
</details>

2) What is the purpose of `latest_followed_at`, and how is it supposed to be computed?
<details><summary>Answer</summary>
📄 From the source: It should be the max of the follow timestamps or zero, and it should be zero when the max follow timestamp is less than the unfollow timestamp.
</details>

3) Why did the first backfill change follower counts?
<details><summary>Answer</summary>
📄 From the source: The backfill called `putUserRelationship`, which chained `_updateUserCounts`, so updating relationships also updated follower/followee counters.
</details>

4) Why is overwriting stats from relationship-derived counts risky in the presence of warehouse lag?
<details><summary>Answer</summary>
📄 From the source: Live follows/unfollows can happen between the snapshot and the backfill execution, so overwriting could introduce new errors.
</details>

5) What is the delta strategy in the second backfill?
<details><summary>Answer</summary>
📄 From the source: Compute the difference between counts derived from relationships (`latest_followed_at > 0`) and the stats-table counts, then apply that difference to correct stats.
</details>

6) In a queue-driven backfill, what failure mode makes idempotency critical?
<details><summary>Answer</summary>
🧠 Engineering knowledge: Message retries and duplicate deliveries can cause the same update to be applied twice unless the update is idempotent or deduplicated.
</details>

7) What are two practical safeguards you would add before running a backfill of 180M messages?
<details><summary>Answer</summary>
🧠 Engineering knowledge: Canary runs + sampled invariant checks, and saved input datasets with run IDs/checkpointing for reproducibility and rollback.
</details>

## ✅ Source coverage map

| Source section / point | What it says (1 line) | Where covered in this note |
|---|---|---|
| Intro incident | Users saw follower counts spike then drop, it was a data problem | 📰 intro, TL;DR |
| Motivation | “Latest From Following” missing/wrong authors during relational shift | 📰 intro, §2 |
| Definition of backfill | Correct data without changing core components, but theirs broke stats | 📰 intro, §1 Backfills, §5 bug |
| “Three things happen when you follow” | Relationship row + increment followees + increment followers | 📰 “What happens…”, §4 normal flow |
| Two DynamoDB tables | Relationship table + stats table | 📰, §5 data model |
| Relationship table columns list | user_id, target_user_id, timestamps, latest_followed_at | §5 data model |
| Stats table columns list | user_id, followers, followees | §5 data model |
| Current follow scenario | Follow creates row, sets medium/latest times, increments counters | §4 normal flow, §5 bug context |
| Current unfollow scenario | Unfollow updates row, zeroes latest, decrements counters | §4 normal flow, §5 timestamps logic |
| `putUserRelationship` code | Switch on social type sets timestamps, then updates counts | §5 bug section |
| Old Medium data (pre-2016 imports) | Twitter/Facebook imports incremented stats, relationships computed by max timestamp | 📰 “Old Medium data”, §5 old logic |
| `isFollowingRelation` function | How Medium decides follow relationship using timestamps | §5 old logic |
| Followers number vs list | Number from stats table, list from relationship table | §5 old logic/data model |
| Image: follower UI screenshot | Illustrates count vs list concept | §5 old logic/data model (explained textually) |
| New column (circa 2016) | `latest_followed_at` created as source of truth, backfilled | 📰 “new column”, §5 why exists |
| Examples of `latest_followed_at` | Three example scenarios with timestamps | §5 why exists (summarized) |
| Problem prompting backfill | `latest_followed_at` incomplete or unfollows not reflected | §2, §5 “what went wrong” |
| Need Snowflake | DynamoDB nonindexed queries too hard, hourly export exists | §5 backfill plan |
| Snowflake query 1 | Find relationships where `latest_followed_at=0` but should be non-zero | §5 backfill plan (query shown) |
| Snowflake query 2 | Find relationships where unfollow should zero `latest_followed_at` | §5 backfill plan (query shown) |
| 180M rows number | Queries returned 180M+ rows combined | 📰 backfill retelling, §6 |
| Export to S3 CSV | Save key pairs to S3 for backfill | 📰 backfill retelling, §5 plan |
| Workflow diagram | CSV → SQS → processors → DynamoDB updates | §3 architecture diagram, §4 sequence |
| Problem callout | Callback `_updateUserCounts` caused stats updates | §5 bug section |
| “Flipped the tables” | Fixed relationships but broke stats, stats were correct before | 📰 bug retelling, §5 bug section |
| Second backfill motivation | Lost original list after weeks, avoid overwriting from ephemeral edges | 📰 second backfill retelling, §5 second backfill |
| Delta pseudocode | Add difference to stats to undo accidental increments | §5 second backfill |
| Delta query | Compute followers/followees from relations, compare to stats, filter diffs | §5 second backfill |
| Diff example | `diff_followers = -10324` decrements followers by 10,324 | 📰 second backfill retelling, §5 worked example |
| “No callbacks this time” | Ensure stats update has no follow-up callbacks | §5 second backfill + ops notes |
| Takeaways list | Check code intent, save data pre-backfill, double-check completion | 📰 takeaways, §8 ops, §11 patterns |

## References

- [How Medium counts your followers, and the backfills that disrupted it](https://medium.engineering/counting-your-followers-facbfafe45d9) (Medium Engineering, 2020-11-24)
