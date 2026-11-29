# How Facebook encodes your videos — Explained

> **Source:** [How Facebook encodes your videos](https://engineering.fb.com/2021/04/05/video-engineering/how-facebook-encodes-your-videos/) · Meta (Facebook Engineering) · 2021-04-05
> **Concept:** 09-scalability-performance-and-reliability
> **Related sources used:** [How Meta brought AV1 to Reels](https://engineering.fb.com/2023/02/21/video-engineering/av1-codec-facebook-instagram-reels/) · [Reducing Instagram’s basic video compute time by 94 percent](https://engineering.fb.com/2022/11/04/video-engineering/instagram-video-processing-encoding-reduction/)
> **Access notes:** Fully accessible. The MVHQ equation in the source is an image attachment (no text); this note reconstructs the underlying math as 🧠 engineering knowledge.
> **Reading time:** ~55 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

📄 From the source: Facebook gets **hundreds of millions of video uploads per day**. To make playback good, it must:
- deliver **high resolution** when possible
- avoid **buffering** (rebuffering stalls)
- do this for huge scale **without burning unlimited compute/power**

📄 From the source: Facebook uses **adaptive bitrate streaming (ABR)**, meaning it stores multiple versions of the same video at different resolutions/bitrates and the player switches between them based on available bandwidth.

📄 From the source: Video quality + bandwidth + compute are in tension.
- Newer codecs like **VP9** compress better than older ones like **H.264**, so they can deliver similar visual quality at a lower bitrate.
- But newer codecs tend to cost more CPU to encode (and sometimes to decode), so encoding everything with “best codec + slowest settings” is not feasible.

📄 From the source: The old pipeline looked like this:
- When a user uploads a video, Facebook quickly generates a set of **baseline ABR encodings** in H.264 for multiple resolutions (example list: **360p, 480p, 720p, 1080p**).
- After that, the system tries to further improve the video by producing additional encodings using:
  - more advanced codecs (example: **VP9**), or
  - more expensive encoding settings (“**recipes**” like “H.264 very slow preset”).

📄 From the source: Facebook had a specialized **encoding compute pool** and a **dispatcher**.
- Encoding jobs are submitted with a numeric **priority**.
- The dispatcher places jobs into a **priority queue** (higher priority first).
- The “video encoding system” is responsible for assigning priorities.

📄 From the source: The old priority assignment was a set of **hard-coded rules**.
- Examples of signals used: whether the video is a licensed music video, whether it’s for a product, how many friends/followers the uploader has.

📄 From the source: The rule-based approach had major problems:
- Each new codec/recipe meant more rules to maintain and tweak.
- Rules are too coarse to optimize end-to-end experience because codecs/recipes have different compute costs and compression gains.
- Video consumption is **extremely skewed**: pages/accounts have very different followings, and a small creator can still go viral.

📄 From the source: Facebook replaced rule-based prioritization with a **Benefit/Cost model** plus an **ML model** for predicting watch time.

📄 From the source: Key observations that motivate Benefit/Cost:
1. Encoding costs compute **only once** (when produced). After that, the encoding can be served many times without re-encoding.
2. Only a small fraction of videos (roughly **one-third**) drive the majority of watch time.
3. Data centers have limited **energy** to power compute.
4. You get the most user benefit per unit of compute by using expensive encodings on videos that are watched a lot.

📄 From the source: They define:
- **Benefit** \(=\) (relative compression efficiency of the encoding family at fixed quality) × (effective predicted watch time)
- **Cost** \(=\) normalized compute cost of missing encodings in the family
- **Priority** \(=\) Benefit / Cost

📄 From the source: What is an “encoding family”?
- It’s a set of encodings that are delivered together.
- Example families: H.264 family contains 360p/480p/720p/1080p lanes; VP9 family contains its own 360p/480p/720p/1080p lanes.

📄 From the source: To compare compression efficiency across families at the same visual quality, they use an internal metric:
- **Minutes of Video at High Quality per GB datapack (MVHQ)**.
- MVHQ answers: “Given **1 GB** of data, how many minutes of video can we stream at or above a chosen high-quality threshold?”

📄 From the source: Example MVHQ numbers for one video:
- H.264 fast preset: **153 minutes**
- H.264 slow preset: **170 minutes**
- VP9: **200 minutes**

📄 From the source: They take H.264 fast as a baseline benefit factor of **1.0**.
- H.264 slow gets benefit factor \(170/153 \approx 1.1\).
- VP9 gets benefit factor \(200/153 \approx 1.3\).

📄 From the source: The catch is MVHQ can only be measured after encoding, but you need it *before* you decide what to encode.
- So they estimate MVHQ for each family using **historical data** given the properties of the uploaded video.

📄 From the source: “Effective predicted watch time” adjusts for device support.
- Example: about **20%** of video consumption happens on devices that cannot play VP9.
- If the predicted watch time is 100 hours, effective predicted watch time is:
  - H.264: 100 hours (widely supported)
  - VP9: 80 hours (because only 80% of watch time can use VP9)

📄 From the source: “Cost” is the normalized compute needed to make the family deliverable.
- A family often needs a minimum set of lanes/resolutions before it is usable for delivery.
- If a video is missing all four VP9 lanes, cost is the sum of estimated CPU for all four lanes.
- If it’s missing only 2 of 4 lanes, cost is sum of the remaining 2 lanes, and that cost is applied to both jobs.

📄 From the source: This creates an important scheduling behavior:
- As more lanes of a family exist, the remaining lanes become more urgent, because you can’t deliver partial families.
- A single video with a complete VP9 family is better than many videos with incomplete VP9 families.

📄 From the source: Now you still need to decide *which* videos deserve advanced encoding.
- Facebook uses **ML to predict watch time in the next hour**.
- Then the benefit-cost priority uses that prediction to allocate compute.

📄 From the source: Features used to predict near-future watch time include:
- uploader’s friend/follower count
- average watch time of their previous uploads
- metadata: duration, width/height, privacy status, post type (Live, Stories, Watch, etc.), age of the post, and its past popularity

📄 From the source: They highlight several challenges:
- Watch time is extremely skewed and high variance: next-hour watch time can range from **0 to >50,000 hours**.
- Best predictor for next hour is **previous watch time trajectory** (time series), but:
  - newly uploaded videos have no trajectory
  - popular videos can dominate training data, and patterns don’t generalize
- Watch time behaves differently by type:
  - Stories are short-lived
  - Live streams peak during the stream and shortly after
  - VOD can have a long tail and “revive” later via sharing
- Better offline ML metrics don’t always mean better product outcomes (less buffering, more HQ watch time, better compute utilization).

📄 From the source: Their training framing:
- They use **watch time event data**.
- Each training row corresponds to a **decision point** where the system must predict.
- They do data cleaning/transformation, **bucketing**, and **weighted sampling** to manage imbalance.

📄 From the source: They built **two models**:
- **Upload-time model**: used at upload time (no watch trajectory yet).
  - It uses performance of other videos the creator has uploaded as a substitute.
- **View-time model**: used later when watch trajectory is available.
  - It uses the richer feature sets described above (including past trajectory).
- When the video accumulates enough history, they switch from upload-time to view-time.

📄 From the source: Offline evaluation and selection:
- They consider both **RMSE** and **MAPE**.
  - RMSE is sensitive to outliers.
  - MAPE is sensitive to small values.
- They also evaluate per-category (video types, ages, popularity segments).

📄 From the source: They explicitly address why RMSE/MAPE aren’t enough:
- Two models can have similar MAPE but very different product outcomes.
- Example: actual watch time is 1,000 minutes.
  - Model A predicts 10 minutes → huge underprediction.
  - Model B predicts 1,990 minutes → huge overprediction.
  - Both can have MAPE ~99%, but Model B is more likely to trigger high-quality encoding.

📄 From the source: So they also analyze the model as a **classification** problem at thresholds.
- Example: threshold of **10 seconds**.
  - Count true/false positives/negatives for “watch time < 10s” vs “≥ 10s”.
- Repeat for multiple thresholds to understand trade-offs:
  - false positives → encode too often (waste compute)
  - false negatives → miss chances to improve popular videos

📄 From the source: Impact:
- The model can also identify older videos that “should have been” encoded with advanced encodings and route compute to them.
- This shifted a large portion of watch time to advanced encodings, causing **less buffering** without adding compute.
- Better compression helps people on limited data plans (e.g., emerging markets) watch more at better quality.
- It also makes adding new recipes easier: you no longer hand-place them in a priority range; benefit/cost determines where they belong.

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| ABR (adaptive bitrate streaming) | Delivering multiple encoded “lanes” so the player can switch bitrate/resolution as bandwidth changes, reducing stalls. |
| Codec | The algorithm + format used to compress/decompress video (e.g., H.264, VP9, AV1). |
| Transcoding / encoding | Re-encoding an uploaded video into new formats/resolutions/bitrates for delivery. |
| Resolution (360p/480p/720p/1080p) | The pixel dimensions of an encoded video; higher resolutions often require higher bitrate to look good. |
| Bitrate | Bits per second sent to the client for video; higher bitrate usually means higher quality but more data usage. |
| Buffering / rebuffering stall | Playback stops because the client can’t download data fast enough; often the user-visible “pain”. |
| Encoding recipe | A tuned set of encoder parameters/presets (e.g., “very slow”) trading compute for compression/quality. |
| H.264 / AVC | A widely supported older-generation codec; cheaper to encode/decode but less efficient than newer codecs. |
| VP9 | A newer codec than H.264; better compression but higher compute and not supported on all devices. |
| AV1 | A newer, royalty-free codec; typically ~30% better efficiency than VP9/HEVC but with higher compute complexity (source: related Meta post). |
| Encoding family | A group of encodings delivered together for one codec/recipe across multiple resolutions (e.g., VP9 360p+480p+720p+1080p). |
| Lane | One encoding variant inside a family (e.g., VP9 720p). |
| Deliverable family | A family that has the required lanes to be used in ABR delivery; partial families provide no delivery value. |
| Priority queue | A scheduling queue where higher-priority jobs are processed first. |
| Dispatcher | The component that orders and assigns encoding jobs to workers/compute pool based on priority. |
| Compute pool | The fleet of machines/containers doing transcoding work. |
| Benefit-Cost model | A formula computing priority as \( \text{Benefit}/\text{Cost} \) to allocate limited compute to maximize user benefit. |
| Benefit | Compression gain (relative at fixed quality) × effective predicted watch time (source definition). |
| Cost | Normalized compute needed to complete missing lanes in a family (source definition). |
| MVHQ | “Minutes of Video at High Quality per GB”; a compression-efficiency metric tied to “minutes watched per data cap” (source). |
| High-quality threshold | A chosen perceptual quality cutoff defining “high quality” for MVHQ; you compute bitrate needed to meet it. |
| Relative compression efficiency | A ratio of MVHQ (or equivalent) vs a baseline encoding to quantify “how much better” a family compresses (source). |
| Predicted watch time | ML model output predicting how much a video will be watched (specifically next hour, per source). |
| Effective predicted watch time | Predicted watch time adjusted by how much of the audience can play the codec (source). |
| Device capability | Whether a client device can decode a given codec (e.g., VP9 not supported on ~20% of consumption, per source). |
| Long-tail distribution | Most videos get tiny watch time, but a few get enormous watch time; makes optimization non-trivial. |
| Watch-time trajectory | The time series pattern of watch time over time; strongest predictor of near-future watch time (source). |
| Upload-time model | ML model variant used when there is no watch-time trajectory yet (source). |
| View-time model | ML model variant used when the video has accumulated a watch-time trajectory (source). |
| Training “decision point” | A training row representing a moment when the system must decide/predict for prioritization (source). |
| Weighted sampling | Training technique to counter skew/imbalance so popular videos don’t dominate (source mentions). |
| Bucketing | Grouping data into bins (e.g., by popularity/type/age) to balance training and evaluation (source mentions). |
| Regression metrics (RMSE/MAPE/Huber) | Offline model error metrics; useful but not always aligned with product impact (source). |
| Classification thresholding | Evaluating model decisions as “high vs low” watch time above thresholds to study false positives/negatives (source). |
| False positive / false negative | Predicting a video is high-watch when it isn’t (wastes compute) vs missing a high-watch video (misses user benefit). |
| Data-center energy constraint | The real-world bound on how much compute you can run; reason to optimize benefit per compute (source). |
| Advanced encoding | More compute-intensive encoding families/recipes (VP9, AV1, very slow presets) that improve compression/quality. |
| Baseline encoding | The “good enough quickly” encodings (in the source: initial H.264 ABR encodings). |
| Manifest (ABR playlist) | The metadata file listing available ABR renditions; used by clients to switch between lanes. |
| DASH packaging | A common way to package/segment MP4 for ABR playback; repackaging can be much cheaper than re-encoding (related Meta post). |

## TL;DR (5 bullets max)

- **Meta optimizes video encoding like an economics problem**: estimate user benefit and divide by compute cost to prioritize work.
- **MVHQ ties compression to user data plans**: “minutes of high-quality video per 1 GB,” making codec gains tangible.
- **“Deliverability” matters**: partial ABR families are useless, so remaining lanes get urgent as a family nears completion.
- **ML predicts near-future watch time** and feeds the benefit-cost scheduler; they use two models to handle “new upload” vs “has trajectory”.
- **Offline model error isn’t enough**: they examine false positives/negatives at watch-time thresholds to avoid wasting compute or missing viral videos.

## 1. Prerequisites — concepts you need first

### 1.1 Video compression basics (codec vs settings)

**What it is:** A codec (H.264/VP9/AV1) is the “language” for compressing video; settings/presets (“recipes”) control how hard the encoder searches for a smaller file at the same quality.

**Why it matters here:** The whole post is about choosing *which codec/settings to spend CPU on*, because better compression usually costs more compute.

**How it works (tiny example):** Suppose your “high-quality” target is fixed and you measure the bitrate needed.
- H.264 fast needs 3.0 Mbps
- VP9 needs 2.3 Mbps
Then VP9 delivers the same quality with \(3.0/2.3 \approx 1.30\times\) better compression (≈ 23% fewer bits).

### 1.2 ABR streaming and “encoding families”

**What it is:** ABR stores multiple renditions (lanes) and the player picks one based on bandwidth.

**Why it matters here:** Meta’s scheduler doesn’t just decide “encode VP9”; it decides “encode the VP9 family for this video,” which requires multiple lanes to be useful.

**How it works (tiny example):** A video might have these lanes:
- 360p @ 400 kbps
- 720p @ 1,500 kbps
- 1080p @ 3,000 kbps
If 1080p isn’t ready yet, a fast network user can still watch 720p, but only if the ABR set is “deliverable” per the platform’s minimum lanes requirement (source: families require a minimum set).

### 1.3 Priority queues and why “urgency increases near completion”

**What it is:** In a priority queue scheduler, jobs have priorities; higher priorities run first.

**Why it matters here:** Meta’s cost model assigns the *same remaining-family cost* to each missing lane, so as fewer lanes remain, each lane’s priority rises.

**How it works (tiny example):** A family needs 4 lanes. Assume each lane costs 10 CPU units and benefit is fixed at 100.
- Missing 4 lanes: cost=40 ⇒ priority \(100/40 = 2.5\)
- Missing 1 lane: cost=10 ⇒ priority \(100/10 = 10\)

### 1.4 MVHQ: “minutes per GB” is just bitrate math

**What it is:** MVHQ turns “compression efficiency” into “how long can I watch on a 1 GB data cap, at high quality”.

**Why it matters here:** The Benefit-Cost model needs a numeric way to compare H.264 vs VP9 (or recipes) at “fixed quality”.

**How it works (tiny example):** 🧠 Engineering knowledge: if a video needs bitrate \(r\) (bits/sec) to meet the high-quality threshold, then:

\[
\text{MVHQ} \approx \frac{8 \cdot 1024^3}{r} \cdot \frac{1}{60} \text{ minutes}
\]

If “high quality” for a video requires \(r = 1{,}000{,}000\) bps (1 Mbps),
then \(8\cdot 1024^3 \approx 8.59\times10^9\) bits, so:
- seconds per GB \(= 8.59\times10^9 / 10^6 \approx 8590\) sec
- minutes per GB \(= 8590/60 \approx 143\) minutes

Now it’s easy to see why “lower bitrate at same quality” directly increases MVHQ.

### 1.5 Long-tail watch time and “power is the budget”

**What it is:** Many systems (including video) have “long tails”: most items get tiny demand; a few get enormous demand.

**Why it matters here:** 📄 From the source: only roughly **one-third** of videos generate the majority of watch time. If you spend equal encoding compute on every video, you waste compute on the tail and starve the head.

**How it works (tiny example):** 💭 Assumption / hypothetical:
- uploads/day = 300M
- VP9 encoding compute cost = 5× H.264-fast

Encoding every upload with VP9 would multiply the advanced-encoding compute budget by ~5×, which is usually infeasible under power constraints.

### 1.6 RMSE vs MAPE vs “decision-quality”

**What it is:** RMSE and MAPE summarize regression error, but product outcomes depend on *which side of a decision boundary you land on*.

**Why it matters here:** 📄 From the source: an underprediction can cause a popular video to miss advanced encoding entirely, while an overprediction might “waste” compute but still improve quality.

**How it works (tiny example):** Actual next-hour watch time = 1,000 minutes.
- Model A predicts 10 → you likely don’t VP9-encode → miss benefit.
- Model B predicts 1,990 → you likely VP9-encode → you get benefit (maybe with some compute waste).
Even if both have similar MAPE, the product outcome differs.

## 2. The problem

### Requirements (functional + non-functional)

📄 From the source: Functional goals:
- Quickly generate baseline ABR encodings so videos can play soon after upload.
- Produce advanced encodings (newer codecs, slower recipes) to reduce buffering and improve quality, especially for high-watch videos.
- Support content creators of all sizes and still allow virality from small creators.

📄 From the source: Non-functional goals:
- Operate at huge scale (hundreds of millions of uploads/day).
- Respect strict compute/energy constraints.
- Make it easy to incorporate new codecs/recipes without constant manual retuning.

### Previous architecture and why it broke

📄 From the source: Priorities were assigned by hard-coded rules (e.g., licensed music, product videos, uploader follower count), then jobs ran from a priority queue.

📄 From the source: This broke down because:
- New codecs/recipes forced constant rule expansion and maintenance.
- Rules are too coarse to optimize an objective that depends on both (a) compression gain and (b) compute cost.
- Followers/friends don’t reliably capture the long tail and virality.

### Why the new design is necessary

📄 From the source: With power-limited compute, the system must maximize user benefit per compute by spending expensive encodes on videos that will be watched.

## 3. The solution at a glance

```mermaid
flowchart LR
  U["Uploader / client"] -->|"upload original"| Ingest["Upload ingest"]
  Ingest --> Basic["Fast baseline encodes<br/>(H.264 ABR lanes)"]
  Basic --> Publish["Video published + baseline playable"]

  Publish --> Signals["Signals + metadata<br/>(uploader history, duration, type, privacy, early watch)"]
  Signals --> ML["Watch-time prediction (ML)<br/>(upload-time vs view-time)"]
  ML --> BC["Benefit/Cost ranker<br/>Priority = Benefit/Cost"]

  BC --> Q["Dispatcher priority queue"]
  Q --> Pool["Advanced encoding compute pool"]
  Pool --> Store["Store encoded families<br/>(e.g., VP9 lanes)"]
  Store --> CDN["Delivery (CDN)"]
  CDN --> Player["Player chooses ABR lane"]
```

In one paragraph: **baseline H.264 ABR encodes** are produced immediately for all uploads. Then a **watch-time ML model** predicts near-future demand, a **benefit-cost model** computes the priority of each advanced encoding family (codec/recipe across resolutions), and the **dispatcher** schedules encoding jobs so the limited compute budget is spent where it produces the most benefit.

## 4. How it works — step by step

We’ll trace one running example end-to-end.

### Running example

💭 Assumption / hypothetical (numbers chosen to be concrete):
- Video id: `v123`
- Duration: 60 seconds, 1080p upload
- Baseline family: H.264 fast ABR lanes (360p/480p/720p/1080p)
- Advanced candidate family: VP9 ABR lanes (360p/480p/720p/1080p)
- Predicted next-hour watch time: 100 hours
- VP9 playable share: 80% (📄 source example says ~20% can’t play VP9)
- Relative compression efficiency (vs H.264 fast at fixed quality): 1.3 for VP9 (📄 source example \(200/153\))
- Normalized compute cost per VP9 lane (units): 360p=1, 480p=2, 720p=4, 1080p=8

### Numbered flow

1. **Upload**: user uploads `v123`.
2. **Baseline encode**: system quickly generates H.264 ABR lanes so the video can be played soon.
3. **Predict demand**: ML predicts watch time for the next hour.
4. **Adjust for compatibility**: VP9 effective watch time = \(100 \times 0.8 = 80\) hours.
5. **Compute benefit**: \(1.3 \times 80 = 104\) benefit units for VP9 family.
6. **Compute cost**: if all VP9 lanes missing, remaining cost \(= 1+2+4+8 = 15\).
7. **Compute priority**: \(104/15 \approx 6.9\).
8. **Enqueue jobs**: dispatcher receives VP9 lane jobs with this family-derived priority.
9. **Finish the family**: as lanes complete, remaining cost drops and the last lanes become more urgent, pulling the family to completion.
10. **Deliver**: compatible devices can now fetch VP9 lanes in ABR, reducing bitrate (and stalls) at fixed quality.

### Sequence diagram

```mermaid
sequenceDiagram
  participant C as Client
  participant I as Ingest
  participant B as BaselineEnc
  participant F as FeatureStore
  participant M as MLPredict
  participant R as BenefitCost
  participant D as Dispatcher
  participant A as AdvancedEnc
  participant S as Storage
  participant P as Player

  C->>I: Upload original v123
  I->>B: Encode baseline H.264 ABR lanes
  B->>S: Store baseline lanes
  I->>F: Record metadata and creator stats
  F->>M: Request next-hour watch prediction
  M->>R: Return predicted watch time
  R->>D: Enqueue advanced lane jobs with priority
  D->>A: Dispatch VP9 lane jobs
  A->>S: Store VP9 lanes when complete
  P->>S: Fetch manifest and segments
  S->>P: Deliver best lane for bandwidth and device
```

## 5. Deep dive — internals

### 5.1 Baseline-first encoding is a publish-latency hedge

In simple terms: **publish quickly with baseline H.264**, then upgrade popular videos later.

📄 From the source: The system still uses quick initial H.264 ABR encodings to ensure every uploaded video is available at good quality soon.

ASCII sketch:

```text
Upload -> baseline encode (fast) -> published
                     |
                     +-> advanced encode (slow, queued by priority)
```

### 5.2 MVHQ: turning “compression” into “minutes per datapack”

In simple terms: MVHQ is “minutes of high-quality video per GB”, which increases when you need fewer bits to hit the same quality.

📄 From the source: MVHQ links compression efficiency to “Given 1 GB of data, how many minutes of HQ video can we stream”.

📄 From the source: Example MVHQ values: 153 min (H.264 fast), 170 min (H.264 slow), 200 min (VP9).

Worked ratios (baseline = H.264 fast):
- H.264 slow factor \(= 170/153 \approx 1.1\)
- VP9 factor \(= 200/153 \approx 1.3\)

### 5.3 Estimating MVHQ before encoding exists

In simple terms: you can’t compute MVHQ without encoding, so you predict it from history.

📄 From the source: They estimate MVHQ using historical data for each encoding family.

🧠 Engineering knowledge: A reasonable estimator uses:
- video metadata (resolution, duration, type)
- uploader history (typical content)
- early signals (initial watch/engagement)
to predict the bitrate needed to meet the HQ threshold under each family.

Worked toy example (estimate bitrate → convert to MVHQ):

💭 Assumption / hypothetical:
- For `v123`, the system predicts the bitrate needed to hit the same “HQ threshold”:
  - H.264 fast: 3.0 Mbps
  - VP9: 2.3 Mbps

Use the MVHQ math (§1.4):

| Family | Predicted HQ bitrate | MVHQ (min/GB) | Relative factor vs H.264 fast |
|---|---:|---:|---:|
| H.264 fast | 3.0 Mbps | \(143/3.0 \approx 48\) | 1.00 |
| VP9 | 2.3 Mbps | \(143/2.3 \approx 62\) | \(62/48 \approx 1.29\) |

This is the same idea as the source’s \(200/153 \approx 1.3\) example: predict “how many minutes per GB” each family buys at fixed quality, then normalize by a baseline.

### 5.4 Effective predicted watch time: compatibility-aware demand

In simple terms: a codec only “applies” to the portion of viewers who can decode it.

📄 From the source: Example says ~20% of consumption cannot play VP9; effective predicted watch time for VP9 is reduced accordingly.

Table (source-style example):

| Family | Predicted watch time | Playable share | Effective predicted watch time |
|---|---:|---:|---:|
| H.264 | 100 h | 100% | 100 h |
| VP9 | 100 h | 80% | 80 h |

### 5.5 Cost: normalized compute for missing lanes (deliverability-aware)

In simple terms: cost is “how much compute is left until this family becomes useful”.

📄 From the source: cost is normalized compute cost of missing encodings in the family; incomplete families provide no value until deliverable.

Worked micro-example:
- Missing all 4 VP9 lanes → remaining cost = sum of all 4 lane costs.
- Missing 1 lane → remaining cost is small, so priority spikes and completion is encouraged.

### 5.6 Why \(Benefit/Cost\) is a good first-order scheduler

In simple terms: it ranks work by “benefit per unit compute”.

📄 From the source: priority = benefit/cost.

🧠 Engineering knowledge: This behaves like a greedy “value density” policy, which is often a practical approximation under constraints.

Worked example (why the ratio makes intuitive sense):

💭 Assumption / hypothetical: Two VP9-family candidates in the queue.

| Video | Effective predicted watch time | Compression factor | Benefit | Remaining family cost | Priority \(=B/C\) |
|---|---:|---:|---:|---:|---:|
| A | 10 h | 1.3 | 13 | 1 | 13.0 |
| B | 100 h | 1.3 | 130 | 50 | 2.6 |

Even though video B has much higher total benefit, it is also far more expensive right now. The ratio says: “finish A first because it yields more benefit per unit compute,” which is exactly what you want when you’re constrained.

### 5.7 ML modeling: cold start vs trajectory

In simple terms: new uploads lack watch history, so the system uses creator priors first, then switches to trajectory-based prediction.

📄 From the source: They use two models:
- upload-time model (no trajectory)
- view-time model (uses watch time trajectory + richer features)

Visual: switching logic (feature availability drives which model is valid)

```text
If video_age < T or trajectory_features missing:
  use upload-time model (creator priors + metadata)
Else:
  use view-time model (trajectory + metadata)
```

Toy feature set comparison:

| Feature | Upload-time model | View-time model |
|---|---|---|
| Uploader avg watch time | ✅ | ✅ |
| Followers/friends | ✅ | ✅ |
| Duration, width/height, privacy, type | ✅ | ✅ |
| Past watch time trajectory (last 5m/15m) | ❌ | ✅ |
| Recent share velocity / engagement deltas | Sometimes | ✅ (often) |

### 5.8 Evaluation: why thresholds matter

In simple terms: the decision boundary (encode or not) is what drives product outcomes.

📄 From the source: They evaluate models using RMSE and MAPE, and also convert to classification at thresholds (example: 10 seconds) to study false positives/negatives.

### 5.9 Backfilling: upgrading older videos when demand changes

In simple terms: re-ranking lets you catch late-breaking popularity.

📄 From the source: The model can identify older videos that should have been encoded with advanced encodings.

Worked operational sketch (how a backfill loop can look):

```text
Every N minutes:
  1) scan videos with rising recent watch trajectory
  2) recompute predicted next-hour watch time
  3) recompute Benefit/Cost for missing advanced families
  4) enqueue newly-justified jobs into the priority queue
```

Tiny example:
- At upload time, `v123` predicted 1 minute next-hour watch time → no VP9.
- Two hours later, sharing spikes and recent trajectory rises.
- Backfill predicts 500 hours next-hour watch time → VP9 Benefit/Cost becomes large → system schedules VP9 lanes.

### 5.10 Extension points (related sources): AV1 and compute savings

In simple terms: the same “benefit vs cost” framing extends naturally to newer codecs (AV1) and to baseline compute reductions.

📄 From related Meta source (AV1 to Reels): AV1 is ~30% more efficient than VP9/HEVC; Meta uses projected watch time thresholds and a two-stage hybrid approach; iPhone rollout saw ~0.6 FB-MOS improvement and 12% bitrate reduction, with AV1 watch time reaching ~70% in the first week.

📄 From related Meta source (Instagram compute reduction): replacing re-encoding with repackaging reduced basic ABR compute by 94% and increased advanced watch-time coverage by 33%; example timings: 86.17s CPU for transcode vs 0.36s for packaging.

## 6. Scaling & performance math

### 6.1 Why “encode everything with the best codec” is infeasible

💭 Assumption / hypothetical:
- uploads/day = 300M
- baseline cost per video = 1 CPU-minute
- VP9 cost per video = 5 CPU-minutes

Baseline compute/day: \(300M\) CPU-min.  
VP9-for-all compute/day: \(1.5B\) CPU-min (5×).

📄 From the source: With limited energy, you must prioritize.

### 6.2 How skew makes prioritization effective

📄 From the source: roughly one-third of videos generate most watch time.

💭 Assumption / hypothetical: If you spend VP9 only on the top third (by predicted demand), you can capture most benefit at ~33% of the “encode everything” cost.

### 6.3 Real compute headroom from baseline optimizations

📄 From related Meta source (Instagram): 94% reduction in basic ABR compute and 33% increase in advanced encoding watch-time coverage show how baseline efficiency directly expands advanced budget.

## 7. Design decisions & alternatives

### 7.1 Why Benefit/Cost scales better than rules

| Choice | Why it helps | What you must get right |
|---|---|---|
| Ratio scoring (Benefit/Cost) | One comparable score across codecs/recipes; easier to add new options | Good MVHQ + cost estimates; model drift monitoring |
| Two-model ML (upload vs view) | Handles cold start without losing trajectory signal later | Smooth switching and calibration |

### 7.2 Alternatives

| Alternative | Benefit | Cost |
|---|---|---|
| Static rule lists | Easy to reason about | Doesn’t generalize; high maintenance |
| Encode-all AV1/VP9 | Max compression | Compute/power blowup; device support issues |
| Per-title convex hull optimization | Optimal RD points per video (related Meta AV1 post) | More compute upfront; needs fast first pass |

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| Model drift | Offline/online metric gap; FP/FN threshold metrics shift | Wrong videos upgraded | Rollback model; recalibrate | Canary + continuous eval |
| Queue starvation | Growing age of pending jobs | Some families never complete | Add aging; quotas | SLO-based scheduling |
| Codec incompatibility | Playback errors; crash telemetry | Bad UX on certain devices | Force H.264 fallback | Capability gating; staged rollout |
| Bad cost estimates | CPU saturation; slow jobs | Throughput collapse | Retune cost model | Periodic re-estimation |

## 9. Critical evaluation

- **Strong alignment to constraints:** 📄 source explicitly optimizes under energy limits.
- **Good handling of long tails:** allocate expensive work where demand is concentrated.
- **Main risk:** false negatives on breakout videos; mitigate via backfill and conservative thresholds.

## 10. Interview angle (Staff / Principal)

### How to explain it

- Baseline-first to protect publish latency.
- ML predicts demand; benefit/cost ranks work.
- Deliverability-aware cost prevents wasted partial families.

### Follow-up questions (with answers)

1) Why do RMSE/MAPE not guarantee product gains?  
<details><summary>Answer</summary>
Because the encoding decision is thresholded. Two models with similar regression error can differ greatly in false negatives for high-value videos, which dominates user impact.
</details>

2) How do you keep the system fair?  
<details><summary>Answer</summary>
Everyone gets baseline encodes first; then apply fairness-aware scheduling (aging, per-uploader quotas) and avoid over-weighting follower count so small creators can still be upgraded when early demand appears.
</details>

