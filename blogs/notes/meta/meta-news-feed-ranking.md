# How machine learning powers Facebook’s News Feed ranking algorithm — Explained

> **Concept:** 03-recommendations-ranking-and-ads
> **Source:** [How machine learning powers Facebook’s News Feed ranking algorithm](https://engineering.fb.com/2021/01/26/ml-applications/news-feed-ranking/) · Meta · January 26, 2021 · By Akos Lada, Meihong Wang, Tak Yan
> **Related sources used:** none
> **Access notes:** fetched directly from local cache; images not captured, diagrams recreated from text
> **Reading time:** ~50 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)
📄 From the source: Meta describes how Facebook’s News Feed ranks content using machine learning for **more than 2 billion people**. Without ranking, a feed could be flooded with low-relevance or overly promotional content, or dominated by the most prolific posters, burying content from close friends.

📄 From the source: The post builds intuition using a hypothetical user, **Juan**, who opens Facebook and has multiple eligible items: a friend’s photo, another friend’s video, an article from a Page, and posts from a Group. The goal is to order these items so Juan sees the most valuable ones first.

📄 From the source: In “ranking theory” terms, you define an **objective function** for a specific viewer \(j\) at time \(t\). For each candidate post \(i\), the system predicts one or more **observable outcome signals** \(Y_{ijt}\) (for example, whether Juan would “like” the post) from a feature vector \(x_{ijt}\) that describes the viewer–post context (post type, relationship between viewer and author, recency, and many other attributes).

📄 From the source: But a feed should not optimize only “likes.” People express preferences by commenting, sharing, watching, and more. So in practice the system predicts **multiple objectives** \(Y_{ijt,k}\) (one per action type \(k\)), then aggregates them into a **single ranking score** \(V_{ijt}\) that can be used to sort items.

📄 From the source: Choosing the “right” objectives is hard at Facebook scale. The blog says they aim for **long-term value**, and they use **surveys** to align the predicted objectives with what people say is meaningful or worth their time (for example, whether an interaction felt meaningful or a post was worth time spent).

📄 From the source: After laying out the math, the blog explains the engineering constraints. A ranking system must score an enormous amount of content in real time: Facebook needs to score posts for billions of people, and **on average there are more than 1,000 posts per user per day**. It also must react to fresh information (a post that got a lot of likes minutes ago, or Juan’s own very recent behavior).

📄 From the source: The described architecture has a **Web/PHP layer** that receives the request from the client UI, then calls a **feed aggregator** (back-end). The feed aggregator fetches actions and objects from **feed leaf databases**, computes features, runs prediction models, aggregates predictions into final ranking scores, and returns a ranked list of **FeedStories** to the front end.

📄 From the source: The aggregator works in three broad steps:
- **1) Query inventory** (candidate generation): collect all posts eligible to rank for Juan. This includes recent posts since last login, plus “unseen but previously ranked” posts via **unread bumping**, and previously seen posts that became interesting again (for example, friends commented) via **action bumping**.
- **2) Score each candidate**: run **multitask neural nets** (using many features, including embeddings) to predict engagement probabilities. To do this at scale, models run **in parallel** across many machines called **predictors**.
- **3) Produce one score from many predictions**: combine predictions into one \(V_{ijt}\) score, using **multiple passes** to reduce compute and to apply rules that depend on an initial ordering (like **content-type diversity**).

📄 From the source: The blog outlines passes and what each is for:
- **Integrity processes** run on every post first, to decide whether any integrity detection measures should apply.
- **Pass 0** runs a lightweight model to select **approximately 500** posts (from the larger inventory) that are most relevant and eligible for ranking. This keeps **high recall** while making later expensive passes cheaper.
- **Pass 1** is the main scoring pass: each story is scored independently, and the ~500 eligible posts are ordered by score.
- **Pass 2** is the contextual pass: contextual features like diversity rules are applied to diversify Juan’s feed.

📄 From the source: For the main scoring aggregation, the blog uses a linear formulation:
\[
V_{ijt} = w_{ijt,1}Y_{ijt,1} + w_{ijt,2}Y_{ijt,2} + \dots + w_{ijt,k}Y_{ijt,k}
\]
It highlights one benefit: actions that a person rarely takes naturally contribute little because their predicted probability \(Y\) is near 0. It also notes they continue researching personalization using observational data, emphasizing incremental changes and controlling for confounding variables.

📄 From the source: The conclusion is that after these steps, the system can produce a scored News Feed in real time, improving the chances that Juan (and billions of others) see personally meaningful content first, and the system is continuously improved by iterating on models and personalization.

