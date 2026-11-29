# Rethinking Zomato Search (Parts 1 & 2) — Explained

> **Source:** [Rethinking Zomato Search (Part One)](https://www.zomato.com/blog/rethinking-zomato-search-pt-1/) · Zomato · May 31, 2022  
> **Source:** [Rethinking Zomato Search (Part Two)](https://www.zomato.com/blog/rethinking-zomato-search-pt-2/) · Zomato · June 8, 2022  
> **Related sources used:**  
> - [XGBoost Learning to Rank docs](https://xgboost.readthedocs.io/en/latest/tutorials/learning_to_rank.html) (pairwise / LambdaRank / LambdaMART objectives)  
> - [LightGBM LambdaRank docs](https://lightgbm.readthedocs.io/en/latest/Advanced-Topics.html#lambdarank) (LambdaRank objective + groups)  
> - [Levenshtein (1965/1966) edit distance origin](https://www.mathnet.ru/php/archive.phtml?jrnid=dan&option_lang=eng&paperid=31411&wshow=paper)  
> - [Siamese networks (Bromley et al., 1993)](https://proceedings.neurips.cc/paper_files/paper/1993/file/288cc0ff022877bd3df94bc9360b9c5d-Paper.pdf)  
> - [Android `SpeechRecognizer` API docs](https://developer.android.com/reference/android/speech/SpeechRecognizer)  
> - [Apple `SFSpeechRecognizer` docs](https://developer.apple.com/documentation/Speech/SFSpeechRecognizer)  
> **Access notes:** Both Zomato posts were fully accessible via WebFetch.  
> **Reading time:** ~45 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

Zomato’s engineering/product teams (the posts are written by **Himanshu Shukla** with collaborators credited at the end) explain how they upgraded Zomato’s **search experience** for “infinite inputs” — typos, slang, multiple languages, regional dish names, and even voice — while still serving **millions of search queries daily**.

The core theme across both parts is: **make user intent explicit early**, and **normalize messy queries into something the search engine can reliably retrieve and rank**.

1. **They first tackled “what kind of search is this?” with Delivery vs Dining autosuggest tabs.**  
   In the search box’s autosuggest [the dropdown you see while typing], Zomato added a one-switch tab so users can tell the system if they’re looking for **Delivery** or **Dining** results. This matters because the “best” result can change with intent (they give the example that your favorite biryani outlet may differ between delivery and dine-in).  
   - They made autosuggest more contextual by **removing noise**: for delivery searches they removed dining-only places and places **outside the delivery radius**.  
   - They also filtered using delivery/dine-out “flags” [boolean attributes on restaurants], making suggestions faster and more relevant.

2. **They replaced brittle ranking rules with an ML “Learn to Rank (LTR)” model.**  
   Their earlier ranking logic had region-specific rules that didn’t generalize well. They wanted better relevance and better “net conversion” [more searches leading to orders].  
   - The LTR model uses features like **regional popularity** (city and location level), historical ordering patterns, keyword match, and user preferences.  
   - They framed training as **pairwise classification** [learn “A should rank above B” for the same query] and used “customer dropout factor” [a behavior signal like “user abandoned without ordering”] to set relevance labels.  
   - They describe using a **gradient-boosting-based** methodology.

3. **They built autocorrect for misspellings like “barger → burger”.**  
   The goal wasn’t just to fix “zero results”, but also to improve relevance when the query was misspelled. They separate spelling errors into two types:  
   - **Phonetic mistakes** [sounds similar] and they used a custom **edit distance** [string distance] with special weights for phonetically similar characters (example mentioned: “ee” and “i”).  
   - **Keyboard-adjacent typos** [fat-finger errors], built by sampling common adjacency mistakes.  
   They also mention using a **Siamese network** [a neural network architecture for similarity] to measure similarity between dish names.  
   Finally, they describe the UI safety valve: when confidence is high, they rewrite and show **“Search instead for …”** to let the user revert; when confidence is low, they keep original results but suggest **“did you mean …”**.

4. **In Part Two, they added voice search to reduce typing friction and be more inclusive.**  
   They position this as following a broader trend: people shifting from text to voice for search, and they note that **Indians use voice search about twice as much as the rest of the world** (they cite Google sources).  
   Their implementation is a pipeline:  
   - **ASR (automatic speech recognition)** [speech-to-text] transcribes audio into text (they say Google on Android and the iOS speech framework on Apple devices).  
   - Their in-house **NLU (natural language understanding)** tries to extract **intent** and **entities** [what the user wants and what objects they mentioned].  
   - The regular search engine executes on those extracted keywords and returns results “in a fraction of a second.”

5. **They started “natural language search”: turning everyday phrasing into searchable queries.**  
   They want users to be able to type/speak like a human (“Pizza outlets near me”, “XYZ ka burger”, “Chai and samosa”) while the backend transforms it into structured search queries.  
   - They built a model to classify common patterns like **dish+dish** (“chai and samosa”) vs **dish+restaurant** (“chai from XYZ”).  
   - They list initial supported templates: restaurant+dish, dish+dish, restaurant+near-me, dish+near-me.  
   They explicitly acknowledge there will still be cases where intent can’t be inferred reliably.

6. **They fixed “regional dish name mismatch” with dish aliases and merging.**  
   The old experience was broken when the menu used a regional name but users searched for the global name (example: **Upit** vs **Upma**, **Payasa** vs **Kheer**). Their approach:  
   - Build a repository mapping regional names to global counterparts.  
   - “Merge” them so searching either name returns restaurants serving either version (they also show the alias in the UI, with the global name in brackets).

They close both posts with the same claim: these features made it easier to find dishes/restaurants/cuisines and **improved overall search → order conversion** (they don’t publish exact percentage numbers), and they emphasize this is an iterative journey rather than a one-off change.

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| Zomato | A food discovery and hyperlocal delivery platform; the system whose search experience the posts describe. |
| Rethinking Zomato Search (Part One/Two) | A 2-part Zomato engineering blog series describing search UX + ranking + query-understanding upgrades. |
| Hyperlocal delivery | Deliveries constrained to a nearby service area, so location heavily influences results. |
| Search pipeline | The typical stages from user input → query understanding → retrieval → ranking → filtering → UI. |
| Autosuggest | The dropdown suggestions shown while a user types in the search box. |
| Intent | What the user is trying to do (e.g., delivery vs dining), not just the literal words typed. |
| Delivery vs Dining | Two different search contexts in Zomato; the same query can imply different “best” results. |
| Delivery radius | A distance/serviceability constraint used to filter out restaurants too far to deliver. |
| Delivery/dine-out flags | Boolean attributes indicating whether a restaurant supports delivery and/or dine-out. |
| Noise (in search) | Irrelevant candidates/suggestions that distract from the user’s intended result set. |
| Learn to Rank (LTR) | An ML approach that learns how to order results for a query/context instead of using hand-written rules. |
| ML (machine learning) | Models trained from data (clicks/orders/etc.) to predict relevance or preferences. |
| Popularity signals | Behavioral signals like clicks/taps/conversions, often computed per region or cohort. |
| Conversion / search-to-order conversion | The rate at which searches lead to orders; a primary business metric mentioned by Zomato. |
| Pairwise classification | Training that compares pairs of results for the same query to learn which should rank higher. |
| Dropout factor | A user-behavior label/signal reflecting abandonment or failure to convert, used to define relevance. |
| Gradient boosting | A family of models (often decision-tree ensembles) commonly used for ranking/tabular features. |
| Gradient Boosted Decision Trees (GBDT) | The typical concrete model class behind “gradient boosting based model” in ranking systems. |
| XGBoost | A popular gradient-boosted tree library that supports ranking objectives (used as related background). |
| LightGBM | Another gradient-boosted tree library; supports LambdaRank-style ranking objectives (related background). |
| LambdaRank / LambdaMART | Pairwise/listwise ranking objectives for LTR that optimize ranking metrics more directly than regression. |
| Regional popularity (Delhi-NCR, Pune, etc.) | Popularity computed at city/location granularity; used as a ranking feature. |
| Autocorrect | A feature that proposes or applies spelling corrections for misspelled queries. |
| Misspelling types (phonetic vs keyboard) | Two error classes: sound-alike spellings vs adjacent-key typos. |
| Edit distance | A metric for “how many edits” convert one string to another; used to generate correction candidates. |
| Levenshtein distance | A classic edit-distance formulation; referenced as background for edit distance. |
| Weighted edit distance | Edit distance where some substitutions are cheaper (e.g., “ee” ↔ “i”) to reflect phonetic similarity. |
| Siamese network | A neural network architecture used to learn similarity between two inputs (here, dish-name similarity). |
| Similarity (dish similarity) | A learned or computed score indicating two dish names likely refer to the same/related thing. |
| Voice search | Searching by speaking, where audio is transcribed to text before search executes. |
| ASR (automatic speech recognition) | Speech-to-text transcription step used in voice search. |
| Android `SpeechRecognizer` | Android API used for voice transcription in the note’s explanation (platform detail). |
| Apple `SFSpeechRecognizer` | iOS speech recognition API mentioned as the Apple-side equivalent. |
| NLU (natural language understanding) | The component that extracts intent/entities from text, especially for voice and NL queries. |
| Entity | A structured object extracted from text (dish name, restaurant name, “near me” constraint, etc.). |
| Natural language search | Letting users type/speak full phrases and mapping them to structured search queries/templates. |
| Template classification | Predicting which query pattern applies (dish+dish vs dish+restaurant vs near-me variants). |
| Near me | A geo-intent phrase that translates into location constraints (radius/serviceability). |
| Dish aliases (Upit/Upma, Payasa/Kheer) | A mapping between regional dish names and global/canonical names to avoid “missing” results. |
| Repository (alias repository) | A curated mapping store of dish names to their regional/global counterparts. |
| Merging (aliases) | Treating alias names as equivalent so searching either name returns results for both. |
| Query rewrite | Changing the user’s raw query (correction/expansion) before retrieval and ranking. |
| Candidate retrieval | Fetching an initial set of potentially matching restaurants/dishes before applying expensive ranking. |
| Ranking | Ordering retrieved candidates by predicted relevance and business goals. |
| Post-processing | Work after retrieval/ranking (e.g., permission checks, business filters), before returning results. |
| Feature flags | Runtime toggles used to roll out/rollback risky changes like rewrites or new rankers safely. |
| Observability | Metrics/logs/traces to understand how rewrites, ranking, and intent detection affect latency and quality. |

## TL;DR (5 bullets max)

- **📄 Zomato added multiple “query understanding” layers** (intent-aware autosuggest, autocorrect, natural-language query parsing, dish aliases) so the search engine sees a *cleaner, more structured query* earlier.
- **📄 Ranking moved from brittle rules to “Learn to Rank” (LTR)** using regional popularity + match features, framed as a **pairwise classification** problem using user drop-off signals.
- **🧠 The real win is latency + relevance together**: doing the *right* normalization/intent filtering *before* ranking cuts candidate-set noise and makes the ranker’s job easier.
- **🧠 These features form a typical modern marketplace search stack**: intent detection → query rewrite/expansion → candidate retrieval → ML ranking → post-processing (availability, distance, delivery radius).
- **💭 Biggest risk is “helpful” rewrites causing regressions** (wrong autocorrect, wrong alias merge, wrong delivery/dining intent), so you need guardrails + online monitoring and rapid rollback.

## 1. Prerequisites — concepts you need first

- **Search pipeline (candidate generation vs ranking)**: large systems first fetch a *reasonable* candidate set quickly (e.g., keyword match, inverted index), then spend extra compute on *ranking* those candidates well.
- **Intent**: what the user means (delivery vs dining, dish vs restaurant), not just the words typed.
- **Auto-suggest**: the dropdown while typing; often powered by query logs and entity indices, and it strongly shapes what users click.
- **Learn-to-Rank (LTR)**: ML models trained specifically to order results (restaurants/dishes/etc.) for a query.
- **Pairwise ranking loss**: instead of predicting a “score” directly, training compares pairs of items for the same query and learns which should rank higher. (This is used by LambdaRank/LambdaMART-style approaches in tools like XGBoost/LightGBM.)
- **Edit distance**: a measure of “how many edits to change one string into another” (insert/delete/substitute). Levenshtein’s classic formulation comes from coding theory (1965/1966).
- **Siamese network**: two identical networks with shared weights trained to judge similarity between two inputs (Bromley et al., 1993). Often used to learn embeddings for “are these two things the same?”.
- **ASR (automatic speech recognition)**: turning audio into text. Android exposes this via `SpeechRecognizer`; iOS via `SFSpeechRecognizer`.
- **NLU (natural language understanding)**: mapping raw text into structured pieces: **intent** (“find restaurant”), **entities** (“pizza”, “near me”), and **constraints** (“delivery”).

## 2. The problem

- **📄 From Part 1:** Search has “infinite inputs” (misspellings, slang, multiple languages, new dishes/restaurants) and is used at massive scale (“millions of search queries daily”).
- **📄 From Part 1:** The same keyword can mean different things depending on **Delivery vs Dining** intent (your favorite “biryani outlet” can differ).
- **📄 From Part 1:** A universal rules-based ranker didn’t work well across all regions/contexts, motivating ML ranking.
- **📄 From Part 1:** Typos and phonetic spellings (“barger”) can lead to bad/empty results.
- **📄 From Part 2:** Voice input and “everyday language” queries (“pizza outlets near me”, “chai and samosa”) don’t map cleanly to keyword search.
- **📄 From Part 2:** Regional dish names (“Upit”) vs global names (“Upma”) break discoverability if treated as separate strings.

Non-functional requirements (implied by the product context):

- **🧠 Latency**: results and autosuggest must feel instant (usually \(<100–300ms\) backend budget for interactive typing).
- **🧠 Reliability**: rewrite/rank changes must not tank conversion; must be measurable, debuggable, and rollbackable.
- **🧠 Geographic heterogeneity**: popularity, language, and dish naming differ by city/region, so models/features must handle locality.

## 3. The solution at a glance

At a high level, Zomato layered **intent-aware query understanding** and **ML ranking** on top of its existing search.

```mermaid
flowchart LR
  U["User input, text or voice"] --> I["Intent signals<br/>delivery vs dining, locale, history"]
  U --> Q["Query understanding"]
  I --> Q

  Q --> AS["Autosuggest<br/>(entities + tabs)"]
  Q --> RW["Query rewrite/expansion<br/>autocorrect, aliases, NL parse"]
  RW --> RET["Candidate retrieval<br/>keyword/entity index"]
  RET --> RANK["ML ranker (LTR)<br/>regional popularity + match + preferences"]
  RANK --> FILT["Business filters<br/>delivery radius, open now, flags"]
  FILT --> RES["Ranked results UI"]
```

One-paragraph view:

- **📄 From Part 1:** Early in the journey (autosuggest), they capture **Delivery vs Dining** intent and filter out irrelevant candidates.  
- **📄 From Part 1:** They apply an ML **Learn-to-Rank** model to sort results using region-aware popularity + match features.  
- **📄 From Part 1 & 2:** They improve query understanding with autocorrect, voice-to-text + NLU, natural-language parsing, and dish aliases so “what the user meant” matches “what the engine retrieves”.

## 4. How it works — step by step

### Running example (used throughout)

User is in Pune, wants delivery, and either:

- types: **`barger near me`**, or
- says: **“burger near me”** (voice),

and expects to see deliverable burger options nearby.

### Step-by-step flow (end-to-end)

1. **Input captured**
   - **📄 From Part 2:** If voice: Android uses Google-powered transcription, iOS uses Apple speech framework, yielding text.
   - **🧠 Engineering knowledge:** Both platforms typically return *n-best hypotheses* + confidences; your UI/logic may pick the top or fuse.
2. **Intent inference (Delivery vs Dining)**
   - **📄 From Part 1:** Autosuggest has a one-switch tab for delivery vs dining; this captures intent early and removes noise.
3. **Autosuggest generation**
   - **📄 From Part 1:** Suggestions are filtered by delivery/dine-out flags and delivery radius (for delivery intent).
4. **Query understanding / rewriting**
   - **📄 From Part 1:** Autocorrect: recognize likely misspellings, show corrected query (“burger”), but preserve a way to search the original.
   - **📄 From Part 2:** Natural Language Search: detect patterns like dish+dish, dish+restaurant, and “near me”.
   - **📄 From Part 2:** Dish aliases: map regional names (“Upit”) to global counterparts (“Upma”) by repository + merging.
5. **Candidate retrieval**
   - **🧠 Engineering knowledge:** Usually an inverted index retrieves candidate entities (restaurants/dishes/cuisines) matching the rewritten query and constraints.
6. **Ranking**
   - **📄 From Part 1:** Learn-to-Rank ranks results based on popularity signals + keyword match + preferences at city/location level.
7. **Post-filters**
   - **📄 From Part 1:** For delivery: filter out far-away/out-of-radius options; for dining: different constraints apply.
8. **Results rendered**
   - The UI may still show “Did you mean …” or “Search instead for …” based on confidence thresholds.

### Sequence diagram (interactive search)

```mermaid
sequenceDiagram
  participant U as User
  participant APP as Zomato app
  participant ASR as ASR service
  participant NLU as Query understanding
  participant IDX as Search index
  participant LTR as Ranker

  U->>APP: Speak or type query
  opt voice
    APP->>ASR: audio
    ASR-->>APP: transcript text
  end
  APP->>NLU: text + context (delivery/dining, location)
  NLU-->>APP: rewrites, entities, intent, headers
  APP->>IDX: retrieve candidates (rewritten query)
  IDX-->>APP: candidate list
  APP->>LTR: features + candidates
  LTR-->>APP: ranked candidates
  APP-->>U: autosuggest + ranked results
```

## 5. Deep dive — internals

This section expands each feature, explicitly marking which post introduced it.

### 5.1 Auto-suggest tabs: Delivery vs Dining (Part 1)

- **📄 From Part 1:** They introduced “one-switch tabs” in autosuggest so users can quickly pick delivery vs dining.
- **📄 From Part 1:** They filtered autosuggest and results based on:
  - delivery/dine-out flags
  - out-of-delivery-radius elimination for delivery intent

**Why this matters (beyond UI):**

- **🧠 Engineering knowledge:** Intent is a *high-value conditioning feature* for everything downstream:
  - different candidate pools (deliverable restaurants vs dine-in places)
  - different ranking objectives (fast delivery vs ambiance)
  - different filters (delivery radius, surge/serviceability)

**Implementation sketch (typical):**

- **🧠** Maintain separate indices or separate filterable fields for delivery and dining.
- **🧠** For autosuggest, precompute popular entities by region and intent to keep typing latency low.

### 5.2 Learn-to-Rank (LTR) via gradient boosting + pairwise training (Part 1)

- **📄 From Part 1:** They used an LTR model to rank based on “past popularity (clicks, taps, conversion etc.) at a regional level”.
- **📄 From Part 1:** Features include:
  - historical ordering patterns
  - popularity information (city + location)
  - keyword match
  - preferences
- **📄 From Part 1:** They “formulated the problem statement as a pairwise classification” and set relevance based on “customer’s dropout factor”.

**What “pairwise classification” usually means:**

- **🧠 Engineering knowledge:** For each query (or query+context), you construct item pairs \((i, j)\) where user behavior implies \(i\) should rank above \(j\).  
  Examples of signals:
  - ordered \(i\) after viewing results, but ignored \(j\)
  - clicked \(i\) but bounced quickly on \(j\)
  - added \(i\) to cart, etc.

**Worked toy example (pairwise labels):**

- **💭 Assumption / hypothetical:** For query “burger” in Pune delivery, user sees 4 restaurants \(A,B,C,D\). They click \(B\) then place order at \(B\). They also scroll past \(A\) and \(C\), and abandon before reaching \(D\).
- Construct preferences like:
  - \(B \succ A\), \(B \succ C\), \(B \succ D\) (winner beats non-winners)
  - optionally, \(A \succ D\) if position/view implies \(A\) was considered and \(D\) wasn’t

**Why gradient boosted trees are common here:**

- **🧠** They handle heterogeneous tabular features well, are fast at inference, and support monotonic constraints / feature interactions.
- **📄** Zomato says their model follows a “gradient boosting based model” methodology.
- **🧠** In practice, libraries implement ranking objectives:
  - XGBoost provides `rank:pairwise`, `rank:ndcg`, `rank:map` (LambdaRank/LambdaMART family).
  - LightGBM provides `lambdarank` with query groups.

**Click/dropout bias caveat (important in production):**

- **🧠 Engineering knowledge:** Logged clicks/conversions are biased by current ranking (position bias). Modern LTR setups often:
  - run randomization buckets (swap/top-k shuffles)
  - apply inverse propensity weighting
  - use counterfactual estimators
- **💭** Zomato didn’t describe their debiasing method; assume they at least rely on experimentation and guardrails.

### 5.3 Autocorrect: phonetic + keyboard typos, plus Siamese similarity (Part 1)

- **📄 From Part 1:** They handle two main misspelling types:
  - **phonetic** (“Paniir” → “Paneer”)
  - **keyboard adjacency** (“Pixxa” → “Pizza”)
- **📄 From Part 1:** They designed a custom edit distance with special weights for phonetically similar characters (e.g., “ee” and “i”).
- **📄 From Part 1:** They reference using a Siamese network to measure similarity between dishes.
- **📄 From Part 1:** UI behavior depends on confidence:
  - **high confidence**: autocorrect query, but allow “Search instead for …”
  - **low confidence**: show original results, plus “Did you mean …”

**How weighted edit distance fits:**

- **🧠 Engineering knowledge:** Standard Levenshtein distance counts all edits equally. Weighted distance changes the cost function, e.g.:
  - substitute \(i \leftrightarrow ee\) cost 0.2 (phonetic equivalence)
  - substitute \(x \leftrightarrow z\) cost 0.7
  - insert/delete cost 1.0

**Where the Siamese network typically helps:**

- **🧠** You can learn embeddings for dish names (and maybe transliterations) so that near-homophones cluster in embedding space.
- **🧠** A common pattern is:
  - generate top-k correction candidates using edit-distance + lexicon
  - rerank candidates with an embedding similarity model
- **💭** Zomato’s exact architecture isn’t given; treat this as a plausible integration.

**Operational guardrails you usually need:**

- **🧠** Brand names and restaurant names are high-risk to autocorrect (“barbeque nation” vs “barbecue”).
- **🧠** Make autocorrect reversible and observable: log the rewrite + confidence; alert on shifts in rewrite rate.

### 5.4 Voice search: ASR + in-house NLU + existing search (Part 2)

- **📄 From Part 2:** Voice search flow:
  1. ASR converts voice to text (Google on Android, Speech framework on iOS)
  2. In-house NLU identifies intent and entities
  3. Search engine fetches results quickly
  4. Integrates with existing text search

**Why “voice search” is not just “text search with audio”:**

- **🧠 Engineering knowledge:** Voice transcripts have special error modes:
  - homophones (“chai” vs “shy”)
  - code-mixed language (Hindi+English)
  - punctuation/word boundaries missing
  - background noise and partial utterances

**API reality check (what platforms do):**

- **🧠** Android `SpeechRecognizer` often streams audio to remote servers and is not meant for continuous recognition; apps must manage permissions and lifecycle (`destroy()`).
- **🧠** Apple `SFSpeechRecognizer` enforces practical limits (e.g., tasks longer than ~1 minute are stopped) and requires explicit user authorization.

### 5.5 Natural language search: phrase patterns → structured query (Part 2)

- **📄 From Part 2:** They built a model to predict if a sentence is:
  - dish+dish (“chai and samosa”)
  - dish+restaurant (“chai from XYZ”)
  - plus “near me” variants

**How this typically works internally:**

- **🧠 Engineering knowledge:** You can treat this as a joint problem:
  - **intent classification**: which template(s) apply
  - **entity extraction**: map spans to dish/restaurant entities
  - **normalization**: canonicalize “near me” to a geo constraint, “XYZ” to an entity ID

**Worked toy example (NL parsing):**

- Input: “pizza outlets near me”  
  - intent: `dish_near_me`
  - entity: `dish=pizza`
  - constraint: `radius=delivery_radius(location)`
  - rewritten retrieval query: “pizza” + geo filter

**Limits (explicitly stated):**

- **📄 From Part 2:** They note there will still be cases where they can’t gauge intent for some natural-language searches.

### 5.6 Dish aliases: regional ↔ global name repository + merging (Part 2)

- **📄 From Part 2:** They created a repository mapping regional names to global counterparts (Upit ↔ Upma; Payasa ↔ Kheer) and “merged these dishes” so either query returns both.

**Two ways to implement “merging” (important nuance):**

- **🧠 Engineering knowledge:**
  1. **Query expansion**: if user searches “Upit”, expand to (“Upit” OR “Upma”).  
     - Pros: reversible, less risky; Cons: ranking may still split.
  2. **Canonical entity mapping**: both names map to a single dish entity ID.  
     - Pros: consistent stats and ranking; Cons: risky if two dishes are not true synonyms.

- **💭** Zomato’s phrase “merged these dishes” suggests (2), but they don’t provide schema details.

## 6. Scaling & performance math

Zomato only says “millions of search queries daily”, so the numbers below are **hypothetical** to illustrate scaling.

- **💭 Assumption:** 20 million searches/day  
  Average QPS \(= \frac{20,000,000}{86,400} \approx 231\) QPS  
- **💭 Assumption:** peak is 10× average → \(\approx 2,300\) QPS at peak

Where the latency budget goes (typical):

- **🧠 Query understanding** (autocorrect, NL template classification): ~1–10ms if lightweight models / cached lexicons
- **🧠 Retrieval** (inverted index / entity index): ~5–30ms
- **🧠 LTR scoring** (GBDT): often ~1–10ms for \(O(10^2)\) trees over \(O(10^2–10^3)\) candidates, depending on implementation and features
- **🧠 Post-filtering + assembly**: ~1–10ms

The real bottleneck is usually:

- **🧠 Candidate set size**: too many candidates → LTR becomes expensive, and relevance suffers.
- **🧠 Feature computation**: joining online features (availability, distance, personalization) can dominate if it hits multiple stores.

How the described features help:

- **📄 Intent-aware filtering (Part 1)** shrinks the candidate set early (delivery radius, flags).
- **📄 Autocorrect + aliases (Parts 1/2)** reduces “no result” cases and improves retrieval recall, so ranking works on better candidates.

## 7. Design decisions & alternatives

### LTR model choice

- **📄** Zomato uses gradient-boosting-based LTR, pairwise framed.
- **🧠 Alternative:** deep neural rankers (e.g., two-tower retrieval + cross-encoder rerank)
  - **Pros:** better semantic matching, multilingual robustness
  - **Cons:** higher latency/cost, harder debugging, requires embedding infra

### Autocorrect strategy

- **📄** Hybrid: custom (phonetic + keyboard) signals + Siamese similarity.
- **🧠 Alternative:** pure language-model spell correction
  - **Pros:** handles unseen words better
  - **Cons:** can hallucinate, needs careful constraints for brand/menu entities

### Dish alias handling

- **📄** Repository + merging.
- **🧠 Alternative:** learn aliases from click logs via embedding similarity + human review pipeline.

## 8. Failure scenarios & operations

| Failure | Detection | User impact | Recovery | Prevention |
|---|---|---|---|---|
| **Autocorrect false positive** (“barger” was intentional brand) | spike in “Search instead for …” clicks, drop in conversion for rewritten queries | wrong results, frustration | rollback rewrite rule/model; lower confidence threshold | entity whitelist/blacklist, per-entity rewrite policies |
| **Wrong delivery/dining intent** | higher bounce rate after switching tabs, offline intent eval | irrelevant candidates | default to neutral + let user switch; retrain intent model | explicit UI affordance, strong priors from user state |
| **Voice ASR errors** | ASR confidence distribution shift; complaint metrics | wrong transcript → wrong results | offer transcript edit; fallback to text search | locale-specific models, per-language monitoring |
| **NL template misclassification** (“chai and samosa” parsed as restaurant+dish) | label drift in annotated set; online A/B regressions | irrelevant results | partial rollouts + canary | incremental templates, human-in-the-loop expansion |
| **Alias merge too aggressive** (two dishes not true synonyms) | increase in “not what I wanted” signals | noisy results | split mapping; add exceptions | require human review, store region-specific mappings |

Operational basics that matter for these features:

- **🧠 Feature flags everywhere**: each rewrite feature should be toggleable independently.
- **🧠 Observability**: log (query, rewrites, confidence, final candidates, top ranks) in privacy-safe form; track rewrite rate, zero-results rate, CTR, conversion.

## 9. Critical evaluation

- **Strengths**
  - **📄** Addresses multiple real-world query failure modes (typos, voice, aliases, NL phrases).
  - **🧠** Intent-aware filtering is a high-leverage change: improves both relevance and performance.
  - **🧠** Pairwise LTR aligns with ranking goals better than pointwise regression on clicks.
- **Weaknesses / open questions**
  - **📄** “Dropout factor” is mentioned but not defined; without debiasing, LTR can amplify popularity/position bias.
  - **🧠** Alias “merging” can create semantic correctness issues without careful governance.
  - **🧠** Voice/NL features add many locale- and language-specific failure modes; needs heavy monitoring.
- **Improvements I’d consider**
  - **🧠** Add a semantic retrieval layer (embeddings) for long-tail phrasing, then keep LTR for final rerank.
  - **🧠** Use counterfactual learning / debiasing for ranking logs where feasible.

## 10. Interview angle (Staff / Principal)

How to present this design:

- Frame it as **reducing entropy before ranking**: “We improved search by making user intent explicit and rewriting queries into a canonical form, then ranking with an ML model trained on behavioral signals.”

Follow-up questions (with model answers):

- **Q: Why pairwise LTR instead of predicting CTR directly?**  
  **A:** Ranking is about ordering within a query context; pairwise/listwise losses optimize relative ordering and are less sensitive to calibration. They also let us express “\(i\) should beat \(j\)” directly from sessions.

- **Q: How do you keep autocorrect from hurting power users?**  
  **A:** Use confidence thresholds, keep it reversible (“search instead for”), add entity allow/deny lists, and monitor rewrite-induced conversion deltas. Roll out via flags and canaries.

- **Q: What metrics would you track?**  
  **A:** Zero-results rate, time-to-first-click, search-to-order conversion, rewrite rate, “search instead for” usage, and long-tail recall (queries previously failing now succeeding), sliced by locale and intent.

Common mistakes:

- Over-trusting click logs without accounting for position bias.
- Shipping query rewrites without a rollback path and rewrite-level observability.

## 11. Key insights & reusable patterns

- **Intent-first search**: capture high-level intent early; everything else becomes easier.
- **Rewrite + rank** beats “just rank” when user inputs are messy.
- **Hybrid systems win**: heuristics for precision + ML for generalization, with guardrails.

## 12. Common misconceptions

- “Voice search is just another input box.”  
  **No**: ASR errors and code-mixed speech make query understanding substantially harder.

- “Aliases are harmless synonyms.”  
  **No**: synonyms are region- and context-dependent; wrong merges can be worse than no merge.

## 13. Revision cheat sheet

- **Search stack**: intent → query rewrite/expansion → retrieval → LTR ranking → filters → UI.
- **LTR (pairwise)**: train on within-query pairs where behavior implies preference.
- **Autocorrect**: weighted edit distance + similarity model, reversible UI, strong monitoring.
- **NL search**: template/intent classification + entity extraction.
- **Aliases**: repository mapping, prefer reversible expansion unless canonicalization is safe.

## 14. Self-test questions

<details><summary>Why does intent-aware filtering often improve both relevance and latency?</summary>
Because it shrinks the candidate pool early, so ranking computes over fewer, more relevant items. That reduces noise in LTR features and lowers retrieval/ranking cost, improving both result quality and speed.</details>

<details><summary>What is the operational difference between “Did you mean …” and “Search instead for …”?</summary>
“Did you mean …” is a low-confidence suggestion while still showing original results; “Search instead for …” is shown when the system has already applied a high-confidence rewrite but keeps a safe escape hatch to the original query.</details>

<details><summary>What’s the biggest hidden risk of training an LTR model on clicks/conversions?</summary>
Position bias and feedback loops: the current ranker determines what gets seen and clicked, so naive training can amplify popularity and degrade long-tail diversity unless you introduce randomization, debiasing, or careful experimentation.</details>

## References

- Zomato Engineering: [Rethinking Zomato Search (Part One)](https://www.zomato.com/blog/rethinking-zomato-search-pt-1/)  
- Zomato Engineering: [Rethinking Zomato Search (Part Two)](https://www.zomato.com/blog/rethinking-zomato-search-pt-2/)  
- XGBoost docs: [Learning to Rank](https://xgboost.readthedocs.io/en/latest/tutorials/learning_to_rank.html)  
- LightGBM docs: [LambdaRank](https://lightgbm.readthedocs.io/en/latest/Advanced-Topics.html#lambdarank)  
- Levenshtein, V. I. (1965): [Binary codes capable of correcting deletions, insertions, and reversals](https://www.mathnet.ru/php/archive.phtml?jrnid=dan&option_lang=eng&paperid=31411&wshow=paper)  
- Bromley et al. (1993): [Signature Verification using a Siamese Time Delay Neural Network](https://proceedings.neurips.cc/paper_files/paper/1993/file/288cc0ff022877bd3df94bc9360b9c5d-Paper.pdf)  
- Android Developers: [`SpeechRecognizer`](https://developer.android.com/reference/android/speech/SpeechRecognizer)  
- Apple Developer Documentation: [`SFSpeechRecognizer`](https://developer.apple.com/documentation/Speech/SFSpeechRecognizer)  

