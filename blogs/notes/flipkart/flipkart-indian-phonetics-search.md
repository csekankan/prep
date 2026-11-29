# Adapting Search to Indian Phonetics — Explained

> **Source:** [Adapting Search to Indian Phonetics](https://blog.flipkart.tech/adapting-search-to-indian-phonetics-cdbe65259686) · Flipkart Tech · Oct 7, 2020
> **Concept:** 01-search-and-autocomplete
> **Related sources used:** none
> **Access notes:** direct fetch was blocked (403), so the text was read in a browser from the live page; images not captured, diagrams recreated from text.
> **Reading time:** ~45 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

📄 From the source: Flipkart saw a big shift in who was searching and how they typed queries, as e-commerce adoption expanded beyond major cities in India into Tier II/Tier III cities and rural areas. Many of these customers are newer to typing in English, and often mix English with Hindi or other vernacular words (often called “Hinglish” when it’s Hindi + English).

📄 From the source: Two concrete query trend changes stood out:

- 📄 From the source: **More colloquial / mixed-language queries.** Example queries include phrases like “Anarkali dress with banarasi dupatta” and “floral print lehenga”.
- 📄 From the source: **More spelling mistakes.** Examples include “doble badsheet plan black colour” instead of “double bed sheet plain black colour”, and “allluminiyam kadai” instead of “aluminium pan”.

📄 From the source: Flipkart’s conclusion was that for many search improvements (vernacular support, voice search, graphical cues, etc.), you still need the system to correctly interpret the words in the user’s query. So they decided to prioritize **spell correction** “upfront”, because otherwise downstream search ranking might never even consider the right products.

📄 From the source: They also observed a behavioral problem: users often don’t realize they made a spelling error. They think they typed the right word and “search failed”. The blog gives examples like:

- 📄 From the source: A user wants “Linen” but spells it “Lenan”.
- 📄 From the source: Users may repeatedly retype the same misspelling in different ways, adding/removing words, because they’re unsure of the right spelling, like typing “Seeling” when they mean “Ceiling”.

📄 From the source: The scope of this post is **phonetic spelling errors**: the word the user typed may be “phonetically correct” (matches how they pronounce it), but not “orthographically correct” (matches standard written English spelling).

📄 From the source: These phonetic errors are especially common when English words are pronounced through the “lens” of local languages and dialects. Flipkart calls these “Phonetic Errors” and aims to rectify them so search can surface the right results.

📄 From the source: A key claim is that many traditional spell correction approaches driven by **edit distance** (including Levenshtein distance and SymSpell) are not well-suited when the misspelling is driven by phonetics rather than “random typos”.

📄 From the source: The blog’s example: user wants “scissors” but types “sessiors”. The Levenshtein edit distance between “sessiors” and “scissors” is 3, but there exists a “closer” word “sessions” at distance 1—so naive edit-distance-based correction will often prefer “sessions” even though “scissors” is what the user meant.

📄 From the source: The blog notes many algorithms exist to transform written text into phonetic representations (it names Soundex, Metaphone, Double Metaphone, Metaphone 3). These algorithms map a token into a phonetic code so that “similar sounding” words map to similar codes.

📄 From the source: Flipkart’s previous phonetic module used **Metaphone 3**. It generated “alternate phonetic pairs” for a token based on phonetic similarity in the Metaphone domain.

📄 From the source: The previous module had a failure mode: Metaphone 3 did not capture the difference precisely for Indian search traffic. In their example, “geyser” and “gixxer” are “very far in phonetic space”, but their Metaphone encodings end up only a single letter edit distance away (so the system sees them as similar). The blog argues this is because Metaphone rules are tuned for native English speakers and miss Indian pronunciation characteristics (it mentions Hindi/Bengali phonemes influencing pronunciation), and therefore it cannot correct many phonetic errors that are intuitive to Indian users.

📄 From the source: So they redesigned the spell system around two needs:

- 📄 From the source: **Capturing Indian nuances.** Example given: “dijainer” should be corrected to “designer”.
- 📄 From the source: **Contextual awareness.** Example given: “casual snickers” should be corrected to “casual sneakers”.

📄 From the source: For “Indian nuances” they built an in-house algorithm called **Sonic**:

- 📄 From the source: Sonic generates word transformations in phonetic space for each query token.
- 📄 From the source: Dictionary lookup and SymSpell lookup generate phonetically similar sounding alternatives.
- 📄 From the source: Sonic ranks alternatives using a custom weighted algorithm ranker and selects the top \(k\) candidates.

📄 From the source: For “contextual awareness”, they point out a limitation of word-level correction: correcting each word independently can destroy the meaning of the full query.

📄 From the source: Example: “layater gas” should become “lighter gas”, not “later gas”. Word-by-word correction might pick “later” because it’s closer to “layater”, but the two-word phrase “lighter gas” is what makes sense.

📄 From the source: To solve that, they use a **deep learning model with contextual embeddings** that maps an input misspelled query sequence to an output corrected query sequence. The blog frames it as a sequence-to-sequence prediction task: misspelt query in, corrected query out. They claim this kind of model can fix “unseen spelling mistakes” better than word-level correction models can (as of the blog’s writing).

📄 From the source: The post ends by showing multiple improvement examples (in images), then concludes:

- 📄 From the source: They improved spell correction and surfaced better results.
- 📄 From the source: This is “tip of the iceberg” for Tier 2 & 3 spelling mistakes.
- 📄 From the source: Next iterations will improve their knowledge base and transformations to better capture regional dialect “flavours”.

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| Spell correction | Taking a raw query and rewriting misspelt tokens into more likely intended tokens before running retrieval/ranking. |
| Query token | A “word-like” unit produced by query parsing (e.g., splitting “doble badsheet plan” into tokens). |
| Phonetics | Studying how words sound when spoken, independent of how they are spelled. |
| Orthography | Conventions for writing a language (spelling rules); contrasted with pronunciation. |
| Phonetic error | A misspelling caused by spelling a word how it sounds (often influenced by a speaker’s native phoneme inventory). |
| Hinglish | A mix of Hindi and English in the same utterance/query. |
| Edit distance | A family of string similarity metrics based on minimum “edits” (insert/delete/substitute) needed to transform one string into another. |
| Levenshtein distance | A classic edit distance metric counting insertions, deletions, substitutions (each cost 1 in the basic form). |
| SymSpell | A spell-correction approach that precomputes deletion variants of dictionary terms to do fast approximate matching at query time. |
| Dictionary lookup | Matching a token against a lexicon of known “correct” words/terms to propose candidates. |
| Candidate generation | The step that produces a set of possible corrections for a misspelt token. |
| Candidate ranking | Choosing the best correction(s) among candidates, using a scoring model or heuristics. |
| \(k\) (top-k) | The number of best-scoring candidate corrections retained for a token. |
| Phonetic encoding | Mapping a word string to a code such that similar-sounding words map to similar codes. |
| Soundex | A phonetic encoding algorithm designed for English names; one of several referenced algorithms. |
| Metaphone | A phonetic encoding algorithm using rule-based transformations for English pronunciation. |
| Double Metaphone | A Metaphone variant that emits primary/alternate encodings to handle multiple pronunciations. |
| Metaphone 3 | A more recent Metaphone variant referenced as Flipkart’s prior approach. |
| Sonic | Flipkart’s in-house phonetic candidate generation + ranking algorithm described in the post. |
| Weighted ranker | A scoring function that combines multiple signals with weights to rank candidates. |
| Contextual awareness | Using surrounding words in the query to decide the best correction (not treating tokens independently). |
| Contextual embedding | A vector representation of words that depends on surrounding words (e.g., transformer embeddings). |
| Sequence-to-sequence model | A model that takes an input token sequence and produces an output token sequence (used for full-query correction). |
| OOV (out-of-vocabulary) | A token not present in the dictionary/knowledge base; common in catalogs with brands and model numbers. |

## TL;DR (5 bullets max)

- **Flipkart’s search saw more Hinglish and more spelling mistakes** as e-commerce grew in Tier II/Tier III and rural India.
- **Phonetic errors break naive edit-distance spell correction**, because “closest by characters” isn’t always “closest by sound” (e.g., “sessiors” → “sessions” beats “scissors”).
- **Metaphone 3 rules (tuned for native English)** missed Indian pronunciation nuances, so Flipkart built **Sonic** to generate and rank phonetically plausible candidates per token (with dictionary + SymSpell signals).
- **They added a contextual deep learning model** to correct the whole query sequence (e.g., “layater gas” → “lighter gas”) when word-level correction loses meaning.

## 1. Prerequisites — concepts you need first

### 1.1 Spell correction in a search engine (and why “upfront” matters)

**What it is:** Spell correction is a **query rewriting** layer: given a raw user query, it outputs a corrected query (or multiple alternatives) that the retrieval/ranking system uses to find products.

**Why it matters here:** 📄 From the source: Flipkart argues you must correct misspellings early, because downstream search won’t consider the right items if key tokens are wrong.

**How it works (worked example):** Suppose the user types:

- Raw query: `doble badsheet plan black colour`

A simple spell-correct pipeline might:

1. Tokenize: `["doble","badsheet","plan","black","colour"]`
2. For each token, generate candidates (dictionary + phonetic algorithms + edit-distance).
3. Choose corrected token(s) and rebuild the query:
   - `doble → double`
   - `badsheet → bed sheet` (could be a split + correction)
   - `plan → plain`
4. Output corrected query: `double bed sheet plain black colour`

Important detail: you often keep **alternatives** (top-\(k\)) rather than a single rewrite, to avoid over-correcting when uncertain.

### 1.2 Edit distance (Levenshtein) and its failure mode for phonetic errors

**What it is:** Levenshtein distance is the minimum number of single-character **insertions, deletions, substitutions** needed to transform one string into another.

**Why it matters here:** 📄 From the source: Flipkart explicitly says classic edit-distance spell correction is “not suitable” for phonetic errors, because the “rules” behind phonetic misspellings don’t match random typing mistakes.

**How it works (tiny example + the blog’s failure):**

- Tiny example: `plan` → `plain` is distance 1 (insert `i`).
- Blog example: user types `sessiors`, intends `scissors`.
  - `dist(sessiors, scissors) = 3` (as stated in the post).
  - But `sessions` is distance 1 away from `sessiors` (substitute `i → n`).

If you only optimize for minimal edit distance, you’ll often choose `sessions`, which is character-close but meaning-wrong. The fix is to incorporate **phonetic similarity** and **context**.

### 1.3 Phonetic encodings (Soundex/Metaphone-style) — why they help

**What it is:** A phonetic encoding turns a word like “scissors” into a code intended to approximate pronunciation. Similar-sounding words should map to the same or nearby codes.

**Why it matters here:** For phonetic errors, you want candidates that are “close by sound”, not just “close by letters”.

**How it works (worked micro-example):**

💭 Assumption / hypothetical: Imagine an encoding that:

- drops vowels
- normalizes certain consonant groups (e.g., `c`, `k`, `q` all become `K`)

Then:

- `scissors` → `SKSSRS`
- `sessiors` → `SSSRS`

These are now closer than the raw strings, so “scissors” can surface as a candidate even if edit distance is not minimal. (Real Soundex/Metaphone are more complex; this is just intuition.)

### 1.4 Why “Indian phonetics” breaks English-native phonetic rules

**What it is:** A phonetic algorithm encodes pronunciation based on rules. If the rules assume native English phoneme mappings, they can fail for users who pronounce English words with influence from Hindi/Bengali/etc.

**Why it matters here:** 📄 From the source: Flipkart saw many Hinglish queries and claims Metaphone 3 doesn’t capture “Indian characteristics” (e.g., Hindi/Bengali phonemes affecting pronunciation).

**How it shows up (worked intuition):**

- `designer` spoken with local pronunciation may be typed as `dijainer` (source example).
- The algorithm must treat `di` and `de` (or `j` vs `s` in some contexts) as plausible phonetic confusions for this user base.

So the candidate generator/ranker must use rules and weights tuned for these confusions, not just English-native ones.

### 1.5 Contextual embeddings + seq2seq correction (word-level vs query-level)

**What it is:** A contextual embedding represents a word in a way that depends on its neighbors. A seq2seq model uses those representations to predict an entire output sequence.

**Why it matters here:** 📄 From the source: Word-level correction can lose the query’s meaning; “layater gas” needs context to become “lighter gas” instead of “later gas”.

**How it works (worked example):**

Input tokens: `["layater","gas"]`

- Word-level might pick:
  - `layater → later` (looks plausible by characters)
  - output: `later gas` (nonsensical product intent)
- Query-level model learns that `lighter` commonly co-occurs with `gas` (as a product phrase):
  - output: `lighter gas`

This is the key advantage: the model uses **co-occurrence and semantics**, not just string similarity.

## 2. The problem

📄 From the source: Flipkart’s search had to adapt to a changing user base in India where:

- **Functional requirement:** Interpret queries that include colloquial/vernacular terms and misspellings, and return relevant products.
- **Non-functional requirement:** Do this at search-time latency, at large scale, without confusing users with wrong “corrections”.

📄 From the source: The immediate pain was spell correction:

- If users misspell “linen” as “lenan”, search results look wrong.
- Users often don’t know they misspelt the word, and may keep trying variations, harming UX and conversion.

📄 From the source: The specific “hard part” addressed in this note is **phonetic errors**:

- The user typed a word that matches their pronunciation, but not the standard spelling.
- A naive “closest string” algorithm can pick the wrong word.

📄 From the source: The prior solution (“Metaphone 3-based phonetic module”) was not capturing Indian phonetic nuance, so it sometimes treated very different-sounding tokens as similar (example: “gixxer” vs “geyser”).

So Flipkart needed a phonetics-aware spell correction system tuned to Indian pronunciation patterns, and a context-aware model to avoid word-level mistakes.

## 3. The solution at a glance

```mermaid
flowchart LR
  U["User query"] --> P["Query parsing + tokenization"]
  P --> W["Word-level phonetic spell module (Sonic)"]
  W -->|"top-k candidates per token"| C["Contextual correction model (seq2seq)"]
  C --> R["Corrected query (or n-best rewrites)"]
  R --> S["Search retrieval + ranking"]

  subgraph WDetail["Sonic (candidate generation + ranking)"]
    T["Token"] --> G["Phonetic transformations (Indian-tuned rules)"]
    T --> D["Dictionary lookup"]
    T --> Y["SymSpell lookup"]
    G --> K["Candidate pool"]
    D --> K
    Y --> K
    K --> Z["Weighted ranker"]
    Z --> O["Top-k candidates"]
  end
```

In one sentence: **Flipkart moved from a mostly rule-based English-native phonetic encoding approach (Metaphone 3) to an Indian-tuned candidate generator/ranker (“Sonic”), then used a context-aware deep model to select the best corrections at the full-query level.**

## 4. How it works — step by step

We’ll trace one running example end-to-end using examples that appear in the source text.

### Running example

Raw query typed by a user:

- `doble badsheet plan black colour`

Goal:

- Correct it to: `double bed sheet plain black colour`

### End-to-end flow (numbered)

1. **Tokenize** the raw query:
   - tokens: `["doble","badsheet","plan","black","colour"]`
2. **For each token, run Sonic candidate generation:**
   - apply Indian-tuned phonetic transformations (📄 From the source: “Sonic generates word transformations in phonetic space”)
   - query a dictionary lexicon for plausible correct terms
   - query SymSpell for fast approximate matches
3. **Score + rank candidates per token:**
   - 📄 From the source: “Sonic ranks these alternatives using a custom weighted algorithm ranker”
4. **Take top-\(k\) candidates for each token**:
   - `doble → ["double", ...]`
   - `badsheet → ["bed sheet", "bedsheet", ...]` (💭 may include splitting; not stated in the blog)
   - `plan → ["plain", ...]`
5. **Run contextual query-level correction:**
   - 📄 From the source: a deep learning model with contextual embeddings predicts corrected query sequence from misspelt input sequence.
6. **Emit a corrected query rewrite** and feed it into the retrieval/ranking stage.

### Sequence diagram (search-time control flow)

```mermaid
sequenceDiagram
  participant US as User
  participant FE as Search UI
  participant SC as Spell Corrector
  participant SO as Sonic (word-level)
  participant DL as Deep Model (contextual)
  participant SE as Search Engine

  US->>FE: Type query
  FE->>SC: Send raw query string
  SC->>SO: Generate top-k candidates per token
  SO-->>SC: Candidate lattice (tokens to candidates)
  SC->>DL: Choose best full-query correction
  DL-->>SC: Corrected query sequence
  SC->>SE: Run retrieval and ranking with corrected query
  SE-->>FE: Return results (and optional Did-you-mean)
  FE-->>US: Show results
```

## 5. Deep dive — internals

### 5.1 Why edit-distance-first spell correction fails for phonetic errors

In simple terms: **phonetic misspellings are systematic (sound-based), but edit distance measures character differences**, so it can pick the “wrong but closer-looking” word.

📄 From the source: `sessiors` vs `scissors` vs `sessions` is the motivating example.

#### Worked example with “sessiors”

Let’s show the decision problem.

| Candidate | Why it shows up | Levenshtein distance to `sessiors` | Problem |
|---|---|---:|---|
| `sessions` | Looks very similar in characters | 1 (as implied by the blog) | Wrong meaning |
| `scissors` | Sounds like the intended term | 3 (as stated) | Looks “far” by characters |

If your ranker is something like:

- score = \(-\)editDistance

then `sessions` always wins. To fix this, you need additional signals:

- phonetic similarity (to prefer same-sounding corrections)
- contextual fit (“gas” makes “lighter” more likely than “later”)

🧠 Engineering knowledge: Many production spell systems treat edit distance as a weak prior (“don’t propose insane changes”), not as the dominant selection criterion—especially for phonetic corrections.

### 5.2 Phonetic encodings: what Soundex/Metaphone are doing under the hood

In simple terms: **phonetic encoders compress words into pronunciation-like codes**, so you can match by “how it sounds” using string matching on codes.

📄 From the source: It cites Soundex, Metaphone, Double Metaphone, Metaphone 3 as available algorithms.

🧠 Engineering knowledge: Encoders are rule-based, lossy transforms (normalize sound-alike letters, drop low-signal letters, and sometimes emit alternate codes for multiple pronunciations).

#### Why encodings can collide (and why that matters)

If the encoding space is too compressed, many distinct words collide into similar codes. Then the system will believe unrelated tokens are “phonetic neighbors”.

📄 From the source: Flipkart’s “geyser” vs “gixxer” example is exactly this kind of collision: the Metaphone 3 codes end up a single letter edit distance apart even though the words are far in “phonetic space”.

#### A practical mental model (without re-implementing Metaphone)

Think of the encoder as a lossy hash:

- Input: token string
- Output: short code
- Goal: codes are stable across reasonable misspellings and pronunciation variants
- Risk: collisions increase candidate set size and false corrections

So success depends on the rules being tuned to your user population’s pronunciation patterns.

### 5.3 What Flipkart changed: from Metaphone 3 to “Sonic”

In simple terms: **they replaced an English-native phonetic encoding approach with a custom Indian-tuned phonetic candidate generator + ranker**.

📄 From the source: Prior module: Metaphone 3-based, generating alternate phonetic pairs in Metaphone domain.

📄 From the source: New module (“Sonic”):

- generates word transformations in phonetic space for each token
- uses dictionary and SymSpell lookups to generate phonetically similar alternatives
- ranks candidates using a custom weighted ranker
- chooses top \(k\)

#### Reconstructed Sonic pipeline (from the text)

The blog includes an illustration image for this pipeline, but the image isn’t available in the cached text. Based on the text description, a faithful reconstructed flow looks like this:

```mermaid
flowchart TD
  Q["Query token: t"] --> A["Sonic phonetic transformations (Indian-tuned)"]
  Q --> B["Dictionary lookup"]
  Q --> C["SymSpell lookup"]

  A --> P["Phonetic neighbor candidates"]
  B --> P
  C --> P

  P --> R["Weighted ranker"]
  R --> K["Top-k candidates for token t"]
```

🧠 Engineering knowledge: The “weighted ranker” is often a linear or tree-based scorer combining signals like:

- phonetic similarity score
- edit distance (lower is better)
- candidate frequency in query logs
- candidate coverage in product catalog (do we have products matching this term?)
- language model probability (if you have an LM)

📄 From the source: The post doesn’t list which signals they used, only that it is “custom weighted”.

#### Worked misspelled-token example: “dijainer” → “designer”

📄 From the source: This is their example of “capturing Indian nuances”.

A plausible (but not claimed) decomposition:

- `dijainer` encodes to a phonetic form close to `designer` under Indian-tuned rules, so `designer` appears in the candidate pool.
- The ranker prefers `designer` because it’s common in the catalog (clothing searches) and is a dictionary word.

💭 Assumption / hypothetical: The ranker score could look like:

\[
score(c) = 2.0 \cdot phoneticSim(t,c) - 0.5 \cdot editDist(t,c) + 1.0 \cdot catalogBoost(c)
\]

The point is not the exact formula, but that phonetics must be a strong positive signal.

### 5.4 Contextual awareness: correcting whole queries, not independent words

In simple terms: **use a model that sees all tokens together so it can prefer the correction that makes a meaningful phrase**.

📄 From the source: Example: “casual snickers” should become “casual sneakers”.

🧠 Engineering knowledge: This happens because “snickers” is a real word (a brand/chocolate bar), and may be closer by characters to the misspelling, but in apparel search, “casual sneakers” is a common phrase.

#### Why word-level correction loses meaning

Word-level correction optimizes each token independently:

- It can’t “know” that two tokens form a phrase (“lighter gas”).
- It can’t enforce consistency (e.g., brand + model names).

📄 From the source: “layater gas” demonstrates this:

- intended: `lighter gas`
- incorrect: `later gas`

#### The seq2seq framing (as described in the blog)

📄 From the source: They assume misspelt query is an input sequence and try to predict the correctly spelt query as an output sequence, using a deep learning model with contextual embeddings.

🧠 Engineering knowledge: A common implementation is a Transformer encoder-decoder (or an encoder-only model with a decoding head), trained on pairs:

- input: noisy query
- output: corrected query

The model learns:

- character-level patterns (common misspellings)
- word-level co-occurrence and phrase-level semantics

#### Worked example (the blog’s “layater gas”)

Candidate lattice for `layater` might include `later` and `lighter`.

At the query level:

- `P(lighter | layater, gas)` is high because “lighter gas” is a known concept.
- `P(later | layater, gas)` is low because “later gas” is rarely meaningful.

So the model picks “lighter” even if it is “farther” by edit distance.

### 5.5 How to combine Sonic (top-k) with a contextual model (a practical design)

In simple terms: **use Sonic to narrow the search space, then use the contextual model to choose the best global correction**.

📄 From the source: The blog describes both a word-level phonetic module and a contextual deep learning module; it does not spell out the integration strategy, so this section is engineering knowledge for a likely production shape.

🧠 Engineering knowledge: A practical integration is “generate top-\(k\) per token, then pick the best full sequence with a contextual scorer” (often beam search over the candidate lattice). This keeps latency bounded and lets context resolve ambiguity like `snickers` vs `sneakers`.

#### Worked micro-example: candidate lattice → best sequence
💭 Assumption / hypothetical: Sonic returns top-2 candidates per token:

| Token | Top-2 candidates |
|---|---|
| `casual` | `casual`, `causal` |
| `snickers` | `snickers`, `sneakers` |

This yields 4 sequences: `casual snickers`, `casual sneakers`, `causal snickers`, `causal sneakers`. A contextual scorer then picks **`casual sneakers`** because it is the most plausible phrase in shopping/search context, even if `snickers` is a “real” word.

## 6. Scaling & performance math

📄 From the source: No explicit latency/QPS numbers are reported, so all math here is hypothetical.

### Back-of-envelope latency budget (hypothetical)

💭 Assumption / hypothetical: average query length is 5 tokens; word-level candidate generation considers ~200 candidates/token and keeps top-\(k=5\). That’s ~1000 candidate scores/query plus one small contextual inference. In practice, the contextual model often dominates CPU unless you batch/cache/gate it.

### The real bottleneck at 10x / 100x

At higher QPS, bottlenecks often shift to:

- **CPU cost of contextual inference** (needs batching, quantization, or a smaller model)
- **memory locality** for dictionary/SymSpell tables (cache misses hurt)
- **hot tokens** (common misspellings) causing skew in candidate generation and cache usage

Mitigations (engineering knowledge):

- Cache corrections for frequent queries/tokens (with TTL, plus versioning of model/rules).
- Batch contextual inference across concurrent queries.
- Use a two-stage approach: only run the deep model when Sonic confidence is low.

## 7. Design decisions & alternatives

### Word-level phonetic correction vs contextual seq2seq correction

| Approach | Strengths | Weaknesses | When to choose |
|---|---|---|---|
| Word-level phonetic module (Sonic-style) | Fast, interpretable, controllable; easy to constrain candidates | Misses context, can choose wrong word in a phrase | When latency is tight, and errors are mostly per-token |
| Contextual model (seq2seq) | Uses full-query meaning, fixes unseen mistakes, handles phrases | More compute, needs training data, can hallucinate corrections | When queries are short but ambiguous and phrase meaning matters |
| Pure edit-distance spell correction | Simple, strong for typos | Fails on phonetic errors, false “closest” words | When errors are mostly adjacent-key typos, not pronunciation-driven |
| Autocomplete / suggestion UX (no hard rewrite) | Avoids over-correction, lets user choose | Extra user interaction | When the cost of a wrong correction is high |

### Why “Indian-tuned phonetics” is a reasonable investment

📄 From the source: Metaphone 3 is tuned to native English and didn’t capture Indian characteristics; Flipkart needed custom behavior to support their market expansion.

🧠 Engineering knowledge: Market-specific phonetics shows up as systematic confusions. Encoding those confusions in the candidate generator and ranker tends to outperform generic English-only rules for this segment.

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| Over-correction (false correction) | Spike in reformulations, click-through drop, user backspaces, “did you mean” rejection | Wrong results shown, lost conversions | Roll back model/rules version; increase confidence threshold | Keep n-best alternatives; only auto-rewrite above confidence |
| Under-correction (missed correction) | Queries with low result count; repeated misspelt retries | Users can’t find products | Add misspelling to KB; tune Sonic rules | Feedback loop from logs, curated misspelling lists |
| Brand/model OOV tokens | High OOV rate; no candidates produced | Brand queries fail | Fallback to no-correct; use catalog as lexicon | Build lexicon from catalog + trending terms |
| Latency blowup at peak | p99 spell-correction latency rises | Search p99 rises | Disable deep model temporarily; reduce candidate pool | Batching, caching, circuit breakers |

## 9. Critical evaluation

**Strengths (from the design):**

- 📄 From the source: Explicitly targets the real user problem (phonetic misspellings) rather than only English-native typos.
- 📄 From the source: Combines rule/lexicon-based candidate generation (Sonic + dictionary + SymSpell) with a contextual model.

**Weaknesses / open questions (not answered in the blog):**

- 💭 Assumption / hypothetical: Training data for seq2seq is hard—needs aligned misspelt/correct pairs; if sourced from logs, it can be biased.
- 📄 From the source: It claims improved outcomes via images, but the cached text does not include numeric metrics (precision/recall, CTR uplift, etc.).
- 🧠 Engineering knowledge: Contextual models can “hallucinate” corrections (rewrite rare proper nouns), so guardrails are crucial.

**Improvements you might consider:**

- Use a confusion-matrix learned from Indian traffic to tune Sonic weights.
- Add per-category context (apparel vs electronics) so “snickers/sneakers” resolves differently by vertical.

## 10. Interview angle (Staff / Principal)

### How to present this design in an interview

Frame it as: **a market-shift-driven query understanding redesign**: behavior change (Hinglish + new-to-typing users) → why edit distance fails for phonetics → Sonic-style candidate gen + contextual selection → safety + measurement.

### Follow-up questions (with model answers)

**Q1. How do you evaluate a spell corrector online without harming users?**  
<details><summary>Answer</summary>
Start in shadow mode (log corrections but don’t apply). Then A/B ramp with guardrails: only auto-rewrite above a high confidence threshold, otherwise show “did you mean”. Watch reformulations, CTR, conversion, and p99 latency.
</details>

**Q2. How do you prevent catastrophic false corrections (brands, proper nouns)?**  
<details><summary>Answer</summary>
Use a “do-not-correct” lexicon from the catalog (brands/models). Require higher confidence to rewrite those tokens, and prefer suggestion UX over silent rewrites under uncertainty.
</details>

**Q3. If edit distance isn’t enough, what scoring signals would you add?**  
<details><summary>Answer</summary>
Add phonetic similarity, token frequency in query logs, presence in catalog index, and contextual fit score from an LM/seq2seq model. Use a weighted ranker to combine them and calibrate confidence.
</details>

**Q4. How would you scale the contextual model at high QPS?**  
<details><summary>Answer</summary>
Batch inference, quantize the model, cache frequent corrections, and gate model usage (only run when Sonic confidence is low). Consider a small distilled model for online use.
</details>

### Common mistakes

- Treating all spelling mistakes as random typos and ignoring phonetics.
- Auto-applying corrections with low confidence (user trust collapses quickly).

## 11. Key insights & reusable patterns
- **Character similarity is not intent similarity** when errors are pronunciation-driven (use a two-stage pipeline: generate/rank candidates, then choose with context).
- **Always build safety rails** (confidence thresholds, suggestion UX, do-not-correct lexicons).

## 12. Common misconceptions

- **Misconception:** “If Levenshtein distance is low, it must be the right correction.”  
  Reality: the closest-by-characters word can be completely wrong semantically (“sessions” vs “scissors”).

- **Misconception:** “A phonetic encoder solves spell correction by itself.”  
  Reality: encoders are lossy; you still need ranking and context to avoid collisions.

## 13. Revision cheat sheet

- **Problem + pitfall:** more Hinglish + more misspellings; edit distance selects character-close but meaning-wrong corrections.
- **Phonetic approach:** encode/transform by sound, tuned to your user population.
- **Flipkart changes:** replace Metaphone 3 module with “Sonic” (Indian phonetic candidate gen + weighted ranking).
- **Context fix:** seq2seq model with contextual embeddings corrects full query (“layater gas” → “lighter gas”).
- **Safety + rollout:** top-\(k\), confidence thresholds, do-not-correct list, shadow + A/B deployment.

## 14. Self-test questions

1. Why can an edit-distance-only spell corrector choose “sessions” over “scissors” for the input “sessiors”?
<details><summary>Answer</summary>
Because “sessions” is only 1 character edit away while “scissors” is 3 edits away, so an edit-distance-only ranker will prefer “sessions” even though “scissors” matches the intended pronunciation.
</details>

2. What is a phonetic encoding, and what tradeoff does it introduce?
<details><summary>Answer</summary>
It maps words to pronunciation-like codes so similar-sounding words become close in code space. The tradeoff is collisions: distinct words can map to similar codes, increasing false candidates.
</details>

3. Why does word-level correction struggle with “layater gas”?
<details><summary>Answer</summary>
Because deciding between “later” and “lighter” requires the context word “gas”. Word-level correction treats “layater” alone and can pick the character-close “later”, producing a nonsensical phrase.
</details>

4. What is the main benefit of combining a phonetic candidate generator with a contextual model?
<details><summary>Answer</summary>
Candidate generation ensures corrections are plausible under phonetic rules, while the contextual model selects the globally coherent correction across the full query, reducing phrase-level mistakes.
</details>

5. Name two operational guardrails you’d add to prevent user trust loss from bad corrections.
<details><summary>Answer</summary>
Use confidence thresholds for auto-rewrites, and maintain a do-not-correct list for brands/proper nouns. Also keep suggestion UX (“did you mean”) rather than silent rewrite under uncertainty.
</details>

## ✅ Source coverage map

| Source section / point | What it says (1 line) | Where covered in this note |
|---|---|---|
| Title | Adapting Search to Indian Phonetics | 📰 plain English; throughout |
| Meta (author/date) | Pooja Kushalappa, Oct 7 2020, 7 min read | Header + 📰 |
| Intro (India internet growth) | Internet/smartphone growth, rural growth, e-commerce expansion | 📰 intro; §2 problem context |
| New customers | Tier II/III and rural users have different needs | 📰 intro; §2 |
| Regional language preference | Users prefer regional languages/dialects | 📰 “colloquial/mixed-language”; §2 |
| Evolving query trends heading | Search query trends changed | 📰 intro |
| Trend: colloquial terms | More Hinglish, vernacular terms; examples | 📰 intro; §4 running example context |
| Trend: spelling mistakes | More spelling errors; examples | 📰 intro; §4 running example |
| “Tackling Spelling First” | Spell correction is important upfront for many approaches | 📰; §1.1 |
| Observation: users unaware | Users assume they typed correctly | 📰; §2 |
| Example: Lenan/Linen | User wants Linen but typed Lenan | 📰; §1.5 |
| Example: Seeling/Ceiling | Users retry misspelt words in many ways | 📰; §2 |
| Scope statement | Scope limited to phonetic spelling issues | 📰; §2 |
| “Phonetic Errors” heading | Defines phonetic errors, gives (image) examples | 📰; §2; §5.1–§5.2 (image content unavailable) |
| Need for radical change | System needed changes for Tier II/III focus | 📰; §2 |
| Why edit distance fails | Levenshtein/SymSpell not suitable; “sessiors/scissors” | 📰; §1.2; §5.1 |
| Orthography definition | Orthography is conventions for writing | 📰; Keywords table |
| List of phonetic algorithms | Soundex/Metaphone/Double Metaphone/Metaphone 3 exist | 📰; §1.3; §5.2 |
| “What had to change?” | Prior module based on Metaphone 3 | 📰; §5.3 |
| Metaphone example image | Metaphone transform of “gixxer” and “geyser” | 📰; §5.2 (gist explained) |
| Problem with Metaphone | Encodings too close though words far in phonetic space | 📰; §5.2 |
| Metaphone limitation | Static rules, English-native, misses Indian characteristics | 📰; §1.4; §5.3 |
| Additional examples image | (Image) more examples of Metaphone failure | §5.3 (not available; limitation stated) |
| “How did we change?” | Needed Indian nuances + contextual awareness | 📰; §2; §5.3–§5.4 |
| Indian nuance example | dijainer → designer | 📰; §5.3 worked example |
| Context example | casual snickers → casual sneakers | 📰; §5.4 |
| “Capturing the Indian nuances” | Build custom module, not native-English algorithms | 📰; §5.3 |
| Sonic description | Sonic generates transformations, uses dictionary+SymSpell, ranks, top-k | 📰; §5.3 diagram + explanation |
| Sonic illustration image | (Image) illustration of generating/ranking alternatives | §5.3 reconstructed Mermaid flow |
| “Contextual Awareness” section | Word-level limitations; need context | 📰; §5.4 |
| layater gas example | Should correct to lighter gas, not later gas | 📰; §1.6; §5.4 |
| Deep model description | Deep learning with contextual embeddings; seq2seq mapping | 📰; §1.6; §5.4 |
| Outcome heading | Shows improvement examples (images) | 📰; §9 (limitations); coverage note |
| Outcome images | Multiple example screenshots (not captured) | Coverage: disclosed missing; design explained in §3–§5 |
| More examples image | Additional examples screenshot | Coverage: disclosed missing; design explained |
| Conclusion | Improved spell correction; next: improve KB/transformations for dialect flavours | 📰 conclusion; §9 improvements |

## References

- Flipkart Tech — Pooja Kushalappa. *Adapting Search to Indian Phonetics* (Oct 7, 2020). Source link in header.