## 📖 Keywords used in this note
| Term | Gist (what it means here) |
|---|---|
| News Feed ranking | Ordering candidate items so a viewer sees higher-value content first. |
| Ranking system | A system that scores items for a user context and sorts by score. |
| Candidate / inventory | The set of eligible items we will consider ranking for a request. |
| Candidate generation | The step that gathers eligible content before scoring it. |
| Objective function | A mathematical function that represents “value” we want to maximize by ordering items. |
| Single-objective optimization | Reducing the problem to one score per item so we can sort items by that score. |
| Multi-objective ranking | Predicting multiple outcome signals (likes, comments, shares, etc.) and combining them into one score. |
| Signal \(Y_{ijt}\) | A predicted outcome for item \(i\), viewer \(j\), time \(t\) (e.g., probability of a like). |
| Feature vector \(x_{ijt}\) | The attributes describing the viewer–item context used for prediction. |
| Recency feature | A feature encoding how recent an item is; often strongly affects engagement. |
| Relationship feature | A feature encoding how connected the viewer is to the author (friend, family, etc.). |
| Multitask learning | One model jointly predicts multiple related targets (e.g., like probability and comment probability) sharing internal representations. |
| Neural network | A function approximator used to map features (including embeddings) to predicted probabilities. |
| Embedding | A dense vector representation learned by deep models that captures similarity (for users, authors, posts, etc.). |
| Predictor | A machine/service running the models to score candidates in parallel at scale. |
| Online inference | Running the trained model at request time to score live candidates (fast, low latency). |
| Offline training | Training models using logged data away from the request path (compute-heavy, not latency-sensitive). |
| Web/PHP layer | The front-end service layer described in the blog that receives client requests and calls the back-end aggregator. |
| Feed aggregator | The back-end service that fetches data, builds features, runs predictors, aggregates predictions, and returns ranked FeedStories. |
| Feed leaf databases | Backing stores that the aggregator queries for actions/objects and summaries needed for ranking. |
| FeedStory | A story object returned to the front end for rendering after ranking. |
| Unread bumping | Making previously ranked-but-unseen posts eligible again in later sessions. |
| Action bumping | Making a previously seen post eligible again when new activity (e.g., comments) makes it interesting. |
| Integrity processes | Pre-ranking checks that decide whether integrity detection measures should apply to content. |
| Pass 0 | A lightweight model pass that selects ~500 candidates to score more deeply later. |
| Recall (in pass 0) | Keeping most of the truly relevant items while reducing candidate count for expensive scoring. |
| Pass 1 | Main scoring pass: score candidates independently and sort by the resulting score. |
| Pass 2 | Contextual pass: apply features/rules that depend on list context (e.g., diversity). |
| Contextual feature | A feature that depends on what else is in the ranked list (not just the item alone). |
| Content-type diversity | A rule/feature to avoid redundant sequences (e.g., too many videos in a row). |
| Linear value function | Combining multiple predicted probabilities into one score via a weighted sum. |
| Weight \(w_{ijt,k}\) | A coefficient controlling how much objective \(k\) contributes to the final score for a context. |
| Confounder | A variable that can create spurious correlations in observational data; needs control when personalizing. |
| Real-time ranking | Ranking that incorporates fresh signals and recent user behavior with low latency. |

## TL;DR (5 bullets max)
- **Multi-stage ranking**: build a large candidate inventory, then use multiple passes (including a lightweight pass 0) to save compute before expensive scoring.
- **Multitask prediction**: predict multiple engagement probabilities with neural networks (using features + embeddings) at request time via parallel predictors.
- **One sortable score**: combine multiple predicted objectives into a single value \(V\) (the blog presents a linear weighted sum) and sort items by it.
- **Context matters**: a final contextual pass adds list-level features like content-type diversity.
- **Training vs inference**: train offline on logged data, then run fast online inference to score live candidates in real time.

## 1. Prerequisites — concepts you need first

### Objective functions and “ranking = sorting by value”
**What it is:** An objective function maps each candidate item to a numeric value; ranking is just sorting by that value.  
**Why it matters here:** The blog frames News Feed ranking as defining value \(V_{ijt}\) for user \(j\) at time \(t\), then ordering items by it.  
**How it works (tiny example):** 💭 Suppose Juan has two candidates \(A\) and \(B\) with values \(V_A=0.72\) and \(V_B=0.41\). The ranked list is \(A\) then \(B\). The hard part is designing \(V\) so it matches “long-term value,” not just clicks.

### From features to probabilities (supervised prediction)
**What it is:** A supervised model learns \(f(x)\approx P(\text{event}\mid x)\) from labeled historical data.  
**Why it matters here:** The blog writes \(Y_{ijt}=f(x_{ijt,1},\dots,x_{ijt,C})\) for each objective (like, comment, share).  
**How it works (tiny example):** 💭 Let \(x\) include `is_video=1`, `minutes_since_post=5`, `close_friend=1`. A model outputs \(Y_{\text{like}}=0.35\), meaning a 35% predicted probability of a like if the item is shown.

