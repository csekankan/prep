# Instacart’s Item Availability (Product + ML + Serving) — Explained

> **Source:** [Part 1 — How Instacart’s Item Availability Evolved Over the Pandemic](https://company.instacart.com/tech-innovation/how-instacarts-item-availability-evolved-over-the-pandemic) · [Part 2 — How Instacart Modernized the Prediction of Real Time Availability for Hundreds of Millions of Items While Saving Costs](https://company.instacart.com/tech-innovation/how-instacart-modernized-the-prediction-of-real-time-availability-for-hundreds-of-millions-of-items-while-saving-costs) · [Part 3 — Instacart’s Item Availability Architecture: Solving for scale and consistency](https://tech.instacart.com/instacarts-item-availability-architecture-solving-for-scale-and-consistency-f5661acb20a6) · Instacart · 2023-07-10 → 2023-09-06
> **Concept:** 05-databases-storage-and-caching
> **Related sources used:** none
> **Access notes:** Parts 1 and 2 were available as locally cached full-text copies from `company.instacart.com` (first line in each cached file). Part 3’s original `tech.instacart.com` page returned 403, so Part 3 was written from a locally cached freedium mirror of the full text (first line shows `https://freedium-mirror.cfd/...`). Images were not captured; diagrams below are recreated from the text.
> **Reading time:** ~80 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

📄 From the source: This is a **three-part series** about item availability at Instacart:

- Part 1 (product): how the pandemic shifted inventory dynamics and why availability is a **selection vs found-rate** operating-point problem.
- Part 2 (ML): how Instacart rebuilt prediction into a hierarchical **G‑T‑R** model (General/Trending/Real‑Time) and modernized the pipeline to improve freshness while reducing compute cost.
- Part 3 (engineering/infra): how they serve and experiment with real-time availability scores at scale (DB materialization, refresh pipelines, and configurable thresholds/deltas).

### 📰 Part 1 — How Instacart’s Item Availability Evolved Over the Pandemic

📄 From the source: COVID was a “pivotal point” that made item availability prediction table stakes, and introduced multiple compounding challenges.

📄 From the source: **Demand surge.** Instacart is a marketplace across many retailers, but fulfillment happens by shoppers in physical stores. That means Instacart must estimate physical availability for **millions of items across 80,000+ retail locations**, each with distinct inventory management systems, so orders can be fulfilled.

📄 From the source: Availability is inherently probabilistic: purchased items are **not reserved** until shoppers pick them up, so “in stock” is a likelihood, not a guarantee.

📄 From the source: **Fast-changing inventory.** Pandemic-era supply chain disruptions and labor shortages made inventory fluctuate rapidly. The model architecture at the time “struggled to keep pace,” increasing the discrepancy between predicted availability and what shoppers actually observed.

📄 From the source: **Shopper supply.** Instacart onboarded **hundreds of thousands of new shoppers**. During the onset of COVID, the percentage of orders canceled because items were out-of-stock (OOS) spiked, causing frustration for customers and shoppers. To keep shoppers efficient and deliveries fast, Instacart needed to maintain high found rates.

📄 From the source: **Other crises.** Even after stabilization, smaller crises still create abrupt shifts (examples listed: floods in New York, shortages of baby formula and tampons). The post includes a chart (no exact values given) showing systematic spikes in the percentage of orders canceled because items are OOS.

📄 From the source: **Selection vs found-rate trade-off.** Instacart uses ML to estimate the likelihood a shopper finds each item. If you are conservative (show fewer items), you risk hiding items that are actually available and eroding confidence. If you are liberal (show more items), found rate drops, also eroding confidence. The post presents a hypothetical tradeoff curve and notes that abrupt shifts can change the curve, making an old threshold suboptimal. By adjusting thresholds, Instacart can re-balance the trade-off while models recalibrate.

📄 From the source: **Found rate matters for retention.** After experiments and analytical modeling, they report two insights:

- Customers with orders that have a perfect found rate are **twice as likely** to retain and re-order compared to those with a low found rate.
- The effect is more significant for **new customers** than existing customers.

📄 From the source: **Setting customer expectations.** They implemented product badges (“low stock” and “many in stock”) and introduced a **Request** button for items running low. They observed a significant decrease in baskets containing items with low availability and an increase in orders (no exact values reported). They also incorporated similar modifications on the shopper side to streamline the experience and prioritize high-demand items.

📄 From the source: **Real-time availability (motivation).** They found they needed to react faster to inventory volatility, and that shopper found/not-found signals are strong predictors. They point readers to later posts (Parts 2 and 3) for how ML + engineering made real-time availability possible.

📄 From the source: **Dynamic thresholds (high-level).** Availability affects many metrics (customer orders, ad revenue, shopper efficiency). During crises, retraining to re-optimize among these metrics is hard, so Instacart developed a “complex set of thresholds” that operate with the ML model to decide purchasability. By changing thresholds, they can trade off between metrics without retraining, and they support different thresholds by segment (retailers, locations, categories). Part 3 explains the engineering system behind these thresholds.

📄 From the source: **Future work.** They call out continued ML improvements (Part 2), investing in more data signals to improve tail/high-volatility items, and deeper retailer integrations (example mentioned: Publix). Part 1 ends with acknowledgments across Product, Data Science, and Engineering.

### 📰 Part 2 — How Instacart Modernized the Prediction of Real Time Availability for Hundreds of Millions of Items While Saving Costs

📄 From the source: Instacart uses shopper signals at massive scale: shoppers scan millions of items per day and mark items as “not found,” and each event becomes a signal for predicting in-store availability. They sometimes communicate low availability to customers in-app (Fig 1 shows a product-specific availability indicator).

📄 From the source: An Instacart “item” is defined as a product within a particular store. The same product sold in different stores is treated as different items because availability differs per store.

📄 From the source: The previous pipeline (Fig 2) generated comprehensive features in Snowflake and ran batch scoring every **2–4 hours**. The ML layer ended when the pipeline wrote scores to a Postgres database for scalable serving.

📄 From the source: They identified four main issues with the previous approach:

- **Interpretability**: when the model is wrong about an item actually in stock, they want a structured model that makes “why” easier to understand.
- **Sparse data**: during the pandemic the catalog grew “several times larger.” There are many shopper signals, but the catalog is “hundreds times larger,” so most items have limited or no signals.
- **Business use-case mismatch** (Fig 3): one score set doesn’t fit all. Example: scheduled next-day delivery—an item might be OOS at order time but restock before fulfillment. Meanwhile, shopper routing should use the most recent signals.
- **Legacy infrastructure + cost/staleness**: with hundreds of millions of items, frequent scoring is not economically necessary/feasible, and there were “several hours” of signal delay from source to serving. They rebuilt the pipeline using **Griffin** (Instacart’s ML-infra MLOps stack) to reduce costs while improving freshness.

📄 From the source: The new model (Fig 4) is hierarchical: **G‑T‑R**.

- **G (General)** describes typical patterns using **7–180 days** of history to provide a stable baseline and address sparsity.
- **T (Trending)** quantifies deviations from baseline using **0.5–30 days** of data to capture near-term shocks.
- **R (Real‑Time)** reacts to the latest observation “today,” using real-time streaming features so the score can change quickly when new information arrives.

📄 From the source: **General scores via a “relevant sample” search (Fig 5).** They search from the most local + recent aggregates outward to find the smallest scope that reaches a required sample size **K** (chosen empirically offline). A frequent item (example: organic banana) can use one store over the last 7 days. A tail product might need 180 days nationwide to reach K.

📄 From the source: **Trending uses XGBoost** (a gradient-boosted decision tree model) to quantify how much deviation to expect due to recent events, trending up/down/steady. They consolidate multiple long-term features into the General score input to give a stable prior, improving offline + online performance and interpretability.

📄 From the source: **Real-time inference uses last-known status and restocking-time features (Fig 6 & Fig 7).** They learn a restocking-to-shelf time distribution (PDF, probability density function) and convert it to a CDF (cumulative distribution function), then use statistics like mean/75th percentile or area under the CDF curve as input features. Real-time signals wane over time, so they filter eligibility by last observation time, e.g. within **10 hours**—a major cost saver because only about **1%** of all items are eligible for real-time scoring.

📄 From the source: **Stratified scheduling reduces cost (Fig 8).** They group items by signal recency: head (signals within 10 hours, about **1%** of all unique items scored), torso (within a month, about **85%**), and tail (the rest). All items get General + Trending daily; only head items get Trending hourly and Real‑Time inference. This reduces compute cost by about **80%** and improves metrics in online experiments.

📄 From the source: The real-time availability model was the first use case for Instacart’s real-time data streaming pipeline and Griffin (including a feature store). With an API that supports multiple model versions (version specified at query time), Instacart can serve different product layers with different score versions for the same item in different contexts (e.g., logistics vs customer cart building).

### 📰 Part 3 — Instacart’s Item Availability Architecture: Solving for scale and consistency

📄 From the source: This post is **part 3 (the final segment)** of a three-part series about Instacart’s inventory/availability problem. Part 1 covered the product problem and the “selection-found rate” tradeoff. Part 2 covered the ML models that produce **Real-time Availability (RTA)** scores for “hundreds of millions of items.” This post covers the **engineering infrastructure** that makes those real-time scores usable at Instacart scale, and makes experimentation fast.

📄 From the source: Instacart needed infrastructure that could:

- **Fetch scores via RPC** (Remote Procedure Call) because the ML team exposed a new scoring RPC.
- **Serve low-latency bulk use cases** at the search “retrieval stage” (filtering needs lots of scores at once). Doing that purely via RPC would be too slow.
- **Guarantee high consistency** across product surfaces (you can’t tell a customer “unavailable” in one place while showing “available” somewhere else).

📄 From the source: Their key move was: **store ML scores in a database** close to the SQL queries that retrieve items. That makes “fast and bulk retrieval” possible using **SQL joins** (instead of per-item RPC calls).

📄 From the source: They built **two ingestion paths** that move model scores into the database:

- **Full sync** (batch-ish refresh): The **ML Availability Scoring Service** writes a refreshed availability-score table to **Snowflake** multiple times a day. Then **DB ingestion workers** periodically read the Snowflake table and **upsert** refreshed rows into the online database, ensuring scores don’t get stale.
- **Lazy score refresh** (on-demand refresh): When an item appears in search results and its score is older than the allowed age, Instacart refreshes it “on demand.” To avoid burdening online systems, refresh work happens in **background jobs** and uses **Kinesis** to aggregate updates before ingestion into the database.

📄 From the source: Why not just do full sync all the time? With “hundreds of millions of items,” frequent full sync is “neither scalable nor efficient,” because scores don’t change equally across the catalog.

📄 From the source: Instacart observed that items searched/purchased more often have more shopper signals and thus their scores change more frequently. So they used **search results as a trigger** for lazy refresh.

📄 From the source: This approach let them “update scores more frequently” while reducing ingestion load by **2/3rds**. They still run full sync “multiple times a day” because scores have a temporal component, and because “tail and out-of-stock items” need to get updated too (including items that were originally filtered out).

📄 From the source: Next, Instacart wanted to experiment with multiple ML models quickly. They built a **Multi-Model Experimentation Framework** that is “configuration-based” to reduce engineering involvement.

📄 From the source: The framework’s core idea is: keep multiple model scores in the same DB table at the same time (one column per model), and use configuration + feature flags to choose which column to use for each experiment. It has three parts:

- **DB column per model**: each model’s score is synced into a dedicated column, avoiding creating/joining new tables for each experiment.
- **Model-column mapping**: service-level config maps model version → DB column. Both full sync and lazy refresh use this config to fetch/sync all configured versions.
- **Experiment-column mapping**: A/B experiments are tied to columns using a unique feature flag per column. The framework supports a default/control column too.

📄 From the source: Operationally, adding a model becomes “update config” (map model version to a free column). Sync systems start populating that column. After at least one full sync runs, you can flip a feature flag to run an experiment. When you pick a winner, you update the mapping so the winning column becomes the new default, and the previous default column becomes available to test another model.

📄 From the source: Then the post shifts to the hard part of using scores: choosing the right **threshold** (an “operating point” on the selection-found rate curve) when filtering in SQL.

📄 From the source: Business needs require different operating points for different segments. As the number of segments and models grew, complexity “grew exponentially.” The post gives an example:

- 3 ML models
- 3 product categories
- 4 retailers
- 2 regions (“inventory areas”)
- 8 user segments (“user buckets”)

📄 From the source: That yields \(3 \* 3 \* 4 \* 2 \* 8 = 576\) combinations, meaning 576 threshold values if you hardcode one threshold per combination.

📄 From the source: To handle this combinatorial explosion, Instacart introduced two pieces:

- **Threshold Resolver**: determines **base thresholds** per ML model. These are “optimal points” on the selection-found curve found through experimentation, and are regularly adjusted as marketplace conditions change.
- **Deltas Framework**: applies fixed positive/negative **deltas** to base thresholds at runtime. Deltas are “stacked” (multiple applicable segments → multiple deltas) to compute the final threshold.

📄 From the source: This modular approach lets teams change base thresholds or deltas independently, and experiment on models without finding optimal thresholds for every segment combination. Because the delta values live in a database, changes can be “quick and precise.”

📄 From the source: The post gives a concrete example: during a shortage of formula baby powder (found rate dropped for that category), the team adjusted deltas for that product category to shift the operating point without changing other segments.

📄 From the source: Finally, Instacart describes **Dynamic Deltas**. Fixed deltas were flexible, but as segments grew, manual tuning didn’t always reach a global optimum. The post uses an analogy: the system went from “a basic bicycle with a handful of levers” to “a racecar… with numerous levers,” and automation was needed.

📄 From the source: They built **Multi-Segment optimization through a feedback loop** that monitors:

- what selection is shown to customers,
- found rate of that selection,
- user behavior metrics (order rate, retention),

and recommends fine delta adjustments per segment. Adjustments are made offline so they can study patterns over time and use more complex methods (e.g., contextual bandits).

📄 From the source: The post concludes by restating the overall challenge: predicting item availability across “millions of items” and “80,000+ retail locations,” each with different inventory systems. Improving “good found rate” is crucial for retention.

📄 From the source: Instacart says that after COVID shifted the operating point, their ML + engineering systems brought “quality of orders to pre-covid levels at a new scale.” They also improved expectation setting so there was an increase in the share of ordered items that are “high in stock.”

📄 From the source: The Thresholds & Delta framework enabled parallel experiments and led to a **6X increase** in experiments run.

📄 From the source: The post ends with a “miles to go” note and thanks to contributors across ML, ML Infra, Engineering, and Engineering Infra.

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| Out-of-stock (OOS) | An item is not available on the shelf when the shopper tries to pick it, which can cause substitutions/cancellations and hurts trust. |
| Selection | The number of items shown as purchasable to a customer (for a query/category), controlled by where you set availability thresholds. |
| Found rate | The fraction of ordered items that shoppers actually find (vs “not found”); the series treats this as a core driver of customer retention. |
| “Low stock” / “many in stock” badges | Product UI signals that communicate predicted availability to customers so they can choose alternatives (the post reports directional improvement, not exact numbers). |
| Request button | A UI affordance that lets customers request an item that appears to be running low, while understanding availability risk. |
| Item (Instacart definition) | A product in a particular store (the same product in different stores is treated as different items because inventory differs by store). |
| G‑T‑R model | A hierarchical availability model with General (long-term baseline), Trending (near-term deviation), and Real‑Time (latest-signal) components. |
| General score (G) | The long-term baseline availability for an item over about 7–180 days, designed to be stable and robust to sparse data. |
| Trending score (T) | A near-term adjustment over about 0.5–30 days that captures short-term shocks relative to the general baseline. |
| Real‑Time inference (R) | A component that reacts to the most recent observation “today,” using real-time features (e.g., time since last observation, last-known status). |
| Sample size K | A required minimum number of observations used when searching for the “most relevant” aggregated data scope for General scoring (the post says K is set empirically; it does not publish a value). |
| XGBoost | A gradient-boosted decision tree model used for the Trending component to quantify deviations from baseline. |
| Restocking time PDF/CDF | A learned distribution over time-to-restock (PDF) and its cumulative version (CDF), used as a feature source for real-time inference. |
| Head / torso / tail grouping | A grouping by signal recency: head items (within ~10 hours, ~1%) get the most frequent scoring; torso (~85%) less frequent; tail least. Used to cut compute costs (~80% reported). |
| Interpretability | The ability to understand *why* a model produced a score, important when a prediction is wrong and follow-up actions are needed. |
| Sparse data | The “tail” problem where most items have few observations, so the model must generalize carefully rather than overfitting noise. |
| Use-case mismatch | The need for different scores/behaviors depending on context, e.g. scheduled ordering vs immediate picking/routing. |
| Griffin | Instacart’s internal ML-infra MLOps stack referenced as the modernization path for pipelines, including tooling such as a feature store. |
| Feature store | A system that computes/stores model features so training and serving reuse consistent feature definitions (the post notes Griffin includes one). |
| Real-time Availability (RTA) | A per-item score predicting whether an item will actually be found in-store if the customer orders it, computed frequently enough to react to shifting inventory. |
| Availability score | The numeric output of an ML model used to filter or rank items, e.g. keep items above a threshold to improve the “found rate” without shrinking selection too much. |
| Real-Time scoring API | Instacart’s internal scoring interface (exposed via RPC) that returns availability scores for items, used by online systems. |
| Retrieval stage | The early phase of search where you fetch a large candidate set and apply coarse filters; here it needs bulk score lookups to drop likely-unavailable items quickly. |
| RPC | A synchronous service-to-service call (here, to fetch ML scores). The post’s point is that per-item RPC doesn’t work well for bulk filtering. |
| Full sync | Periodic ingestion where refreshed scores are exported to an offline table and then bulk-upserted into the online DB multiple times per day. |
| Lazy score refresh | On-demand score refresh triggered by items appearing in search results, with refresh work done in background and ingested later. |
| Temporal component | The idea that a score’s correctness decays with time, so even “unchanged” items must be refreshed periodically to avoid stale decisions. |
| Tail items | Rarely seen/searched items with weak signals. They won’t be refreshed by “search-triggered” mechanisms often, so they need full sync. |
| Out-of-stock items filtered earlier | Items that were previously excluded can become available again, so they still need a path to be re-evaluated and re-enter selection. |
| Snowflake | The offline analytical warehouse used as the refresh table source for full sync (a convenient place to publish bulk score refreshes). |
| DB ingestion workers | Batch/background workers that read offline refresh data (e.g. Snowflake exports) and write/upsert into the online database. |
| Upsert | “Insert or update” DB writes used by ingestion workers so refreshed items get updated without separate existence checks. |
| Kinesis | A streaming log used to aggregate refresh updates from background refresh jobs before ingesting them into the online DB. |
| Ingestion load | The volume of writes (and related compute) required to keep the score table fresh; the post reports lazy refresh reduced it by 2/3. |
| Multi-Model Experimentation Framework | Instacart’s internal framework to sync multiple model versions in parallel and run A/B tests by selecting which score column to read. |
| DB column per model | A design where each model under test gets its own column in the same score table, simplifying query logic during experimentation. |
| Model-column mapping | A service-level configuration mapping from model version identifiers to the DB column where that version’s scores are stored. |
| Experiment-column mapping | A configuration tying an experiment (via feature flag) to a specific column/model, plus a designated default/control column. |
| Default/control experience | The baseline behavior in experiments, typically reading scores from a chosen “default” model column. |
| Feature flag per column | A switch used to route some traffic to read from one model’s column (treatment) while others read the default (control). |
| Operating point | A chosen threshold on the selection-found curve that trades off showing more items (selection) vs ensuring shown items are found (found rate). |
| Selection-found rate curve | A conceptual curve describing the tradeoff between how many items you show and what fraction are actually found. Different thresholds move you along the curve. |
| Threshold | The cutoff applied to a score in SQL filtering, e.g. keep items with availability_score ≥ threshold. |
| Segment | A slice of traffic/items where you want different behavior, e.g. product category, retailer, region, or user bucket. |
| Threshold Resolver | Instacart’s internal component that returns “base thresholds” per model, learned/updated through experimentation and marketplace changes. |
| Base threshold | A per-model threshold representing the default operating point before applying segment-specific adjustments. |
| Delta | A fixed numeric adjustment added to (or subtracted from) a base threshold to tailor behavior for a segment. |
| Stacked deltas | Applying multiple deltas when an item/request belongs to multiple eligible segments, by summing adjustments. |
| Deltas Framework | Instacart’s internal approach that stores deltas in a DB and computes final thresholds at runtime by base + stacked deltas. |
| Combinatorial explosion (576 example) | The blow-up in threshold configurations if you hardcode one threshold per (model × product × retailer × region × user bucket) combination. |
| Dynamic Deltas | An extension where deltas aren’t just manually set but are adjusted by an optimization system using observed outcomes. |
| Multi-Segment optimization | The feedback-loop system that monitors outcomes and recommends per-segment delta tweaks to approach a global optimum. |
| Feedback loop | Measure outcomes → compute adjustments → apply new deltas → observe again, repeatedly. |
| Bias adjustment objective | One possible per-segment objective: adjust deltas so the average observed found rate matches the predicted score. |
| Order rate | A user behavior metric used as an optimization signal, e.g. do delta changes cause more users to place orders. |
| Retention | A long-horizon user metric used to judge whether availability tuning improves repeat usage, not just immediate found rate. |
| Contextual bandits | An online/offline decision technique for choosing actions (delta tweaks) based on context to maximize a reward (e.g. retention), balancing exploration vs exploitation. |
| “Good found rate” | The business-level goal: customers consistently receive the items they selected (or high-quality substitutes), driving trust and retention. |

## TL;DR (5 bullets max)

- Part 1: Availability is a **selection vs found-rate** operating-point problem; Instacart used product UX (badges + request) to set expectations and protect retention.
- Part 2: They modernized ML into **G‑T‑R** (General/Trending/Real‑Time), using a sample-size‑**K** search for stable baselines, XGBoost trending, and real-time scoring for only **~1%** of items to save cost (**~80%** compute reduction reported).
- Part 3: They materialize scores into an online DB so search can bulk-filter via joins, then keep it fresh with **full sync + lazy refresh** (reported **2/3** less ingestion load).
- They scale experimentation with **column-per-model** + config/feature flags so multiple versions can run in parallel and winners can become the default quickly.
- They avoid threshold combinatorics (**576** example) using base thresholds + stacked deltas, and evolve toward Dynamic Deltas via a feedback loop.

## 1. Prerequisites — concepts you need first

### Availability scoring + thresholding (core)
**What it is:** A model outputs a score \(s\) per item. A threshold \(t\) turns that score into a decision: keep the item if \(s \ge t\), filter it otherwise.  
**Why it matters here:** Instacart’s whole architecture exists to (a) keep \(s\) fresh at scale and (b) choose \(t\) consistently across surfaces and segments.  
**How it works (tiny example):** Suppose three items have scores \([0.92, 0.55, 0.33]\). If \(t=0.60\), only the first item is kept. If you lower to \(t=0.40\), you keep the first two items (higher selection) but risk lower found rate.

### Hierarchical G‑T‑R scoring (core)
**What it is:** A single “availability score” is decomposed into components: a stable baseline (General), a near-term deviation (Trending), and a latest-signal override (Real‑Time).  
**Why it matters here:** It lets Instacart keep most items cheap/stable while still reacting quickly for the small set with very recent signals—and it supports context-aware scoring (order planning vs shopper routing).  
**How it works (tiny example):** 💭 Assumption / hypothetical: For our “baby formula” item, a baseline \(G=0.70\) is adjusted by a shortage trend \(T=-0.15\) → \(0.55\). A very recent “not found” signal yields an additional real-time adjustment \(R=-0.20\) → \(0.35\) for immediate picking. The key idea is component separation, not these numbers.

### Bulk serving via “DB + SQL join” (core)
**What it is:** Instead of calling a scoring service for each candidate item, you materialize scores into a DB table and join them in one query.  
**Why it matters here:** Retrieval-stage filtering can touch thousands of candidates per query; per-item calls explode latency and cost.  
**How it works (tiny example):** You have `items(item_id, name, ...)` and `availability_scores(item_id, score_v1, updated_at, ...)`. A search query returns candidate `item_id`s; you join once and apply `WHERE score_v1 >= threshold`.

### “Full sync” vs “lazy refresh” (core)
**What it is:** Two complementary ways to keep materialized values fresh: batch refresh for everything (full sync) and demand-driven refresh for what users touch (lazy).  
**Why it matters here:** The post’s primary scaling insight is that hot items need frequent refresh, while the long tail doesn’t—yet you still need periodic global refresh for correctness.  
**How it works (tiny example):** If “milk” is searched constantly, lazy refresh updates it often. If “rare spice #123” is never searched, only full sync updates it a few times/day so it can eventually re-enter selection.

### Segmentation + stacked deltas (core)
**What it is:** Start with a base threshold per model, then add small adjustments (deltas) for product/retailer/region/user segments.  
**Why it matters here:** Without it, you end up with a threshold per combination (576 example) which is operationally unmanageable.  
**How it works (tiny example):** Base \(t=0.60\). Category delta for “formula” is \(-0.05\) (be more permissive), retailer delta is \(+0.02\) (be stricter), user bucket delta is \(-0.01\). Final \(t = 0.60 - 0.05 + 0.02 - 0.01 = 0.56\).

### Feedback-loop optimization for knobs (core)
**What it is:** Measure outcomes, adjust knobs, repeat. Here, knobs are deltas; outcomes include found rate and retention.  
**Why it matters here:** As segments grow, manual delta tuning can fight itself and miss the global optimum.  
**How it works (tiny example):** If segment A’s found rate drops below target and retention drops, the system proposes increasing strictness (raise threshold) or changing deltas, then evaluates the effect after a window.

## 2. The problem

📄 From the source: Instacart needs to predict and act on item availability across “millions of items” and “80,000+ retail locations,” each with distinct inventory systems.

📄 From the source: COVID-era volatility (demand shocks, supply chain disruptions, and changes in shopper supply) shifted the selection-found trade-off curve. That made previously “good” thresholds suboptimal and increased the need for fast reaction using recent shopper signals.

📄 From the source: Customer journeys also diversified (e.g., scheduled delivery vs instant delivery), creating a context problem: the most helpful score for order-time planning may differ from the most helpful score for immediate shopper routing.

### Context and requirements

- 📄 From the source: Scores must be **accessible via a new ML RPC** (integration requirement).
- 📄 From the source: Scores must support **low-latency bulk filtering** at retrieval time (performance requirement).
- 📄 From the source: Scores must be **consistent across surfaces** (correctness + trust requirement).
- 📄 From the source: The system must support **rapid experimentation** with multiple model versions and segment-specific operating points (velocity requirement).

### Why an RPC-only approach breaks

🧠 Engineering knowledge: Bulk retrieval-stage filtering is latency-sensitive and “fan-out heavy.” If you have \(N\) candidates and do \(N\) RPCs (even batched), you often run into:

- tail latency compounding (slowest call dominates),
- concurrency limits / connection pools,
- rate limits / cost,
- and an inability to “join” scores with other predicates efficiently.

📄 From the source: Instacart therefore needed an “alternate approach” on top of the scoring RPC for fast bulk use cases.

### Why “just full-sync everything” breaks

📄 From the source: With “hundreds of millions of items,” full-syncing frequently is not scalable or efficient because most items don’t change enough to matter.

## 3. The solution at a glance

```mermaid
flowchart LR
  subgraph Offline["Offline refresh + experimentation inputs"]
    Scoring["ML Availability Scoring Service<br/>(publishes refreshed scores)"]
    SF["Snowflake table<br/>(refreshed scores multiple times/day)"]
    Scoring --> SF
  end

  subgraph Online["Online serving path"]
    Search["Search retrieval + filtering<br/>(SQL queries)"]
    DB["Online DB<br/>(availability score columns)"]
    Search -->|"SQL join + threshold filter"| DB
  end

  subgraph Refresh["Score refresh systems"]
    Full["Full sync ingestion workers"]
    Lazy["Lazy refresh background jobs"]
    Kin["Kinesis stream<br/>(aggregated updates)"]
  end

  SF -->|"periodic read + upsert"| Full --> DB
  Search -->|"items appear with old score"| Lazy --> Kin -->|"batched ingest"| DB
```

In one sentence: Instacart materializes real-time availability scores into an online DB for bulk SQL use, keeps those scores fresh using a hybrid of periodic full sync plus search-triggered lazy refresh, and layers a config-driven multi-model + threshold/delta system on top to experiment and tune behavior without combinatorial explosion.

## 4. How it works — step by step

We’ll trace one running example end-to-end.

### Running example

💭 Assumption / hypothetical: A customer searches “baby formula” at Retailer R1 in Region West. Search returns 2,000 candidate items. Each candidate has:

- `item_id`
- `category = formula | other`
- `retailer_id = R1`
- `region = West`
- `user_bucket = U3`
- `score_modelA` and `score_modelB` (two model columns under test)
- `updated_at` per score column

### Step-by-step flow

1. **Candidates are retrieved.** The search system produces a candidate set (2,000 item_ids).
2. **Scores are joined in SQL.** The query joins candidates to `availability_scores` on `item_id`.
3. **Staleness is checked.** If a score is older than the allowable age, the system schedules a lazy refresh for that item (background).
4. **Which model column is used is decided.** A feature flag routes this request to read from `score_modelA` (control) or `score_modelB` (treatment).
5. **Threshold is computed at runtime.**
   - Base threshold comes from **Threshold Resolver** for the chosen model.
   - Segment deltas are read from DB and stacked (category, retailer, region, user bucket).
   - Final threshold \(t\) is computed as base + sum(deltas).
6. **Filtering happens.** Items with score < \(t\) are filtered out.
7. **Later, lazy refresh updates the DB.** Background refresh pushes updated score(s) through Kinesis aggregation and ingests them into the DB, so future queries see fresher scores.
8. **Full sync periodically corrects the tail.** Multiple times a day, full sync reads refreshed scores from Snowflake and upserts into DB, ensuring long-tail/out-of-stock items get re-evaluated.

### Sequence diagram (online query + lazy refresh trigger)

```mermaid
sequenceDiagram
  participant U as User
  participant S as SearchService
  participant D as OnlineDB
  participant J as LazyRefreshJob
  participant K as KinesisStream
  participant W as IngestionWorker

  U->>S: Search query
  S->>D: SQL query with join on availability scores
  D-->>S: Candidates + scores + updated_at
  S->>S: Compute threshold, apply filter
  S->>J: Enqueue refresh for stale item_ids
  J->>K: Publish aggregated score updates
  K->>W: Deliver batched updates
  W->>D: Upsert updated scores
  S-->>U: Results (filtered)
```

## 5. Deep dive — internals

### Part 1: selection vs found-rate trade-off + thresholds (core)
In simple terms: **availability is choosing an operating point**—how much to show (selection) versus how often shown items are actually found (found rate).

📄 From the source: Part 1 frames item availability as a probabilistic problem (items aren’t reserved until picked) and highlights the **selection vs found-rate** tradeoff. Being too conservative hides available items; being too liberal hurts found rate and trust.

🧠 Engineering knowledge: You can think of the system as:

- the model produces a score \(s \in [0,1]\) (estimated probability an item will be found),
- a threshold \(t\) decides purchasability (\(s \ge t\) → show as available),
- moving \(t\) shifts you along the curve: higher \(t\) → higher found rate but lower selection; lower \(t\) → higher selection but lower found rate.

Worked example (running item: “baby formula”):

💭 Assumption / hypothetical: Search returns 100 formula items. Their score distribution shifts down during a shortage.

| Threshold \(t\) | Items shown (selection) | Expected found rate | What it feels like |
|---:|---:|---:|---|
| 0.80 (strict) | 20/100 | High | Customers see fewer options but are less likely to have cancellations. |
| 0.50 (lenient) | 70/100 | Lower | Customers see many options but more of them end up “not found.” |

Recreated “operating point” diagram (from Part 1’s discussion):

```mermaid
flowchart LR
  Scores["Availability scores s<br/>(probability item will be found)"] -->|"choose threshold t"| Decide["Decision: show if s ≥ t"]
  Decide --> Sel["Selection<br/>(# items shown)"]
  Decide --> FR["Found rate<br/>(% ordered items found)"]
  Sel --> Trust["Customer trust + retention"]
  FR --> Trust
  Knobs["Controls from series<br/>(badges, request, deltas)"] --> Decide
```

📄 From the source: Part 1 then motivates two complementary “controls”:

- **Product expectation setting** (badges like “low stock”, and a Request button) so customers make informed choices when risk is high.
- **Dynamic thresholds** (expanded in Part 3) so the system can adjust the operating point quickly during crises without retraining a model for every scenario.

📄 From the source: Why care so much? Because found rate affects retention: customers with perfect found rate orders are reported as **2× more likely to retain and re-order**, with a stronger effect for new customers.

### Part 2: G‑T‑R availability scoring + cost control (core)
In simple terms: **most items get cheap, stable scoring**, and a small “hot” subset gets fast real-time updates.

📄 From the source: Part 2 introduces a hierarchical **G‑T‑R** model:

- **General (G)**: stable baseline from **7–180 days** of history.
- **Trending (T)**: near-term deviation from baseline using **0.5–30 days** of history (with XGBoost).
- **Real‑Time (R)**: latest-signal inference “today,” using real-time streaming features and restocking-time statistics.

Recreated mental model:

```mermaid
flowchart LR
  Signals["Shopper + retailer signals<br/>(found / not found, inventory levels)"] --> G["General (G)<br/>7–180 days baseline"]
  Signals --> T["Trending (T)<br/>0.5–30 days deviation"]
  Signals --> R["Real-Time (R)<br/>latest signals today"]
  G --> Combine["Combine components<br/>(final availability score)"]
  T --> Combine
  R --> Combine
```

Recreated pipeline contrast (from Part 2’s figures, simplified):

```mermaid
flowchart LR
  subgraph Legacy["Legacy scoring (Fig 2, simplified)"]
    LSignals["Signals"] --> LSF["Snowflake<br/>(feature generation)"]
    LSF --> LBatch["Batch scoring job<br/>(every 2–4 hours)"]
    LBatch --> LDB["Serving DB<br/>(scores)"]
  end

  subgraph Modern["Modernized scoring (Fig 8, simplified)"]
    MSignals["Signals"] --> MStream["Real-time streaming pipeline"]
    MStream --> MFS["Feature store<br/>(via Griffin)"]
    MFS --> MModel["G‑T‑R scoring"]
    MModel --> MDB["Serving DB<br/>(scores + schedules)"]
    Sched["Head/torso/tail schedules<br/>(~1% real-time, ~85% torso)"] --> MDB
  end
```

Worked example 1: “relevant sample” search for General scores (sample size K)

📄 From the source: To compute \(G\), Instacart searches from the most local+recent aggregates outward until it finds a scope with at least **K** observations (the post says K is chosen empirically; it does not publish a value).

💭 Assumption / hypothetical: Let \(K=50\). For “baby formula” at Store S in Region West:

1. Store S, last 7 days: 12 observations → not enough.
2. Store S, last 30 days: 28 observations → not enough.
3. Region West, last 30 days (same product): 63 observations → enough → compute \(G\) as the found rate over this scope.

Worked example 2: why only ~1% gets Real‑Time scoring (cost control)

📄 From the source: Real-time signals decay in predictive power, so they filter by last observation time, e.g. only items with last-known status within **10 hours**. They report this makes only about **1%** of all items eligible for real-time scoring, which is a major cost saver. They also report a stratified schedule (head/torso/tail) that reduces compute cost by about **80%**:

- head: within 10 hours → ~1% (gets Trending hourly + Real‑Time),
- torso: within a month → ~85% (gets daily General+Trending),
- tail: the rest (also daily General+Trending, but the point is far less frequent “expensive” real-time work).

### RTA serving architecture: why “DB materialization” wins
In simple terms: **SQL joins beat per-item RPCs** when you need thousands of scores quickly and consistently.

📄 From the source: Instacart needed both low latency (bulk filtering) and high consistency (same notion of availability everywhere). Materializing scores into a DB addresses both:

- low-latency bulk queries (join once),
- and a consistent “source of truth” for downstream surfaces (everyone reads the same table/columns).

🧠 Engineering knowledge: This is a common pattern when a scoring service is expensive to call at high fan-out:

- **online compute** produces scores,
- **storage** materializes them,
- **query-time** uses storage as an indexable join input.

Here’s a concrete query sketch for our example:

```sql
-- 💭 hypothetical schema and query shape
SELECT i.item_id, i.name, s.score_modelA, s.updated_at_modelA
FROM candidate_items i
JOIN availability_scores s USING (item_id)
WHERE s.score_modelA >= :threshold
ORDER BY i.text_relevance DESC
LIMIT 50;
```

### Full sync ingestion (core mechanism)
In simple terms: **publish refreshed scores to an offline table, then periodically upsert into the online DB**.

📄 From the source: Full sync flow:

1. ML Availability Scoring Service writes refreshed scores into a Snowflake table multiple times/day.
2. DB ingestion workers read that Snowflake table periodically.
3. Workers upsert refreshed items into the online DB so scores aren’t stale.

Recreated diagram:

```mermaid
flowchart TD
  A["ML Availability Scoring Service"] -->|"refreshes multiple times/day"| B["Snowflake: refreshed_scores"]
  B -->|"periodic scan / incremental read"| C["DB ingestion workers"]
  C -->|"upsert (insert/update)"| D["Online DB: availability_scores"]
```

🧠 Engineering knowledge: The tricky parts in full sync are usually:

- **incremental reads** (don’t scan everything every time),
- **idempotent writes** (upsert helps),
- and **backpressure** (avoid overwhelming the online DB).

The post doesn’t specify the incremental mechanism, so treat this as a general caution, not a claim about Instacart’s exact implementation.

### Lazy score refresh (core mechanism)
In simple terms: **refresh what users touch, when they touch it—without adding online latency**.

📄 From the source: Lazy refresh is triggered by an item showing up in search results **and** exceeding an allowable age. The refresh activity runs in background jobs, with updates aggregated in Kinesis before DB ingest.

Recreated diagram:

```mermaid
flowchart LR
  S["Search results include item_id"] -->|"score too old"| J["Background refresh jobs"]
  J -->|"aggregate updates"| K["Kinesis"]
  K -->|"batch ingest"| W["Ingestion workers"]
  W -->|"upsert"| D["Online DB: availability_scores"]
```

📄 From the source: Why this matters: many scores don’t change enough to matter, but hot items do. Search-triggered refresh updates hot items more often, and the post reports it reduced ingestion load by **2/3rds**.

🧠 Engineering knowledge: Lazy refresh typically must handle two subtle risks:

- **thundering herd**: the same hot item gets enqueued repeatedly. You need aggregation/dedup (the post’s Kinesis aggregation hints at this).
- **stale-but-served window**: the user query still uses the old score for this request (since refresh is background), so correctness improves on subsequent queries, not necessarily the current one.

### Why Instacart kept both full sync and lazy refresh
In simple terms: lazy refresh keeps hot items fresh; full sync prevents the tail from rotting.

📄 From the source: Instacart still needed full sync “multiple times a day” because:

- there is a temporal component to scores (freshness matters),
- tail items need occasional updates,
- and items that were filtered out (e.g., out-of-stock) need a chance to be updated so they can reappear.

Worked example (why both are needed):

| Item (hypothetical) | Shows up in search often? | Lazy refresh helps? | Full sync still needed? | Why |
|---|---:|---:|---:|---|
| “Milk” | Yes | Yes | Maybe | Hot items get frequent triggers; full sync is mostly a safety net. |
| “Rare spice #123” | No | No | Yes | Tail items won’t trigger refresh, but their scores can still become stale over time. |
| “Currently out-of-stock item” | No (because filtered) | No | Yes | If it never re-enters search, only a periodic global refresh can “notice” it’s available again. |

🧠 Engineering knowledge: This is the classic “cache invalidation” analogue for materialized ML features:

- demand-driven refresh handles skew,
- global refresh handles fairness and correctness drift.

### Multi-Model Experimentation Framework (core mechanism)
In simple terms: **store multiple model scores side-by-side and choose which one to use with config + feature flags**.

📄 From the source: The framework is configuration-based to reduce engineering support, and it syncs distinct model scores concurrently so update frequency is consistent across models (fair comparison).

Recreated diagram:

```mermaid
flowchart TB
  subgraph Config["Service-level configuration"]
    MC["Model-Column mapping<br/>model_version -> score_column"]
    EC["Experiment-Column mapping<br/>feature_flag -> score_column<br/>+ default/control column"]
  end

  subgraph Sync["Sync systems (populate all configured columns)"]
    FS["Full sync"]
    LR["Lazy refresh"]
  end

  subgraph DB["Online DB: availability_scores table"]
    C1["score_col_A (Model A)"]
    C2["score_col_B (Model B)"]
    C3["score_col_C (free/next)"]
  end

  MC --> FS
  MC --> LR
  FS --> DB
  LR --> DB
  EC -->|"selects column at read time"| Q["Query / filtering logic"]
  Q --> DB
```

📄 From the source: Launching a new model experiment becomes:

1. Add mapping “new model version → a free DB column” in config.
2. Full + lazy sync start populating that column in subsequent cycles.
3. After full sync has run at least once, flip a feature flag to run an experiment.
4. Update mapping so the winning column becomes the default/control, freeing the old one.

🧠 Engineering knowledge: The big advantage is speed (no schema proliferation). The big cost is **schema coupling**: you need spare columns, and column naming/versioning discipline.

### Threshold Resolver + Deltas Framework (core mechanism)
In simple terms: **base thresholds per model + small per-segment adjustments beat “threshold per combination.”**

📄 From the source: The combinatorial pain comes from needing different operating points for segments, plus trying multiple models. The post’s example yields 576 combinations.

Let’s make that concrete.

#### Worked example: from 576 thresholds to one base + a few deltas

💭 Assumption / hypothetical: Suppose we have these segment axes:

- model ∈ {A, B, C}
- category ∈ {formula, produce, pantry}
- retailer ∈ {R1, R2, R3, R4}
- region ∈ {West, East}
- user_bucket ∈ {U1…U8}

Without deltas, you’d need a table like:

| model | category | retailer | region | user_bucket | threshold |
|---|---|---|---|---|---|
| A | formula | R1 | West | U3 | 0.57 |
| A | formula | R1 | West | U4 | 0.58 |
| … | … | … | … | … | … |

That explodes.

With deltas, you instead store:

- base_threshold[model]
- delta_category[category]
- delta_retailer[retailer]
- delta_region[region]
- delta_user_bucket[user_bucket]

Then compute:

\[
t(model, category, retailer, region, bucket) =
base(model) + \Delta_{cat} + \Delta_{ret} + \Delta_{reg} + \Delta_{bucket}
\]

This is exactly what the post means by “stacked deltas.”

Recreated diagram:

```mermaid
flowchart LR
  Req["Request context<br/>model + segments"] --> TR["Threshold Resolver<br/>returns base(model)"]
  Req --> DR["Delta lookup<br/>(DB-backed)"]
  TR --> Sum["Stack deltas + base<br/>t = base + Σ deltas"]
  DR --> Sum
  Sum --> Filter["SQL filter<br/>score >= t"]
```

📄 From the source: Base thresholds are “optimal points” for each ML model found by experimentation and updated as marketplace conditions change. Deltas are fixed adjustments (positive or negative) applied at runtime.

📄 From the source: Example benefit: during a baby formula shortage, they adjusted only the formula delta to shift behavior for that category without touching everything else.

### Dynamic Deltas: when knobs need automation
In simple terms: **manual deltas don’t scale when many segments interact, so Instacart adds an optimizer that proposes delta tweaks from observed outcomes**.

📄 From the source: As segments increased, independent adjustments didn’t always reach the global optimal operating point. They built “Multi-Segment optimization through feedback loop.”

Recreated diagram:

```mermaid
flowchart TD
  Serve["Serve selection using<br/>thresholds + deltas"] --> Observe["Observe outcomes<br/>found rate, order rate, retention"]
  Observe --> Optimize["Offline optimization<br/>recommend delta adjustments<br/>(may use contextual bandits)"]
  Optimize --> Update["Write new deltas to DB"]
  Update --> Serve
```

📄 From the source: The optimization function can vary by segment:

- simple bias adjustment (align predictions vs observed outcomes),
- or more sophisticated objectives like improving long-term retention.

📄 From the source: Adjustments are made offline to observe patterns over longer periods and enable more complex approaches (e.g., contextual bandits).

### Recreating the post’s “trend” figures (no numeric axes provided)
In simple terms: the post reports directional improvements but does not provide exact values.

📄 From the source: “% of orders with all items found” returned to pre-COVID levels at a new scale. No precise values are given; the figure is “scaled to illustrate trends.”

```mermaid
flowchart LR
  Pre["Pre-COVID<br/>(baseline quality)"] --> Covid["COVID surge<br/>(quality drops)"] --> Recover["Post improvements<br/>(back to baseline<br/>at higher scale)"]
```

📄 From the source: “% of ordered items that are high in stock” increased steadily due to expectation-setting product changes. Again, the figure is scaled and does not include numbers.

```mermaid
flowchart LR
  T1["Earlier"] -->|"steady increase"| T2["Later"]
```

## 6. Scaling & performance math

### Why full sync alone is expensive

📄 From the source: Instacart has “hundreds of millions of items.” A full refresh multiple times/day is costly.

💭 Assumption / hypothetical: Put rough numbers on it:

- items = 300,000,000
- score row size (item_id + scores + timestamps) ≈ 32 bytes for the updated columns (very rough)
- full sync runs = 4/day

Then daily write volume to the online DB is approximately:

\[
300M \* 32B \* 4 \approx 38.4 \text{ GB/day (just payload bytes)}
\]

💭 Assumption / hypothetical: Real write amplification is higher (indexes, WAL, replication, overhead). Even if your DB can handle it, it steals capacity from user-facing queries and increases operational risk.

### Why lazy refresh reduces load (and why the post’s “2/3rds” matters)

📄 From the source: Using search-triggered refresh reduced ingestion load by **2/3rds**.

Interpretation with a toy model:

- 💭 Assumption / hypothetical: Suppose full sync would write 300M rows per cycle.
- If lazy refresh plus less frequent full sync reduces ingestion by 2/3, then you’re doing roughly 1/3 the writes compared to the baseline plan.

The core reason is skew: a small fraction of items account for most searches/orders and thus benefit from frequent refresh, while most items rarely change enough to matter.

### What changes at 10× / 100× scale

- At **10× traffic**, the number of “hot items” grows, but still follows a long-tail pattern. Lazy refresh remains valuable, but you need stronger dedup/aggregation and careful DB write throttling.
- At **100× catalog size**, naive “column per model” can become painful (schema growth). You may need partitioning by retailer/region or a separate score store, and more sophisticated incremental full sync.

## 7. Design decisions & alternatives

### Why “materialize scores in DB” vs serve purely by RPC?

| Option | Pros | Cons | When to choose |
|---|---|---|---|
| Materialize scores in DB + SQL joins | Fast bulk retrieval, consistent reads across surfaces, simpler query-time logic | Requires refresh pipelines, freshness management, DB write load | When many online reads need bulk access to scores and consistent behavior |
| RPC at read time (even batched) | Always freshest score, no storage pipeline | High fan-out latency/cost, tail latency, consistency drift across callers | When calls are small, infrequent, or can tolerate latency; or when freshness must be per-request |
| Hybrid: DB for bulk + RPC for exceptions | Best of both if designed well | More moving parts | When you need bulk speed but sometimes need freshest or “cold-start” scores |

📄 From the source: Instacart uses the hybrid spirit: an RPC exists, but bulk use cases read from DB, and refresh pipelines keep DB reasonably fresh.

### Why “column per model” vs “table per model” during experiments?

| Design | Pros | Cons |
|---|---|---|
| Column per model (Instacart approach) | Easy joins, simple query shape, no extra join tables per experiment | Schema coupling, limited columns, migration discipline required |
| Table per model | Cleaner separation, unlimited models | More SQL joins, harder to keep read path simple, more engineering to plumb new tables |
| Key-value score store per model (e.g., `(item_id, model_id) -> score`) | Flexible model count, avoids schema changes | Needs careful indexing and query planning; join can be heavier |

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| Full sync job delayed or fails | Missing expected run markers, stale distribution in `updated_at` | Tail items grow stale; filtered-out items may not recover | Re-run full sync; backfill from Snowflake table | Alerting on staleness; idempotent upserts; runbook |
| Lazy refresh backlog grows | Queue depth/lag, Kinesis iterator age | Hot items remain stale longer; quality regresses | Scale workers; throttle enqueues; prioritize hottest items | Dedup/aggregation, rate limits, autoscaling |
| Inconsistent model-column mapping between services | Config mismatch alarms, experiment anomalies | Different surfaces read different columns → inconsistent availability | Roll back config; force reload; pin to default | Centralized config distribution + validation checks |
| Feature flag misroutes traffic | Experiment metrics look wrong, sudden shifts | Wrong model used; invalid experiment conclusions | Disable flag; revert to control | Guardrails on flag rollout; gradual ramp |
| DB write amplification overload | DB CPU/write IOPS spikes, query latency rises | User-facing query latency increases; timeouts | Shed load; slow ingestion; prioritize reads | Separate write/read nodes; backpressure; capacity planning |
| Score staleness SLA too lax/strict | Quality metrics drift; ingestion cost spikes | Too lax → stale decisions; too strict → excessive refresh | Adjust allowable age | Choose SLA by outcome metrics; segment-specific staleness |
| Delta values misconfigured | Segment metrics regress | Wrong operating point for segment | Roll back deltas; audit changes | DB constraints, review workflow, small-step changes |
| Dynamic deltas overfit short-term | Retention drops despite found-rate gains | Long-term degradation | Pause optimizer; revert to stable deltas | Offline evaluation windows; conservative step sizes |

## 9. Critical evaluation

### Strengths

- 📄 From the source: Hybrid refresh (lazy + full) cut ingestion load by **2/3rds** while keeping freshness where it matters.
- 📄 From the source: Config-driven multi-model sync makes experiments fast and fair (models updated at the same frequency).
- 📄 From the source: Base+delta modularity prevents combinatorial thresholds (576 example) and enables rapid targeted action (formula shortage).

### Weaknesses / hidden assumptions

- 🧠 Engineering knowledge: “Column per model” assumes you can maintain a stable table schema with spare capacity, and safely recycle columns without confusing consumers or analysts.
- 🧠 Engineering knowledge: Background refresh implies users can still see stale scores for the current query; you need to verify that “eventual freshness” is good enough for customer trust.
- 🧠 Engineering knowledge: Dynamic deltas assume you can attribute changes in user metrics to delta changes, despite confounders (seasonality, promotions, inventory changes).

### Improvements to consider (hypothetical)

- 💭 Assumption / hypothetical: Add explicit **freshness-aware filtering**, e.g. treat “too stale” as “unknown” and keep items but de-rank, to reduce harm from stale negatives.
- 💭 Assumption / hypothetical: Consider a flexible score store keyed by `(item_id, model_id)` if the number of concurrent models grows beyond what fixed columns allow.

## 10. Interview angle (Staff / Principal)

### How to present this design

- Start with the **user trust problem**: inconsistent availability erodes trust fast.
- Explain the **serving bottleneck**: retrieval-stage filtering needs bulk score access; RPC fan-out doesn’t scale.
- Present the **core architecture**: materialize scores into DB + hybrid refresh (full sync + lazy refresh).
- Emphasize **operational scalability**: avoid full-catalog refresh where unnecessary; exploit skew.
- Close with **experiment velocity + correctness**: multi-model framework + threshold resolver + deltas, then dynamic optimization.

### Follow-up questions (with answers)

**Q1: Why keep a full sync if lazy refresh handles hot items?**  
📄 From the source: Tail/out-of-stock items still need refresh, and scores have a temporal component. Full sync ensures everything gets periodic reconsideration.

**Q2: What consistency problems happen if different surfaces call the scoring RPC directly?**  
🧠 Engineering knowledge: Different clients may batch differently, use different timeouts, apply different caching, or call different versions. Materializing into a shared DB reduces divergence.

**Q3: What’s the key risk of “one column per model”?**  
🧠 Engineering knowledge: Schema becomes the experiment platform. If you run out of columns or mismanage column reuse, you can break queries, analytics, or experiments.

**Q4: How do deltas avoid the 576-combination explosion?**  
📄 From the source: You store base thresholds per model and a small set of deltas per segment. At runtime you stack deltas, turning many combinations into a sum of a few terms.

**Q5: Why do Dynamic Deltas offline rather than in real time?**  
📄 From the source: Offline tuning lets you observe patterns over longer windows and use more complex techniques like contextual bandits, reducing noisy overreaction.

**Q6: How would you monitor this system?**  
🧠 Engineering knowledge: Track score staleness distribution, ingestion lag, query latency, found rate by segment, and experiment health. Alert on staleness spikes and config mismatches.

### Common mistakes

- Treating “freshness” as a single global SLA instead of segment- and outcome-dependent.
- Forgetting the long tail: optimizing only for hot items can silently degrade catalog coverage over time.
- Running too many concurrent models without a plan for schema/versioning.

## 11. Key insights & reusable patterns

- **Materialize expensive signals** into a query-friendly store when online fan-out is the bottleneck.
- Use **skew-aware refresh**: demand-driven for hot keys + periodic global refresh for correctness drift.
- Separate “global defaults” from “local overrides” using **base + deltas** to defeat combinatorics.
- As knobs multiply, move to **closed-loop optimization** with cautious offline updates.

## 12. Common misconceptions

- “Lazy refresh means real-time.” It often means **real-time triggering** but **background updating**; current-request decisions can still be stale.
- “A/B testing models is just a feature flag.” You also need **synchronized refresh frequency** so the comparison is fair.
- “More segments always helps.” More segments can create interactions that manual tuning can’t reason about; you may need automation (Dynamic Deltas).

## 13. Revision cheat sheet

- **Product**: badges + request button help set expectations when availability risk is high.
- **Model**: G‑T‑R separates baseline vs trend vs latest-signal updates; only ~1% needs real-time scoring → ~80% compute savings (reported).
- **Serving**: DB materialization + SQL join for bulk filtering.
- **Freshness**: full sync (global, periodic) + lazy refresh (hot, triggered) → 2/3 less ingestion load (reported).
- **Experiments**: column per model + model-column config + feature flags for experiments → quick swap winner to default.
- **Thresholding**: base threshold per model + stacked deltas per segment → avoid 576+ hardcoded thresholds.
- **Automation**: dynamic deltas via feedback loop optimizing found rate + order rate + retention.

## 14. Self-test questions

<details><summary>1) Why is storing scores in a DB table helpful for retrieval-stage filtering?</summary>
Answer: Because retrieval-stage filtering needs thousands of scores quickly. A DB join fetches scores in one query, avoiding per-item RPC fan-out and enabling consistent filtering logic.</details>

