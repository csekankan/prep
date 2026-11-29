# Anomaly Detection in Time Series Using Statistical Analysis (Granomaly) — Explained

> **Concept:** 07-observability-and-logging
> **Source:** [Anomaly Detection in Time Series Using Statistical Analysis](https://medium.com/booking-com-development/anomaly-detection-in-time-series-using-statistical-analysis-cc587b21d008) · Booking.com · Apr 15, 2025
> **Related sources used:** none
> **Access notes:** The original is a Medium post. This note was written from a **local cached mirror copy** in `sources/cache/booking-time-series-anomaly-detection.md`, which was read via a Freedium mirror (the cached file’s first line references `freedium-mirror.cfd`). **Images were not captured**, so diagrams below are recreated from the article text.
> **Reading time:** ~55 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

📄 From the source: Booking.com wanted better alerting for “business metrics” (examples: orders, sales, user actions) where **static thresholds** don’t work because the metric naturally rises and falls during the day.

📄 From the source: A common “naïve” approach is: **compare the metric to exactly one week ago** (same day-of-week, same time) and alert if it’s lower/higher by some amount.

📄 From the source: This can catch some problems, but it fails long-term because:
- If there’s an anomaly today, **next week’s baseline becomes corrupted** (the bad week becomes the new reference).
- It only compares against a **single week**, so **gradual multi-week declines** can slip through.

📄 From the source: The author explored a statistical approach. The key building blocks are:
- **Mean** (average)
- **Standard deviation** (how much values typically fluctuate)
- **Z-score** (how many standard deviations a value is from the mean)

📄 From the source: If you take historical data for the same time-of-day across past weeks (example given: look at the last **4 weeks** at the same time), you can compute a mean and standard deviation. Then you can compute a z-score for each point in the current week. When they tried this, “anomalous” points often had z-scores below about **-3**.

📄 From the source: A z-score threshold like \(-3\) is statistically meaningful: it corresponds to a very rare tail event (the article cites a Z-score table where **\(-3\)** corresponds to **0.135%** of data points below it).

📄 From the source: But z-score-based alerting had major practical problems:
- Their business metrics were stored in **Graphite**, and Graphite made it hard to compute the “right” windows for mean/stddev (the closest function was `movingAverage`, which didn’t solve the need).
- Alerts spiked at **night** for regional metrics: at low traffic, deviations are small, z-scores get volatile, so you get false alarms.
- Z-scores are **not human-readable**. “Z-score is -3.1” doesn’t tell an on-call engineer how many orders were lost. A better alert is “we lost **N orders** in the last 10 minutes.”

📄 From the source: So they changed the approach. Instead of producing a z-score and alerting on it, they decided to compute a **prediction range** (lower/upper bounds) for the metric, write those bounds back into Graphite as two additional time series, and let **Grafana** do the anomaly detection by checking whether the current value falls outside the range.

📄 From the source: Graphite wasn’t powerful enough for their computations, so they built a small service whose only job was producing the prediction range. They called it **Granomaly**.

📄 From the source: Granomaly’s high-level flow:
1. Read historical metric data from Graphite (example: **4–5 weeks**).
2. Filter out outliers caused by past incidents.
3. Compute a prediction range (upper and lower bounds).
4. Write the computed bounds back to Graphite as two separate metrics.

📄 From the source: Initial prediction range algorithm:
- For each evaluation time \(t\), take a time window around \(t\) (example: **20 minutes**).
- For each of the past 4–5 weeks, collect the historical values for the **same day-of-week** and **same time-of-day window**.
- Compute a **percentile**: Nth percentile is the lower bound, and (100−N)th percentile is the upper bound.
- Example: if N=5, use **5th** and **95th** percentiles. If evaluating 12:00, gather values from **11:50 to 12:10** from previous weeks.

📄 From the source: This worked “surprisingly well” and was smooth if you tuned the percentile parameter, but it failed when there were **overlapping outages**: multiple prior weeks had anomalies at the same time-of-day, which distorted the range.

📄 From the source: They needed automatic “incident filtering” without manually tracking incidents.

📄 From the source: First attempt: exclude the **most deviant week**.
- Take the last \(N\) weeks.
- Create \(N-1\) combinations by excluding one week at a time.
- Compute standard deviation for each combination.
- Pick the combination with the smallest standard deviation.

📄 From the source: This filters big incidents, but it has a fatal flaw: it **always** assumes there is an outlier week, so it excludes something even when data is normal, which makes the prediction range unstable.

📄 From the source: Final outlier-exclusion approach (“statistical trickery”) operates **per time slice**:
- For a given interval (e.g., “the value at 12:03”), consider the values at that same time-of-day/day-of-week across previous weeks (a small set of points, one per week).

📄 From the source: Outlier exclusion is done in two steps:
1. **Compute absolute z-scores** of those values (so “far from mean” in either direction becomes large).
2. **Normalize** z-scores by:
   - Taking the **median** of all z-scores.
   - Subtracting each z-score from that median (a “distance from median z-score”).
   - Keeping points whose normalized z-score is within a **threshold of 0.6** (chosen empirically).

📄 From the source: Why normalize? Because even when there are no true outliers, the “highest” and “lowest” values in a small sample can yield higher absolute z-scores, and a fixed z-score cutoff would wrongly remove normal points. Median-based normalization prevents that: in a “no anomaly” example, no points exceeded the 0.6 threshold, so nothing is filtered.

📄 From the source: After filtering out past anomalies, the prediction range becomes smooth again even with overlapping outages across weeks.

📄 From the source: Detection happens in **Grafana**, not Granomaly. They configured dashboards/alerts to trigger when the metric falls outside the predicted range. They had two alert types per metric:
- A “significant drop” alert.
- A “gradual decline over an extended period” alert (“slow-burning incidents”).

📄 From the source: To make Grafana alert queries simpler, Granomaly produces another derived series: the **offset metric**:
- If the current value is within the range, offset = 0.
- If above upper bound, offset = current − upperBound.
- If below lower bound, offset = current − lowerBound (negative).

📄 From the source: Then alerting is: sum latest offset values over a time window and compare to a threshold. This also improves “human readability” because you can translate offsets into “lost orders” or “extra orders”.

📄 From the source: They also needed to handle known events (holidays, weekends, Super Bowl, World Cup) where metrics behave differently. Tuning that in Grafana alone was hard, so they added a **correction metric** configured in Granomaly:
- Default correction is 0 (no correction).
- For an event, set a correction value (example: 10) treated as a **percentage expansion** of the prediction range.
- Offset is computed relative to this adjusted range.

📄 From the source: Another tricky case: detecting an anomalous drop while the metric is **overperforming**.
- They had a real situation with **15–20%** more traffic than predicted.
- A small incident caused a drop, but it didn’t cross the lower prediction bound because the overall level was high.
- They called this a “double anomaly”: overperforming + hidden drop.

📄 From the source: They introduced an “adjustment factor” metric computed in the dashboard:
- Look back a couple hours.
- Compute a factor that, if multiplied by the current metric, would place it “better” within the prediction range.
- Plot “adjusted origin” and trigger alerts if either the original or adjusted metric drops.

📄 From the source: Because tuning was hard and real incidents aren’t frequent enough, they built a **simulation page** in their service:
- Configure parameters for a metric.
- See the resulting prediction range.
- Simulate anomalies/outages to test the outlier-exclusion algorithm.
- This reduced the feedback loop “from days to seconds”.

📄 From the source: The conclusion is not “detection is solved”; it’s “detection is the easy part.” Understanding *why* a business metric changed is hard when there are no correlated errors. It might be marketing, partner outages, A/B tests, weather, or other business factors.

📄 From the source: A practical tactic: break core metrics into components (region, device, marketing channel, etc.) to narrow down where the anomaly is coming from, then scale dashboards across those dimensions.

📄 From the source: Final lessons:
- Simple stats (z-score, stddev, percentiles) can work well for time-series anomaly detection.
- Past anomalies must be filtered or they distort baselines.
- Simulation/short feedback loops are critical for tuning.
- Interpreting anomalies is the hardest part.

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| Anomaly detection | Detecting “unusual” behavior in a time series compared to historical patterns, to trigger alerts. |
| Time series | A metric sampled over time (e.g., orders per minute). Here it’s the object we build bounds for. |
| Business metric | A product/business-facing metric (orders, purchases) whose changes matter operationally. |
| Seasonality | Predictable repeating patterns (daily/weekly) in a metric. The approach assumes strong weekly seasonality. |
| Baseline | The expected “normal” behavior used to compare current values against; naïve baselines can get corrupted. |
| Naïve week-over-week comparison | Comparing “now” only to exactly one week ago; fails when last week contains incidents. |
| Standard deviation (\(\sigma\)) | A measure of typical spread around the mean; used to quantify normal fluctuation. |
| Mean (\(\mu\)) | Average of historical values; used with \(\sigma\) to define “normal range” in z-score logic. |
| Z-score | \(z=(x-\mu)/\sigma\), “how many standard deviations from the mean” a value is. |
| Z-score table | A table mapping z-scores to tail probabilities (e.g., \(-3\) ≈ 0.135% below). |
| Moving window / sliding window | A time window around “now” (e.g., 20 min) used to collect comparable historical values. |
| Day-of-week alignment | Comparing values at the same time-of-day on the same weekday across past weeks. |
| Percentile / quantile | A rank-based statistic, e.g., 5th percentile is a low bound robust to some outliers. |
| Prediction range | A lower and upper bound time series representing “expected” metric values at each time. |
| Upper/lower bounds | The two series written back into Graphite to represent the prediction range. |
| Graphite | Time series storage/query system used as the source of metrics and the sink for predicted bounds. |
| Grafana | Visualization/alerting tool used to detect anomalies by comparing the metric to prediction bounds. |
| Granomaly | Booking.com’s service that computes prediction ranges (not alerts) and writes them back to Graphite. |
| Outlier | A historical point/week that is “too deviant” (usually due to an incident) and should be excluded. |
| Incident filtering | Removing past incident data so it doesn’t distort future expectations. Done automatically here. |
| Absolute z-score | The magnitude \(|z|\), treating extreme highs and lows as equally “deviant”. |
| Median | The middle value (50th percentile). Used as a robust “center” for z-score normalization. |
| Z-score normalization (as used here) | Subtracting each z-score from the median z-score to decide which points to exclude. |
| Empirical threshold (0.6) | A tuned cutoff used on normalized z-scores to decide if a point is excluded. |
| Overlapping outages | Multiple historical weeks having anomalies at the same time window, distorting bounds. |
| “Most deviant week” exclusion | An attempted method that always removes one week, causing instability when data is normal. |
| Offset metric | Derived series: 0 when within bounds, otherwise distance to nearest violated bound. |
| Human-readable alert | An alert describing “impact” in domain units (e.g., lost orders) rather than abstract z-scores. |
| Slow-burning incident | A gradual decline over time that’s important operationally but can be missed by point checks. |
| Correction metric | Configurable event adjustment that expands prediction ranges for known events (holiday, etc.). |
| Adjustment factor | A factor computed from recent history to detect drops even during unexpected overperformance. |
| Overperforming traffic | A period where the metric is far above predicted level (article example: +15–20%). |
| Simulation page | A UI to tune parameters and test algorithms with historical data, reducing iteration time. |
| Feedback loop | Time from “change a parameter” to “see if it works”; simulation reduces it dramatically. |
| Metric decomposition | Splitting a core metric by region/device/channel to narrow down where an anomaly originates. |
| A/B test | Controlled experiment that can break behavior for a subset of users and show up as a metric anomaly. |

## TL;DR (5 bullets max)

- **Static thresholds and naïve week-over-week comparisons break** for seasonal, volatile business metrics.
- Booking built **Granomaly**, a small service that computes **prediction bounds** from Graphite history and writes them back to Graphite; **Grafana** alerts when metrics fall outside the range.
- Z-scores are useful but produced **false alerts at low-traffic times** and were **not human-readable**, so they moved to **percentile-based bounds** plus an **offset** metric for actionable alerting.
- The hardest engineering part was **filtering past incidents** so overlapping historical outages don’t corrupt future baselines; they used **median-normalized absolute z-scores** with a tuned **0.6** threshold.
- The hardest operational part is still **interpreting anomalies**; simulation and metric decomposition shorten the “detect → understand” loop.

## 1. Prerequisites — concepts you need first

### Standard deviation and why it matters for alerting

**What it is:** Standard deviation \(\sigma\) measures how much values typically vary around the mean \(\mu\). High \(\sigma\) means “naturally noisy”; low \(\sigma\) means “stable”.

**Why it matters here:** Z-scores divide by \(\sigma\). When \(\sigma\) is small (e.g., low night traffic), tiny absolute changes become large z-score swings, producing false alerts.

**How it works (tiny example):** Suppose historical orders-per-minute at 02:00 are \([8, 9, 10, 9]\). Then \(\mu=9\), \(\sigma \approx 0.7\). If the current value is \(7\), then \(z=(7-9)/0.7 \approx -2.9\) (looks “extreme” even though it’s only 2 orders/min down).

### Z-score: “distance from expected,” not “impact”

**What it is:** \(z=(x-\mu)/\sigma\) measures how many standard deviations a value \(x\) is from the historical mean \(\mu\).

**Why it matters here:** The blog starts with z-score alerting and explains why it’s operationally awkward (hard to interpret and sensitive at low traffic).

**How it works (tiny example):** If daytime orders are \(\mu=600\) with \(\sigma=50\), and current \(x=450\), then \(z=(450-600)/50=-3\). This is statistically “rare,” but it still doesn’t directly say “how many orders we lost,” which on-call needs.

### Percentiles: bounds without assuming “bell curve”

**What it is:** The \(p\)th percentile is the value below which \(p\%\) of observations fall. It’s rank-based, not model-based.

**Why it matters here:** Granomaly uses percentiles (Nth and 100−Nth) to produce a prediction range that’s robust to skewed distributions and easier to explain as a range.

**How it works (tiny example):** Values \([90, 100, 105, 110, 140]\). The 5th percentile is near the minimum (~90), the 95th is near the maximum (~140). Using (5th, 95th) gives a wide but robust range.

### Weekly seasonality and “same time last weeks”

**What it is:** Seasonality is repeating patterns (daily/weekly). Weekly seasonality means “Mondays at 12:00 look similar across weeks.”

**Why it matters here:** The algorithm aligns by **day-of-week and time-of-day** (look at 11:50–12:10 from past weeks when evaluating 12:00).

**How it works (tiny sketch):**
```
Mon 12:00:  610  605  620  200  615   (5 prior weeks)
              ^ incident week (should be filtered)
```
We want a range from “normal weeks” and avoid the incident week.

### Graphite vs Grafana (division of responsibilities)

**What it is:** Graphite stores and serves time series. Grafana visualizes and evaluates alert rules over time series.

**Why it matters here:** Booking intentionally kept Granomaly small: it computes bounds and writes them to Graphite, while Grafana performs anomaly detection/notifications. This separation reduces coupling and keeps alert logic easy to iterate.

**How it works (tiny example):** You store:
- `orders.per_min`
- `orders.per_min.pred.lower`
- `orders.per_min.pred.upper`
Grafana alerts when `orders.per_min < lower` or `orders.per_min > upper`.

### Robust statistics: why median helps with small samples

**What it is:** The median is less sensitive to outliers than the mean. Robust methods behave sanely when there’s one extreme point.

**Why it matters here:** The outlier filter uses the **median of z-scores** so that in “no anomaly” weeks you don’t falsely throw away the “highest” point just because it’s the highest.

**How it works (tiny example):** If z-scores are \([0.2, 0.4, 0.5, 0.6]\), the median is ~0.45. The “distance to median” is small for all, so none are excluded.

## 2. The problem

📄 From the source: The alerting goal is to detect problems in metrics like “orders” quickly (minutes/hours), not only by checking once per day.

### Context and requirements

- **Functional requirements**
  - Detect “sudden drops” (outages) and “slow-burning” declines.
  - Handle metrics with strong daily/weekly seasonality.
  - Produce alerts that are actionable (ideally in domain units).
  - Avoid repeated false positives at predictable low-traffic periods.
- **Non-functional requirements**
  - Simple enough to run broadly across many metrics.
  - Fast iteration (tunable parameters, quick feedback).
  - Minimal coupling to alerting/notification tooling.

### Previous approaches and why they broke

📄 From the source: **Static thresholds** fail because “normal” varies through the day.

📄 From the source: **Naïve week-over-week** fails because incidents corrupt next week’s baseline and it can’t see multi-week drifts.

📄 From the source: **Z-score alerting** fails operationally because:
- Graphite’s query language doesn’t easily express the needed historical windows.
- Low-traffic periods create noisy z-scores and false alerts.
- Z-scores aren’t human-readable impact.

### Why a new design is needed

📄 From the source: They needed a system that:
- Builds an expected range per time slice.
- Filters out historical incidents automatically.
- Produces alert inputs that Grafana can easily consume and that can be expressed in impact units.

## 3. The solution at a glance

```mermaid
flowchart LR
  M["Graphite: raw metric<br/>orders.per_min"] -->|read 4–5w history| G["Granomaly service<br/>(compute bounds)"]
  G -->|write bounds| L["Graphite: lower bound<br/>orders.per_min.pred.lower"]
  G -->|write bounds| U["Graphite: upper bound<br/>orders.per_min.pred.upper"]
  L --> F["Grafana: dashboard + alert rules"]
  U --> F
  M --> F
  F -->|notify| O["On-call"]
```

📄 From the source: Granomaly produces **two extra time series** (upper/lower bounds) in Graphite. Grafana compares the current metric to those bounds and triggers alerts.

🧠 Engineering knowledge: This division is powerful because it lets you iterate on:
- **Range computation** (a backend service)
- **Alert semantics** (Grafana rules)
independently, while using Graphite as the “contract” between them.

## 4. How it works — step by step

### Running example (used throughout)

💭 Assumption / hypothetical: We monitor `orders.per_min` for “Germany mobile web checkout”. We sample one point per minute.

At **Monday 12:00**, the last 5 weeks’ values for that same minute are:

| Week | Value (orders/min) |
|---:|---:|
| W-5 | 610 |
| W-4 | 605 |
| W-3 | 620 |
| W-2 | 200 | 
| W-1 | 615 |

Week W-2 had an incident (drop to 200) and should not distort today’s bounds.

### Numbered flow

1. **Granomaly reads history** from Graphite (e.g., the last 4–5 weeks of `orders.per_min`).
2. For each evaluation time \(t\) (e.g., 12:00), it collects a **window** around \(t\) (e.g., 11:50–12:10) for the same weekday across the past weeks.
3. It runs **outlier exclusion** per “time slice” across weeks (the median-normalized z-score method) to drop incident points.
4. It computes percentile bounds:
   - lowerBound = \(N\)th percentile
   - upperBound = \((100-N)\)th percentile
5. It writes the bounds back to Graphite as:
   - `orders.per_min.pred.lower`
   - `orders.per_min.pred.upper`
6. Grafana runs alert rules:
   - **sudden drop**: `orders.per_min` below `pred.lower` by a large offset
   - **slow burn**: persistent negative offset over a longer window

### Sequence diagram

```mermaid
sequenceDiagram
  participant Gr as Graphite
  participant Ga as Granomaly
  participant Gf as Grafana

  Ga->>Gr: Query history (4–5 weeks)
  Gr-->>Ga: Time series points
  Ga->>Ga: Filter outliers (median-normalized |z|)
  Ga->>Ga: Compute percentile bounds per time step
  Ga->>Gr: Write lower/upper bound series
  Gf->>Gr: Read metric + bounds
  Gf->>Gf: Evaluate alert rules (drops, slow burns)
  Gf-->>Gf: Trigger notification if outside range
```

## 5. Deep dive — internals

### 5.1 Why z-scores were tempting, and why they failed in practice

In simple terms: z-scores give you a clean “rare event” number, but operationally they were hard to compute in Graphite, noisy at night, and not easy to interpret as business impact.

📄 From the source: They observed “anomalous” points often had z-scores below **-3**, and cited a z-score table showing \(-3\) corresponds to **0.135%** probability below it.

🧠 Engineering knowledge: Z-scores implicitly assume a *stable distribution* and a meaningful \(\sigma\). When traffic is low, \(\sigma\) can be tiny (few transactions), so even “normal randomness” creates large z-score swings.

Worked example (night volatility):
- History at 03:00: \([0, 1, 0, 1, 0]\) orders/min.
- \(\mu=0.4\), \(\sigma\approx0.49\).
- Current value \(x=0\) gives \(z\approx-0.82\), and \(x=1\) gives \(z\approx+1.22\).
With such sparse counts, you may oscillate across thresholds unless you build extra smoothing/aggregation.

### 5.2 Prediction ranges: “expected interval,” not “expected point”

In simple terms: instead of guessing “the one true value,” Granomaly computes a lower and upper bound so natural volatility is tolerated.

📄 From the source: They chose a **range** specifically because some business metrics fluctuate too much for point prediction.

🧠 Engineering knowledge: This is a common practical choice:
- A point forecast makes alerts overly sensitive to noise.
- A band (prediction interval) is easier to alert on: “outside band = unusual.”

Visual (conceptual band):
```
upper  ────────────╮      ╭──────────
metric      ╭──────┼──────┼──╮
lower  ─────╯      ╰──────╯  ╰────────
```

### 5.3 Sliding window + percentiles: the first “good enough” algorithm

In simple terms: for each moment, look at the same moment in past weeks (plus/minus some minutes), then take low/high percentiles as the bounds.

📄 From the source: For evaluation at 12:00, they used a window like **11:50–12:10** over the past **4–5 weeks**, then chose the \(N\)th and \(100-N\)th percentiles (example \(N=5\) giving 5th/95th).

Worked example (toy):
- Collected historical values across weeks/windows: \([590, 600, 610, 605, 620, 200]\)
- 5th percentile ≈ 200 (bad, dominated by incident)
- 95th percentile ≈ 620
This shows why **incident filtering is mandatory**: percentiles alone don’t fix overlapping incidents if the incident is frequent enough inside the sample.

🧠 Engineering knowledge: Percentiles are robust to *some* outliers, but robustness depends on sample size and chosen \(N\). With 5 weeks, a single bad week is 20% of the sample for a single minute slice—too large for 5th/95th to “ignore.”

### 5.4 Overlapping outages: why multi-week history can be worse than one week

In simple terms: if the same time-of-day was broken in multiple past weeks, your historical sample is contaminated, so your “expected band” moves toward the broken behavior.

📄 From the source: Their range got distorted when two weeks had drops around the same time-of-day, so percentiles struggled.

ASCII illustration:
```
Week A: 600 600 600 600
Week B: 600 200 200 600   (incident)
Week C: 600 250 250 600   (incident)
Week D: 600 600 600 600
```
If you include B and C, the “normal low bound” may shift down toward ~200–250.

### 5.5 First attempt: exclude the “most deviant week” (and why it’s unstable)

In simple terms: try removing one week to minimize standard deviation, but it always removes something—even when nothing is wrong.

📄 From the source: Algorithm:
1. Take past \(N\) weeks.
2. Generate \(N-1\) combinations excluding one week each time.
3. Compute standard deviation for each combination.
4. Pick combination with smallest standard deviation.

🧠 Engineering knowledge: This is like “leave-one-out” variance minimization. It’s biased toward removing natural extremes, because in any finite sample, removing the most extreme point usually reduces variance.

Worked example:
- Weeks: \([600, 610, 590, 605, 615]\) (no incident)
- Removing 590 reduces stddev, so you “filter” a normal week and narrow bounds incorrectly.

### 5.6 Final outlier exclusion: median-normalized absolute z-scores

In simple terms: compute how “weird” each week’s value is (absolute z-score), then only exclude values that are unusually weird *relative to the rest* (distance from the median z-score).

📄 From the source: Per time slice:
1. Compute standard deviation for the set of values and absolute z-score per value.
2. Compute the **median** of the z-scores.
3. Subtract each z-score from the median to get a “normalized” z-score.
4. Keep points within a threshold of **0.6** (empirically chosen).

#### Worked example A: one obvious outlier

💭 Assumption / hypothetical dataset matching the blog’s narrative:
- Values across 5 weeks: \([600, 610, 590, 605, 200]\)
- Mean \(\mu=521\), stddev \(\sigma\approx161\)
- Absolute z-scores:
  - 600 → \(|(600-521)/161| \approx 0.49\)
  - 610 → 0.55
  - 590 → 0.43
  - 605 → 0.52
  - 200 → \(|(200-521)/161| \approx 1.99\)
- Median z-score ≈ 0.52
- Distance-to-median:
  - normal weeks: \(|0.49-0.52|=0.03\), \(|0.55-0.52|=0.03\), …
  - outlier week: \(|1.99-0.52|=1.47\) (>> 0.6)
Result: 200 is excluded.

#### Worked example B: no real outlier

Values: \([600, 610, 590, 605, 615]\)
- z-scores will vary (someone is “highest,” someone “lowest”), but the median-based distance stays small, so no value crosses 0.6 and nothing is excluded.

📄 From the source: This is exactly the behavior they wanted: don’t assume an outlier exists.

🧠 Engineering knowledge: The approach is “robust” in spirit (median reference), but it still depends on:
- sample size (weeks)
- distribution shape
- the empirical 0.6 threshold

### 5.7 Writing bounds back to Graphite: treating Graphite as an API

In simple terms: the service produces two new time series alongside the original metric, so all downstream tools can reuse them.

🧠 Engineering knowledge: Writing derived series back to the TSDB has practical benefits:
- You can reuse bounds in many dashboards without re-running complex computations in Grafana/queries.
- You can backfill/recompute bounds offline if logic changes.

💭 Assumption / hypothetical metric naming:
- `orders.per_min`
- `orders.per_min.pred.lower`
- `orders.per_min.pred.upper`

Concrete “contract” (what’s written where):

| Time series | Producer | Stored in | Consumer | What it means |
|---|---|---|---|---|
| `orders.per_min` | App/business pipeline | Graphite | Grafana + Granomaly | Raw observed metric (orders/min) |
| `orders.per_min.pred.lower` | Granomaly | Graphite | Grafana | Predicted lower bound at each time |
| `orders.per_min.pred.upper` | Granomaly | Graphite | Grafana | Predicted upper bound at each time |

```mermaid
flowchart LR
  R["orders.per_min (raw)"] -->|"read history"| S["Granomaly"]
  S -->|"write pred.lower"| L["orders.per_min.pred.lower"]
  S -->|"write pred.upper"| U["orders.per_min.pred.upper"]
  R --> G["Grafana"]
  L --> G
  U --> G
```

### 5.8 Grafana detection: sudden drops vs slow burns

In simple terms: Grafana checks whether the metric is outside the bounds. Different alert rules catch different shapes of incidents.

📄 From the source: They configured two alerts per metric:
- “significant drops”
- “gradual decline over an extended period” (slow-burning)

🧠 Engineering knowledge: These two classes often require different aggregation:
- Sudden drop: evaluate near-real-time, short windows, require large deviation.
- Slow burn: evaluate longer windows and smaller sustained deviations.

Example (pseudologic, not from source):
- Sudden drop: trigger if `min(metric - lowerBound, 10m) < -X`
- Slow burn: trigger if `sum(offset_negative, 6h) < -Y`

### 5.9 Offset metric: turning “outside range” into “impact units”

In simple terms: offset = how far you are outside the allowed band; summing offset gives a rough “total loss” (or gain).

📄 From the source: Definition:
- within range → 0
- above upper → current − upper
- below lower → current − lower

Worked example:
- lower=580, upper=640, current=540 → offset=540−580=-40 orders/min “below expectation”
- Summed across 10 minutes → \(-400\) “orders short” over 10 minutes (units depend on how the metric is defined).

🧠 Engineering knowledge: This is a big operational win:
- Alerts can say “we are missing ~400 orders in 10 minutes,” matching what humans need.
- It also linearizes the problem: instead of many time points, you can alert on the integral of deviation.

### 5.10 Correction metric: handling known events cleanly

In simple terms: you can “widen” the acceptable range for known special periods without hacking Grafana alert logic.

📄 From the source: Correction:
- default 0
- event set to value (example 10)
- treated as a percent expansion of prediction range
- offset computed using adjusted range

Worked example (percent widening):
- predicted range: [580, 640]
- correction=10% widens to [522, 704] (one possible widening interpretation)

💭 Assumption / hypothetical: The blog doesn’t specify the exact widening formula (symmetric vs asymmetric). The key is: correction expands tolerance during known events.

### 5.11 Detecting a drop during unexpected overperformance: adjustment factor

In simple terms: if the whole metric is shifted upward (e.g., unexpected traffic surge), a relative drop might not cross the absolute lower bound; adjustment factor rescales to detect it.

📄 From the source: They had a period of **15–20%** higher traffic than predicted. A small drop stayed within lower bound, so it was missed.

📄 From the source: They introduced “adjustment factor”:
- look back a couple of hours
- compute a single multiplier that positions current metric “better” within the range
- trigger if either original or adjusted metric drops

🧠 Engineering knowledge: This is a form of short-term level-shift normalization:
- You estimate the local scale/level.
- You re-express the signal to test for relative drops.

Toy example:
- predicted band at time \(t\): [580, 640]
- current metric is 720 (overperformance)
- if last 2h average is 1.15× predicted center, adjustment factor ~1/1.15=0.87
- adjusted metric = 720×0.87 ≈ 626 (now comparable to band)

### 5.12 Simulation page: shrinking the tuning feedback loop

In simple terms: tuning anomaly detection is hard, so they built a UI to try parameters and simulate incidents quickly.

📄 From the source: Their simulation page:
- lets anyone “plug in” a metric
- configure parameters
- see prediction range output
- simulate anomalies/outages to test the outlier filter
- reduced feedback loop “from days to seconds”

🧠 Engineering knowledge: Simulation is essential because:
- Real incidents are rare.
- You need a repeatable way to evaluate false positives/negatives across scenarios.

Example of “what you tune” (typical knobs implied by the article):

| Parameter | What it changes | Common failure if mis-set |
|---|---|---|
| History length (weeks) | How much past data defines “normal” | Too short: unstable bounds, too sensitive to one bad week |
| Window size (minutes) | How much time around \(t\) is considered comparable | Too small: noisy bounds, too big: smears sharp patterns |
| Percentile \(N\) | Band width (Nth / 100−Nth) | Too tight: alert flood, too wide: missed incidents |
| Outlier threshold (0.6) | How aggressively history is filtered | Too low: throws away normal points, too high: incident poisoning |
| Correction windows | Event-specific widening | Missing events: false alerts on holidays |

Feedback loop sketch:
```
choose metric + params -> compute bounds -> visualize vs history -> simulate incident -> adjust params -> repeat
```

### 5.13 “Understanding the anomaly” is the real hard part

In simple terms: detection tells you “something changed,” but business metrics can change for many non-bug reasons, so diagnosis needs decomposition and context.

📄 From the source: Examples of causes with no obvious system errors:
- holidays / events / weather
- marketing campaigns changing
- partner issues
- A/B test breaking a click handler for a subset of users

📄 From the source: Recommendation: break metrics into components (region/device/channel) to narrow scope.

🧠 Engineering knowledge: This is the observability pattern “reduce cardinality carefully”:
- You want enough dimensions to isolate causes,
- but not so many that dashboards explode without automation (dashboards-as-code is hinted but out of scope in the blog).

Practical diagnosis flow (from “anomaly detected” to “likely cause”):

```mermaid
flowchart TD
  A["Alert: metric outside predicted range"] --> B["Check data quality: gaps, lag, metric definition changes"]
  B --> C["Check known events: holiday, promo, correction metric configured?"]
  C --> D["Decompose metric: region, device, channel, partner"]
  D --> E["Correlate with context: A/B tests, marketing changes, partner health"]
  E --> F["Decide response: rollback, mitigate, escalate, or accept shift"]
```

## 6. Scaling & performance math

📄 From the source: Granomaly reads **4–5 weeks** of history and computes bounds using a sliding window (example **20 minutes**) aligned by day-of-week/time-of-day.

💭 Assumption / hypothetical: We sample 1 point/minute and recompute bounds every minute.

### Cost per metric (rough)

- **History points per metric:**  
  5 weeks × 7 days/week × 24 h/day × 60 min/h  
  \(= 5×7×24×60 = 50{,}400\) points.

- **Window points used per evaluation:**  
  20-minute window around \(t\) could mean 20 points (or 21 including endpoints); call it ~20.

- **Comparable weeks:** ~5.

So one “evaluation” uses ~\(20×5 = 100\) historical points (plus filtering + percentile computation).

If you evaluate every minute, that’s 1,440 evaluations/day. Naively: \(1{,}440×100=144{,}000\) point-visits/day per metric.

### Scaling to many metrics

💭 Assumption / hypothetical: 10,000 metrics.
- Total point-visits/day ≈ \(10{,}000×144{,}000 = 1.44×10^9\) point-visits/day.

🧠 Engineering knowledge: That number is large enough that you typically need:
- batching Graphite queries (fetch chunks, not per-minute per-metric)
- caching aligned week slices
- precomputing per-time-slot historical sets (e.g., “all Mondays 12:00 across 5 weeks”)
- running Granomaly as a scheduled batch per metric group instead of per-metric tight loops

### The real bottleneck: data movement, not math

🧠 Engineering knowledge: Percentiles/z-scores over ~100 points are cheap. The expensive parts are:
- pulling many time series points from Graphite (I/O + query time)
- writing back two bound series (write amplification)
- cardinality explosion if you compute bounds for many high-dimensional metric variants

### What changes at 10× / 100×

- **10× metrics:** query fanout and TSDB load dominate; you need stronger batching, caching, and possibly compute bounds at coarser resolution for less critical metrics.
- **100× metrics:** you likely need hierarchical aggregation (compute bounds for aggregates first), and stricter governance on metric cardinality (avoid per-user / per-session series).

## 7. Design decisions & alternatives

### Why this design (as described) is attractive

- **Separation of concerns:** Granomaly computes bounds; Grafana alerts.
- **Tool leverage:** Graphite remains the system of record; Grafana remains the alert UI.
- **Explainability:** “outside band” + “offset in units” is easier to reason about than pure z-scores.

### Alternatives (and when to use them)

| Approach | Pros | Cons | Good fit when |
|---|---|---|---|
| Static thresholds | Simple | Breaks with seasonality | Infra metrics (disk, memory) |
| Week-over-week compare | Easy | Baseline corruption, misses slow drifts | Very stable metrics with rare incidents |
| Z-score alerting | Statistically principled | Noisy at low volume, hard to interpret impact | High-volume metrics with stable variance |
| Percentile prediction band (this post) | Robust-ish, explainable | Needs outlier filtering, assumes repeating patterns | Weekly seasonal metrics with occasional incidents |
| Holt-Winters / ETS | Models seasonality + trend | More complexity, tuning, sometimes fragile | Strong seasonality + smooth trends |
| STL decomposition + robust residual bounds | Separates seasonality/trend | Heavier compute, more moving parts | Many metrics where trend changes matter |
| Prophet-style models | Handles holidays/events | More infra + training, still needs monitoring | When you can encode calendars and accept model overhead |
| ML anomaly detection (autoencoders, LSTM, etc.) | Can catch complex patterns | Harder to explain/operate, needs labeled evaluation | When simple stats fail and you have ML maturity |

🧠 Engineering knowledge: In practice, you usually start with bands + robust filtering (like Granomaly), then move to richer models only if false positives/negatives remain unacceptable.

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| Graphite returns gaps / missing points | Bounds show discontinuities, alerts spike | False positives/negatives | Fill missing data (carry-forward), suppress alerts on missing-data windows | Data quality checks, ingestion monitoring |
| Timezone / DST misalignment | Weekly alignment “shifts,” bounds wrong | Alerts fire at wrong times | Recompute with fixed timezone alignment | Store in UTC, explicit timezone handling |
| Granomaly down / lagging | Bounds stale; Grafana compares to old bands | Miss incidents or page unnecessarily | Alert on freshness of bound series | Run HA, alert on last-updated timestamps |
| Metric definition changes (renamed, scaled) | Sudden persistent offsets | Many false alerts | Reset baselines / recompute history window | Versioned metric names, change management |
| Low traffic periods | z-score volatility, narrow bands | False positives | Aggregate (e.g., 10-min sums), widen bands at low volume | Minimum-volume gating, correction-like widening |
| Holidays / special events not configured | “Normal” shifts | False alerts | Add correction window | Calendar-based event ingestion |
| Overlapping incidents contaminate history | Bands drift toward broken state | Miss future incidents | Outlier exclusion (blog’s key fix) | Keep sufficient clean history, robust filters |
| Parameter mis-tuning (percentile too tight) | Alert flood | On-call fatigue | Roll back parameters | Simulation + guardrails on parameter ranges |

## 9. Critical evaluation

### Strengths

- 📄 From the source: Uses simple statistics but addresses the real hard part: **filtering past anomalies**.
- 📄 From the source: Improves operational usability with **offset** (impact-like) alerting.
- 🧠 Engineering knowledge: The “write bounds to Graphite” pattern scales organizationally: many teams can build alerts off the same bounds.

### Weaknesses / hidden assumptions

- 📄 From the source: The 0.6 threshold is **empirical**; it may not transfer across metrics without per-metric tuning.
- 🧠 Engineering knowledge: Assumes weekly seasonality. Metrics with regime changes or non-weekly seasonality can break (e.g., product launches).
- 🧠 Engineering knowledge: Small sample sizes (only 4–5 weeks) make robust statistics harder; one bad week is a large fraction of the sample.

### Improvements to consider (not in the source)

🧠 Engineering knowledge:
- Add a “minimum sample size” rule before excluding points (avoid aggressive filtering with too few weeks).
- Detect and handle **trend** explicitly so slow burns don’t rely only on Grafana rules.
- Use calendar metadata (holidays) as first-class inputs instead of manual correction configs.
- Add offline evaluation: replay incidents and compute alert precision/recall.

## 10. Interview angle (Staff / Principal)

### How to present this design

Explain it as a pragmatic observability system:
- Start with “thresholds don’t work for seasonal business metrics.”
- Present “bounds-as-a-metric” as the key abstraction.
- Highlight the hardest part: “robustly excluding historical incident points without manual curation.”
- Emphasize operational UX: “offset makes alerts actionable.”

### Follow-up questions (with model answers)

**Q1: Why not just use z-scores end-to-end?**  
Answer: z-scores are useful but brittle with low traffic (small \(\sigma\)), hard to compute with the needed time windows in Graphite, and not human-readable. Bounds + offsets keep statistical power while producing impact-like units.

**Q2: How would you prevent “baseline poisoning” from past incidents?**  
Answer: You need robust filtering before computing expectations. The blog’s approach computes absolute z-scores per time slice and excludes points that are unusually deviant relative to the median z-score distribution, so you don’t always exclude something.

**Q3: What’s the scaling bottleneck?**  
Answer: Data movement (querying and writing lots of time series) dominates. The math per point is small. You batch Graphite reads, cache aligned windows, and constrain metric cardinality.

**Q4: How do you handle holidays and events?**  
Answer: Either encode calendars into the model or provide an explicit “correction” mechanism that widens bounds during known events. The blog uses a correction metric configured in the service.

**Q5: How do you detect a drop during unexpected overperformance?**  
Answer: Add a short-term level normalization (adjustment factor) so you can detect relative drops even when absolute values are shifted up, and alert on original + adjusted series.

**Q6: What do you do after detection, when there are no errors?**  
Answer: Decompose the metric (region/device/channel) to localize. Correlate with experiments (A/B tests), marketing changes, and partner dependencies. Detection is only the first step; diagnosis needs richer context.

### Common mistakes

- Treating anomaly detection as “pick a threshold” and ignoring seasonality/volume effects.
- Assuming one algorithm fits all metrics; not investing in tuning workflow (simulation).
- Alerting on abstract scores without converting to impact units.
- Ignoring baseline poisoning from incident-contaminated history.

## 11. Key insights & reusable patterns

- **Bounds-as-metrics:** write expectations back into the TSDB so alerts and dashboards can reuse them.
- **Separate compute from alerting:** service computes bounds; Grafana handles detection/notifications.
- **Robust incident filtering:** exclude historical anomalies before computing future expectations.
- **Actionable alerting:** derive an offset in domain units, then alert on aggregated impact.
- **Tune via simulation:** shorten feedback loops with parameter playgrounds and incident replays.

## 12. Common misconceptions

- “If I compare to last week, I’m handling seasonality.” (You are, but you’re also poisoning baselines and missing slow drifts.)
- “Z-score = severity.” (It’s distance in standard deviations, not business impact.)
- “Percentiles automatically ignore anomalies.” (Not with small samples or overlapping incidents.)
- “Once detected, the cause is obvious.” (Business metrics can shift for many non-technical reasons.)

## 13. Revision cheat sheet

- **Goal:** alert on “outside expected range” for seasonal business metrics.
- **Naïve baseline:** week-over-week compare → baseline poisoning, misses slow decline.
- **Z-score:** statistically clean but noisy at low traffic and not human-readable.
- **Granomaly pattern:** compute bounds in a service → write `lower/upper` series → Grafana alerts.
- **Bounds algorithm:** sliding window, aligned by weekday/time; use Nth and (100−N)th percentiles.
- **Key fix:** filter incident history using median-normalized absolute z-scores (threshold 0.6).
- **Operational UX:** offset metric converts violations into domain units; correction metric handles events.
- **Hard truth:** detection is easier than diagnosis → decompose metrics and build context.

## 14. Self-test questions

1) Why does week-over-week comparison fail after an incident?  
<details><summary>Answer</summary>The incident week becomes the next week’s baseline, so recurring incidents can be missed. It also only compares one week, missing gradual multi-week decline.</details>