### Multi-objective ranking via weighted sums
**What it is:** When you care about multiple predicted outcomes, you combine them into one score so you can sort.  
**Why it matters here:** The blog’s core aggregation is \(V=\sum_k w_k Y_k\).  
**How it works (tiny example):** 💭 If \(Y_{\text{like}}=0.30\), \(Y_{\text{comment}}=0.05\), and weights are \(w_{\text{like}}=1\), \(w_{\text{comment}}=4\), then \(V=1\cdot0.30+4\cdot0.05=0.50\). Even a rarer action can matter if its weight is larger.

### Multitask learning (one network, many heads)
**What it is:** A multitask neural network shares lower layers (a shared representation) but has separate outputs (“heads”) for different targets.  
**Why it matters here:** The blog says they score candidates with **multitask neural nets** to produce multiple \(Y_{k}\) predictions efficiently.  
**How it works (tiny example):** 💭 A shared network computes a hidden vector \(h\). Then one head outputs \(Y_{\text{like}}=\sigma(W_\ell h)\), another outputs \(Y_{\text{share}}=\sigma(W_s h)\). This shares computation and can improve generalization when tasks are related.

### Candidate generation, recall, and multi-pass ranking
**What it is:** You usually can’t run your most expensive model on every possible item, so you first narrow candidates with a cheaper stage that aims for high recall.  
**Why it matters here:** The blog’s pass 0 selects ~500 items from a larger inventory before deeper scoring.  
**How it works (tiny example):** 💭 If you start with 5,000 candidates and pass 0 keeps 500, you’ve reduced expensive compute by \(10\times\). If pass 0 has 95% recall, most of the truly top items are still present for later passes.

### Training vs inference (offline vs online)
**What it is:** Training learns model parameters from past data; inference uses those parameters to score new examples at runtime.  
**Why it matters here:** The blog mentions offline learning systems and real-time scoring on predictors; understanding the split explains latency constraints and freshness challenges.  
**How it works (tiny example):** 💭 Offline: train a model on weeks of logs. Online: at request time, build features for Juan + a candidate post and compute \(Y_{\text{like}}\) in milliseconds.

## 2. The problem
📄 From the source: News Feed must serve personalized content for billions of people with very different preferences and a huge, constantly changing pool of content.

- **Context & requirements**
  - 📄 From the source: Rank content so feeds are not flooded with irrelevant, overly promotional, or “too frequent poster” content.
  - 📄 From the source: Optimize for long-term value aligned with what people say is meaningful (via surveys).
  - 📄 From the source: Operate at extreme scale: **>2B people** and **>1,000 posts per user per day on average**.
  - 📄 From the source: Compute rankings in real time and incorporate very fresh signals (new likes, new user actions).

- **Why it’s hard**
  - 📄 From the source: Many objectives matter (like/comment/share/watch), and they can disagree per item.
  - 🧠 Engineering knowledge: Ranking must balance **latency**, **throughput**, and **model quality**. The highest-quality models tend to be the most expensive.
  - 🧠 Engineering knowledge: Some ranking features are **contextual** (depend on what else you show), so you can’t treat every item fully independently in the final step.

- **Why multi-stage ranking is needed**
  - 📄 From the source: Scoring “all candidate stories” with heavy neural nets is expensive. The system uses multiple passes (including a lightweight pass 0) so expensive computation is spent only on a smaller set with high recall.

## 3. The solution at a glance

```mermaid
flowchart TD
  U["User device (iOS/Android/Web)"] -->|request feed| W["Web/PHP layer"]
  W -->|query feed| A["Feed aggregator (ranking backend)"]

  A -->|fetch actions & objects| D["Feed leaf databases"]
  D -->|objects + action history + summaries| A

  A -->|batch candidates| P["Predictors (parallel model inference)"]
  P -->|predicted probabilities Y_ijt,k| A

  A -->|"multi-pass scoring: integrity, pass 0, pass 1, pass 2"| A
  A -->|ranked FeedStories| W
  W -->|render list| U
```

📄 From the source: The feed aggregator is the core. It gathers candidates, computes features, calls predictors to get multitask engagement probabilities, then combines those predictions into a single score via multiple passes (ending with contextual diversity) and returns the ranked list.

## 4. How it works — step by step
We’ll trace **one concrete request** end-to-end using the blog’s characters and content, then zoom in on how the scoring works.

### Running example: Juan opens Facebook
📄 From the source: Juan has eligible content including:
- Wei’s **cocker spaniel photo**
- Saanvi’s **morning run video**
- An **article** from Juan’s favorite Page (Milky Way viewing)
- Several **recipes** from Juan’s favorite cooking Group