3) Why does priority rise as lanes complete?  
<details><summary>Answer</summary>
Because remaining family cost drops, increasing \(Benefit/Cost\), and incomplete families have no delivery value.
</details>

4) How would you validate end-to-end success?  
<details><summary>Answer</summary>
A/B tests measuring stalls/buffering, delivered bitrate, perceptual quality, advanced-encoding watch-time coverage, and compute utilization, plus monitoring FP/FN at watch-time thresholds.
</details>

### Common mistakes

- Ignoring device decode constraints when selecting codecs.
- Optimizing offline regression metrics only.
- Allowing many incomplete families (no delivery value).

## 11. Key insights & reusable patterns

- Value density scheduling under constraints.
- Baseline-first, upgrade-later.
- Decision-point ML training.
- Deliverable-set completion beats partial progress.

## 12. Common misconceptions

- “Just use AV1 everywhere”: compute and decode constraints prevent that today.
- “Followers predict popularity”: trajectory is stronger, and virality exists.

## 13. Revision cheat sheet

- Priority \(=\) (compression efficiency × effective predicted watch time) / remaining family compute.
- MVHQ: minutes per GB at a HQ threshold.
- Two ML models: upload-time and view-time.
- Evaluate FP/FN across thresholds, not just RMSE/MAPE.