2) What does a z-score actually measure?  
<details><summary>Answer</summary>How many standard deviations a value is above/below the historical mean, \(z=(x-\mu)/\sigma\). It is not directly business impact.</details>

3) Why can z-score alerting be noisy at night?  
<details><summary>Answer</summary>Low traffic reduces variance (\(\sigma\)), so small absolute changes become large z-score swings, producing false positives.</details>

4) What is the key output of Granomaly?  
<details><summary>Answer</summary>Two time series (lower and upper prediction bounds) written to Graphite. Grafana uses them to detect anomalies.</details>

5) Why do you need outlier exclusion before computing percentiles?  
<details><summary>Answer</summary>With only a few weeks of history, incident points are a large fraction of the sample and can shift percentiles, especially if multiple weeks have overlapping incidents.</details>

6) What problem does the “most deviant week” exclusion method have?  
<details><summary>Answer</summary>It always excludes one week even when no outlier exists, narrowing or destabilizing the prediction range.</details>

7) What’s the “offset metric,” and why is it useful?  
<details><summary>Answer</summary>Offset is 0 inside the prediction band and otherwise the distance to the violated bound. It’s useful because summing offset over time yields an impact-like value in domain units.</details>

8) After detecting an anomaly with no error spikes, what’s a good next step?  
<details><summary>Answer</summary>Decompose the metric by region/device/channel to localize, then correlate with experiments, marketing changes, partner dependencies, and external events.</details>