### Step-by-step flow (inference path)
1. **Request arrives.** Juan’s client app sends “open News Feed” to the Web/PHP layer.  
2. **Aggregator gathers inventory.** The Web/PHP layer queries the feed aggregator, which pulls candidate posts from leaf databases:
   - 📄 From the source: posts since last login
   - 📄 From the source: **unread-bumped** posts (ranked before but not seen)
   - 📄 From the source: **action-bumped** posts (seen before but now have interesting new activity)
3. **Features are built.** For each candidate \(i\), build features \(x_{ijt}\) like post type, recency, relationship, and more.  
4. **Predict engagement for each candidate.** Call predictor machines in parallel to compute multitask predictions \(Y_{ijt,k}\) (probabilities of actions such as like/comment/share).  
5. **Integrity checks run.** Apply integrity processes to decide whether any integrity detection measures should apply.  
6. **Pass 0 narrows candidates.** 📄 From the source: Run a lightweight model to keep **~500** posts with high recall.  
7. **Pass 1 scores and orders.** Score each remaining candidate independently and sort by the resulting value score \(V_{ijt}\).  
8. **Pass 2 adds context.** Add contextual features/rules like content-type diversity, possibly reshuffling to avoid redundant sequences.  
9. **Return ranked FeedStories.** Send the ranked list back to Web/PHP and then to the client for rendering.

```mermaid
sequenceDiagram
  participant C as Client
  participant W as Web/PHP
  participant A as FeedAggregator
  participant D as LeafDB
  participant P as Predictors

  C->>W: Request News Feed for Juan
  W->>A: Query feed
  A->>D: Fetch actions, objects, summaries
  D-->>A: Candidate inventory + data
  A->>P: Score candidates in parallel
  P-->>A: Predictions Y_ijt,k
  A->>A: Integrity processes
  A->>A: Pass 0 select ~500
  A->>A: Pass 1 compute V_ijt and sort
  A->>A: Pass 2 contextual diversity
  A-->>W: Ranked FeedStories
  W-->>C: Render feed list
```

### Worked scoring example (one user, four candidates)
This is **not from the blog’s numbers**; it’s a small hypothetical to make the math concrete.

💭 Assumption / hypothetical: Juan has 4 candidates, and the predictor outputs three probabilities per item:
- \(Y_1 = P(\text{like})\)
- \(Y_2 = P(\text{comment})\)
- \(Y_3 = P(\text{share})\)

💭 Assumption / hypothetical: Juan’s weights reflect what’s “meaningful” for him (survey-aligned, plus personalization), with \(w_{\text{like}}=1\), \(w_{\text{comment}}=3\), \(w_{\text{share}}=2\).

| Candidate item | Type | \(Y_{\text{like}}\) | \(Y_{\text{comment}}\) | \(Y_{\text{share}}\) | \(V = 1Y_L + 3Y_C + 2Y_S\) |
|---|---:|---:|---:|---:|---:|
| Saanvi morning run | video | 0.32 | 0.06 | 0.04 | \(0.32 + 0.18 + 0.08 = 0.58\) |
| Wei cocker spaniel | photo | 0.24 | 0.02 | 0.01 | \(0.24 + 0.06 + 0.02 = 0.32\) |
| Milky Way article | link | 0.10 | 0.01 | 0.09 | \(0.10 + 0.03 + 0.18 = 0.31\) |
| Group sourdough recipes | group post | 0.18 | 0.05 | 0.02 | \(0.18 + 0.15 + 0.04 = 0.37\) |

Result: pass 1 would rank the items as **Saanvi video (0.58)**, **Group recipes (0.37)**, **Wei photo (0.32)**, **Milky Way article (0.31)**.  
📄 From the source: This kind of disagreement between objectives (e.g., “like” vs “share”) is exactly why multiple predictions are combined into a single score.

## 5. Deep dive — internals

### Inventory query and bumping logic
In simple terms: **Before you can rank, you must decide what you’re even allowed to rank.** The aggregator builds a candidate set that includes new, unseen, and “interesting again” posts.

📄 From the source: Eligible inventory includes:
- non-deleted posts shared with Juan by friends, Groups, or Pages he is connected to since last login
- **unread bumping**: posts ranked in previous sessions but not seen are eligible again
- **action bumping**: previously seen posts can re-enter if they trigger interesting conversations (e.g., comments)

ASCII sketch of inventory building:
```
Sources of candidates for this session
  New since last login  --->+
  Previously ranked but unseen (unread bump) --->+--> Candidate inventory
  Seen before but new activity (action bump) --->+
```

🧠 Engineering knowledge: This is a **recall problem**. If the inventory misses a great post, no later model can recover it. That’s why ranking systems tend to be conservative about candidate generation and use bumping to avoid missing good-but-older items.

### Features and embeddings in the request path
In simple terms: **A model can’t score a post unless you translate “Juan + this post + right now” into numbers.** Features are those numbers; embeddings are learned dense vectors that encode similarity.

