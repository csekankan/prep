# A deep dive on deep search (Figma) — Explained

> **Source:** [A deep dive on deep search](https://www.figma.com/blog/deep-search/) · Figma (Shloak Jain) · 2020-07-21  
> **Related sources used:** [Elasticsearch arrays](https://www.elastic.co/guide/en/elasticsearch/reference/8.19/array.html) · [Elasticsearch `text` field type](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/text) · [Elastic blog: Practical BM25 (variables)](https://www.elastic.co/blog/practical-bm25-part-2-the-bm25-algorithm-and-its-variables)  
> **Access notes:** Fully accessible via WebFetch. (Images omitted by extractor; all technical text was accessible.)  
> **Reading time:** ~40–55 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

**Who wrote it and what they shipped.** The post is by **Shloak Jain** (Figma engineer). It explains “**deep search**”: a feature that lets you search for a file by **words inside the file**, not just the file name or metadata. If you remember a phrase from a design (“Important Text 1” / a snippet of copy), deep search returns files that contain that phrase anywhere in their internal document structure.

**Why this was hard at Figma.** Figma runs in the browser, but the file contents are stored server-side. Their earlier search work (including “Universal Search”) mainly indexed **metadata** stored in a database (file title, creator, etc.). The classic pipeline for that looks like:

1. Tail database tables for changes.
2. Stream changed IDs through a messaging system.
3. Indexers read the latest DB rows and write documents into an **Elasticsearch** cluster.

That works for metadata, but it doesn’t work for “text inside the design” because Figma file contents live elsewhere.

**Where the “real” content lives.** Figma files (they call them “**Fig files**”) are stored as a `.fig` document type in **Amazon S3**. A `.fig` file is basically a **tree**: each node is an object like a frame/rectangle/vector/text, and nodes have properties. To index text, you have to:

- fetch the `.fig` file from S3,
- walk the whole tree (can be thousands of nodes),
- extract text node contents,
- and then index it.

That’s computationally expensive compared to reading metadata rows from a database.

**The key product/infra tradeoff: staleness vs cost.** Figma autosaves frequently (they say a save happens about **every 30 seconds** while editing). Recomputing “all text in the file” on every save would be too expensive. So they made a deliberate tradeoff:

- Accept that deep search can be **stale for a short time**, and
- **deduplicate** file changes and process them in batches.

Their approach: deduplicate file changes **every hour**, then send the “latest version” of those changed files to be processed by **file-analyzer workers** (a worker platform they originally built for **Design System Analytics (DSA)**).

**How the deep search index is built (step by step).**

1. Every hour, pick the set of files that changed in that window (deduplicated).
2. For each file, a **file-analyzer worker** opens it from S3 and walks the `.fig` tree.
3. The worker extracts only **text nodes** and ignores other node types.
4. It hands extracted text to the deep-search indexer.
5. The indexer writes one Elasticsearch “document” per file, with a multi-value field like:
   - `text_instances: ["Important Text 1", "Important Text 2", "Important Text 3", ...]`

That’s the core trick: a query match can hit any entry in `text_instances`, and the file becomes retrievable by the words inside it.

**What to index vs what is just noise.** They emphasize that deep search is “art as much as science.” They experimented with variants to decide what improves search vs what just adds noise. Two concrete conclusions they share:

- **Page names often aren’t useful**: pages tend to be generic (“Idea”, “Rough draft”, “Final”), so indexing page names adds little signal compared to indexing actual content.
- **Component instances matter, and frequency matters**: they debated deduplicating text by ignoring component instances (since instances are copies of a main component). Deduplicating would shrink the index, but they decided to keep instances because repeated text should rank higher. Their example: if a string appears **100 times** in a file, it should rank higher than a file where it appears once.

**Who built it.** Shloak notes the working group was small. He started on infrastructure investigation (as an intern at the time), then partnered with **Stella** (collaboration team) to productize it. He also credits **Lizhi** (infra) for keeping file search performant, and describes coordination across infra and data science for rollout.

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| Figma | Web-based collaborative design tool whose internal file contents are indexed for deep search. |
| Deep search | Feature that lets users find files by text content inside the file, not just metadata like name/creator. |
| Universal Search | Earlier Figma search improvements focused on metadata and discovery; deep search builds on this direction. |
| Design System Analytics (DSA) | Prior system whose “file-analyzer worker” platform deep search reuses for heavy periodic file processing. |
| Metadata | Database-stored fields like file title, team id, folder name, creator; cheaper to index than full file content. |
| Search index | An Elasticsearch/Lucene index storing documents (files) and fields used for retrieval. |
| Elasticsearch | Search engine (Lucene-based) used to index and query metadata and extracted in-file text. |
| Inverted index | Core search data structure mapping tokens → documents; makes queries fast once content is indexed. |
| Document (in search) | The unit indexed in Elasticsearch; here it is a Figma file (not the `.fig` format). |
| Field (in search) | A named attribute on the indexed document, such as `name` or `text_instances`. |
| `text` field type | Elasticsearch field type used for full-text search (tokenization + scoring). |
| Arrays (multi-value fields) | Elasticsearch supports multiple values per field; each value is indexed for matching. |
| `text_instances` | The multi-value field holding extracted strings from every text node in a file. |
| BM25 | Default Lucene/Elasticsearch ranking function; term frequency and other factors influence score. |
| Term frequency (tf) | BM25 component; repeated occurrences can boost ranking (with saturation). |
| Autosave (≈30 seconds) | Figma saves frequently during editing; indexing on every save would be too expensive for deep search. |
| Staleness | How out-of-date deep search results may be; accepted briefly to avoid excessive compute. |
| Deduplication (hourly) | Coalescing many changes into one “latest file version” per hour before heavy processing. |
| Indexing cadence | How often the system rebuilds/updates the deep search index for changed files. |
| Messaging system | The system used in regular search to stream changed IDs from database changes to indexers. |
| Regular search indexing pipeline | The metadata-only pipeline: tail DB tables → message IDs → indexers pull DB rows → index ES. |
| Fig file | Figma’s internal term for its file representation; stored as `.fig` documents in S3. |
| `.fig` document | The file format stored in S3; treated as a tree that must be walked to extract text. |
| Amazon S3 | Object storage where `.fig` files are stored and retrieved for deep search processing. |
| Tree of nodes | The structural view of a `.fig` file: nodes represent objects with properties and child relationships. |
| Node types | Objects like frames, rectangles, vectors, or text; deep search only extracts text nodes. |
| Text node | Node containing user-visible text; its content becomes entries in `text_instances`. |
| Walking the tree | Traversing all nodes in a `.fig` file to find text nodes; expensive for large files. |
| File-analyzer workers | Worker fleet that opens files and extracts information (text for deep search; other signals for DSA). |
| Worker | Background process that runs compute-heavy tasks off the user-facing critical path. |
| Component | A reusable design element; instances are copies placed throughout files. |
| Instance (component instance) | A placed copy of a component; deep search indexes text from instances too. |
| Deduplicating instances | The idea of ignoring instance text to shrink the index; rejected because frequency matters. |
| Index size | Storage footprint of the Elasticsearch index; can be reduced by dedupe but may harm ranking quality. |
| Noise | Indexed content that hurts search quality more than it helps; they found page names often add noise. |
| Page name | A label for pages within a file; often generic (“Idea”, “Final”) and less useful than content text. |
| Ranking | Ordering search results; influenced by BM25 scoring and frequency of matched text. |

## TL;DR (5 bullets max)

- 📄 Figma’s “deep search” indexes **text inside .fig files** (stored in S3), not just metadata in SQL tables. A worker opens a file, walks its object tree, extracts text nodes, and indexes them into Elasticsearch.  
- 📄 Because recomputing “all text in a file” is expensive and saves happen every ~30 seconds, Figma **deduplicates file changes hourly** and accepts temporary staleness to save massive compute.  
- 📄 Text is stored as a **multi-value Elasticsearch field** `text_instances` (one value per text node), so a file matches when any text node matches.  
- 📄 They chose to index **component instances too**, deliberately *not* deduplicating repeated text: frequency should boost ranking (a string repeated 100× should rank higher).  
- 🧠 Under the hood, this is a classic split: **heavy content extraction offline** + **fast inverted-index query online**, with careful “what to index” decisions to avoid noise.

## 1. Prerequisites — concepts you need first

### What “search indexing” really means
🧠 A search index (Elasticsearch/OpenSearch) is primarily an **inverted index**:
- Documents (here: “files”) have fields (here: `name`, `folder_name`, `text_instances`, …).
- Text fields are **analyzed** into tokens; the index maps token → list of matching document IDs.

### Elastic `text` fields and arrays
📄 In Elasticsearch, there is no special “array” type; any field can hold multiple values of the same type. A `text` field can hold an array of strings and ES indexes each value. ([arrays docs](https://www.elastic.co/guide/en/elasticsearch/reference/8.19/array.html), [`text` field type](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/text))

### BM25 ranking (why “frequency” matters)
🧠 Lucene/Elasticsearch default scoring is BM25. One important term is term frequency \(tf\): a term that occurs more often in a document usually boosts its score, with saturation. (Background: [Practical BM25](https://www.elastic.co/blog/practical-bm25-part-2-the-bm25-algorithm-and-its-variables))

## 2. The problem

### Context and requirements
📄 Before deep search, Figma search mainly operated on **metadata in a database** (file name, folder, creator). The indexing pipeline tails DB tables, streams changed IDs through a messaging system, and indexers read the latest DB rows and write to Elasticsearch. (From the source)

📄 Deep search is about a different user intent:
- Users remember **snippets of copy** or an idea, not the file name.
- They want search results based on **text inside designs**, anywhere in the file. (From the source)

### Why metadata-only indexing isn’t enough
📄 Figma’s “Fig files” (their internal name) are stored as a **`.fig` document type in Amazon S3** and can be thought of as a **tree of nodes** (frame, rectangle, vector, text, …), each with properties. (From the source)

To search inside the file, you must:
- retrieve the `.fig` from S3, and
- walk potentially **thousands of nodes** and extract text. (From the source)

### Why naive “index every save” is too expensive
📄 Figma saves edits about every **30 seconds**, so indexing deep contents at the same cadence would do enormous duplicated work. (From the source)

## 3. The solution at a glance

```mermaid
flowchart LR
  DB["Relational DB (metadata)"] --> Tail["CDC / table tailing"]
  Tail --> MQ["Messaging"]
  MQ --> MetaIndexer["Metadata indexer"]
  MetaIndexer --> ES["Elasticsearch (search index)"]

  S3["S3 (.fig files)"] -->|Hourly dedup list| FileAnalyzer["File-analyzer workers"]
  FileAnalyzer --> DeepIndexer["Deep-search indexer"]
  DeepIndexer --> ES
```

📄 Figma keeps the existing metadata indexing pipeline, but adds a second pipeline that periodically opens `.fig` files and indexes `text_instances` into Elasticsearch. (From the source)

## 4. How it works — step by step

### Running example
💭 You worked on a signup flow months ago. You remember the microcopy “Reset password” but not the file name.

You type: **reset password**

### Indexing flow (offline / periodic)

1. 📄 The system identifies which files changed recently.
2. 📄 Because saves happen every ~30 seconds, Figma **deduplicates all file changes every hour** and processes only one “latest version per file per hour”. (From the source)
3. 📄 A **file-analyzer worker** (originally built for “Design System Analytics”) downloads the `.fig` from S3 and walks the node tree. (From the source)
4. 📄 It extracts the contents of **text nodes** and ignores other node types. (From the source)
5. 📄 It sends the extracted text node strings to the deep search indexer.
6. 📄 The deep search indexer writes a document to Elasticsearch with a multi-value field `text_instances` containing one string per text node. (From the source)

Example document shape (from the source):

```json
{
  "id": 123,
  "folder_id": 28,
  "team_id": 456,
  "text_instances": [
    "Important Text 1",
    "Important Text 2",
    "Important Text 3"
  ]
}
```

### Query flow (online)

1. 🧠 You issue a query against Elasticsearch over `text_instances` (and likely other metadata fields).
2. 🧠 ES analyzes “reset password” into tokens, finds documents whose `text_instances` contain those tokens, scores them (BM25), and returns top hits.
3. 📄 Figma’s ranking intention: if a string appears **many times** in a file (e.g., 100 instances of the same component), that file should rank higher than a file with the string once. (From the source)

## 5. Deep dive — internals

### 5.1 Why `text_instances` is modeled as a multi-value field
📄 They store “each text node’s contents” into an ES multi-value field labeled `text_instances`. (From the source)

🧠 Why this is a pragmatic fit:
- You avoid complex nested schemas for “file → pages → layers → text nodes”.
- ES’s natural unit is a **document**; keeping “one doc per file” avoids cross-doc joins.
- Arrays of strings are natural in ES; they’re indexed as multiple values of the same field. (See [arrays docs](https://www.elastic.co/guide/en/elasticsearch/reference/8.19/array.html))

🧠 A nuance you should know:
- ES inserts a `position_increment_gap` between array elements. This matters for phrase queries spanning across elements (generally they won’t match across elements). For deep search, this is often acceptable because a phrase should be within a text node, not across two different nodes.

### 5.2 The compute driver: “walk the file tree”
📄 Retrieving a `.fig` and walking it is “extremely computationally expensive” because the file may have thousands of nodes. (From the source)

🧠 What is expensive here (typical costs)
- Parsing + validating the file format
- Traversing a large object graph
- Extracting and normalizing text (case folding, whitespace, maybe language handling)
- Potential decompression (if stored compressed)
- Cold reads from object storage (S3)

### 5.3 Hourly dedup is a systems tradeoff, not a search trick
📄 They chose to allow deep search results to be “stale for a short amount of time” to save “a significant amount of duplicated work.” (From the source)

🧠 How to frame this as a design decision:
- **Correctness requirement**: results eventually reflect edits.
- **Freshness requirement**: bounded staleness (they pick ~hour-ish).
- **Cost requirement**: avoid \(O(\text{saves})\) recomputation.

This is a classic “indexing cadence” decision: if the marginal value of minute-level freshness is low for the feature, you buy massive cost reduction.

### 5.4 “What should we index?” is the real product+infra coupling
📄 They debated whether to store instances vs only main components, page names vs layer text, etc. They found page names often generic (“Idea”, “Rough draft”, “Final”) and lower signal than actual page content. (From the source)

📄 They decided **instances matter** and **frequency matters**, despite index-size growth; they wanted a file with “Figma is cool” repeated 100× to rank higher. (From the source)

🧠 Search ranking is where infra meets UX:
- Indexing fewer things reduces cost but can harm recall.
- Indexing too much adds noise and harms precision.
- Sometimes you intentionally keep duplicates because ranking benefits.

## 6. Scaling & performance math

### 6.1 Why “index every save” multiplies cost
📄 Autosave cadence is ~30 seconds. (From the source)

💭 Hypothetical math to illustrate the dedup win (not Figma numbers):
- Suppose an active file is edited for 2 hours.
- Saves every 30s ⇒ 240 saves.
- Deep indexing requires parsing+walking thousands of nodes each time.

If you index every save, you do ~240× the work per file-session. Hourly dedup reduces that to ~2 indexing runs, a **~120× reduction** for that session.

### 6.2 Index size vs ranking quality
📄 They considered de-duplicating instances to shrink index size, but kept them to allow frequency-based ranking. (From the source)

🧠 Rough storage intuition (hypothetical):
- If a file has \(N\) text nodes, you store \(N\) strings in `text_instances`.
- Duplicating instances can increase \(N\) dramatically; it’s a conscious cost tradeoff to improve ranking.

## 7. Design decisions & alternatives

| Approach | Pros | Cons | When it wins |
| --- | --- | --- | --- |
| 📄 Hourly dedup + offline extraction | Big compute savings; simpler rollout | Bounded staleness | When “minutes-late” results are acceptable |
| Index every save | Fresh results | Massive compute cost; noisy intermediate states | For mission-critical, high-freshness search |
| Client-side extraction upload | Server saves compute | Privacy/security risk; inconsistent clients | If clients can safely compute/submit features |
| Store “bag of words” instead of strings | Smaller index | Harder debugging/snippets; may harm phrase search | If you only need keyword matching |
| Nested per-node docs (one doc per text node) | Better per-node results | Joins/aggregation complexity; more docs | If you want to jump to exact layer occurrence |

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
| --- | --- | --- | --- | --- |
| File-analyzer backlog | Worker queue depth; S3 read latency | Staler results | Autoscale workers; prioritize recent files | Capacity planning; backpressure |
| Parser crash on malformed file | Error rate; specific file IDs | Missing deep results for those files | Quarantine + retry; fix parser | Fuzzing; schema validation |
| Partial extraction (miss some text nodes) | Differential checks vs ground truth | Lower recall | Fix traversal/extraction; reindex | Golden tests with known `.fig` fixtures |
| Excessive noise (index too much) | Search satisfaction metrics | Poor precision | Adjust extraction policy | A/B experiments; feature flags |
| Hot team / hot files | Disproportionate compute | Starvation of others | Per-tenant rate limits; fairness | Sharded queues per tenant |

## 9. Critical evaluation

### Strengths
- 📄 Uses a proven approach: batch extraction + inverted index. (From the source)
- 📄 Explicitly chooses staleness to control cost. (From the source)
- 📄 Product-driven indexing decisions (instances, page names) tied to observed user behavior. (From the source)

### Weaknesses / risks
🧠
- Hourly dedup can frustrate “I *just* changed text” workflows (e.g., handoff).
- Treating “file” as the doc makes it harder to highlight *where* inside a huge file the match occurs (unless you also store location metadata— not described in the source).
- Index growth from instances can become a cost cliff unless managed.

### Practical improvements (hypothetical)
💭
- Two-tier freshness: a cheap “recent edits” auxiliary index for the last N minutes, merged at query time.
- Store lightweight location metadata (node IDs) for top matches to enable deep-linking to layer.

## 10. Interview angle (Staff / Principal)

### How to present this design
Frame it as: “How do we search inside a complex binary-ish document stored in object storage?”
- Separate **content extraction** from **query serving**.
- Pick a freshness SLA (hourly) based on cost/value.
- Choose the indexing unit (“one doc per file”) to match ES strengths.

### Follow-up questions with model answers

1) **Why did they deduplicate hourly instead of reacting to every save?**  
📄 Because opening + walking `.fig` files is expensive and saves happen every ~30 seconds; hourly dedup avoids duplicated work at acceptable staleness. (From the source)

2) **Why keep instances if it increases index size?**  
📄 Because frequency should influence rank; repeated strings should rank a file higher. (From the source)  
🧠 This aligns with BM25’s term frequency contribution.

3) **What is the indexing “document” here and why?**  
🧠 The ES document is the file. That keeps queries fast and avoids cross-document joins.

### Common mistakes
- Picking freshness targets without quantifying compute cost multipliers.
- Indexing “everything” and drowning relevance in noise.
- Not instrumenting backlog → staleness and letting it silently degrade.

## 11. Key insights & reusable patterns

- Heavy content extraction belongs in **batch/async pipelines**.
- Decide freshness as a **product/infra contract**.
- Index design is about **what not to index** as much as what to index.

## 12. Common misconceptions

- “Search is just Elasticsearch.”  
🧠 Elasticsearch is the last mile; the hard part is extraction, data modeling, and relevance decisions.

- “Duplicates are always bad.”  
🧠 Sometimes duplicates encode useful relevance signal (frequency).

## 13. Revision cheat sheet

- 📄 Metadata search: CDC → indexer → ES.  
- 📄 Deep search: hourly dedup → file-analyzer opens `.fig` from S3 → extracts text nodes → `text_instances[]` in ES.  
- 📄 Staleness is intentional to control compute.  
- 📄 Instances are indexed; frequency affects rank.

## 14. Self-test questions

1) Why is deep search expensive compared to metadata search?  
<details><summary>Answer</summary>
Because metadata search reads small DB rows, while deep search must fetch and parse a `.fig` file from S3 and traverse thousands of nodes to extract text.
</details>

2) What tradeoff did hourly dedup make explicit?  
<details><summary>Answer</summary>
Less compute and duplicated work in exchange for bounded staleness (results can lag edits by up to about an hour).
</details>

3) Why does indexing component instances improve ranking?  
<details><summary>Answer</summary>
Because repeated text increases term frequency; the system’s intended behavior is to rank files higher when matching text appears many times.
</details>

## References

- Figma: [A deep dive on deep search](https://www.figma.com/blog/deep-search/)  
- Elasticsearch: [Arrays](https://www.elastic.co/guide/en/elasticsearch/reference/8.19/array.html)  
- Elasticsearch: [`text` field type](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/text)  
- Elastic blog: [Practical BM25 — algorithm variables](https://www.elastic.co/blog/practical-bm25-part-2-the-bm25-algorithm-and-its-variables)