## ✅ Source coverage map

| Source section / point | What it says (1 line) | Where covered in this note |
|---|---|---|
| Intro | Static thresholds work for infra, not for user behavior; need faster detection than daily checks | 📰 intro; §2 |
| Definition | Anomaly detection uses historical data; ML or stats; article focuses on stats | 📰 intro |
| “The Naïve Approach” | Compare metric to exactly one week ago | 📰 naïve approach; §2 |
| Naïve flaw #1 | Today’s anomaly becomes next week’s baseline | 📰 naïve flaw; §2 |
| Naïve flaw #2 | Only one week considered, gradual multi-week decline can be missed | 📰 naïve flaw; §2 |
| “Statistics” | Standard deviation quantifies fluctuation; show mean ± stddev bands | 📰 statistics; §1 stddev; §5.1 |
| Window example | Look at last 20 minutes vs same time over 4 weeks | 📰 statistics; §3/§4/§5.3 |
| “What is a Z-Score?” | Wikipedia definition; z-score formula; distance from mean | 📰 z-score; §1 z-score prerequisite |
| Z-score detection | Compute mean/stddev from history; anomalies had z < -3 | 📰 z-score approach; §5.1 |
| Z-score table number | z = -3 corresponds to 0.135% below | 📰 z-score table; §5.1 |
| Graphite limitation | Hard to define time windows; only movingAverage nearby | 📰 z-score problems; §2/§5.1 |
| Nighttime false alerts | Low activity reduces deviation, z-scores become volatile | 📰 z-score problems; §1 stddev; §5.1 |
| Human readability | Z-score alerts aren’t actionable; prefer “lost N orders” | 📰 z-score problems; §5.9 |
| “Alternative Approach” | Predict a range (upper/lower), not a single value | 📰 alternative; §5.2 |
| Granomaly motivation | Graphite alone not powerful, build a small service | 📰 alternative; §3 |
| Granomaly steps | Read history, filter incidents, compute range, write to Graphite | 📰 Granomaly flow; §4 |
| Sliding window percentiles | Use 20m window, take Nth and (100-N)th percentiles | 📰 percentile method; §5.3 |
| Example times | Evaluating 12:00 uses 11:50–12:10 from previous weeks | 📰 method; §5.3 |
| Overlapping outages | Percentiles struggle when multiple past weeks have incidents | 📰 overlapping outages; §5.4 |
| First attempt algorithm | Exclude week that minimizes stddev across combinations | 📰 most deviant week; §5.5 |
| First attempt flaw | Always assumes an outlier exists → unstable range | 📰 flaw; §5.5 |
| Outlier exclusion idea | Exclude most deviant data points automatically | 📰 outlier exclusion; §5.6 |
| Step 1 | Compute absolute z-scores per point across weeks | 📰 steps; §5.6 |
| Step 2 | Normalize via median of z-scores; threshold 0.6; keep within | 📰 steps; §5.6 |
| Normalization rationale | Prevent excluding points when there is no real outlier | 📰 rationale; §5.6 |
| Real-world result | Smooth prediction range even with overlapping anomalies | 📰 result; §5.6 |
| “Detecting the Anomalies” | Granomaly doesn’t detect; Grafana detects outside range | 📰 detection; §4/§5.8 |
| Two alert types | Significant drop + gradual decline (“slow-burning”) | 📰 alerts; §5.8 |
| Offset metric intro | Offset is difference to bounds, 0 when within | 📰 offset; §5.9 |
| Offset usage | Sum offsets over period, compare to threshold | 📰 offset usage; §5.9 |
| Correcting for events | Hard in Grafana; add correction metric in service | 📰 correction; §5.10 |
| Correction definition | Correction value as % expanding range; default 0; example 10 | 📰 correction; §5.10 |
| Overperforming + hidden drop | 15–20% more traffic; small incident unnoticed | 📰 overperformance; §5.11 |
| Adjustment factor | Compute factor from last hours; alert on original + adjusted metric | 📰 adjustment factor; §5.11 |
| Simulating incidents | Simulation page to tune, simulate anomalies/outages; faster feedback | 📰 simulation; §5.12 |
| Understanding anomaly | Detection easy; diagnosing business metric declines is hard | 📰 understanding; §5.13 |
| Decompose metrics | Track per region/device/channel to narrow down causes | 📰 decomposition; §5.13 |
| Conclusion | Simple stats can work; need incident filtering, simulation, interpretation | 📰 conclusion; §11 |

## References

- 📄 From the source: Ivan Shubin, “Anomaly Detection in Time Series Using Statistical Analysis,” Booking.com Development Blog (Medium), Apr 15, 2025. (Read via local Freedium mirror cache; see Access notes.)  