📄 From the source: Features include post type, relationship signals, and embeddings (learned feature representations from deep models), plus many other signals.

Worked micro-example of feature construction:
| Feature | Meaning | Example value |
|---|---|---:|
| `is_video` | candidate is a video | 1 |
| `minutes_since_post` | recency | 5 |
| `viewer_author_close` | closeness proxy | 0.9 |
| `author_embedding` | learned vector | \([0.2, -0.1, ...]\) |
| `topic_embedding` | learned vector | \([0.05, 0.3, ...]\) |

🧠 Engineering knowledge: At Facebook scale, building features is often as expensive as running the model. Systems typically:
- batch candidates to reuse work
- cache stable features
- separate “fast” online features from “slow” offline-computed features

### Predictors and parallel model inference
In simple terms: **Instead of scoring 1,000+ posts on one machine, distribute scoring across many predictor machines.** Each predictor runs the neural nets and returns predicted probabilities.

📄 From the source: To calculate predictions for more than 1,000 posts per user at billions-of-users scale in real time, models run in parallel on multiple machines called predictors.

```mermaid
flowchart LR
  A["Feed aggregator"] -->|batch of candidates| P1["Predictor 1"]
  A -->|batch of candidates| P2["Predictor 2"]
  A -->|batch of candidates| P3["Predictor 3"]
  P1 -->|Y_ijt,k| A
  P2 -->|Y_ijt,k| A
  P3 -->|Y_ijt,k| A
```

🧠 Engineering knowledge: The aggregator–predictor boundary is often chosen so:
- predictors can be scaled horizontally
- models can be updated with controlled rollouts
- the aggregator remains focused on feature assembly + orchestration + post-processing

### Multi-pass ranking: integrity, pass 0, pass 1, pass 2
In simple terms: **Use cheap stages to narrow the set, then expensive stages to get quality, then a final stage to enforce list-level constraints.**

📄 From the source: “Multiple passes are needed to save computational power and to apply rules … that depend on an initial ranking score.”

Table of passes from the blog:
| Stage | Purpose | Output |
|---|---|---|
| Integrity processes | Decide which integrity detection measures (if any) apply | candidate set with integrity decisions |
| Pass 0 | Lightweight model selects ~500 relevant posts | reduced candidate set (high recall) |
| Pass 1 | Main scoring, independent scoring then ordering | sorted list by \(V_{ijt}\) |
| Pass 2 | Contextual rerank, apply diversity/contextual features | final ranked list |

🧠 Engineering knowledge: Multi-pass ranking is a compute-quality trade:
- early stages are optimized for **throughput** and **recall**
- later stages are optimized for **precision** (better ordering among the top items)
- contextual rules are applied last because they need the whole list context

### Pass 1 scoring: combining multitask predictions into one value
In simple terms: **Predict many probabilities, then collapse them into one score you can sort by.**

📄 From the source: The blog uses a linear combination:
\[
V_{ijt} = \sum_{k=1}^K w_{ijt,k}\,Y_{ijt,k}
\]

Why linear is attractive (from the blog + implications):
- 📄 From the source: If Juan rarely does an action, the corresponding \(Y\) is close to 0 and contributes minimally.
- 🧠 Engineering knowledge: Linear scores are easy to compute, debug, and reason about. You can explain why an item ranked higher (which terms contributed).

Worked example: contribution breakdown (same hypothetical from §4)
| Candidate | Like contribution \(1\cdot Y_L\) | Comment contribution \(3\cdot Y_C\) | Share contribution \(2\cdot Y_S\) | Total \(V\) |
|---|---:|---:|---:|---:|
| Saanvi video | 0.32 | 0.18 | 0.08 | 0.58 |
| Milky Way article | 0.10 | 0.03 | 0.18 | 0.31 |

This highlights a key ranking behavior: even with a lower like probability, an article can still compete if its share probability is high and shares are weighted more.

### Training vs inference: what’s learned offline vs computed online
In simple terms: **Offline training produces the model; online inference uses it to rank the feed at request time.** The blog’s request path is dominated by inference and feature building.

📄 From the source: The system uses “offline learning systems” and runs “multitask neural nets” at request time on predictors.

```mermaid
flowchart LR
  L["Logged data (past impressions, actions, surveys)"] --> T["Offline training jobs"]
  T --> M["Trained model artifacts"]
  M --> P["Predictor fleet (online inference)"]
  R["Live request: Juan + candidates"] --> P
  P -->|predictions Y_ijt,k| A["Aggregator computes V_ijt"]
```

🧠 Engineering knowledge: Separating training from inference lets you:
- train on huge datasets without hurting user latency
- validate and deploy model versions safely
- keep online inference stable and predictable

## 6. Scaling & performance math
This section uses the blog’s stated scale plus clearly marked assumptions.