<details><summary>2) What problem does “lazy refresh” solve compared to frequent full sync?</summary>
Answer: It exploits skew: hot items that matter change often and get refreshed frequently, while cold items don’t trigger refresh and avoid unnecessary write load. The post reports this reduced ingestion load by 2/3.</details>

<details><summary>3) Why do you still need periodic full sync when lazy refresh exists?</summary>
Answer: Tail and filtered-out items won’t appear in search often, but they can become relevant again. Scores also decay over time, so periodic refresh prevents long-term staleness drift.</details>

<details><summary>4) How does “column per model” speed up experimentation?</summary>
Answer: You can sync multiple model versions into fixed columns and switch which column is read via configuration and feature flags, without creating new tables or changing query joins each time.</details>

<details><summary>5) What is the purpose of the Threshold Resolver?</summary>
Answer: It provides base thresholds per model (the default operating point on the selection-found curve), learned and adjusted via experiments and marketplace changes.</details>

<details><summary>6) How do stacked deltas reduce configuration complexity?</summary>
Answer: Instead of defining a threshold for every segment combination, you define a base threshold plus a small set of per-segment deltas, and compute the final threshold as base + sum(deltas).</details>

<details><summary>7) Why might Dynamic Deltas outperform fixed deltas as segment count grows?</summary>
Answer: With many interacting segments, local manual tweaks can push the system away from a global optimum. A feedback-loop optimizer can adjust multiple deltas coherently using observed outcomes and longer-horizon metrics.</details>

