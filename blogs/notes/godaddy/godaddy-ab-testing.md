# GoDaddy’s A/B Testing (Experimentation) Series — Explained

> **Source:** [How A/B Testing Transformed Product Development at GoDaddy](https://www.godaddy.com/resources/news/how-a-b-testing-transformed-product-development-at-godaddy) · [How A/B Testing Brings Teams Together at GoDaddy](https://www.godaddy.com/resources/news/how-a-b-testing-brings-teams-together-at-godaddy) · [How A/B Testing Fuels Innovation at GoDaddy](https://www.godaddy.com/resources/news/how-a-b-testing-fuels-innovation-at-godaddy) · GoDaddy · (dates not present in local cached copies)
> **Concept:** 14-applied-ml-and-ml-platforms
> **Related sources used:** none (local cache only, per assignment)
> **Access notes:** Part 4 is referenced by Parts 1–3 as “part four here”, but its URL could not be found (and per assignment, no web tools were used to search further). This note therefore covers Parts 1–3 fully, and calls out what Part 4 likely would have addressed as 💭 hypothetical.
> **Reading time:** ~55 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

GoDaddy published a four-part series about how they use controlled experiments (A/B tests) to build products. Only the first three parts were available via the provided local cache, but they are coherent as a “why culture matters” story:

### 📰 Part 1 — How A/B Testing Transformed Product Development at GoDaddy

📄 From the source: GoDaddy says A/B testing wasn’t always central to their product development. Like many teams, they relied on customer feedback, business priorities, and judgment.

📄 From the source: Over time they “built and embraced a culture of experimentation” where A/B testing became central. They describe running “hundreds of experiments” at any given time across customer touchpoints. They emphasize that experimentation is more than validation, it becomes a guiding decision-making framework that lets teams act faster and with more confidence while staying aligned with customer needs.

📄 From the source: They define A/B testing as randomly assigning users to a control group vs one or more variants, and evaluating which performs better on chosen metrics. They call this randomized controlled experimentation (RCE) and say results are analyzed with statistical methodologies to determine (with statistical significance) which version improves outcomes.

📄 From the source: They list common controlled experiment shapes:

- A/B (A vs B)
- A/B/n (three or more variants)
- Multivariate (test combinations of multiple changes)
- Champion/Challenger (iteratively refine a challenger then test against champion)

📄 From the source: They contrast these with “Pre/Post” testing (measure before vs after without a control), noting it is more susceptible to external influences like seasonality, but can help when randomization isn’t possible.

📄 From the source: They share a motivating example: a redesign of GoDaddy’s domain transfer flow. They assumed simplification would improve success rates, and it did, but they struggled to isolate causality because external factors (seasonality, marketing campaigns, macro trends) could explain observed movement. A/B testing helped because it allowed a direct comparison “under the same conditions”.

📄 From the source: They say A/B testing helped them:

- control external factors to pinpoint what drove improvements
- increase confidence so teams iterate faster
- prioritize changes delivering greatest impact

📄 From the source: They emphasize that “statistically significant losses” can be just as valuable as wins. They describe an early iteration of a GoDaddy Auctions bidding flow that backfired (worse outcomes than hoped), and how the team used it to learn: review results, collect more feedback (surveys + session recordings), brainstorm, build a new flow addressing frictions, and launch an improved iteration that became a winner.

📄 From the source: They introduce a “power of velocity” framing: speed is motion, velocity is moving in the right direction. Before A/B experimentation, cycles were slow: months building features, then scrambling to analyze after launch, learning too late to adjust. With experimentation, learning compounds over time.

📄 From the source: They quote CEO Aman describing a healthy experimentation culture as balancing positive, negative, and inconclusive outcomes. If every experiment wins, they might be “playing it too safe”. They also claim that experiments aligned to product themes and clearly defined customer problems drive stronger product experiences than scattered one-off experiments.

📄 From the source: Part 1 closes with “catalyst for collaboration”: experimentation changed how cross-functional teams (product, design, engineering, analytics, customer success) work together. Experiments become cross-functional from the start: define hypothesis, design test, monitor, discuss, iterate, and share learning.

📄 From the source: They argue their “gold standard” is randomized experiments + robust stats that answer:

- “How certain can I be of this decision?” (confidence)
- “What return can I expect?” (incremental value)
- “Pulling this lever results in this outcome.” (causality)

📄 From the source: They say experimentation helped them move away from “HIPPO” culture (Highest Paid Person’s Opinion) toward evidence-based decisions.

### 📰 Part 2 — How A/B Testing Brings Teams Together at GoDaddy

📄 From the source: Part 2 starts with a scale claim: GoDaddy teams ran a record-breaking **2,000+ A/B experiments in 2024**, more than any year before. The “surprise” benefit they highlight is better teamwork, not just better outcomes.

📄 From the source: They describe a leadership-driven mindset shift: treat initiatives as hypotheses to test rather than long roadmaps built on assumptions. CTO Charles Beadnall is quoted saying they “acknowledge that we don’t know the future” and will “experiment our way into that.”

📄 From the source: They frame a failed test as “a new data point.” After each test, they ask:

1. What did we learn about customers, tech, and impact?
2. Did our hypothesis hold up?
3. What should we try next?

📄 From the source: They connect this to psychological safety: teams are celebrated for insight, not just “wins” (and they explicitly say they avoid framing outcomes as wins/losses). Leadership reinforces that every result is a learning opportunity.

📄 From the source: They introduce the “experiment squad” model: experiments can originate anywhere (including frontline insights). When a hypothesis looks promising, they form a cross-functional squad around it like a shared mission and disband after the question is answered (or stay together across a series). They list squad roles:

- Product manager (hypothesis definition, test design)
- Designer (user experience)
- Engineer (implementation, edge cases)
- Analyst (metric validity)
- Stakeholders (marketing, legal, VPs) for alignment

📄 From the source: They explain how squads build a shared language quickly. They mention an example acronym: “iGCR” (incremental gross cash receipt). They also call out alignment on: how they define an experiment, how to set experiments up correctly, and what makes an experiment conclusive.

📄 From the source: They describe scaling experimentation via culture, process, and tools at three levels:

- Company-wide culture: leadership sets learning-over-certainty tone; company-wide showcases celebrate top experiments regardless of outcome; training programs and playbooks; stories and collaboration. They also mention they “make learning enjoyable” and specifically reference videos by Daniel Hedblom (“Dr. Dan”) as entertaining experimentation snippets.
- Cross-team alignment: shared language, consistent tools, and unified metrics framework. Experiments are tied to OKRs and Opportunity Solution Trees (OSTs). Outcomes are reported in a standardized way (a template) so insights are accessible and comparable across teams.
- Individual team execution: squads run their own experiments. They highlight tools like **Hivemind**, their internal experimentation platform, which provides test setup, randomization, data integrity, and real-time results. They mention guardrails and a Minimum Detectable Effect (MDE) calculator to estimate required sample size and test duration before launching.

📄 From the source: They describe challenges and how they addressed them:

- Collaboration consistency: early on, independent tests led to isolated learnings, duplicated work, and missed chances to build on each other. They created operating mechanisms (team-level and company-level) to break silos, align around OKRs/key initiatives, and make “impact” explicit for prioritization.
- Balancing speed and quality: as experimentation scaled, quality varied. Their rule of thumb: quantity first to build muscle, then improve quality. They introduced lightweight peer reviews and shared criteria for “good” experiments, and they aim for a mix of fast low-effort tests and slower high-impact tests.

📄 From the source: Part 2 closes with more numbers and investments:

- In **2024** alone, GoDaddy ran **over 2,000 controlled experiments**.
- Since Aman Bhutani became CEO in **2019**, he championed experimentation culture and contributed to **$1.6 billion** in revenue growth.
- They hosted **11** company-wide Experimentation Showcases.
- They invested in experimentation: launched a fully in-house platform, expanded multi-region capabilities, introduced tools for complex designs and post-rollout analysis, and added a gamified quality scoring system (Bronze → Platinum badges).

### 📰 Part 3 — How A/B Testing Fuels Innovation at GoDaddy

📄 From the source: Part 3 argues innovation is built “test by test.” They list common innovation roadblocks before experimentation became a habit:

- fear of failure and reputational risk
- long development cycles that lock teams into unvalidated ideas
- high stakes pushing teams to safe incremental changes over bold bets

📄 From the source: They use the “Zone to Win” model: four zones with different priorities. They say the “Incubation Zone” is suited for A/B testing and “big swings”; the “Productivity Zone” is about efficiency and scalability, where experimentation shifts to optimizing task speed and adoption to ensure reliable scaling.

📄 From the source: They say experimentation reframes innovation as a series of learnable steps: unexpected outcomes become insights, rapid iterative tests replace slow high-stakes launches, and each test becomes a safe environment to explore.

📄 From the source: They then give several product examples where experimentation supported iteration and innovation:

- “From prompt to presence with Airo”: they describe Airo as a product that helps entrepreneurs go from idea to online in minutes (domains, logos, starter websites, social posts/ads, and for U.S. customers, help registering an LLC). They also say Airo served as a learning sandbox across the customer journey. They report an A/B experiment: identifying customers with a propensity for WordPress during Airo onboarding, offering a WordPress site, and observing a **35% lift** in Managed WordPress conversions for that segment.
- “LLM-powered domain discovery”: they describe a Generative AI Domain Search integrating LLMs with a vector database of “hundreds of millions of names”, balancing relevancy and diversity. They cite a Venture Forward **2024** survey: **44%** of microbusinesses believe GenAI helps them compete with larger businesses. They report an A/B experiment: personalized Generative AI driving **~17.8% more domains purchased** vs baseline segment.
- “Turning a domain into a checkout”: they describe Payable Domains as branded pay links to accept payments without a website, shareable by text/QR/social. They report an A/B experiment: adding live preview drove a **5% increase** in activation.

📄 From the source: They highlight “safety breeds courage”: controlled rollouts de-risk change while using guardrails to monitor conversion, revenue, and other customer success metrics. Leaders reinforce “curiosity over certainty.” They quote a Product and AI CTO: “Evidence beats opinion, every time.”

📄 From the source: They describe systems supporting innovation:

- Hivemind standardizes configuration, randomization, and analysis so teams can focus on learning.
- For A/B/n experiments, Hivemind requires categorizing scorecard metrics into three groups: Decision, Guardrail, Informative.
- Shared playbooks, post-rollout analysis, and shared learning spaces reduce reinvention.
- Teams can access any ongoing experiment to understand setup and derive insights.
- A gamified quality scoring system (Bronze → Platinum badges) nudges better test quality.

📄 From the source: They describe experimentation as a flywheel: each A/B cycle feeds the next, compounding learning. They end by teasing Part 4: scaling experimentation so “every team, everywhere” can innovate with confidence.

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
| --- | --- |
| A/B testing | A randomized controlled experiment where users are split into control vs variant groups, then outcomes are compared on pre-defined metrics. |
| Randomized controlled experimentation (RCE) | A family of experiments that use random assignment so differences in outcomes can be attributed (causally) to the change, not confounders like seasonality. |
| Control group | Users who see the “baseline” experience; used as the reference point for measuring incremental impact. |
| Treatment / variant | The changed experience being tested against control. |
| A/B/n | A test with one control and multiple variants. |
| Multivariate test | A design that tests combinations of multiple changes at once to estimate interaction effects. |
| Champion/Challenger | An iterative model where an existing “champion” is challenged by variants that evolve over time. |
| Pre/Post testing | Measuring before vs after a change without a concurrent randomized control, which can be biased by time-varying factors (seasonality, campaigns). |
| Seasonality | Predictable time-based shifts (e.g., holidays) that can move metrics independent of a product change. |
| Hypothesis | A falsifiable statement like “If we do X for segment Y, metric Z will improve by at least D.” |
| Experiment squad | GoDaddy’s cross-functional team formed around a hypothesis (PM, designer, engineer, analyst, plus stakeholders), then disbanding after learning. |
| Psychological safety | A team norm where people feel safe to try ideas and share results (including negative ones) without fear of blame. |
| HIPPO culture | “Highest Paid Person’s Opinion” driving decisions instead of evidence. |
| Incremental impact | The causal difference in outcomes between treatment and control. |
| iGCR | “Incremental gross cash receipt” (GoDaddy acronym mentioned as an example of shared language). |
| Decision metric | A metric used to decide whether the change is good (primary success metric). |
| Guardrail metric | A safety metric that should not regress beyond an acceptable bound while optimizing for the decision metric. |
| Informative metric | Extra diagnostics that help explain why results happened, without being the decision criterion. |
| Minimum Detectable Effect (MDE) | The smallest effect size a test is planned to reliably detect with chosen power and significance; used to estimate sample size and duration. |
| Sample ratio mismatch (SRM) | A quality issue where observed group assignment ratios differ from expected, often indicating a bug or biased exposure logging. |
| Exposure logging | Recording which users were actually exposed to which variant, at a specific “trigger” moment, so attribution is correct. |
| Attribution window | The time window during which outcomes are counted as influenced by exposure (e.g., 24h after seeing a new onboarding). |
| Zone to Win | A model of four zones (from the source) used to frame innovation vs productivity priorities; incubation encourages experimentation. |
| Opportunity Solution Tree (OST) | A planning artifact (mentioned in the source) to connect customer opportunities to solutions and experiments, improving alignment. |
| OKRs | Objectives and Key Results; used in the source as the company-level framework experiments align to. |
| Hivemind | GoDaddy’s internal experimentation platform (from the source) for setup, randomization, integrity, and real-time results. |
| Multi-region experimentation | Running the platform across multiple regions (mentioned in the source) to support global products and resilience. |
| Post-rollout analysis | Analysis after rolling out a change beyond the experiment period, to ensure impact holds and detect long-term effects (mentioned in the source). |
| Gamified quality scoring | Badges (Bronze → Platinum) that nudge teams toward higher-quality experiments (from the source). |
| Vector database | A database optimized to store and retrieve vector embeddings; used in the source’s GenAI domain search example. |
| LLM | Large Language Model; used in the source as part of GenAI domain search. |
| Relevancy vs diversity (ranking) | Showing results that match the query intent (relevancy) while also providing varied options (diversity), so choices are both fitting and exploratory. |
| Experimentation showcase | A company-wide event (11 in 2024 per the source) where experiments and learnings are shared and celebrated. |

## TL;DR (5 bullets max)

- **GoDaddy frames A/B testing as culture, not tooling**: experiments become the default way to make decisions, learn, and collaborate across product/design/engineering/analytics.
- **Scale requires “systems + habits”**: squads, shared templates, unified metrics, peer reviews, and an internal platform (Hivemind) that standardizes setup, randomization, and analysis.
- **Innovation is decomposed into safe, fast iterations**: controlled rollouts reduce perceived risk so teams attempt bolder ideas and learn from unexpected outcomes.
- **Reported outcomes include**: 2,000+ experiments in 2024, 11 showcases, $1.6B revenue growth since 2019 (leadership attribution), plus specific experiment lifts (35%, ~17.8%, 5%).
- **Staff-level takeaway**: the hard part is not the math, it’s building a trustworthy end-to-end pipeline (assignment → exposure logging → metrics → analysis → decision) with guardrails like SRM detection.

## 1. Prerequisites — concepts you need first

### Randomization and control groups (why they isolate causality)

**What it is:** Randomization means assigning eligible units (usually users) to control vs variant using a rule that is not influenced by user behavior or outcomes.

**Why it matters here:** Part 1’s domain transfer example calls out the core failure mode of pre/post analysis: seasonality and campaigns move the metric at the same time as the change. Randomization makes those external factors approximately equal in both groups, so the difference is plausibly caused by the change.

**How it works (worked example):**

```text
Week of year:             48 (holiday ramp)
External factor:          +10% conversion for everyone this week
Change under test:        +2% conversion (only if treatment)

If you ship and compare Pre vs Post:
  you see +12% and can’t separate +10% vs +2%

If you randomize during the same week:
  control gets +10%, treatment gets +10% +2%
  difference (treatment - control) ≈ +2%
```

### Experiment unit, eligibility, and exposure (who counts, and when)

**What it is:** An experiment needs a clear unit (user, account, session), eligibility rules (who can enter), and an exposure trigger (the moment you consider someone “in” the experiment).

**Why it matters here:** GoDaddy emphasizes “data integrity” and “setup correctly.” You can only trust results if you consistently count the right population and log exposure at the right moment. Bad triggers create biased samples and confusing “inconclusive” outcomes.

**How it works (tiny example):**

| Concept | Example for an onboarding experiment |
| --- | --- |
| Unit | `user_id` |
| Eligibility | new signups, U.S. only, not enterprise accounts |
| Exposure trigger | first time user sees onboarding step 1 |
| Outcome window | purchases within 7 days of exposure |

### Decision vs guardrail metrics (optimizing safely)

**What it is:** A decision metric is the primary “did it work” KPI. Guardrails are safety checks that should not regress too far, even if the decision metric improves.

**Why it matters here:** Part 3 says Hivemind requires classifying metrics into decision/guardrail/informative. This is how you avoid “local optimization” that harms the business (e.g., conversion up but refunds explode).

**How it works (worked example):**

```text
Decision metric:  Managed WordPress conversion rate
Guardrails:       churn, refunds, support contacts, latency
Informative:      click-through on onboarding step, time-to-first-action

Decision rule (example):
  ship only if decision metric improves AND no guardrail regresses > pre-set bound
```

### Statistical significance vs practical significance (p-value isn’t impact)

**What it is:** Statistical significance says “the observed difference is unlikely under the null hypothesis.” Practical significance asks “is the magnitude worth shipping?”

**Why it matters here:** Part 1 talks about “statistical significance” and “incremental value.” Staff-level decision-making needs both: a tiny but significant lift might not justify complexity; a big but noisy lift might need more data or a better design.

**How it works (numeric example):**

| Group | Users | Conversions | Conversion rate |
| --- | ---:| ---:| ---:|
| Control | 50,000 | 5,000 | 10.00% |
| Treatment | 50,000 | 5,150 | 10.30% |

Lift \(=\) \(10.30\% - 10.00\% = 0.30\%\) absolute (\(+3\%\) relative).
Even if this is statistically significant, you still ask: is +0.30% worth the engineering + risk?

### Minimum Detectable Effect (MDE) and test duration (planning, not guessing)

**What it is:** MDE is the smallest effect you plan to reliably detect (given power and significance). Smaller MDE means you need more sample size (longer duration or more traffic).

**Why it matters here:** Part 2 says Hivemind includes an MDE calculator to estimate required sample size and test duration before launch. This prevents “underpowered” tests that are inconclusive and waste cycles.

**How it works (worked example with simple intuition):**

```text
Baseline conversion: 10%
Traffic:             100,000 eligible users/week
Goal:                detect a 0.5% absolute lift (10.0% -> 10.5%)

Intuition:
  detecting a smaller lift requires more data
  if you cut MDE in half, you need ~4x sample (rule of thumb for many rates)
```

### Sample ratio mismatch (SRM) (the “your randomization is broken” alarm)

**What it is:** SRM happens when you expected a split (say 50/50) but observed (say 55/45), beyond what random chance should produce.

**Why it matters here:** GoDaddy highlights “data integrity” and “setup correctly.” SRM is a classic integrity guardrail: it catches bugs like only some platforms firing the exposure event, or eligibility filters applied differently by variant.

**How it works (numeric example you can do by hand):**

Expected: 50/50. Observed: 11,000 control, 9,000 treatment (total 20,000).

```text
Expected each: 10,000
Deviation:     +1,000 / -1,000

If this happens, stop trusting the effect size.
First debug: assignment key, eligibility, exposure logging, cross-device identity.
```

## 2. The problem

📄 From the source: GoDaddy describes three related problems that experimentation solves:

- **Causality and confounding:** With pre/post analysis (domain transfer redesign), they couldn’t tell if changes were caused by the redesign or by seasonality/campaigns.
- **Slow learning loops:** Before structured experimentation, teams spent months building, then analyzed too late to adjust.
- **Org-scale collaboration and alignment:** Work happened in silos; learnings stayed isolated, leading to duplicated work and missed opportunities.

🧠 Engineering knowledge: Under the hood, these problems appear as concrete failure modes:

- Without randomization, you cannot separate “time effects” from “change effects.”
- Without a standard platform, teams implement inconsistent assignment and logging, producing incomparable results.
- Without shared metrics and templates, one team’s “conversion” is another team’s “activation,” and insights don’t transfer.
- Without integrity guardrails (SRM, exposure correctness, bot filtering, etc.), people lose trust and revert to HIPPO decisions.

## 3. The solution at a glance

🧠 Engineering knowledge: At Staff level, “experimentation” is a socio-technical system. Culture makes teams want to experiment; a platform makes results trustworthy; rituals make learning spread.

```mermaid
flowchart LR
  subgraph People["People & process (culture)"]
    A["Leadership: learning > certainty"] --> B["Experiment squads (PM/Design/Eng/Analyst)"]
    B --> C["Templates + peer review"]
    C --> D["Showcases + shared learning"]
  end

  subgraph Platform["Experimentation platform (tooling)"]
    E["Experiment config\n(hypothesis, metrics, eligibility)"] --> F["Assignment & bucketing\n(deterministic hashing)"]
    F --> G["Exposure logging\n(when user sees variant)"]
    G --> H["Metric pipeline\n(events -> aggregates)"]
    H --> I["Analysis & guardrails\n(SRM, metrics)"]
    I --> J["Decision + rollout\n(ship/iterate/stop)"]
  end

  People -->|drives consistent usage| Platform
  Platform -->|creates trusted evidence| People
```

One-paragraph explanation: GoDaddy describes building a culture (leadership mindset, squads, shared language, showcases) and investing in tools (Hivemind, templates, MDE calculator, guardrails, multi-region) so many teams can run controlled experiments at once, learn from every outcome, and compound insights across the org.

## 4. How it works — step by step

We’ll use one running example that matches the series’ themes and examples:

💭 Assumption / hypothetical: You want to test an onboarding change similar in shape to the Part 3 “propensity for WordPress” experiment. The hypothesis is:

> If we identify users likely to want WordPress during onboarding and offer them a WordPress path, Managed WordPress conversions will increase, without hurting guardrails.

### Numbered flow (what happens end-to-end)

🧠 Engineering knowledge:

1. **Define**: The squad writes the hypothesis, decides the decision metric (Managed WordPress conversions), guardrails (refunds/support contacts), and eligibility (new users in certain countries).
2. **Plan**: Choose MDE and duration (using an MDE calculator like the one mentioned in Part 2).
3. **Configure**: Create an experiment config in the platform (like Hivemind): experiment key, variants, split, eligibility, metric definitions, and analysis plan.
4. **Assign**: When an eligible user hits the trigger (first onboarding step), an assignment service deterministically maps `user_id` to a bucket and picks control vs treatment.
5. **Serve**: The application renders the correct UI (control or variant).
6. **Log exposure**: The system logs an exposure event (user, experiment, variant, timestamp, device/app version).
7. **Collect outcomes**: Purchase/conversion events stream into the metrics pipeline (and are joined to exposed users).
8. **Compute**: Aggregations compute rates and deltas (decision + guardrails), with quality checks (e.g., SRM).
9. **Analyze**: Analysts and tooling compute confidence intervals / significance and generate a scorecard: decision metric effect + guardrail status + informative diagnostics.
10. **Decide**: The squad reviews outcomes (including negative or inconclusive) and decides: ship, iterate (new variant), or stop.
11. **Share**: Outcomes are written up in a standardized template so other teams can reuse learnings (Part 2), and highlighted in showcases (11 in 2024 per Part 2).

### Sequence diagram (request-time + data-time)

```mermaid
sequenceDiagram
  participant U as User
  participant App as Product UI
  participant Assign as Assignment service
  participant Log as Exposure log
  participant Events as Event stream
  participant Metrics as Metrics pipeline
  participant Analyze as Analysis UI

  U->>App: Open onboarding
  App->>Assign: Get assignment (experiment_key, user_id)
  Assign-->>App: variant = control|treatment
  App->>U: Render variant UI
  App->>Log: Record exposure (user_id, variant, ts)
  Log->>Events: Publish exposure event
  App->>Events: Publish outcome events (click, purchase)
  Events->>Metrics: Aggregate per variant
  Metrics->>Analyze: Update scorecard (effects + guardrails)
```

## 5. Deep dive — internals

### Assignment and bucketing (deterministic randomization at scale)

In simple terms: you “randomly” assign users by hashing an ID into buckets so assignment is stable and unbiased, even across many services.

🧠 Engineering knowledge:

**Why hashing works:** If you compute something like `hash(user_id + experiment_key) mod 10,000`, you get a bucket 0–9999 that is “random-looking” but deterministic. You can map bucket ranges to variants (e.g., 0–4999 control, 5000–9999 treatment).

**Worked example (tiny numbers):**

```text
Buckets: 0..9
Split:   50/50
Control: buckets 0..4
Treat:   buckets 5..9

user_id=42 -> hash(...) mod 10 = 7 -> treatment
user_id=99 -> hash(...) mod 10 = 1 -> control
```

**Staff-level pitfalls:** SRM appears when assignment is correct but exposure logging is biased (e.g., some clients never send exposure events), or when eligibility differs across variants (e.g., treatment code path filters users).

### Exposure logging (measuring what users actually saw)

In simple terms: you must log the moment a user truly sees the variant, otherwise you analyze the wrong population.

🧠 Engineering knowledge:

There are two common approaches:

- **Intention-to-treat (ITT):** analyze everyone assigned, even if they never saw the UI. This preserves randomization but can dilute effect size.
- **Triggered/exposed analysis:** analyze only those who were exposed at a defined trigger. This can increase sensitivity but can introduce bias if exposure depends on behavior that differs by variant.

**Worked example (why trigger choice matters):**

| Variant | Assigned | Exposed | Purchased |
| --- | ---:| ---:| ---:|
| Control | 10,000 | 8,000 | 400 |
| Treatment | 10,000 | 6,000 | 360 |

If treatment changes UX so fewer people reach the exposure trigger, an “exposed-only” analysis can hide a real regression (because you dropped hard-to-reach users disproportionately). This is why platforms often standardize trigger definitions and run integrity checks.

### Metric pipelines (turning events into trustworthy scorecards)

In simple terms: experimentation needs a repeatable way to join exposure to outcomes, aggregate metrics, and compute deltas with quality checks.

🧠 Engineering knowledge:

At minimum you need:

- a stream of exposure events (experiment_key, variant, user_id, timestamp)
- a stream of business events (purchases, conversions, refunds, support contacts)
- a join/attribution rule (who counts as “in” and within what window)
- aggregation by variant and segment
- guardrails (SRM, missing logging, data latency)

```mermaid
flowchart TD
  Ex["Exposure events\n(user_id, experiment, variant, ts)"] --> J["Join & attribution\n(window, identity)"]
  Out["Outcome events\n(purchase, conversion, refund)"] --> J
  J --> Agg["Aggregations\nper variant, per segment"]
  Agg --> QC["Quality checks\nSRM, missing exposure, bots"]
  QC --> Score["Scorecard\nDecision + Guardrail + Informative"]
```

📄 From the source: Part 2 explicitly calls out “data integrity” as a platform capability, and Part 3 calls out required metric categorization (Decision/Guardrail/Informative), which is typically enforced at this scorecard layer.

### Statistical decisioning (a worked significance example)

In simple terms: you compare rates between groups and quantify uncertainty so you know whether differences are likely real.

🧠 Engineering knowledge (worked example with a z-test for two proportions):

Suppose your decision metric is “domain purchased within 7 days.” You observed:

| Group | Users | Purchased | Rate |
| --- | ---:| ---:| ---:|
| Control | 50,000 | 5,000 | 10.00% |
| Treatment | 50,000 | 5,300 | 10.60% |

Compute the absolute lift: \(0.60\%\). Relative lift: \(0.60 / 10.00 = 6\%\).

Now approximate standard error using pooled proportion \(p\):

- \(p = (5000 + 5300) / (100000) = 0.103\)
- \(\text{SE} = \sqrt{p(1-p)(1/n_c + 1/n_t)}\)
- \(\text{SE} \approx \sqrt{0.103 \cdot 0.897 \cdot (1/50000 + 1/50000)}\)
- \(\text{SE} \approx \sqrt{0.0924 \cdot 0.00004} \approx \sqrt{0.000003696} \approx 0.00192\) (≈ 0.192%)

z-score \(= 0.0060 / 0.00192 \approx 3.13\). That corresponds to a small p-value (often “significant” at 0.05).

Key point: this math is only meaningful if your assignment + exposure + metrics are trustworthy. That is why the series spends so much time on culture and “doing experiments correctly”.

### Guardrails, stopping rules, and “do no harm”

In simple terms: guardrails keep you from shipping a “win” that causes unacceptable damage elsewhere.

🧠 Engineering knowledge:

Guardrails are usually implemented as:

- thresholds (e.g., refunds must not increase by more than X%)
- sequential monitoring (alerts if a metric is trending badly mid-test)
- pre-defined stopping rules (pause if harm is likely)

**Worked example (guardrail gating):**

```text
Decision metric: +0.6% absolute conversion
Guardrail:       support contacts per user

If conversion improves but support contacts increase sharply,
you treat the experiment as harmful or require mitigation before shipping.
```

📄 From the source: Part 3 explicitly mentions using guardrails to monitor conversion, revenue, and other customer success metrics during controlled rollouts.

### Templates, write-ups, and discoverability (making learning compound)

In simple terms: you only “get value” from a test if its results are understandable, reusable, and searchable by other teams.

📄 From the source: Part 2 says all teams are required to report outcomes in a standardized way via an experimentation template, and that teams can access any ongoing experiment to understand its setup and derive insights.

🧠 Engineering knowledge:

A practical template enforces:

- a clear hypothesis and motivation
- metric definitions (exact numerator/denominator)
- eligibility and trigger definition
- expected MDE / duration plan
- results (decision + guardrails + diagnostics)
- interpretation and next steps

| Template field | Why it exists (what breaks if missing) |
| --- | --- |
| Hypothesis + rationale | Without it, you can’t tell what question the experiment answered or whether the result generalizes. |
| Eligibility + exposure trigger | Without it, populations drift and you can’t compare results across runs or teams. |
| Metric definitions (exact) | Without it, “conversion” means different things, and learnings don’t transfer. |
| Planned MDE + duration | Without it, teams launch underpowered tests and call them “inconclusive” without knowing why. |
| Decision + guardrail outcomes | Without it, teams optimize locally and ship hidden harm. |
| Diagnostics + next steps | Without it, negative results don’t turn into actionable iteration (the “flywheel” stalls). |

This is also where “HIPPO avoidance” becomes operational: the write-up is evidence-first, and leadership sees the same standard scorecard across teams.

## 6. Scaling & performance math

📄 From the source: GoDaddy reports “hundreds of experiments” running simultaneously and **2,000+ experiments in 2024**.

🧠 Engineering knowledge (back-of-envelope, explicitly hypothetical):

💭 Assumption / hypothetical: Suppose:

- 2,000 experiments/year \(\approx\) 167/month
- average experiment duration \(\approx\) 2 weeks
- average concurrent experiments \(\approx 167 \times 2/4 \approx 83\) (same order as “hundreds” depending on true durations and traffic)

Now consider logging load:

💭 Assumption / hypothetical:

- eligible exposures/day across products: 50 million
- each exposure event payload: 200 bytes

Daily exposure logging volume:

\[
50{,}000{,}000 \times 200 \text{ bytes} = 10{,}000{,}000{,}000 \text{ bytes} \approx 10 \text{ GB/day}
\]

That’s only exposures. Add outcome events and you quickly reach tens/hundreds of GB/day. The real bottleneck often isn’t compute, it’s **data correctness and latency**:

- late-arriving events delay decisioning
- identity joins (user across devices) create misattribution
- instrumentation differences create SRM and “ghost” effects

At 10× scale (20,000 experiments/year or much higher traffic), the scaling challenge is:

- **operational tooling** (debuggability, integrity alerts, standard templates)
- **self-serve guardrails** (MDE planning, peer review criteria)
- **multi-region** correctness (consistent assignment keys and data pipelines across regions)

📄 From the source: Part 2 says GoDaddy invested in a fully in-house platform and multi-region capabilities, which is consistent with these bottlenecks.

## 7. Design decisions & alternatives

📄 From the source: GoDaddy advocates randomization and robust statistics as the “gold standard”, while acknowledging pre/post can be useful when randomization isn’t possible.

🧠 Engineering knowledge (comparison):

| Approach | When it works | Strengths | Weaknesses |
| --- | --- | --- | --- |
| Randomized A/B | You can randomize exposure | Best causal inference, controls confounders | Requires instrumentation + traffic; can be slow for rare metrics |
| A/B/n | You have enough traffic to split among multiple variants | Faster exploration of multiple ideas | Multiple comparisons, lower power per variant |
| Multivariate | You want interaction effects between multiple changes | Efficiently learns combinations | Complex analysis and interpretation |
| Champion/Challenger | You want continuous iterative improvement | Operationally simple framing | Can bias toward incrementalism if overused |
| Pre/Post | Randomization not possible (policy/legal/infra limits) | Simple to implement | Confounded by time, campaigns, seasonality |

Staff-level “when to choose what” heuristic:

- If you can randomize, prefer A/B because it answers “did this cause the change?”
- If you cannot, pre/post should be framed as directional evidence with strong caveats and additional controls (e.g., matched cohorts).

## 8. Failure scenarios & operations

🧠 Engineering knowledge: At scale, most experimentation incidents are data-quality or instrumentation issues, not statistical ones.

| Failure | Detection | Impact | Recovery | Prevention |
| --- | --- | --- | --- | --- |
| SRM (split mismatch) | SRM check triggers (expected vs observed assignment) | Invalidates results, may bias decisions | Pause analysis, debug assignment and exposure | Deterministic hashing, consistent eligibility, automated SRM alarms |
| Missing exposure events | Drop in exposure volume, client version skew | Wrong population, misleading effect sizes | Backfill if possible, extend test, fix instrumentation | SDK instrumentation, release gating, canary checks |
| Variant leakage (users see both) | Identity graph anomalies, duplicated exposures | Dilutes effect, confuses interpretation | Enforce sticky assignment at user/account level | Strong identity keys, consistent caching, server-side assignment |
| Metric definition drift | Scorecard changes unexpectedly between runs | Non-comparable experiments | Freeze metric definitions per experiment | Central metric catalog, versioned definitions |
| Peeking / early stopping abuse | Many tests stop when “looks good” | Inflated false positives | Enforce stopping rules | Sequential testing methods or governance |
| Segment misclassification | Segment sizes differ across variants | Wrong conclusions for targeted experiments | Recompute segment features, rerun analysis | Feature pipelines with lineage, validation checks |
| Multi-region inconsistency | Different variants in different regions | Hard-to-debug mixed experiences | Unify assignment service and keys | Global config propagation and consistency checks |

📄 From the source: The series repeatedly emphasizes “setup correctly”, “data integrity”, and guardrails, which map directly onto these operational concerns.

## 9. Critical evaluation

Strengths (supported by the source’s claims):

- 📄 From the source: Strong emphasis on learning from negative outcomes, which is essential for innovation and psychological safety.
- 📄 From the source: Concrete organizational patterns (squads, templates, showcases, peer reviews) that scale beyond a single analytics team.
- 📄 From the source: Tooling that shapes behavior (metric categorization, MDE calculator, quality scoring badges), which is often more effective than policies alone.

Limitations / open questions (not answered in the available parts):

- 💭 Assumption / hypothetical: Part 4 likely covers “how to scale everywhere” with more operational detail (governance, platform architecture, multi-region correctness). It’s referenced but inaccessible, so we cannot attribute any specifics to GoDaddy.
- 🧠 Engineering knowledge: The hardest unsaid part is identity and attribution (cross-device, logged-in vs anonymous), which can dominate bias and SRM risk.
- 🧠 Engineering knowledge: High-impact experimentation also requires long-term metric frameworks (retention, cohort LTV) that are slower than short-term conversion lifts.

## 10. Interview angle (Staff / Principal)

How to present this in an interview:

- Start with the problem: pre/post confounding and slow feedback loops.
- Explain the socio-technical solution: culture + squads + templates + platform guardrails.
- Then go deep on the platform flow: assignment, exposure logging, metric joins, SRM, decision/guardrail/informative metrics.
- Finish with operational maturity: peer review, quality scoring, showcases, discoverability of experiments.

Follow-up questions (with model answers):

1. **How do you ensure randomization is stable across services?**  
   <details><summary>Answer</summary>Use deterministic hashing on a stable identifier (user/account) plus experiment key to produce a bucket. Keep assignment logic centralized (or a shared SDK) so every service computes the same mapping. Cache assignments to avoid flicker.</details>

2. **What is SRM and why do you care?**  
   <details><summary>Answer</summary>Sample ratio mismatch is when observed variant counts differ significantly from the expected split. It often indicates bugs (instrumentation, eligibility, exposure logging) that can bias results. If SRM triggers, you typically pause decisioning until you debug.</details>

3. **How do you pick decision vs guardrail metrics?**  
   <details><summary>Answer</summary>Decision metrics reflect the objective of the hypothesis and are aligned to business value. Guardrails protect critical dimensions (revenue quality, customer support load, latency, cancellations). You define guardrails up front so you don’t rationalize harm after the fact.</details>

4. **What’s the most common reason experiments end up “inconclusive”?**  
   <details><summary>Answer</summary>Underpowered tests (too small sample, too small effect) and noisy measurement (bad triggers, missing exposure events, metric definition ambiguity). That’s why planning via MDE calculators and enforcing standard triggers matters.</details>

5. **How do you stop a culture from optimizing for “winning experiments”?**  
   <details><summary>Answer</summary>Reward learning quality, not positive deltas. Share negative results, require standardized write-ups, and run showcases that celebrate insight. Tooling can also help: quality scores and templates encourage rigor over cherry-picking.</details>

Common mistakes:

- Treating an experimentation program as “just a stats problem” instead of a product + platform + culture system.
- Logging assignment but not true exposure, leading to biased populations.
- Letting teams define metrics ad hoc, making results incomparable and non-reusable.
- Ignoring SRM and other integrity signals because the p-value “looks good.”

## 11. Key insights & reusable patterns

- **Culture is an enabling constraint:** leadership sets “learning > certainty”, which makes teams willing to run bold tests.
- **Squads are a scaling unit:** experiments need cross-functional ownership, not an “analytics service desk.”
- **Templates + discoverability create compounding learning:** standardized write-ups prevent duplicated work and let insights travel.
- **Platforms should shape behavior:** forcing metric categorization and planning (MDE) nudges teams into good habits.
- **Guardrails protect trust:** integrity checks (SRM) and safety metrics prevent bad decisions that would collapse confidence.

## 12. Common misconceptions

- “A/B testing is only for UI tweaks.”  
  🧠 Engineering knowledge: The same platform supports onboarding flows, ranking strategies, and larger product bets, as long as exposure and metrics are definable.

- “If it’s statistically significant, we should ship.”  
  🧠 Engineering knowledge: You still need practical significance, guardrail safety, and an integrity check that the experiment was run correctly.

- “Negative experiments are failures.”  
  📄 From the source: GoDaddy emphasizes statistically significant losses can be valuable, and that teams learn from unexpected outcomes.

## 13. Revision cheat sheet

- **Goal:** isolate causal impact and compound learning.
- **Core pipeline:** config → deterministic assignment → exposure logging → event join → aggregates → guardrails (SRM) → decision.
- **Metric types:** decision (optimize), guardrail (do no harm), informative (diagnose).
- **Planning:** pick MDE + duration; avoid underpowered tests.
- **Quality signals:** SRM, missing exposure, leakage, metric drift.
- **Org patterns:** squads, templates, showcases, shared language (OKRs/OSTs).

## 14. Self-test questions

1. Why does randomization help control for seasonality in Part 1’s domain transfer example?  
   <details><summary>Answer</summary>Because both control and treatment run concurrently, so seasonality affects both groups similarly. The difference between groups isolates the change effect.</details>

2. What’s the difference between logging assignment and logging exposure, and why does it matter?  
   <details><summary>Answer</summary>Assignment is what the system intended; exposure is what the user actually saw. If many assigned users never see the variant (or exposure is biased), effect estimates can be diluted or biased.</details>

3. Give one plausible cause of SRM besides “hashing is wrong.”  
   <details><summary>Answer</summary>Biased exposure logging (e.g., a client version fails to send exposure), eligibility filters applied after assignment differently per variant, or bots filtered differently.</details>

4. Why does A/B/n typically require more traffic than A/B for the same sensitivity?  
   <details><summary>Answer</summary>Because traffic is split among more variants, reducing sample size per variant and increasing uncertainty unless overall traffic increases or MDE is larger.</details>

5. Why might a team adopt a rule like “quantity first, then quality,” as described in Part 2?  
   <details><summary>Answer</summary>To build organizational muscle and normalize experimentation. Once teams are running tests routinely, lightweight governance and tooling can raise rigor without blocking adoption.</details>

6. In Part 3, what is the purpose of guardrails during controlled rollouts?  
   <details><summary>Answer</summary>To de-risk bold changes by monitoring safety metrics (conversion, customer success signals, etc.) so you can stop or mitigate harm while still learning.</details>

7. Why do standardized templates increase the ROI of experiments?  
   <details><summary>Answer</summary>They make outcomes comparable, searchable, and reusable across teams, reducing duplicated work and letting insights compound.</details>

## ✅ Source coverage map

| Source section / point | What it says (1 line) | Where covered in this note |
| --- | --- | --- |
| **Part 1 — How A/B Testing Transformed Product Development at GoDaddy** |  |  |
| Editor’s note | First in a four-part series; links to parts 2–4 | 📰 Part 1 intro; Access notes |
| A/B wasn’t central | Used feedback/priorities/judgment, wanted to be more data-driven | 📰 Part 1 |
| Culture of experimentation | Hundreds of experiments across touchpoints; A/B is central framework | 📰 Part 1; TL;DR; §3 |
| What’s A/B testing? | Random assignment control vs variants; metrics comparison | 📰 Part 1; §1 Randomization |
| RCE and statistical significance | A/B is an RCE; analyzed with stats for significance | 📰 Part 1; §5 Statistical decisioning |
| RCE types list | A/B, A/B/n, multivariate, champion/challenger | 📰 Part 1; Keywords; §7 |
| Pre/Post mention | Useful but susceptible to seasonality, etc. | 📰 Part 1; §7 |
| Domain transfer redesign | Pre/post couldn’t isolate causality due to external factors | 📰 Part 1; §2; §1 Randomization |
| A/B benefits list | Controls external factors, boosts confidence, prioritizes impact | 📰 Part 1; §2 |
| Losses are valuable | Statistically significant losses can be valuable | 📰 Part 1; Common misconceptions |
| Auctions bidding flow iteration | Losing iteration led to surveys/session recordings, brainstorm, improved winner | 📰 Part 1 |
| Customer empathy toolkit | A/B plus surveys/session recordings to understand what/why | 📰 Part 1; §5 Templates (learning) |
| Power of velocity | Velocity vs speed; learning compounds | 📰 Part 1; §2 |
| CEO Aman quote | Healthy culture balances positive/negative/inconclusive; all wins means too safe | 📰 Part 1; §11; §10 mistakes/answers |
| Collaboration catalyst | Experiments unify cross-functional work from start to sharing | 📰 Part 1; §3; §10 |
| Gold standard questions | Confidence, incremental value, causality | 📰 Part 1; TL;DR; §5 Statistical decisioning |
| HIPPO culture | Move from opinion-driven to evidence-based decisions | 📰 Part 1; Keywords; §5 Templates |
| **Part 2 — How A/B Testing Brings Teams Together at GoDaddy** |  |  |
| Scale statement | Record-breaking 2,000+ experiments in 2024 | 📰 Part 2; TL;DR; §6 |
| Better teamwork | Experiments changed how teams work together | 📰 Part 2; TL;DR |
| Shift in mindset | Leadership commits to learning > certainty, treat initiatives as hypotheses | 📰 Part 2; §3; §11 |
| CTO quote | “Experiment our way into that” | 📰 Part 2 |
| Post-test questions | What learned, hypothesis, what next | 📰 Part 2 |
| Psychological safety | Celebrate insight; avoid win/loss framing | 📰 Part 2 |
| Squad model origin | Experiments can originate anywhere; squads form/disband | 📰 Part 2; Keywords |
| Squad roles list | PM, designer, engineer, analyst, stakeholders | 📰 Part 2 |
| Shared language | Acronyms like iGCR; alignment on definitions and conclusiveness | 📰 Part 2; Keywords |
| Scaling with systems: culture | Showcases, training/playbooks, shared stories | 📰 Part 2; §11 |
| Dr. Dan videos | Daniel Hedblom videos for experimentation learning | 📰 Part 2 |
| Scaling with systems: alignment | Shared tools/metrics; tied to OKRs/OSTs; standardized reporting | 📰 Part 2; Keywords; §5 Templates |
| Scaling with systems: execution | Hivemind platform: setup, randomization, integrity, real-time results | 📰 Part 2; Keywords; §3; §5 |
| MDE calculator guardrail | MDE calculator estimates sample size/duration | 📰 Part 2; §1 MDE |
| Challenge: inconsistent collaboration | Isolated learnings caused duplication; created operating mechanisms | 📰 Part 2; §2; §11 |
| Challenge: speed vs quality | Quantity first then quality; peer reviews; criteria; mix of tests | 📰 Part 2; §8; §10 |
| 2024 controlled experiments | Over 2,000 controlled experiments across products | 📰 Part 2; §6 |
| CEO since 2019 | Aman Bhutani CEO since 2019, championed experimentation | 📰 Part 2 |
| $1.6B revenue growth | Contributed to $1.6B in revenue growth since 2019 | 📰 Part 2; TL;DR |
| 11 showcases | Hosted 11 company-wide showcases | 📰 Part 2; TL;DR |
| Investments list | In-house platform, multi-region, complex designs, post-rollout analysis, quality scoring | 📰 Part 2; §6; §8 |
| **Part 3 — How A/B Testing Fuels Innovation at GoDaddy** |  |  |
| Innovation is iterative | “Test by test” framing | 📰 Part 3 intro |
| Innovation challenges | Fear of failure, long cycles, safe bets | 📰 Part 3 |
| Zone to Win model | Four zones; incubation vs productivity implications | 📰 Part 3; Keywords |
| Culture shift bullets | Unexpected outcomes to insights, rapid iteration, safe environment | 📰 Part 3; §11 |
| Airo description | Airo helps go from idea to online quickly; learning sandbox | 📰 Part 3 |
| WordPress propensity experiment | Offer WordPress path drove 35% lift in Managed WordPress conversions for segment | 📰 Part 3; TL;DR; running example §4 |
| GenAI domain search | LLM + vector DB of hundreds of millions of names; relevancy + diversity | 📰 Part 3; Keywords |
| Venture Forward 2024 | 44% of microbusinesses believe GenAI helps them compete | 📰 Part 3; TL;DR |
| Personalized GenAI experiment | ~17.8% more domains purchased vs baseline segment | 📰 Part 3; TL;DR |
| Payable Domains | Pay link for payments without website; shareable via text/QR/social | 📰 Part 3 |
| Live preview experiment | Live preview drove 5% activation increase | 📰 Part 3; TL;DR |
| Safety breeds courage | Guardrails for controlled rollouts to de-risk | 📰 Part 3; §5 Guardrails |
| Leadership quote | “Evidence beats opinion, every time” | 📰 Part 3 |
| Hivemind standardizes | Configuration/randomization/analysis standardized | 📰 Part 3; §3; §5 |
| Metric categorization table | Decision vs Guardrail vs Informative required | 📰 Part 3; §1 Metrics |
| Discoverability | Access ongoing experiments for setup/insights | 📰 Part 3; §5 Templates |
| Bronze–Platinum badges | Gamified quality scoring system | 📰 Part 3; Keywords; §5 Templates |
| Flywheel loop | Each experiment feeds next; compounding learning | 📰 Part 3; §11 |
| Part 4 teaser | Final article about scaling everywhere | 📰 Part 3 close; Access notes |

## References

- GoDaddy (Part 1): [How A/B Testing Transformed Product Development at GoDaddy](https://www.godaddy.com/resources/news/how-a-b-testing-transformed-product-development-at-godaddy)
- GoDaddy (Part 2): [How A/B Testing Brings Teams Together at GoDaddy](https://www.godaddy.com/resources/news/how-a-b-testing-brings-teams-together-at-godaddy)
- GoDaddy (Part 3): [How A/B Testing Fuels Innovation at GoDaddy](https://www.godaddy.com/resources/news/how-a-b-testing-fuels-innovation-at-godaddy)