### How much scoring work is implied?
📄 From the source: Facebook ranks for **>2B people**, and there are **>1,000 posts per user per day on average**.

💭 Assumption / hypothetical: Suppose “1,000 posts per user per day” roughly matches “1,000 candidates that need scoring per feed request,” and suppose each user opens feed \(r\) times/day. Then total daily candidate scorings is approximately:
\[
2\cdot 10^9 \text{ users} \times r \times 10^3 \text{ candidates/request}
\]
- If \(r=2\), that’s \(4\times 10^{12}\) candidate scores/day.

🧠 Engineering knowledge: This is why multi-stage ranking exists. If pass 0 reduces candidates from, say, 5,000 to ~500, and only the 500 go through the expensive model, the expensive compute is cut by about \(10\times\).

### Where the real bottleneck tends to be
🧠 Engineering knowledge: In large ranking systems, the bottleneck is usually one of:
- **feature fetching** (fanout to storage/services)
- **feature construction** (CPU + memory bandwidth)
- **model inference** (CPU/GPU, batch sizes, latency SLOs)
- **tail latency** (slowest predictor shard gates the response)

📄 From the source: The design explicitly uses parallel predictors and multiple passes to save compute, indicating inference/compute is a first-class constraint.

### What changes at 10x / 100x?
🧠 Engineering knowledge:
- At **10x** traffic, systems often hit tail-latency cliffs; multi-pass design helps because you can drop to cheaper passes under load.
- At **100x**, architecture must rely heavily on: caching stable features, aggressive candidate trimming, more parallelism, and careful SLO-based degradation (e.g., skip pass 2 diversity under extreme overload).

## 7. Design decisions & alternatives

### Why multi-pass instead of one big model on everything?
📄 From the source: Multiple passes save computational power while enabling contextual rules.

Comparison (general, not Meta-specific):
| Option | Pros | Cons | When to choose |
|---|---|---|---|
| Single expensive model on full inventory | Highest potential quality | Often infeasible at scale, high latency/cost | Small inventory or offline ranking |
| Two-stage (retrieve then rank) | Big compute savings, scalable | Risk of losing good items if early stage has low recall | Large-scale feeds/search |
| Multi-pass with contextual stage | Adds list-level constraints like diversity | More complexity, harder to reason end-to-end | Feeds where “experience” matters beyond top-1 |

### Why a linear value function?
📄 From the source: Linear combination is “simple and tractable,” and rare actions naturally have low impact when \(Y\) is near 0.

Alternatives (common in industry):
- 🧠 Engineering knowledge: **Nonlinear aggregators** (e.g., a second-stage model that ingests \(Y_k\) and context) can model interactions but are harder to explain and may be less stable.
- 🧠 Engineering knowledge: **Constraint-based reranking** can enforce rules (fairness, integrity, diversity) but adds optimization complexity.

## 8. Failure scenarios & operations
This table mixes what the blog implies with standard production concerns. Anything not in the blog is labeled as engineering knowledge.

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| Predictor fleet partial outage | 🧠 error rate, timeouts, missing prediction counts | fewer items scored, worse ranking quality, higher latency | 🧠 fall back to cheaper model or cached scores, reduce candidate count | 🧠 redundancy, canarying model deploys, circuit breakers |
| Leaf DB latency spike | 🧠 p95/p99 read latency, RPC timeouts | slow feature fetch, request tail latency | 🧠 degrade features, use cached summaries | 🧠 capacity planning, rate limiting, bulkheads |
| Pass 0 recall regression | 🧠 offline eval + online quality metrics | top items may be filtered out early, quality drop | 🧠 rollback model version | 🧠 strict evaluation gates, shadow traffic |
| Integrity pipeline misclassification | 🧠 integrity metrics, audits | bad content shown or good content suppressed | 🧠 rollback rules/models, manual overrides | 🧠 human review loops, conservative thresholds |
| Diversity rules too strong | 🧠 distribution shift in content types | feed feels less relevant | 🧠 tune weights, disable contextual pass | 🧠 experimentation framework, guardrail metrics |
| Data drift (behavior changes) | 🧠 prediction calibration/CTR drift | degraded model accuracy | 🧠 retrain, adjust features | 🧠 continuous monitoring, frequent retraining |

## 9. Critical evaluation
- **Strengths**
  - 📄 From the source: Clear separation of concerns (inventory → predictions → aggregation → contextual adjustments).
  - 📄 From the source: Multi-pass design is explicitly built around compute constraints at massive scale.
  - 📄 From the source: Uses surveys to align objectives with “meaningful” value, not only raw engagement.

- **Weaknesses / open questions (not answered in the blog)**
  - 🧠 Engineering knowledge: Weighted sums can be sensitive to calibration differences across \(Y_k\). If one probability is systematically higher, it can dominate unless calibrated.
  - 🧠 Engineering knowledge: Bumping logic can re-surface older content; if not tuned, it can increase repetition or stale experiences.
  - 🧠 Engineering knowledge: Contextual diversity is valuable, but it can conflict with pure predicted relevance; it needs careful guardrails.