<details><summary>8) Why does Part 2 real-time score only ~1% of items?</summary>
Answer: Because the predictive power of “latest observation” features decays quickly. Part 2 filters real-time eligibility by a recency window (example: last observed within 10 hours) so only the hot head items are scored in real time, saving compute while still reacting fast where it matters.</details>

## ✅ Source coverage map

| Source section / point | What it says (1 line) | Where covered in this note |
|---|---|---|
| Series context | Three-part series: Part 1 (product tradeoffs), Part 2 (ML model/pipeline), Part 3 (serving + experimentation infra) | 📰 plain English (opening), Access notes |
| Part 1 — Series framing | Part 1 of 3, outlining product/ML/engineering innovations for inventory challenges | 📰 Part 1 |
| Part 1 — COVID: the pivotal point | Pandemic is the pivotal point that increased complexity and made availability table stakes | 📰 Part 1 |
| Part 1 — Demand surge | Marketplace + physical-store picking makes it hard to know physical availability for millions of items across **80,000+** locations | 📰 Part 1 |
| Part 1 — Fast-changing inventory | Supply chain + labor changes caused rapid fluctuations; older model struggled, creating prediction vs outcome discrepancy | 📰 Part 1 |
| Part 1 — Shopper supply | Onboarded **hundreds of thousands** of new shoppers; OOS cancellations spiked; need high found rates for efficiency | 📰 Part 1 |
| Part 1 — Other crises (examples) | Smaller crises (floods in NY, baby formula + tampon shortages) still tip the balance; chart shows OOS-cancel spikes | 📰 Part 1 |
| Part 1 — Selection vs found-rate trade-off | Need to balance selection shown vs found rate; curve shifts on shocks; adjust thresholds to re-balance while models recalibrate | 📰 Part 1; §5 “Part 1: selection vs found-rate…” |
| Part 1 — Retention insight #1 | Perfect-found-rate orders → customers **2×** as likely to retain/re-order vs low found rate | 📰 Part 1; §5 “Part 1…” |
| Part 1 — Retention insight #2 | Effect is stronger for **new customers** than existing customers | 📰 Part 1 |
| Part 1 — Key learnings | Wraps up lessons around expectation setting, real-time availability motivation, and thresholding controls | 📰 Part 1 |
| Part 1 — Setting expectations | Badges (“low stock”, “many in stock”) + Request button; decreased low-availability baskets and increased orders (directional) | 📰 Part 1 |
| Part 1 — Real-time availability motivation | Shopper found/not-found info is predictive power; need faster reaction to volatility | 📰 Part 1 |
| Part 1 — Dynamic thresholds | Thresholds operate with ML model to trade off metrics without retraining; support different thresholds by segments | 📰 Part 1; §5 “Part 1…”; §5 “Threshold Resolver + Deltas” |
| Part 1 — Future work | ML improvements (Part 2), more data signals, retailer integration (example: Publix) | 📰 Part 1 |
| Part 1 — Postface | Reiterates why availability remains hard and why follow-up ML + infra work matters | 📰 Part 1 (closing) |
| Part 1 — Acknowledgments | Thanks contributors across Product, Data Science, Engineering | 📰 Part 1 |
| Part 2 — Series framing | Part 2 of 3; modernize real-time availability prediction and reduce costs | 📰 Part 2 |
| Part 2 — Signals at scale | Shoppers scan “millions of items per day” and mark “not found,” producing large-scale availability signals | 📰 Part 2 |
| Part 2 — Fig 1 | Product-specific availability indicator in the app | 📰 Part 2 |
| Part 2 — “Item” definition | Item = product within a particular store; same product across stores treated as different items | 📰 Part 2; Keywords |
| Part 2 — Previous pipeline (Fig 2) | Snowflake-based feature generation; batch scoring every **2–4 hours**; writes to Postgres for serving | 📰 Part 2 |
| Part 2 — Interpretability challenge | Need structured model so wrong predictions are easier to understand and act on | 📰 Part 2; Keywords |
| Part 2 — Sparse data challenge | Catalog grew “several times”; catalog is “hundreds times” larger than signals; most items have few/no signals | 📰 Part 2; Keywords |
| Part 2 — Use-case mismatch (Fig 3) | One score set isn’t enough; scheduled delivery vs immediate routing need different contexts | 📰 Part 2; §2 (context) |
| Part 2 — Legacy infra challenge | Hundreds of millions of items makes frequent scoring expensive; “several hours” signal delay; rebuild with Griffin | 📰 Part 2; Keywords |
| Part 2 — New model (G‑T‑R, Fig 4) | General (7–180 days), Trending (0.5–30 days), Real‑Time (today) components | 📰 Part 2; §1 “Hierarchical G‑T‑R…”; §5 “Part 2…” |
| Part 2 — General scores (Fig 5) | Search local+recent aggregates outward until sample size **K** satisfied; bananas vs tail example | 📰 Part 2; §5 “Part 2…” |
| Part 2 — Trending model | XGBoost trending quantifies deviations; general score provides stable prior; improves interpretability | 📰 Part 2; Keywords |
| Part 2 — Real-time inference (Fig 6/7) | Use latest observations and restocking-time PDF→CDF features; can use mean/75th percentile/AUC as features | 📰 Part 2; Keywords |
| Part 2 — Eligibility filter | Only items with last status within **10 hours** eligible; only about **1%** of all items real-time scored | 📰 Part 2; §5 “Part 2…” |
| Part 2 — Stratified schedules (Fig 8) | Head within 10 hours (**~1%**) get hourly Trending + Real‑Time; torso within month (**~85%**) and tail get daily; compute cost down **~80%** | 📰 Part 2; §5 “Part 2…” |
| Part 2 — New stacks | First use case of real-time streaming pipeline + Griffin feature store | 📰 Part 2; Keywords |
| Part 2 — Multi-version API | API supports multiple model versions; version specified in query; can return different scores by context (logistics vs cart building) | 📰 Part 2 |
| Part 2 — Conclusion | Better offline/online performance without cost trade-offs; reduced model complexity and scoring/feature engineering burden | 📰 Part 2 |
| RTA infrastructure challenge #1 | Need to fetch scores via new ML RPC | 📰 plain English; §2 (requirements) |
| RTA infrastructure challenge #2 | Need low-latency bulk fetching; RPC too slow | 📰 plain English; §2; §5 (“DB materialization wins”) |
| RTA infrastructure challenge #3 | Need high consistency across surfaces | 📰 plain English; §5 |
| Key approach | Store scores in a DB for SQL joins | 📰 plain English; §3 diagram; §4; §5 |
| Two ingestion methods | Full sync and lazy score refresh | 📰 plain English; §3 diagram; §5 (two subsections) |
| Full sync details | Snowflake table updated multiple times/day; ingestion workers upsert to DB | 📰 plain English; §5 “Full sync ingestion” + diagram |
| Lazy refresh details | Updated on demand when item appears in search + too old; background jobs; Kinesis aggregation | 📰 plain English; §5 “Lazy score refresh” + diagram |
| Why full sync alone is bad | Full sync frequently not scalable for hundreds of millions of items | 📰 plain English; §2; §6 |
| Hot items insight | Frequently searched/purchased items have more signals, scores change more | 📰 plain English; §5 “Lazy refresh” |
| Search as trigger | Use search results as trigger for lazy refresh | 📰 plain English; §4 flow |
| Reported load reduction | Lazy refresh reduced ingestion load by 2/3rds | 📰 plain English; TL;DR; §5; §6 |
| Need full sync anyway | Temporal component; tail + out-of-stock items need chance to update | 📰 plain English; §5 “kept both” |
| Multi-Model framework goal | Evaluate multiple models scalably using RTA infrastructure | 📰 plain English; §5 “Multi-Model Experimentation Framework” |
| Config-based design | Reduce engineering support using configuration | 📰 plain English; §5 |
| Concurrent syncing | Distinct model scores synced concurrently, same update frequency | 📰 plain English; §5 |
| Component #1 | DB column per model | 📰 plain English; §5 diagram; §7 alternatives |
| Component #2 | Model-column mapping used by full+lazy sync | 📰 plain English; §5 diagram |
| Component #3 | Experiment-column mapping via feature flags + default/control | 📰 plain English; §5 diagram |
| How to launch model experiment | Update config; sync runs; after full sync use feature flag; map winner to default | 📰 plain English; §5 |
| Deltas problem statement | Need different thresholds for segments; complexity grows quickly | 📰 plain English; §5 “Threshold Resolver + Deltas” |
| 576 formula | Example combination count: 3*3*4*2*8=576 | 📰 plain English; TL;DR; §5 worked example |
| Threshold Resolver definition | Determines base thresholds per model; optimal points; adjusted over time | 📰 plain English; §5 |
| Deltas Framework definition | Apply fixed positive/negative deltas to base thresholds; stack when multiple segments | 📰 plain English; §1 prereq; §5 with diagram + math |
| Modularity benefit | Adjust thresholds/deltas independently; easier model experiments | 📰 plain English; §5 |
| Formula shortage example | Adjust deltas for formula baby powder shortage | 📰 plain English; §5 |
| Dynamic deltas motivation | Many segments, manual levers not globally optimal; need automation | 📰 plain English; §5 “Dynamic Deltas” |
| Feedback loop | Monitor selection, found rate, order rate/retention; recommend delta adjustments per segment | 📰 plain English; §5 feedback loop diagram |
| Optimization function variety | Can be bias adjustment to sophisticated retention goals | 📰 plain English; §5 |
| Offline fine-tuning | Adjustments made offline; can use contextual bandits | 📰 plain English; Keywords; §5 |
| Challenge recap | Millions of items, 80,000+ locations, unique inventory systems | 📰 plain English; §2; §5 |
| Matching pre-COVID quality | Brought quality to pre-COVID levels at new scale | 📰 plain English; §5 trend recreation |
| Setting expectations | Increased % of ordered items that are high in stock | 📰 plain English; §5 trend recreation |
| Experimentation capability result | 6X increase in experiments run | 📰 plain English; TL;DR; §9 strengths |
| Postface quote + ongoing work | “miles to go…” and more work ahead | 📰 plain English (ending) |
| Acknowledgements | Thanks to ML / ML Infra / Eng / Eng Infra members | 📰 plain English (ending) |

## References

- Instacart: “How Instacart’s Item Availability Evolved Over the Pandemic.” Locally cached full text (see Access notes).
- Instacart: “How Instacart Modernized the Prediction of Real Time Availability for Hundreds of Millions of Items While Saving Costs.” Locally cached full text (see Access notes).
- Instacart (mirror): “Instacart’s Item Availability Architecture: Solving for scale and consistency.” Locally cached from freedium mirror because the original `tech.instacart.com` page returned 403 (see Access notes).
