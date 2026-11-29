# How DoorDash leverages LLMs for better search retrieval — Explained

> **Source:** [How DoorDash leverages LLMs for better search retrieval](https://careersatdoordash.com/blog/how-doordash-leverages-llms-for-better-search-retrieval/) · DoorDash · 2024-11-19  
> **Related sources used:** [Building DoorDash’s product knowledge graph with large language models](https://careersatdoordash.com/blog/building-doordashs-product-knowledge-graph-with-large-language-models/) · [Lucene index internals (segments, postings, doc values, points)](https://lucene.apache.org/core/8_11_4/core/org/apache/lucene/index/package-summary.html) · [Lucene HNSW KNN vectors](https://lucene.apache.org/core/9_12_3/core/org/apache/lucene/document/KnnFloatVectorField.html)  
> **Access notes:** Fully accessible via WebFetch. Inline figures were referenced in the post but not fully captured as images. The post mentions “see this paper” about prompt-noise/context-window effects; the specific paper link was not present in the fetched text, so I do not cite it directly.  
> **Reading time:** ~45 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

**Who wrote it and what problem DoorDash has.** The post is by **Eduardo Martinez** (DoorDash, Nov 19 2024). It explains how DoorDash used **LLMs** to improve **search retrieval** for queries that bundle many constraints (compound queries). Their motivating example: “**vegan chicken sandwich**.” A similarity-only retrieval system (like embeddings) might return:

- vegan sandwiches,
- vegetarian sandwiches,
- chicken sandwiches,
- vegan chicken sandwiches,

but only the last option matches the intent exactly. They emphasize that not all attributes are equally negotiable: **dietary restrictions often must be enforced** more strictly than preferences like protein choice or flavor.

**Their core thesis.** A “flexible hybrid system” works best:

- use keyword-style retrieval to enforce rules (e.g., must be vegan),
- plus richer query/document understanding to interpret what the user actually meant.

### How DoorDash frames a search engine (two journeys)

They describe search as two pipelines that meet at retrieval:

1. **Document journey**: ingest and annotate items/stores with metadata, then index them.
2. **Query journey**: parse/understand the user query, then retrieve matching documents, then rank.

They note that DoorDash has multiple “vertical intents” (restaurant/food vs grocery/retail), so query understanding includes predicting which vertical the user means.

### Their foundations: knowledge graphs + taxonomies

DoorDash processes documents using knowledge graphs for both food and retail. These graphs provide structured metadata (tags/attributes). They give an example retail item:

- “Non-Dairy Milk & Cookies Vanilla Frozen Dessert - 8 oz”

with metadata like:

- Dietary Preference: “Dairy-free”
- Flavor: “Vanilla”
- Product category: “Ice cream”
- Quantity: “8 oz”

Queries can be segmented into pieces and linked to those concepts. The hard part is choosing the “right” segmentation granularity: “vanilla ice cream” should map to *both* dish type/category and flavor.

## LLMs for query understanding: what they do and how they control risk

### Query segmentation

They describe traditional segmentation approaches (PMI / n-grams) as breaking down on ambiguous or overlapping entities. Example: “turkey sandwich with cranberry sauce” — is cranberry sauce a separate item or an attribute?

Their LLM approach: instead of free-form segments, they use the knowledge-graph **taxonomies** as a **controlled vocabulary** and prompt the model to output structured slots. For example, rather than:

`["small", "no-milk", "vanilla ice cream"]`

they ask for:

```
{
  Quantity: "small",
  Dietary_Preference: "no-milk",
  Flavor: "vanilla",
  Product_Category: "ice cream"
}
```

They report the hallucination rate for segmentation is low (**< 1%**), and categorization under taxonomies helps because it gives context about valid relationships.

### Entity linking

After segmentation, they map each segment to a canonical knowledge-graph concept (e.g., “no-milk” → “dairy-free”) so retrieval isn’t limited to exact string matches in item names.

They again highlight hallucinations as the main risk: the model might invent a concept that doesn’t exist in their graph. Their mitigation is to constrain the model’s choices:

1. Produce embeddings for the query and for each taxonomy concept label.
2. Use an **ANN** system to retrieve the closest **100** taxonomy concepts (“candidate labels”) for the query (they cite context-window limits and prompt noise as reasons not to include more).
3. Prompt the LLM to select the best concept(s) from that candidate list (this is their RAG-style pattern).

The result is a set of linked taxonomy concepts that can be used directly as retrieval constraints.

### How they use the structured signal in retrieval

They explain how this enables “rule-like” logic:

- make dietary restrictions a **MUST** condition,
- treat softer preferences as **SHOULD** (boost) conditions.

### How they evaluate and operate it

They say high precision matters most for critical attributes (dietary), so they:

- add post-processing steps to validate outputs and reduce hallucinations,
- run manual audits: annotators review statistically significant samples to verify segmentations and links,
- and use findings to refine prompts and processes.

### Memorization vs generalization (why LLMs aren’t the only tool)

They warn that batch inference over a fixed query set can be highly accurate (memorization-like), but doesn’t scale to DoorDash’s long tail and fast-changing environment. They argue for a hybrid approach that mixes:

- LLM-driven understanding,
- embedding retrieval,
- lexical methods like **BM25**,
- and heuristics/statistical/rule-based logic for real-time generalization.

### System integration: rankers must catch up

They emphasize a systems effect: improving retrieval changes which items users see and click, which changes training data, which requires **retraining rankers** to fully benefit from new signals.

## Results they report (numbers)

They describe a concrete surface: the “Popular Dishes” carousel. After deploying retrieval/query-understanding improvements:

- They observed nearly a **30% increase** in the carousel trigger rate over baseline (more items could be retrieved to populate it).
- They saw a **> 2% increase** in whole page relevance (**WPR**) for dish-intent queries.
- Online testing also showed improvements in engagement and same-day conversions.
- After retraining the ranker on new engagement data, they report an additional **+1.6% WPR** improvement.

**Where they point next.** They list future directions like query rewriting, suggesting search paths, broader attribute coverage, and deeper consumer-profile understanding enabled by richer query/catalog signals.

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| DoorDash | Marketplace/search system owner; the post describes their retrieval improvements using LLMs + knowledge graphs. |
| Search retrieval | The stage that fetches candidate items/stores for a query before ranking. |
| Retrieval vs ranking | Retrieval gets a candidate set; ranking orders those candidates using richer features/models. |
| Compound query | A query with multiple constraints (diet, size, flavor, dish type) like “small no-milk vanilla ice cream.” |
| User intent | What the user actually wants; can be violated if retrieval matches only “similarity” but not constraints. |
| Hard constraint | A requirement that must not be violated (e.g., dietary restrictions). |
| Soft preference | A preference that can be relaxed (e.g., flavor) to improve recall without violating intent. |
| Hybrid retrieval system | Combining lexical retrieval + embeddings + structured understanding so the system is both flexible and rule-like. |
| Keyword retrieval | Lexical search using an inverted index (e.g., BM25) to match exact/near-exact terms. |
| Embedding retrieval | Vector similarity search over embeddings; good for semantic matches but may violate hard constraints. |
| Document | Search “document”; at DoorDash it can mean an item/product or a store/restaurant. |
| Query | The text a user enters; must be understood/structured before retrieval. |
| Document understanding | Annotating items/stores with metadata so retrieval can filter/boost based on attributes. |
| Query understanding | Parsing/segmenting/linking query text into structured signals used for retrieval constraints. |
| Vertical intent | Classification of whether a query is about restaurant/food vs retail/grocery, affecting which ontology to use. |
| Metadata | Structured attributes attached to documents (dietary tag, flavor, category, quantity, etc.). |
| Knowledge graph | Structured graph of entities/relationships used to define concepts and provide consistent metadata. |
| Taxonomy | A curated hierarchy of concepts (cuisines, dish types, dietary preferences, product categories, brands). |
| Ontology | The overall “schema” of concepts and relationships; used to guide what outputs are allowed. |
| Controlled vocabulary | Restricting the LLM to output only concepts/labels that exist in DoorDash taxonomies. |
| LLM | Large Language Model; used here for query segmentation and entity linking under constraints. |
| Hallucination | LLM producing a plausible but invalid concept not in the knowledge graph; mitigated via constraints and validation. |
| Query segmentation | Splitting a query into meaningful parts and labeling them by taxonomy slots. |
| PMI | Pointwise mutual information; a traditional statistical approach sometimes used for segmentation. |
| n-gram analysis | Traditional approach using frequent word sequences to form segments; can fail on ambiguity. |
| Slot / taxonomy category | A structured field like `Dietary_Preference` or `Product_Category` used in model output and retrieval logic. |
| Structured output | JSON-like mapping from slots to values; reduces ambiguity and improves downstream usability. |
| Entity linking | Mapping free text (“no-milk”) to canonical concepts (“dairy-free”) in the knowledge graph. |
| Canonical concept | The normalized concept ID/label in the knowledge graph used for indexing and retrieval constraints. |
| ANN | Approximate nearest neighbor retrieval used here to shortlist candidate taxonomy labels for the LLM to choose from. |
| Embeddings (for labels/queries) | Vector representations created for queries and taxonomy concept labels to enable ANN retrieval. |
| Candidate labels (top 100) | The retrieved shortlist of 100 taxonomy concepts passed to the LLM to constrain entity linking. |
| RAG | Retrieval-augmented generation; used here as “retrieve candidates then have the LLM select from them.” |
| Context window | LLM limit on prompt size; motivates retrieving only a small candidate list. |
| Prompt noise | Extra irrelevant prompt content that can degrade model performance; another reason to keep candidate lists short. |
| MUST / SHOULD logic | Retrieval logic where critical attributes are required (MUST) and others are treated as boosts (SHOULD). |
| Post-processing | Validation steps applied to LLM outputs to prevent hallucinations and ensure correctness. |
| Manual audit | Human review of sampled outputs to measure quality and catch systematic errors. |
| Annotators | Humans performing audits/labeling to evaluate query segmentation/entity linking quality. |
| Long tail | Rare/unseen queries; motivates generalization rather than batch memorization. |
| Memorization vs generalization | Tradeoff between accurate pre-processing of known queries vs robustness to new queries. |
| BM25 | Lexical ranking function for keyword retrieval; cited as a strong baseline method in hybrid systems. |
| Heuristics / rule-based methods | Non-LLM logic used to generalize in real time and enforce constraints. |
| Ranker | Model/system that orders retrieved candidates; must incorporate new query-understanding signals. |
| Popular Dishes carousel | Product surface used as an example for measuring retrieval improvements. |
| Trigger rate (+30%) | Metric: how often the carousel appears; improved retrieval increased triggers by ~30%. |
| WPR | Whole page relevance; a metric DoorDash uses to measure overall relevance of results on the page. |
| WPR lift (>2% and +1.6%) | Reported relevance improvements: >2% WPR for dish-intent queries and +1.6% after ranker retraining. |
| Same-day conversions | Conversion metric mentioned as improving after retrieval improvements. |

## TL;DR (5 bullets max)

- **DoorDash uses LLMs to turn messy natural-language queries into structured “taxonomy slots”** (like `Dietary_Preference`, `Cuisine`, `Product_Category`) that can be used as precise retrieval constraints. 📄
- **They reduce hallucinations by constraining outputs to a controlled vocabulary (their knowledge-graph taxonomies)**, and by using ANN retrieval to present the LLM with a shortlist of valid candidates to choose from. 📄
- **The practical win is “rule-like” retrieval with “language-like” understanding**: e.g., dietary constraints become hard filters (MUST), while softer preferences become boosts (SHOULD). 📄/🧠
- **They treat LLM query understanding as a new signal that must be integrated with rankers**; improved retrieval changes user behavior, which then changes training data, which then changes ranking. 📄/🧠
- **The hard engineering problems are: latency/cost, long-tail generalization, taxonomy evolution, and evaluation** (manual audits + online experiments). 📄/🧠

## 1. Prerequisites — concepts you need first

- **Retrieval vs. ranking**
  - **Retrieval**: produce a *candidate set* quickly (hundreds/thousands). Think: “what could match?”  
  - **Ranking**: order candidates with heavier models/features. Think: “what’s best for this user right now?”
- **Keyword retrieval (inverted index)**
  - An inverted index maps term → list of documents containing the term. Lucene organizes indexes into immutable **segments**; it supports postings, stored fields, doc values, and points. 🧠📄([Lucene index internals](https://lucene.apache.org/core/8_11_4/core/org/apache/lucene/index/package-summary.html))
- **BM25 (why keyword search is still strong)**
  - BM25 is a classic lexical scoring function; roughly: reward term matches, saturate term frequency, penalize long fields. 🧠
- **Knowledge graph + taxonomy (controlled vocabulary)**
  - A taxonomy is a curated set of categories/labels (e.g., cuisines, dietary tags) arranged hierarchically. DoorDash maintains taxonomies for restaurant + retail concepts. 📄
- **Entity linking**
  - Map a mention in text (“no milk”) to a canonical concept (“dairy-free”) rather than relying on exact strings. 📄/🧠
- **Approximate nearest neighbor (ANN) retrieval**
  - Given a vector, find nearest vectors fast (sublinear-ish). Many systems use HNSW graphs; Lucene also supports HNSW-based KNN vector search. 🧠📄([Lucene KNN vectors](https://lucene.apache.org/core/9_12_3/core/org/apache/lucene/document/KnnFloatVectorField.html))
- **LLM hallucination**
  - LLMs can output fluent but invalid/unsupported entities. Constraining to a controlled vocabulary is a common mitigation. 🧠

## 2. The problem

### Context and requirements (functional + non-functional)

- **Functional requirements**
  - Users submit **compound queries** with multiple constraints: “vegan chicken sandwich”, “small no-milk vanilla ice cream”. 📄
  - The system must **enforce “hard” constraints** (dietary restrictions) while still **offering flexibility** on “soft” preferences (size, flavor). 📄
  - Support multiple **verticals** (restaurants vs grocery/retail) with different ontologies. 📄

- **Non-functional requirements**
  - **High precision** on safety/critical attributes (dietary). 📄
  - **Low latency** at interactive search QPS; cannot blindly add seconds of LLM calls per query. 🧠
  - **Robustness** to the long tail: unseen queries, new products, evolving taxonomies. 📄/🧠

### Previous architecture and why it broke

- **Pure document similarity / embeddings can “almost match” the intent but violate hard constraints**.
  - Example from the post: for “vegan chicken sandwich”, embedding similarity can retrieve “chicken sandwiches” (not vegan) or “vegan sandwiches” (wrong protein) when only “vegan chicken sandwiches” truly fits. 📄
- **Traditional query segmentation (PMI / n-grams) struggles on ambiguity + overlapping entities**.
  - Example: “turkey sandwich with cranberry sauce” — is “cranberry sauce” a separate item or an attribute? 📄

### Why the new solution is necessary

- DoorDash needs a hybrid retrieval system that:
  - **Understands** complex natural language (where LLMs shine), *and*
  - **Acts like a deterministic filter/boost system** for policy and relevance (where structured taxonomies + keyword retrieval shine). 📄/🧠

## 3. The solution at a glance

### One high-level diagram

```mermaid
flowchart LR
  Q["User query (text)"] --> QU["Query understanding"]
  QU --> SEG["LLM segmentation into taxonomy slots"]
  SEG --> CANDS["ANN retrieve candidate taxonomy labels"]
  CANDS --> LINK["LLM entity linking (choose valid labels)"]
  LINK --> PLAN["Build retrieval plan (MUST/SHOULD)"]
  PLAN --> RET["Hybrid retrieval (keyword + metadata)"]
  RET --> RANK["Rankers (ML / rules / personalization)"]
  RANK --> OUT["Search results + carousels"]
```

### One-paragraph explanation

📄 From the source: DoorDash uses LLMs to **segment** a query into meaningful parts *and* categorize each part into a taxonomy slot (e.g., `Dietary_Preference`, `Flavor`). Then they **entity-link** those segments to canonical knowledge-graph concepts. To keep this precise (avoid hallucinations), they constrain the LLM using a **controlled vocabulary** and a **retrieval step** that supplies the LLM a shortlist of candidate labels. The resulting structured signal is used to build retrieval logic such as **hard MUST constraints** for dietary restrictions and **soft SHOULD boosts** for flexible attributes.

## 4. How it works — step by step

### Running example introduced here

We’ll trace the query:

- Query: **“small no-milk vanilla ice cream”** 📄

And we’ll assume one candidate product document:

- Item: **“Non-Dairy Milk & Cookies Vanilla Frozen Dessert — 8 oz”** 📄

### Numbered flow (what happens per query)

1. **Detect vertical intent** (restaurant vs retail) as part of query understanding. 📄  
2. **LLM query segmentation with taxonomy slots**: instead of raw spans, prompt the LLM to output a structured mapping: 📄
   - `Quantity: "small"`
   - `Dietary_Preference: "no-milk"`
   - `Flavor: "vanilla"`
   - `Product_Category: "ice cream"`
3. **Candidate generation for entity linking (ANN retrieval)**: embed the query segment (or whole query) and retrieve the closest ~100 taxonomy concepts from the knowledge graph. 📄
4. **LLM entity linking constrained to those candidates**: the LLM chooses among retrieved labels, e.g. `"no-milk" → "Dairy-Free"`. 📄
5. **Post-processing + validation**: apply checks to prevent invalid outputs; then run **manual audits** on batches to measure quality. 📄
6. **Translate structured query into retrieval logic**: build a retrieval plan that enforces certain slots as hard constraints (MUST) and others as soft (SHOULD). 📄/🧠
7. **Retrieve candidates from the search index** (keyword + structured metadata). 📄/🧠
8. **Rank and render**: rankers consume the new query-understanding signals; improved retrieval changes engagement; the ranker is retrained and updated accordingly. 📄

### Sequence diagram (systems view)

```mermaid
sequenceDiagram
  participant U as User
  participant FE as Search frontend
  participant QU as Query understanding
  participant ANN as ANN taxonomy retrieval
  participant LLM as LLM service
  participant IDX as Search index
  participant R as Ranker

  U->>FE: Enter query text
  FE->>QU: Query text + user/context
  QU->>LLM: Prompt for slot-based segmentation
  LLM-->>QU: Slots + spans
  QU->>ANN: Embed + retrieve top taxonomy candidates
  ANN-->>QU: Candidate labels (controlled vocabulary)
  QU->>LLM: Prompt: pick canonical labels only
  LLM-->>QU: Entity links (canonical concepts)
  QU->>IDX: Retrieval plan (filters + boosts)
  IDX-->>QU: Candidate documents
  QU->>R: Candidates + features + query signals
  R-->>FE: Ranked results
  FE-->>U: Results page / carousel
```

## 5. Deep dive — internals

### 5.1 Document understanding: why the knowledge graph matters

📄 From the source: DoorDash documents (items/stores) are enriched with **metadata** derived in part from knowledge graphs for food and retail. That metadata includes attributes like dietary preference, category, quantity, and flavor.

🧠 Engineering knowledge: the key trick is that once you have canonical attributes, retrieval becomes “database-like”:

- **Hard filters**: `dietary = dairy_free`
- **Soft boosts**: `flavor = vanilla` (boost)
- **Facets/filters UI**: the same attributes power filter chips and analytics.

📄 From the related source: DoorDash also uses LLMs to build and enrich its product knowledge graph (e.g., brand extraction, organic labeling, generalized attribute extraction) using pipelines that combine in-house models, LLM extraction, and duplicate detection via retrieval of similar entities. ([Product KG with LLMs](https://careersatdoordash.com/blog/building-doordashs-product-knowledge-graph-with-large-language-models/))

### 5.2 Query segmentation: PMI/n-grams vs LLMs-with-structure

📄 From the source: classical segmentation methods (PMI, n-grams) degrade on ambiguous multi-entity queries. LLMs can do better *if guided*.

🧠 Engineering knowledge: slot-structured outputs help because they:

- Reduce ambiguity (“vanilla ice cream” can be decomposed into both `Flavor` and `Product_Category`).
- Provide a schema that downstream systems can validate.
- Allow incremental rollout: you can introduce one slot (dietary) first and expand.

### 5.3 Entity linking with “constrained RAG”

📄 From the source: DoorDash constrains entity linking using a controlled vocabulary and supplies candidates via ANN retrieval, then asks the LLM to choose from those candidates.

🧠 Engineering knowledge: this is a pattern worth naming explicitly:

- **Step A (retrieval)**: fetch a small set of valid, relevant labels (limits context size + reduces noise).
- **Step B (generation/selection)**: use an LLM to pick/format the answer, *but only among the allowed set*.

This behaves more like **classification** than free-form generation.

#### Worked mini-example: “no-milk” → “Dairy-Free”

💭 Assumption / hypothetical: Suppose the ANN retriever returns these candidate concepts:

- `"Dairy-Free"` (id: 17)
- `"Vegan"` (id: 44)
- `"Lactose-Free"` (id: 81)
- `"Sugar-Free"` (id: 103)

The constrained LLM prompt can be “choose exactly one label id from the list, then output JSON”.

Why this helps:

- If the LLM wants to hallucinate `"Non-Dairy"` (not a canonical label), it can’t: it must select from the list.
- If the ANN list is missing `"Dairy-Free"`, you’ll see systematic errors (retriever recall issue) rather than opaque “LLM magic”.

### 5.4 Turning taxonomy signals into retrieval logic (MUST/SHOULD)

📄 From the source: DoorDash wants dietary restrictions to take precedence; they propose enforcing such attributes as MUST while others are SHOULD.

🧠 Engineering knowledge: you can implement this in any index that supports boolean queries and boosting.

#### Example retrieval plan

Given linked entities:

- `Dietary_Preference = Dairy-Free`
- `Product_Category = Ice cream`
- `Flavor = Vanilla`
- `Quantity = Small` (maybe weak / ambiguous)

A retrieval plan might be:

- **MUST**: `Dietary_Preference:Dairy-Free`
- **MUST**: `Product_Category:"Ice cream"`
- **SHOULD**: `Flavor:Vanilla` (boost)
- **SHOULD**: lexical match on “vanilla” in title/description (boost)
- **OPTIONAL**: quantity constraints (or use it only for ranking)

This yields high precision for the safety-critical attribute, while keeping recall for preferences.

### 5.5 Evaluations and online metrics: why “manual audit + A/B” is common

📄 From the source:

- DoorDash adds post-processing steps to prevent hallucinations.
- They run **manual audits** on each batch of processed queries.
- They report online improvements:
  - ~30% increase in “popular dish carousel” trigger rate after retrieval improvements.
  - >2% increase in Whole Page Relevance (WPR) for dish-intent queries.
  - retraining rankers on new engagement further improved WPR (+1.6%). 📄

🧠 Engineering knowledge: for query understanding, offline metrics are hard because:

- The “correct” segmentation can depend on product supply in the user’s geo.
- Multiple interpretations can be acceptable (underspecified queries).
- You need to measure user outcomes (click, order, satisfaction), not just label accuracy.

### 5.6 Memorization vs generalization: the “long tail” constraint

📄 From the source: batch inference over a fixed query set can be accurate but doesn’t scale; it becomes stale and hard to maintain. Generalizing methods (embedding retrieval, heuristics, statistical models) handle unseen queries better. A hybrid is best.

🧠 Engineering knowledge: this is fundamentally a **systems problem**:

- **If you run LLM inference for every query**, latency/cost explode.
- **If you precompute everything**, freshness/coverage fail.
- Hybrids commonly look like:
  - Precompute popular queries.
  - Fall back to lightweight models + lexical retrieval.
  - Use LLMs selectively (only ambiguous queries, only when confidence is low, only for specific slots like dietary).

## 6. Scaling & performance math

💭 Assumption / hypothetical: Suppose DoorDash global search serves:

- Peak **20k QPS** search queries (across regions)
- Average query understanding budget: **20 ms p99** on the critical path

### Why “LLM-in-the-loop” must be selective

If you add an LLM call of even **200 ms p99**, you likely blow the end-to-end latency SLO unless:

- You do it asynchronously (not on the critical path), or
- You cache heavily, or
- You only run it for a small fraction of queries.

### Candidate-then-select reduces token and latency costs

📄 From the source: they retrieve top ~100 taxonomy candidates to fit in the context window and reduce prompt noise.

🧠 Engineering knowledge: if your taxonomy has 100k concepts, listing them all is impossible; retrieving 100 turns the problem into:

- ANN search latency (often a few ms to tens of ms, depending on index + hardware)
- A small LLM prompt (hundreds to a few thousand tokens)

### Cacheability

🧠 Engineering knowledge:

- Popular queries repeat (head of distribution). Cache:
  - `query_text → linked entities`
  - `segment → canonical label`
- But beware **staleness** when taxonomies change; cache keys often include a taxonomy version.

## 7. Design decisions & alternatives

| Approach | Pros | Cons | When to use |
| --- | --- | --- | --- |
| **Pure lexical (BM25)** | Fast, interpretable, easy to constrain | Weak semantic matching, synonyms | When you have strong text fields + good analyzers |
| **Pure embeddings retrieval** | Great semantic recall | Hard to enforce hard constraints; can violate dietary | When recall is primary and constraints are weak |
| **LLM end-to-end retrieval** | Strong understanding | Cost/latency, hallucinations, hard to debug | Rare in high-QPS search; maybe for low-QPS assistants |
| **Hybrid (lexical + structured KG + selective LLM)** | Best of both; controllable | Complex; multiple failure modes | DoorDash-like marketplaces with policy constraints |

📄 From the source: DoorDash explicitly chooses a **flexible hybrid system** (keyword retrieval + robust query/document understanding) to enforce rules like “vegan only”.

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
| --- | --- | --- | --- | --- |
| **LLM outputs invalid label** | Post-processing validation fails; audit | Wrong filters → bad results | Fall back to lexical retrieval | Constrain outputs; candidate lists; schema validation |
| **ANN retriever misses true label** | Systematic audit errors on a slot | Hard constraints misapplied | Expand candidate set; improve embeddings | Monitor recall; taxonomy coverage checks |
| **Taxonomy changed (rename/merge)** | Spike in “unknown concept” | Cache becomes stale | Invalidate caches by taxonomy version | Versioned concepts; migration tools |
| **Query intent misclassified (wrong vertical)** | Downstream retrieval quality drop | Query hits wrong index | Fallback to multi-vertical retrieval | Confidence thresholds; multi-armed intent model (if needed) |
| **Ranker not updated for new signals** | Online metrics regress after retrieval change | Relevance instability | Retrain ranker; feature pipelines | Staged rollouts; counterfactual evaluation |

🧠 Engineering knowledge (operational tips):

- Add an “explain” debug view: show slots, linked entities, and which were MUST/SHOULD.
- Treat query-understanding as a versioned feature: roll out with canaries.
- Keep a safe fallback path that does not depend on LLM services.

## 9. Critical evaluation

- **Strengths**
  - 📄 Strong hallucination mitigation via controlled vocabulary + ANN candidate lists.
  - 📄 Clear integration point: query understanding becomes a structured signal for retrieval + ranking.
  - 🧠 Debuggability improves: you can inspect slots/labels and reason about errors.

- **Weaknesses / hidden assumptions**
  - 🧠 Your taxonomy must be *high quality* and have coverage; otherwise, “constraint to controlled vocabulary” becomes “constraint to wrong vocabulary”.
  - 🧠 ANN retrieval quality becomes a new bottleneck; embedding drift can silently degrade.
  - 📄 Manual audits do not scale perfectly; you need smart sampling (head + tail, sensitive slots).

- **Improvements**
  - 🧠 Add confidence scores per slot + per linked entity; use them to decide MUST vs SHOULD dynamically.
  - 🧠 Introduce “abstain” for LLM: if no candidate is good, don’t force a bad label.
  - 🧠 Use weak supervision signals (click/order) to learn which attributes are truly hard constraints for users.

## 10. Interview angle (Staff / Principal)

### How to present this design in an interview

- **Frame the problem**: compound queries + hard constraints + long-tail language.
- **Explain the hybrid**:
  - lexical retrieval for speed
  - structured metadata for precision
  - LLMs for translating text → structure (selectively + constrained)
- **Focus on operationalization**: evaluation, audits, fallbacks, and ranker feedback loops.

### Follow-up questions with model answers

- **Q: Why not just use embeddings for retrieval?**  
  **A:** Embeddings optimize semantic similarity, not policy constraints. For dietary restrictions, you want strict filtering. Hybrid retrieval uses structured attributes as hard constraints and embeddings/lexical signals for recall. (📄/🧠)

- **Q: How do you reduce LLM hallucinations?**  
  **A:** Turn free-form generation into constrained selection: supply a candidate list from the KG (ANN), require the output to be one of those candidates, validate schema, and keep a fallback path. (📄/🧠)

- **Q: How do you evaluate query understanding?**  
  **A:** Combine manual audits for precision on critical slots with online A/B tests for user outcomes. Offline metrics alone won’t capture ambiguity and marketplace supply constraints. (📄/🧠)

### Common mistakes

- **Treating LLM output as ground truth** without validation and controlled vocabularies.
- **Ignoring feedback loops**: retrieval changes behavior; rankers must be retrained and monitored.
- **No fallback path**: coupling search availability to LLM inference availability is risky.

## 11. Key insights & reusable patterns

- **Constrained RAG for classification**: ANN shortlist + LLM selection.
- **Turn “semantic understanding” into structured features** that retrieval/ranking can consume deterministically.
- **MUST vs SHOULD is a powerful product knob** for “hard constraints vs preferences”.

## 12. Common misconceptions

- **“LLMs replace search engines.”**  
  In high-QPS search, LLMs are more often used as *feature generators* or *query translators*, not as the retrieval engine itself. 🧠

- **“If we constrain outputs, we lose LLM power.”**  
  Constraining outputs often *increases* usefulness by making results reliable and debuggable. 🧠

## 13. Revision cheat sheet

- **Goal**: compound queries → structured constraints.
- **Core pipeline**: LLM slot segmentation → ANN candidate labels → constrained entity linking → MUST/SHOULD retrieval plan → ranker.
- **Safety**: controlled vocabulary + validation + audits + fallbacks.
- **Scaling**: selective inference + caching + versioned taxonomies.

## 14. Self-test questions

<details><summary>Why does DoorDash use a controlled vocabulary for LLM outputs?</summary>
Because free-form LLM outputs can hallucinate non-existent concepts. Restricting outputs to known taxonomy concepts makes the system precise, consistent with the knowledge graph, and easier to validate/debug. 📄/🧠
</details>

<details><summary>What does ANN retrieval buy you in the entity-linking prompt?</summary>
It narrows the choice set to a small list of plausible, valid labels (fits in the context window, reduces noise), turning the LLM’s job into selecting the best match rather than inventing new labels. 📄/🧠
</details>

<details><summary>Give an example of MUST vs SHOULD for the query “small no-milk vanilla ice cream”.</summary>
MUST: `Dietary_Preference=Dairy-Free`, `Product_Category=Ice cream`. SHOULD: `Flavor=Vanilla` and lexical “vanilla” match; Quantity may be used as a weak boost or handled in ranking. 📄/🧠
</details>

<details><summary>What’s the “memorization vs generalization” issue in LLM query understanding?</summary>
If you batch-infer on a fixed query set you get high accuracy but poor freshness/coverage on new queries; if you infer online for everything you get latency/cost problems. A hybrid approach uses caching, selective inference, and lightweight generalizing methods. 📄/🧠
</details>

## References

- DoorDash — [How DoorDash leverages LLMs for better search retrieval](https://careersatdoordash.com/blog/how-doordash-leverages-llms-for-better-search-retrieval/)
- DoorDash — [Building DoorDash’s product knowledge graph with large language models](https://careersatdoordash.com/blog/building-doordashs-product-knowledge-graph-with-large-language-models/)
- Apache Lucene — [Index package summary (segments, postings, doc values, points)](https://lucene.apache.org/core/8_11_4/core/org/apache/lucene/index/package-summary.html)
- Apache Lucene — [KNN float vector field (HNSW)](https://lucene.apache.org/core/9_12_3/core/org/apache/lucene/document/KnnFloatVectorField.html)