- **Potential improvements (general)**
  - 🧠 Engineering knowledge: Use uncertainty-aware scoring (downweight uncertain predictions) to reduce overconfident mistakes.
  - 🧠 Engineering knowledge: Train models with objectives that better approximate long-term value (requires careful causal thinking to avoid confounding).

## 10. Interview angle (Staff / Principal)
How to present this design: describe it as a **large-scale multi-stage ranking pipeline** with clear SLO-driven boundaries: candidate generation for recall, predictor fleet for inference throughput, pass-based ranking to manage compute, and contextual reranking for experience constraints.

### Follow-up questions (with model answers)
1. **How do you make sure pass 0 doesn’t remove the truly best items?**  
   <details><summary>Answer</summary>Measure and optimize pass-0 recall on offline data, run online shadow evaluations, and keep the lightweight stage conservative. Add bumping logic (as in the blog) to give items multiple chances. Use guardrails that detect quality regressions quickly and support fast rollback.</details>

2. **Why do a contextual pass instead of baking diversity into the model?**  
   <details><summary>Answer</summary>Contextual constraints depend on the ranked list (e.g., “don’t show three videos in a row”), which is awkward to enforce per-item independently. A contextual reranker can look at the whole list and adjust ordering with explicit rules, while leaving per-item relevance scoring focused and simpler.</details>

3. **What are the main scaling bottlenecks in this architecture?**  
   <details><summary>Answer</summary>Feature fetching and construction, parallel inference throughput, and tail latency. You mitigate them with batching, caching, horizontal scaling of predictors, multi-pass candidate reduction, and SLO-based degradation paths.</details>

4. **What can go wrong with a linear value function \(V=\sum wY\)?**  
   <details><summary>Answer</summary>Mis-calibrated probabilities can skew the score, weights can be hard to tune across segments, and interactions between objectives (e.g., “likes” and “shares” together) are not captured. You address this with calibration, careful experiments, and possibly a learned combiner model—balanced against interpretability and stability.</details>

5. **How do training and inference differ operationally?**  
   <details><summary>Answer</summary>Training is offline, batch, compute-heavy, and versioned; inference is online, latency-bounded, and must be reliable under traffic spikes. You need strong versioning, rollout controls, and monitoring so that training improvements don’t destabilize inference SLOs.</details>

### Common mistakes
- Treating “ranking” as only a model problem and ignoring candidate generation and systems constraints.
- Forgetting that contextual constraints (diversity, integrity) often require a post-processing pass.
- Not distinguishing **offline training** from **online inference**, leading to unrealistic proposals.

## 11. Key insights & reusable patterns
- **Retrieve-then-rank** (candidate generation → expensive scoring) is a general pattern for large-scale ranking.
- **Multi-pass pipelines** let you spend compute where it matters (top candidates) and keep latency under control.
- **Multitask learning** is a practical way to predict many related engagement signals with shared computation.
- **Contextual reranking** is how you enforce list-level product constraints without complicating the core scorer.

## 12. Common misconceptions
- **“Just predict clicks and sort by CTR.”** CTR is one signal; the blog explicitly frames multiple objectives and long-term value alignment via surveys.
- **“A single end-to-end model will always win.”** At massive scale, compute and latency constraints often force multi-stage designs; quality must be achieved within those constraints.
- **“If an item was seen once, it’s never eligible again.”** The blog describes unread bumping and action bumping that intentionally reintroduce items.

## 13. Revision cheat sheet
- **Pipeline**: inventory → features → predictors → integrity → pass 0 (~500) → pass 1 (score & sort) → pass 2 (context/diversity).  
- **Math**: predict \(Y_{ijt,k}=f_k(x_{ijt})\), then combine into \(V_{ijt}=\sum_k w_{ijt,k}Y_{ijt,k}\).  
- **Systems**: aggregator orchestrates, predictors scale horizontally, multi-pass reduces compute, contextual pass enforces list-level rules.  
- **Mindset**: ranking is an optimization + systems problem, not only a model choice.

## 14. Self-test questions
1. Why do you need to reduce multiple objectives into one \(V\) score to rank a feed?
2. What is the purpose of pass 0, and what is the key metric to protect when designing it?
3. Give one reason content-type diversity is better applied in a contextual pass than in per-item scoring.
4. What’s the difference between unread bumping and action bumping?
5. In the blog’s linear value function, why do “rare” actions often have minimal effect automatically?
6. Name two likely production bottlenecks in this architecture and one mitigation for each.

