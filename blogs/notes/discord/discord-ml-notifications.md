# Building delightful notifications using ML (Discord) — Explained

> **Source:** [Building delightful notifications using ML](https://discord.com/blog/building-delightful-notifications-using-ml) · Discord · 2020-10-29  
> **Related sources used:** [NEP: Notification System and Relevance (Pinterest)](https://medium.com/pinterest-engineering/nep-notification-system-and-relevance-a7fff21986c7) · [Machine-learning notification service (US Patent)](https://exa.ai/library/legal/patent/0sj4q0cqv5t)  
> **Access notes:** Fully accessible via WebFetch for the Discord blog and the Pinterest article; the patent mirror was accessible as text and used for architectural details and pacing/candidate-generation concepts.  
> **Reading time:** ~50 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

📄 From the source: Discord argues that “delightful notifications” are hard because you need to get three things right at once:

- **Right content** (tell me about the right stuff),
- **Right time** (don’t interrupt me at the wrong moment),
- **Right surface** (email vs push vs in-app, etc.).

📄 From the source: User feedback (opens, clicks, ignores, unsubscribes) provides signal, but it’s delayed — which is exactly why they say **machine learning (ML)** is useful. The post is written as a “start simple, then add layers” outline for building an ML-first notification system.

📄 From the source: Note on the page date — the Discord page shows **August 12, 2022** as the publish date (this note’s header date may differ).

### Step 1: List the inputs (where notification candidates come from)

📄 From the source: Discord groups notification inputs into categories:

1. **Direct messages (DMs)**: can be urgent, important-but-not-urgent, or spam/scam.
2. **Mentions/tags**: the system may need to decide how interruptive a ping should be, especially at high volume (they use an example of millions of people tagging a celebrity).
3. **Posts from followed users/topics** (“connected content”).
4. **All posts** (“unconnected content”), e.g., everything in a large server.
5. **Creator/platform-driven** notifications: promotions, recommendations, join suggestions, friend suggestions, etc.

### Step 2: List the channels (where you can notify)

📄 From the source: Channels are notification “surfaces” the platform pushes to the user (not surfaces the user navigates to intentionally, like a home feed). They list:

1. **Email** notifications (often filtered into “promotions”).
2. **Push notifications** (mobile).
3. **In-app notifications** for logged-in users (they cite examples like games).
4. **Notification inbox/tab** (often a superset of push; may also badge the app icon).
5. **Updating an existing notification** (instead of creating many separate ones), e.g., collapse “250 likes” into one updated row in the inbox.

### Step 3: Insert a decision-maker: the Smart Notification System (SNS)

📄 From the source: The first architectural leap is to put a **Smart Notification System (SNS)** in the middle:

Inputs → **SNS** → Channels

📄 From the source: SNS makes two key decisions for each candidate notification:

- **Drop vs send**
- If send, **which channel**

📄 From the source: To learn over time, the system must also **log user interactions** with notifications — but those interactions happen later (delayed feedback). The blog notes this “closed loop” requirement even when diagrams omit it for simplicity.

### Step 4: Acknowledge that channels themselves can be “smart”

📄 From the source: Channels differ:

- Some are **synchronous** (deliver immediately).
- Some are **asynchronous** (operate on a cadence, like daily email digests).
- Some are **not idempotent** (you can’t update an already-sent push), while others (like an inbox/tab) *can* update an existing item.

📄 From the source: For “smart channels,” the SNS may enqueue/store notification data for the channel to consume and optimize (instead of “fire-and-forget sending”).

### Step 5: Some notifications stay relevant later (the “reconsider” problem)

📄 From the source: Some notifications (email digests, notable push summaries) may be worth sending **later** even if not sent right away. That implies a “reconsider later” loop.

📄 From the source: The problem is scale: reconsidering older content independently for each user can become huge when you have millions of users and millions of messages.

📄 From the source: Their proposed solution is **Smart Inputs**: notification generators that run periodically and decide:

- what to send,
- whom to send,
- when to send,

based on what exists and what has already been sent — which removes the need for SNS to hold an enormous per-user “reconsider list.”

### Step 6: Put it together as a real stack

📄 From the source: In a “consumer internet company like Discord,” the industrial stack includes:

- **Simple inputs**: “creator went live,” direct messages.
- **Smart inputs**: email digest, “inorganic push” (notable posts chosen by the platform).
- **Smart channel**: notification inbox/tab that can batch, dedupe, and update items.

### Key design choice: separate the ML brain from the platform machinery

📄 From the source: They recommend separating:

- a **Notifications Platform** service that owns intake, routing, delivery to channels, and system guarantees, from
- an ML-driven **Smart Notification Service** (the “brain”) that the platform calls to decide drop/send/channel.

This separation lets platform engineering and ML teams work in parallel and keeps responsibilities clean.

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| Discord | The company publishing the “delightful notifications using ML” design outline. |
| Notification | A platform-initiated message meant to bring the user back or keep them informed (as opposed to content the user actively browses). |
| Notification system | The end-to-end pipeline from event generation → decisioning → delivery → logging user outcomes. |
| Delightful notifications | Discord’s goal: the right content at the right time on the right surface with minimal annoyance. |
| Machine learning (ML) | Statistical models used to predict which notifications are worth sending and on which channel. |
| User feedback | Signals like open/click/ignore/unsubscribe that tell the system whether notifications were good; used as training labels. |
| Delayed feedback | The fact that labels arrive later (minutes/hours/days), not at the time of decisioning. |
| Input | A source of notification candidates (DMs, mentions, posts, recommendations). |
| Candidate notification | A potential notification item that the system could send or drop. |
| Direct message (DM) | 1:1 or group messages that often carry an expectation of being notified. |
| Spam / scam DM | Unwanted DMs that the system should suppress or route differently. |
| Mention / tag | A user being referenced in content; can be high-volume and interruptive. |
| Connected content | Posts from users/topics the recipient explicitly follows. |
| Unconnected content | Posts not directly “followed,” e.g., all messages in a large community/server. |
| Creator/platform-driven notifications | Notifications generated by the platform itself (promotions, recommendations, join suggestions). |
| Channel | The surface by which the platform reaches out to a user (email, push, in-app, inbox). |
| Surface | Another word for a channel destination UI (e.g., notification tab/inbox). |
| Email notification | A channel that may be batched/cadenced and often filtered by the email provider. |
| Push notification | A mobile OS notification; typically non-idempotent once sent. |
| In-app notification | A notification rendered inside the app when the user is active/logged in. |
| Notification inbox/tab | A UI surface that can hold a history of notifications and may allow updating/collapsing items. |
| Badging | Showing a badge count on an app icon to indicate unseen notifications. |
| Updating an existing notification | Replacing/collapsing many similar events into one evolving item (e.g., likes) to reduce spam. |
| Idempotent (channel behavior) | A channel is “idempotent” here if it can update/merge notifications instead of creating many separate ones. |
| Synchronous channel | A channel that delivers immediately (or close to immediately) after decisioning. |
| Asynchronous channel | A channel that delivers on a schedule/cadence (e.g., daily digest), requiring storage/queues. |
| SNS (Smart Notification System) | The decision layer between inputs and channels that chooses drop vs send and the channel. |
| Decision maker | The SNS role: central policy + ML that decides what the user sees. |
| Drop vs send | The core binary decision for each candidate notification. |
| Smart channel | A channel that has its own queue/store and optimization logic (batching, dedupe, formatting). |
| Smart input | A periodic notification generator (like a digest) that selects items over a lookback window and decides timing/recipients. |
| Reconsider loop | Re-evaluating older items later for potential notification (expensive at scale if done per user centrally). |
| Digest | A batched periodic notification containing multiple items (often via email). |
| Inorganic push notifications | Platform-selected push notifications (not directly triggered by a new DM/mention), e.g., “notable posts.” |
| Logging interactions | Recording user actions (open/click/ignore) so the system can learn and be evaluated. |
| Training data | Past notifications and user outcomes used to train ML models. |
| Selection bias | Data distortion when you only observe outcomes for items the system chose to send. |
| Feedback loop | A dynamic where the system’s choices influence what data it collects, which can reinforce biases. |
| Candidate generation | Producing a pool of possible notifications before ranking/selection. |
| Ranking | Scoring and ordering candidates so the system can choose a subset to send. |
| Pacing | Rate control: limiting how many notifications a user receives to avoid fatigue and spam. |
| Notification fatigue | User annoyance and disengagement caused by too many or poorly timed notifications. |
| Policy engine | A rules-and-constraints layer (limits, dedupe, preferences, safety) that sits around/above ML scores. |
| Dedupe | Collapsing duplicates so the same “thing” doesn’t notify the user repeatedly. |
| Diversity constraints | Rules to avoid over-sending one type of notification and to broaden coverage across categories. |
| User preferences / opt-outs | Per-user settings that must be enforced regardless of ML score. |
| Safety constraints | Hard rules preventing unsafe/abusive notifications, even if ML would predict engagement. |
| Notifications Platform | The “plumbing” service responsible for reliable intake and delivery to channels. |
| Smart Notification Service (ML service) | The ML-driven module that advises the platform whether/where to notify for each candidate. |
| Pinterest NEP | A related Pinterest engineering article used elsewhere in this note for additional production notification-system detail. |
| Relevance (notifications) | Predicting whether a notification is likely to matter to a user; used for ranking/selection. |
| US Patent (notification service) | A referenced patent mirror used in this note for extra architectural ideas (candidate generation, pacing concepts). |
| PID controller | A control-system component referenced elsewhere in this note (via related sources) for keeping send volumes on target. |

## TL;DR (5 bullets max)

- **Discord’s core insight is architectural**: put a **Smart Notification System (SNS)** between “notification producers” and “delivery channels” to decide *send vs drop* and *which channel*, and to log delayed feedback for ML. 📄
- **You need “smart channels” and “smart inputs”**: some channels (email, push) operate on their own cadence and need queuing/batching; some inputs (digests) should periodically reconsider older content so SNS doesn’t keep huge per-user “reconsider” state. 📄
- **ML is only useful if the system is built for learning**: you must log outcomes, handle delayed labels, and avoid feedback loops that make training data biased. 📄/🧠
- **A production SNS is really a policy engine**: it enforces rate limits, dedupe, diversity, user preferences, and safety constraints on top of ML scores. 📄/🧠
- **Comparable systems (Pinterest NEP) add explicit policy control** like randomization logs + PID controllers to align send volumes while iterating quickly. 🧠📄

## 1. Prerequisites — concepts you need first

- **Notification “surface/channel”**
  - Where the notification appears: push, email, in-app inbox, badges, notification tab.
- **Synchronous vs asynchronous channels**
  - Synchronous: deliver immediately (e.g., in-app notifications).
  - Asynchronous: batched or scheduled (e.g., daily email digests). 📄
- **Eligibility, pacing, and fatigue**
  - Rules that cap or space notifications to prevent annoyance/spam.
- **Candidate generation vs ranking**
  - Generate possible notifications (events) → rank/select a few to send.
- **Delayed feedback**
  - Whether a notification was opened/clicked/unsubscribed is observed later (minutes/hours/days), not at decision time. 📄
- **Selection bias / feedback loops**
  - If you only show “high-score” candidates, your training data won’t represent the full candidate distribution.

## 2. The problem

### Context and requirements (functional + non-functional)

📄 From the source: Discord has many “inputs” that can generate notifications (messages, mentions, content), and many “channels” to deliver them. Without coordination, users get:

- too many notifications
- redundant notifications
- notifications via the wrong channel at the wrong time

Functional requirements:

- Decide for each candidate notification: **drop vs send**, and if send, **which channel**. 📄
- Support channels that are **idempotent or not** (some surfaces can update an existing notification; others can’t). 📄
- Support notifications that remain relevant later (digests, push summaries). 📄

Non-functional requirements:

- **Throughput**: events at platform scale.
- **Consistency**: preferences and opt-outs enforced.
- **Learnability**: must log outcomes to improve. 📄

### Previous architecture and why it broke

📄 From the source: a simple direct pipeline “input → channel” can’t optimize globally across types/channels, and it’s hard to learn because feedback is delayed and channels behave differently.

### Why the new solution is necessary

📄 From the source: insert a “decision maker” layer (SNS) between inputs and channels; store/log outcomes; add smart channels and smart inputs to keep the system scalable and optimizable.

## 3. The solution at a glance

### One high-level diagram

```mermaid
flowchart LR
  IN["Inputs (events)"] --> SNS["Smart Notification System"]
  SNS --> CH["Channels (surfaces)"]
  CH --> U["User"]
  U --> LOG["Delayed interaction logs"]
  LOG --> TRAIN["Training + evaluation"]
  TRAIN --> SNS

  SNS --> SQ["Smart channel queues/stores"]
  SI["Smart inputs (digests)"] --> SNS
```

### One-paragraph explanation

📄 From the source: Discord’s SNS sits between notification generators (“inputs”) and delivery surfaces (“channels”). For each candidate, SNS decides to drop or send, and if send, routes it to the best channel. Because many channels are asynchronous (email, push), SNS sometimes writes to a per-channel queue/store (“smart channels”) rather than delivering immediately. Some notifications may become relevant later; rather than keeping a massive “reconsider list” in SNS, Discord proposes “smart inputs” that periodically generate digest-style notifications by looking at older content and past sends. Critically, SNS logs delayed user interactions so ML models can be trained and improved over time.

## 4. How it works — step by step

### Running example introduced here

User “Asha” is:

- in 50 servers (some high-volume)
- opted into push + email
- tends to open push in the evening and email digest in the morning 💭

Events happen:

- “Direct message mention” (high urgency)
- “Popular message in a server she follows” (medium urgency)
- “Several messages across a day” (digestable)

### End-to-end flow

1. **Inputs emit candidate events** (DM mention, server highlights, friend activity). 📄  
2. **SNS normalizes events** into a common schema (user, content id, type, metadata). 🧠  
3. **SNS computes features**:
   - user preferences/opt-outs
   - last-send times (fatigue)
   - content features (author, channel, popularity)
   - historical engagement patterns (time-of-day) 🧠
4. **SNS ranks / scores** candidates, then applies **policy constraints** (caps, dedupe, diversity). 🧠
5. **SNS routes to channel**:
   - urgent: send immediately via in-app/push
   - non-urgent: enqueue to a smart channel store for batching (email/push digest). 📄
6. **Channels deliver** at their cadence; some channels can update/replace prior notifications. 📄
7. **Delayed feedback is logged** (open/click/disable/unsub). 📄
8. **Models + policies are retrained/tuned**; rollouts are monitored to avoid regressions. 🧠

### Sequence diagram (implementation view)

```mermaid
sequenceDiagram
  participant P as Producer (event source)
  participant SNS as SNS (decision layer)
  participant SC as Smart channel store
  participant Push as Push channel
  participant Email as Email channel
  participant User as User
  participant Log as Interaction log

  P->>SNS: Candidate event
  SNS->>SNS: Eligibility + features + scoring
  alt Immediate send
    SNS->>Push: Send push
    Push-->>User: Notification
  else Async/batched
    SNS->>SC: Write event for channel
    SC->>Email: Batch/schedule
    Email-->>User: Digest email
  end
  User-->>Log: Open/click/ignore/unsub (delayed)
  Log-->>SNS: Training data + diagnostics
```

## 5. Deep dive — internals

### 5.1 Smart channels: queues, idempotency, and cadence

📄 From the source:

- Some channels are asynchronous and operate on their own cadence (e.g., daily emails).
- Not all channels are idempotent; some prefer to optimize their own product experience.
- For “smart channels”, notification data is sent to a storage/queue for the channel to consume and optimize.

🧠 Engineering knowledge: channel implementation patterns

- **Smart channel store** is often a KV keyed by `(user_id, channel)` with:
  - pending candidates
  - last-send timestamps
  - aggregation state (e.g., “5 new messages in #channel”)
- Channels can implement:
  - **replace/update** (collapse multiple events into one notification)
  - **batching** (send at a time window)
  - **channel-specific rendering** (subject lines vs push text)

### 5.2 The “reconsider loop” problem and smart inputs

📄 From the source: Some notifications remain relevant later (email digest, push summaries). Reconsidering every old message for every user would be too expensive; Discord suggests moving this responsibility to “Smart Inputs” that periodically look at older content and what’s already been sent.

🧠 Engineering knowledge: what this avoids

- SNS doesn’t need a huge per-user list of “things to reconsider”.
- Digest logic becomes specialized per notification type (“daily digest”, “weekly recap”).

### 5.3 ML tasks in an SNS: what you can actually model

📄 From the source: SNS needs logging because user interaction is delayed; this enables learning and optimization.

🧠 Engineering knowledge: typical prediction heads

- **Engagement**: open/click probability (per channel)
- **Negative outcomes**: unsubscribe/disable probability
- **Session lift**: probability of returning within X hours/days
- **Channel preference**: push vs email vs in-app
- **Send-time optimization**: best time-of-day/day-of-week

📄 From Pinterest NEP (as a concrete reference): NEP uses a multi-head model predicting push open, email click, unsubscribe, plus session labels; it uses content/user features and user sequences with transformer components. It logs both “production sends” and randomized variants (random send/no-send) for evaluation/policy tuning. ([NEP article](https://medium.com/pinterest-engineering/nep-notification-system-and-relevance-a7fff21986c7))

### 5.4 Learning with delayed feedback: logging and bias control

📄 From Discord: interactions are delayed; logging is required.

📄 From Pinterest NEP: logging strategies include:

- sampling sent notifications for training
- “random send” and “greedy” variants for evaluation and policy tuning

🧠 Engineering knowledge: why randomization matters

- If you only log the top-scored items you send, you can’t estimate what would have happened if you had sent something else.
- Randomized exploration (small %) improves the ability to learn unbiased estimators and tune thresholds.

### 5.5 Policy layer: constraints, caps, and volume control

📄 From Discord: SNS decides drop/send and channel; it must incorporate channel nuances and idempotency.

🧠 Engineering knowledge: the policy layer usually enforces:

- per-user daily caps
- per-type caps (e.g., “at most 1 highlight push per day”)
- deduplication (same content across surfaces)
- diversity (don’t send 5 notifications about the same server)
- safety/privacy constraints (don’t leak muted servers or blocked users)

📄 From Pinterest NEP: they compute a linear utility from model predictions and apply per-segment thresholds; they also built a PID controller to tune thresholds to align send volume to targets. ([NEP article](https://medium.com/pinterest-engineering/nep-notification-system-and-relevance-a7fff21986c7))

📄 From the patent mirror: the described system includes an audience selection service, pacing/cadence decisions, candidate generation, and smart channels that decide which surface and when to send. ([Patent mirror](https://exa.ai/library/legal/patent/0sj4q0cqv5t))

### 5.6 Storage + compute: practical scaling decisions

🧠 Engineering knowledge:

- **Event volume** can be huge; you need backpressure and cheap storage for pending candidates.
- **Feature freshness** matters (e.g., last-send time, current engagement).
- **Serving latency**: push can tolerate small delays; in-app inbox may require sub-100ms.

📄 From Pinterest NEP: they cache user features for consistency between send-time features and engagement-time logging; they run real-time inference on a GPU cluster for throughput. ([NEP article](https://medium.com/pinterest-engineering/nep-notification-system-and-relevance-a7fff21986c7))

## 6. Scaling & performance math

💭 Assumption / hypothetical: Suppose Discord-like scale:

- 50M DAU
- 500M notification candidate events/day

Average candidate rate:

- \(500\text{M} / 86400 \approx 5,800\) events/sec (average), with spikes much higher.

### Why you need batching and “smart inputs”

If you tried to keep a reconsider list for “older content might be relevant later” per user:

- even 100 pending items/user would be \(5\text{B}\) items at 50M users → not feasible.

Smart inputs turn it into:

- periodic jobs per segment/user bucket
- compact state: “what has already been sent”

### Throughput for scoring

If you score 5,800 events/sec and each scoring call costs 1 ms CPU, that’s ~5.8 CPU-seconds/sec ⇒ ~6 vCPUs *just for scoring*, ignoring overhead. Real systems also fetch features, write logs, do policy evaluation, and handle spikes; so you design for large headroom and/or micro-batching.

## 7. Design decisions & alternatives

| Design | Pros | Cons |
| --- | --- | --- |
| **No SNS (producers send directly)** | Simple | No global optimization; hard to learn; inconsistent user experience |
| **SNS with only rules** | Predictable; easy to debug | Doesn’t personalize well; brittle as products scale |
| **SNS with ML + policy (Discord approach)** | Personalization + control; improves over time | Requires logging infra, experiments, and careful bias control |

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
| --- | --- | --- | --- | --- |
| **Notification storm (spam)** | Send-rate alarms; user complaints | Unsubscribes/disable | Kill-switch per type/channel | Hard caps; staged rollouts; anomaly detection |
| **Delayed label pipeline broken** | Missing engagement logs | Model training stops/degrades | Backfill; revert to older model | Monitoring on log volumes + lag |
| **Model regression** | A/B metrics drop; unsub spikes | User experience harm | Roll back model/policy | Canary experiments; guardrails |
| **Feature staleness** | Drift in open rates; data freshness monitors | Wrong pacing decisions | Fall back to coarse rules | Feature-store SLAs; caching with TTL |
| **Idempotency bugs** | Duplicate pushes/emails | User annoyance | De-dupe repair scripts | Stable keys per (user, content, type) |
| **Privacy/opt-out breach** | Audit alerts | Trust breach | Incident response | Hard enforcement in policy layer; immutable preference store |

## 9. Critical evaluation

- **Strengths**
  - 📄 Clear separation: SNS decides; channels deliver; logs feed learning.
  - 📄 Smart inputs avoid unbounded reconsider state.
  - 🧠 The approach generalizes: any multi-surface platform can adopt this.

- **Weaknesses / risks**
  - 🧠 Feedback loops: optimizing opens can increase unsubscribes if fatigue modeling is weak.
  - 🧠 Cold start: new notification types need exploration and safe caps.
  - 🧠 Hard to attribute causality without careful randomization.

- **Improvements**
  - 🧠 Add formal “counterfactual logging” with randomization per segment (Pinterest-style) to better tune policies.
  - 🧠 Build a unified “global user budget” across all notification types.
  - 🧠 Model “long-term retention vs short-term opens” explicitly (multi-objective).

## 10. Interview angle (Staff / Principal)

### How to present this design in an interview

- Present SNS as a **platform**: “orchestration + policy + learning”.
- Walk through:
  - event schema
  - scoring
  - policy constraints
  - smart channels
  - logging + delayed labels
- Emphasize “safety valves”: caps, kill switches, rollbacks.

### Follow-up questions with model answers

- **Q: Why not let each channel optimize independently?**  
  **A:** Users experience notifications holistically. Independent channel optimization causes over-sending and inconsistent decisions. SNS centralizes the decision so constraints and learning apply across channels. 📄/🧠

- **Q: How do you handle delayed feedback in training?**  
  **A:** Log exposures and later engagements keyed by stable ids; join with appropriate attribution windows; monitor lag; and use randomization to reduce selection bias. 📄/🧠

- **Q: What does “smart input” buy you?**  
  **A:** It avoids keeping enormous per-user reconsider state in SNS by moving digest generation into periodic jobs that scan older content and past sends. 📄/🧠

### Common mistakes

- Optimizing for “opens” only without modeling fatigue/unsub risk.
- Lacking strict caps and kill-switches.
- Training only on “sent” data without exploration logs.

## 11. Key insights & reusable patterns

- **Insert an orchestration layer** between producers and channels.
- **Treat notifications as a constrained optimization problem**, not just ranking.
- **Design for learning**: logging + delayed labels + exploration.

## 12. Common misconceptions

- **“ML alone fixes notifications.”**  
  Policy constraints and system design (queues, batching, idempotency) matter as much as the model. 🧠

- **“Asynchronous channels are just slower.”**  
  They have different semantics (batching, replace/update) and can be optimized differently; they often require a smart channel store. 📄/🧠

## 13. Revision cheat sheet

- **SNS responsibilities**: drop/send, channel choice, pacing, dedupe, logging.
- **Smart channels**: store/queue + cadence + aggregation.
- **Smart inputs**: periodic digest generation to avoid reconsider blow-up.
- **Learning loop**: exposures → delayed engagement → training → rollout.

## 14. Self-test questions

<details><summary>Why does Discord insert a Smart Notification System between inputs and channels?</summary>
To make global decisions (drop/send/channel) consistently across notification types and to enable learning by logging delayed feedback, instead of letting each producer/channel act independently. 📄/🧠
</details>

<details><summary>What problem do “smart inputs” solve?</summary>
They avoid the need for SNS to keep a massive per-user “reconsider later” list for content that might become relevant later (digests). Smart inputs periodically generate these notifications by scanning older content and prior sends. 📄/🧠
</details>

<details><summary>Give three policy constraints an SNS typically enforces.</summary>
Per-user caps, deduplication across channels/types, and pacing/fatigue constraints (minimum spacing between “inorganic” notifications). 🧠
</details>

<details><summary>Why do randomized logs (e.g., “random send/no-send”) help ML notification systems?</summary>
They reduce selection bias and enable better evaluation and threshold/policy tuning by observing outcomes for a broader distribution of candidates, not just the model’s top picks. 📄/🧠
</details>

## References

- Discord — [Building delightful notifications using ML](https://discord.com/blog/building-delightful-notifications-using-ml)
- Pinterest Engineering (Medium) — [NEP: Notification System and Relevance](https://medium.com/pinterest-engineering/nep-notification-system-and-relevance-a7fff21986c7)
- Patent mirror — [Machine-learning notification service](https://exa.ai/library/legal/patent/0sj4q0cqv5t)