## 14. Self-test questions

1) What is MVHQ and how does it relate to bitrate?  
<details><summary>Answer</summary>
Minutes of HQ video per GB. At fixed quality, lower required bitrate means more minutes per GB. MVHQ is roughly proportional to \(1/\text{bitrate}\).
</details>

2) Why is “effective watch time” needed?  
<details><summary>Answer</summary>
Because a codec only benefits viewers who can decode it. Effective watch time discounts predicted demand by compatibility.
</details>

3) Why do incomplete families have no value?  
<details><summary>Answer</summary>
ABR delivery needs a minimum set of lanes. Partial families can’t be safely offered, so compute spent on them is wasted until completion.
</details>

4) Why use two ML models?  
<details><summary>Answer</summary>
New uploads lack trajectory, so you need a cold-start model; later you switch to a trajectory-based model for better prediction.
</details>

5) Give one reason a false negative is especially costly here.  
<details><summary>Answer</summary>
It prevents a popular video from getting advanced encodes during the period when most viewing happens, losing large user benefit.
</details>

## ✅ Source coverage map

| Source section / point | What it says (1 line) | Where covered in this note |
|---|---|---|
| Intro: scale and constraints | Hundreds of millions of uploads/day; compute efficiency matters | 📰 intro; §6.1 |
| Intro: ABR | ABR improves experience by adapting to bandwidth | 📰; Keywords; §1.2 |
| Intro: codec vs compute | VP9 better compression than H.264 but more compute | 📰; §1.1; §6.1 |
| Traditional pipeline | Quick H.264 ABR first, then advanced codecs/recipes | 📰; §5.1 |
| Dispatcher + queue | Specialized compute pool and dispatcher use priority queue | 📰; Keywords; §3 diagram |
| Old rules | Hard-coded rules based on content type and follower count | 📰; §2 |
| Problems with rules | Too coarse, hard to maintain, long-tail skew | 📰; §2; §1.5 |
| Benefit-Cost observations | Encode once, 1/3 videos drive watch time, energy limited, spend compute on watched videos | 📰; §2; §6.2 |
| Benefit/Cost definitions | Benefit, cost, priority definitions | 📰; §4; §5.2-§5.6 |
| MVHQ definition | MVHQ is minutes HQ per GB datapack | 📰; §1.4; §5.2 |
| MVHQ example numbers | 153, 170, 200 minutes | 📰; §5.2 |
| Effective watch time | Adjust for device support, example 20% cannot play VP9 | 📰; §4; §5.4 |
| Missing-lane cost | Cost sums missing lanes; urgency increases near completion | 📰; §1.3; §4; §5.5 |
| Prediction target | Predict next-hour watch time | 📰; §4 |
| Features | Creator stats + metadata + past popularity | 📰; §5.7 |
| Watch time variance | Range 0 to >50,000 hours | 📰; §1.5 |
| Trajectory best predictor | Past trajectory best predictor but missing at upload | 📰; §5.7 |
| Two models | Upload-time and view-time models, switch later | 📰; §5.7 |
| Offline metrics | RMSE and MAPE used for model selection | 📰; §1.6 |
| Threshold evaluation | Classification at thresholds (example 10 seconds) to study FP/FN | 📰; §5.8; §10 |
| Impact | Shift watch time to advanced encodings, less buffering w/o more compute | 📰; §9 |
| Impact: older videos | Identify older videos needing advanced encoding | 📰; §5.9 |
| Impact: new recipes | Easier to add new recipes; priority auto-calculated | 📰; §7 |

## References

- Meta (Facebook Engineering). [How Facebook encodes your videos](https://engineering.fb.com/2021/04/05/video-engineering/how-facebook-encodes-your-videos/). 2021-04-05.
- Meta Engineering. [How Meta brought AV1 to Reels](https://engineering.fb.com/2023/02/21/video-engineering/av1-codec-facebook-instagram-reels/). 2023-02-21.
- Meta Engineering. [Reducing Instagram’s basic video compute time by 94 percent](https://engineering.fb.com/2022/11/04/video-engineering/instagram-video-processing-encoding-reduction/). 2022-11-04.