<details><summary>Answer</summary>
1) Sorting needs one scalar; combining multiple \(Y_k\) into \(V\) makes items comparable.  
2) To cut expensive compute; protect recall so top items aren’t filtered out.  
3) Diversity depends on the list context (what else is adjacent).  
4) Unread bumping reconsiders previously ranked-but-unseen items; action bumping resurfaces seen items when new activity occurs.  
5) If \(Y_k\approx 0\), then \(w_k Y_k\approx 0\) even if \(w_k\) is non-zero.  
6) Feature fetch latency (mitigate caching/batching), predictor tail latency (mitigate parallelism + timeouts + fallbacks).  
</details>

## ✅ Source coverage map
| Source section / point | What it says (1 line) | Where covered in this note |
|---|---|---|
| Opening motivation | Ranking prevents feeds being flooded with irrelevant/promotional or overly frequent posters’ content | 📰 plain English; §2 |
| Scale claim | System serves more than 2 billion people | 📰 plain English; §2; §6 |
| “Juan” setup | Hypothetical user Juan with items from friends, Page, Group | 📰 plain English; §4 running example |
| Objective function framing | Define objective for Juan and do single-objective optimization | 📰 plain English; §1 objective functions; §2 |
| Like as observable value signal | Likes as one concrete signal; predict \(Y\) from attributes | 📰 plain English; §1 supervised prediction |
| Notation \(x_{ijt}\) and \(Y_{ijt}=f(x)\) | Predict outcomes from many characteristics (post type, relationship, etc.) | 📰 plain English; §1 features→probabilities; §5 features |
| Example recency/relationship reasoning | More interaction + recent video implies higher like probability | 📰 plain English; §4 scoring intuition |
| Multiple objectives | Preferences include share/watch/comment; multiple \(Y_{ijt,k}\) | 📰 plain English; §1 multi-objective; §4 |
| Aggregating into \(V_{ijt}\) | Need to combine multiple predictions into a single value score | 📰 plain English; §1 weighted sums; §5 pass 1 |
| Surveys for long-term value | Use surveys to align metrics with what people say is meaningful | 📰 plain English; §2 requirements; §9 strengths |
| “Models disagree” point | Different objectives can disagree, aggregation uses meaningful actions | 📰 plain English; §4 worked example |
| Real-time + freshness | Must score in real time, incorporate fresh likes and recent user actions | 📰 plain English; §2; §6 bottlenecks |
| 1,000+ posts/day per user | More than 1,000 posts per user per day on average | 📰 plain English; §2; §6 |
| Architecture: Web/PHP and feed aggregator | Web/PHP queries feed aggregator | 📰 plain English; §3 diagram; §4 sequence |
| Aggregator responsibilities | Collect info, analyze features, predict \(Y\), aggregate to \(V\) | 📰 plain English; §3; §5 |
| Leaf DB fetch | Aggregator fetches actions/objects/object summary from leaf DBs | 📰 plain English; §3 diagram; §4 steps |
| Step 1: query inventory | Gather candidate posts; include bumping logic | 📰 plain English; §4 steps; §5 inventory |
| Unread bumping | Unseen but previously ranked posts eligible again | 📰 plain English; §5 inventory |
| Action bumping | Previously seen posts eligible again if interesting conversation occurs | 📰 plain English; §5 inventory |
| Step 2: score candidates | Use multitask neural nets; many features incl embeddings | 📰 plain English; §5 features; §5 predictors |
| Predictors | Run models in parallel on multiple machines called predictors | 📰 plain English; §5 predictors diagram |
| Step 3: combine into \(V\) via passes | Multiple passes save compute + apply rules like diversity | 📰 plain English; §5 multi-pass |
| Integrity processes | Applied to every post before pass 0 | 📰 plain English; §5 multi-pass table |
| Pass 0 | Lightweight model selects approximately 500 relevant posts | 📰 plain English; §4 steps; §5 multi-pass; §6 |
| Pass 1 | Main scoring pass; score independently then order ~500 posts | 📰 plain English; §5 pass 1 |
| Pass 2 | Contextual pass adds content-type diversity rules | 📰 plain English; §5 multi-pass; §4 steps |
| Diversity example | Avoid redundant content types, e.g., multiple videos in a row | 📰 plain English; §5 multi-pass; §7 |
| Linear value formula | \(V=\sum wY\) presented as simple/tractable | 📰 plain English; §5 pass 1 |
| “Rare actions minimal role” benefit | If \(Y\) is near 0, impact is minimal | 📰 plain English; §5 pass 1 |
| Personalization research note | Continue researching personalization with observational data; incremental, control confounders | 📰 plain English; Keywords; §9 |
| Conclusion | System produces scored feed in real time; continuously improved | 📰 plain English; §11 insights |

## References
- 📄 Meta Engineering: [How machine learning powers Facebook’s News Feed ranking algorithm](https://engineering.fb.com/2021/01/26/ml-applications/news-feed-ranking/)
