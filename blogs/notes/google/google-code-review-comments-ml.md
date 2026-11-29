# Resolving Code Review Comments with ML (Google) — Explained

> **Source:** [Resolving code review comments with ML](https://research.google/blog/resolving-code-review-comments-with-ml/) · Google Research · 2023-05-10  
> **Related sources used:** [Resolving Code Review Comments with Machine Learning (ICSE-SEIP’24, DOI)](https://doi.org/10.1145/3639477.3639746) · [Google Research publication page](https://research.google/pubs/resolving-code-review-comments-with-machine-learning/) · [Large sequence models for software development activities (DIDACT)](https://research.google/blog/large-sequence-models-for-software-development-activities/)  
> **Access notes:** All listed sources were accessible via fetch. The DOI page itself is a landing page; methodological details are taken from the accessible ICSE paper text excerpt and the Google Research publication page.  
> **Reading time:** ~45 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

**Who and what.** Google Research describes a production system that suggests **code edits** to help authors resolve natural-language **code review comments**. The goal is to save time in a workflow that happens millions of times per year at Google scale.

**The pain (with their numbers).**
- Google sees **millions of reviewer comments per year**.
- Authors spend an average of **~60 minutes of active “shepherding” time** between sending a change for review and finally submitting it.
- In their measurements, the author’s active work time to address reviewer comments grows **almost linearly** with the number of comments.

Google’s claim is that there’s enough repeated “small fix” work (rename, refactor, add a check, adjust formatting, import, add a test) that ML can propose the edit directly from the comment text.

### How they frame the task: “predict the code edit”

**Turn comment resolution into an edit-prediction problem.** They train a model to predict the code edit needed to address a reviewer comment.
- The model is **pre-trained** on various coding and developer-activity tasks (examples they list include renaming a variable, repairing a broken build, editing a file).
- It is then **fine-tuned** for this specific task using reviewed code changes, the reviewer comments, and the edits the author actually made to address those comments.

**Why Google can do this (data advantage).** Google uses a **monorepo** (one repository for essentially all software artifacts), which lets them build training data from a very large corpus of real code changes across many languages and domains.

### Training iteration (what they changed to improve quality)

**Improve the dataset, not just the model.** They iterated on the training dataset itself:
- compared training on datasets with a single reviewer comment per file vs multiple comments per file,
- used classifiers to clean up training data, guided by a small curated dataset,
- selected models using offline **precision** and **recall** metrics.

### Serving + UX: making suggestions safe enough to trust

**They treated this like a product feature, not a demo.** They built serving infrastructure and a user experience designed around developer trust:
- explored UX alternatives using user studies,
- ran an internal beta and collected user feedback (including a **“Was this helpful?”** control next to suggestions),
- calibrated the final model for a **target precision of 50%** (they define this as “50% of suggested edits on the evaluation dataset are correct”).

They argue 50% is a practical balance: higher precision reduces how often suggestions show up (lower coverage), while lower precision shows more wrong edits and wastes time and erodes trust.

**High-level serving flow (as described).**
1. A new reviewer comment appears.
2. The system constructs model input in the same format used for training.
3. It queries the model to generate a suggested edit.
4. If the model is confident enough and additional heuristics are satisfied, the suggestion is sent to downstream systems.
5. Downstream systems (the code review UI and the IDE) display the suggestion and log events such as preview/apply.
6. A logging pipeline aggregates these events to compute funnel metrics like acceptance rates.

**Why there are two surfaces: code review tool + IDE.**
- The code review tool integration is “best” for streamlined review (low friction).
- The IDE integration supports a critical edge case: when the code has changed since the review snapshot, the IDE can present a **3-way merge** UI that merges the ML suggestion with the author’s local changes.

### Results (numbers reported in the blog)

**Offline + online are consistent.**
- Offline evaluation indicates the model addresses **52% of comments** at the **50% target precision** setting.
- Online metrics confirm similar coverage: they see model suggestions above confidence threshold for around **50% of relevant reviewer comments**.

**When shown, suggestions are often used.**
- **40%–50%** of all *previewed* suggested edits are *applied* by code authors.

**They fixed a “discoverability” problem using UX.**
- In beta, authors previewed only **~20%** of generated suggested edits.
- After introducing a prominent **“Show ML-edit”** button next to the reviewer comment, preview rate increased to **~40%** at launch.

**They handled conflicts explicitly.** They found many suggestions in the code review tool weren’t applicable because the author changed code during review. They added a button to open the IDE merge view; they then observed:
- **>70%** of those are applied in the code review tool,
- **<30%** are applied in the IDE.

**Quality vs quantity tradeoff improved acceptance.** Using “not helpful” feedback, they added serving-time heuristic filters to remove recurring failure patterns. They report “trading quantity for quality” increased real-world acceptance rates.

**Big-picture outcome.** They say results doubled the overall fraction of reviewer comments addressed with an ML-suggested edit from beta to full internal launch (a **2×** improvement). At Google scale, they frame this as automating resolution of **hundreds of thousands** of comments per year and saving **hundreds of thousands of hours annually** (their estimate).

**What’s next.** They mention a planned **12-week A/B experiment** across all Google developers to measure impact more rigorously, and they’re exploring:
- showing suggestions to reviewers while drafting comments,
- expanding IDE experiences so authors can ask for edits via natural-language commands.

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| **Google Research** | The org publishing the blog post describing the ML-suggested edits system for code review comments. |
| **Code review** | Process where a reviewer reads a proposed code change and requests improvements before it’s submitted/merged. |
| **Reviewer comment** | Natural-language feedback attached to a specific file/line range requesting a change. |
| **Comment resolution** | The author’s edits that address the reviewer’s request (and ideally satisfy the reviewer). |
| **Shepherding time** | The author’s active time spent driving a change through review until submission; blog reports ~60 minutes on average. |
| **ML (machine learning)** | Models trained from data to predict edits; used here to propose code changes from comment text. |
| **Large sequence model** | Model that maps an input token sequence (code + comment) to an output token sequence (edit). |
| **Text-to-text** | Framing where both input and output are sequences of tokens; in this case, predict a diff-like edit. |
| **Diff / patch** | Representation of changes as deletions (`-`) and insertions (`+`) around context lines. |
| **Multitask model** | One model trained across multiple tasks (rename, build repair, edits, review tasks) to learn broad code patterns. |
| **Transformer (T5-style)** | Encoder-decoder architecture referenced in the note; commonly used for sequence-to-sequence generation. |
| **DIDACT** | Google methodology for training large sequence models on many developer-activity tasks before fine-tuning to a target task. |
| **Pre-training** | Initial training phase on broad datasets/tasks to learn general representations before specializing. |
| **Fine-tuning** | Additional training on a narrower dataset for the target task (review comment resolution). |
| **Monorepo** | Single repository containing most code; enables building large training datasets across many projects/languages. |
| **Training dataset** | Collected examples used to train/validate the model (review snapshots, comments, and the edits applied). |
| **Classifier (data cleaning)** | Model used to filter/clean training examples to improve quality (reduce noise/mislabels). |
| **Offline evaluation** | Measuring metrics on held-out datasets (precision/recall, coverage) before deployment. |
| **Precision** | Fraction of shown suggestions that are correct; blog uses a target precision of 50%. |
| **Recall / coverage** | Fraction of eligible comments where the system can provide a suggestion above threshold (blog reports ~50%). |
| **Calibration / thresholding** | Choosing confidence thresholds so only sufficiently reliable suggestions are shown. |
| **Confidence score** | Model-derived estimate used to decide whether to show a suggestion. |
| **Heuristics (serving-time filters)** | Hand-built rules used to filter out known-bad suggestion patterns to protect trust. |
| **Serving infrastructure** | Production system that builds model inputs, queries the model, gates results, and returns suggestions to UI. |
| **Downstream systems** | The code review frontend and IDE that display suggestions and record user interactions. |
| **Code review frontend / UI** | The review tool interface where suggestions can be previewed and applied as part of the review flow. |
| **IDE** | Integrated development environment; used here for applying suggestions and handling conflicts via merge UI. |
| **3-way merge** | Merge method combining base version, local edits, and ML-suggested edits when code diverged since review. |
| **Merge view** | UI that lets a developer resolve conflicts between local changes and suggested edits. |
| **User study** | UX research method used to test different suggestion surfaces and interactions before broad rollout. |
| **Internal beta** | Early limited deployment inside Google used to gather feedback and measure funnel metrics. |
| **“Was this helpful?” feedback** | UI control used to collect explicit quality feedback; used to identify failure patterns. |
| **Funnel metrics** | Shown → previewed → applied tracking to understand real impact beyond offline metrics. |
| **Preview rate** | Fraction of generated suggestions that users open/inspect; blog reports ~20% in beta, ~40% at launch. |
| **Acceptance / apply rate** | Fraction of previewed suggestions that are applied; blog reports ~40–50%. |
| **Discoverability** | UX challenge where users don’t notice or try a feature; addressed with a “Show ML-edit” button. |
| **A/B experiment** | Controlled experiment (here 12 weeks) to measure causal impact on productivity and behavior. |
| **Supported languages** | The subset of programming languages/file types eligible for the feature; ineligible ones are filtered out. |
| **V1 / V2** | Versioning referenced in the note: later versions may change surfaces (e.g., reviewer-in-the-loop) and impact. |

## TL;DR (5 bullets max)

- **📄 From the source:** Google built and deployed an assistant that proposes **code edits** to resolve **line-level** code review comments; in production, **7.5% of all reviewer comments** are resolved via an **applied ML-suggested edit** (V2).  
- **📄 From the source:** The core modeling trick is to turn “comment resolution” into **text-to-text**: inline the review comment into the code (as a fake code comment) and predict the **diff-like edit** that resolves it.  
- **📄 From the source:** They train a **multitask T5-style Transformer** (via DIDACT) on billions of software-engineering examples (code review, edit prediction, build repair, etc.), then fine-tune/tune thresholds for the comment-resolution task.  
- **🧠 Engineering knowledge:** The hard part in production isn’t just the model; it’s **precision gating**, **UI trust**, **reviewer control**, and **conflict handling** (3-way merges) so users can safely accept suggestions.  
- **🧠 Engineering knowledge:** This is a canonical “LLM in workflow” system design: offline metrics (recall@X) + online funnel metrics (shown → previewed → applied) + guardrails to prevent rare but trust-destroying failures.

## 1. Prerequisites — concepts you need first

- **Code review + “comment resolution”**  
  **🧠 Engineering knowledge:** A reviewer leaves a natural-language comment anchored to a file/line range; the author edits code and replies “Done”, “Fixed”, etc. The “resolution” is the *code change* that makes the reviewer satisfied.

- **Diff / patch representation**  
  **🧠 Engineering knowledge:** A patch encodes edits as deletions (`-`) and insertions (`+`) around context lines. Predicting edits (instead of full files) can be shorter and closer to what dev tools apply.

- **Text-to-text Transformer (T5)**  
  **🧠 Engineering knowledge:** Encoder-decoder Transformer trained with cross-entropy to generate a target token sequence from an input token sequence.

- **Precision vs recall + thresholding**  
  **🧠 Engineering knowledge:** If you only show suggestions above a confidence threshold, increasing the threshold usually increases precision but reduces recall/coverage.

- **Competitive baseline idea (for evaluation)**  
  **🧠 Engineering knowledge:** For automation tools, “success” is rarely accuracy alone; it’s whether users *apply* the suggestion (acceptance), and whether it saves time without harming trust.

## 2. The problem

- **Context and requirements**
  - **📄 From the source:** Google sees **millions** of reviewer comments per year; authors spend meaningful “shepherding” time in review iterations.  
  - **📄 From the source:** The author’s *active work time* to address comments grows roughly linearly with number of comments.  
  - **🧠 Engineering knowledge:** A useful assistant must be:
    - **High precision** (wrong edits are costly and erode trust)
    - **Low friction** (easy to preview/apply)
    - **Integrated** into existing review/IDE flows
    - **Safe under concurrency** (code evolves while suggestions are computed)

- **Previous “architecture” and why it broke**
  - **📄 From the source:** Without ML, addressing comments is manual: read comment → search context → edit → rerun tests → reply.
  - **🧠 Engineering knowledge:** Traditional static analyzers/autofixers handle *tool-generated* findings well, but human comments are free-form and context-heavy (“please refactor for readability”).

- **Why the new solution is necessary**
  - **📄 From the source:** Many comments are simple and repetitive (typos, defensive checks, small refactors), so a model can propose edits directly.
  - **🧠 Engineering knowledge:** Even saving small edits matters at “millions of comments/year” scale because savings compound across engineers.

## 3. The solution at a glance

```mermaid
flowchart LR
  R["Reviewer writes line comment<br/>(Critique UI)"] --> E["Eligible? (line-level, human, supported file)<br/>filters + heuristics"]
  E -->|yes| I["Build model input:<br/>review snapshot + inline comment(s)<br/>+ task prompt"]
  I --> M["Text-to-text model (T5-style)<br/>predicts diff-like patch"]
  M --> G["Confidence + safety gating<br/>(precision threshold, heuristics)"]
  G -->|pass| S["Surface suggestion in UI:<br/>author and/or reviewer preview"]
  S --> A["Apply as patch to CL / workspace<br/>3-way merge if needed"]
  A --> L["Log funnel + feedback:<br/>shown → previewed → applied<br/>bugs/thumbs"]
  G -->|fail| N["No suggestion shown"]
```

- **📄 From the source:** Early versions generated suggestions asynchronously for authors; later (V2) suggestions appear for reviewers while typing so they can approve/reject before the author sees them.  
- **🧠 Engineering knowledge:** That reviewer-in-the-loop step is a “human verification layer” that increases trust and lets you lower model confidence thresholds without exposing low-quality suggestions to authors.

## 4. How it works — step by step

### Running example (we’ll trace throughout)

**💭 Assumption / hypothetical:** A reviewer leaves a comment on a C++ change: “check if `ptr` is nullptr before dereferencing”.

1. **📄 From the source:** The system listens for new reviewer comments.  
2. **📄 From the source:** It filters out ineligible comments (e.g., not line-anchored, automated-tool comments, unsupported file types).  
3. **📄 From the source:** It constructs the **model input** by taking the code snapshot and inserting the reviewer comment as a *synthetic* line comment at the anchor location, plus a task prompt like “Please fix the code-review comments.”  
4. **📄 From the source:** The model generates an **edit representation** (diff-like) as output.  
5. **📄 From the source:** The backend applies confidence thresholding (precision target) and additional heuristic filters (e.g., avoid risky delete-only edits).  
6. **📄 From the source:** The UI shows the suggestion; in V2, the reviewer can preview/approve it during comment entry.  
7. **📄 From the source:** If the author applies it and the CL state has diverged, the IDE can open a **3-way merge** to reconcile.  
8. **📄 From the source:** The system logs the funnel (predicted → previewed → applied) to measure impact.

```mermaid
sequenceDiagram
  participant Rev as Reviewer (UI)
  participant Crit as Critique (review system)
  participant Svc as ML Suggestion Service
  participant Model as DIDACT/T5 Model
  participant Auth as Author (UI/IDE)
  participant Log as Metrics/Logs

  Rev->>Crit: Add line comment
  Crit->>Svc: Notify new comment + snapshot id
  Svc->>Svc: Eligibility filters + input building
  Svc->>Model: Generate patch suggestion
  Model-->>Svc: Patch + confidence
  Svc->>Svc: Threshold + heuristic gating
  alt V2 reviewer preview enabled
    Svc-->>Rev: Show suggestion while typing
    Rev-->>Crit: Approve / reject
  end
  Svc-->>Auth: Surface suggestion in UI
  Auth->>Crit: Apply suggestion (or ignore)
  Crit-->>Log: Record shown/previewed/applied
```

## 5. Deep dive — internals

### 5.1 Problem formulation: “comment → edit” as text-to-text

- **📄 From the source:** Input = code snapshot + inline comment(s) inserted as code comments; output = **diff-like patch** that resolves the comment.  
- **📄 From the source:** They add a **task prompt** line at the top to support multitask training (“Please fix the code review comments.”).

**🧠 Engineering knowledge:** Why this representation works in production:
- It matches what dev tools can apply (patches) and what users can review quickly (diffs).
- It avoids generating an entire file (large output, higher risk of unrelated changes).
- It creates a single “language” (tokens) for both code and natural-language comments.

### 5.2 Context window fitting: pruning around the comment

- **📄 From the source:** To fit within context limits, they prune lines farthest from any inlined annotation, keeping more local context around the comment anchor.

**🧠 Engineering knowledge:** This is an “information locality” assumption: most fixes depend on nearby code. It can fail for cross-file refactors; production gating should downrank those.

### 5.3 DIDACT multitask training mixture

- **📄 From the source:** The model is a T5-style Transformer trained using **cross-entropy**, and tuned to maximize **exact sequence match** on the patch target.  
- **📄 From the source:** DIDACT mixes tasks such as:
  - Code review comment resolution
  - Edit prediction (snapshot → next snapshot)
  - Variable renaming
  - Code review comment prediction (location + content)
  - Build error repair
  - Span denoising (T5 pretraining objective)
- **📄 From the source:** Training corpus is **>3B examples**, with code review contributing **~60M examples** (with a more liberal inclusion set in pretraining than in fine-tuning/eval).

**🧠 Engineering knowledge:** Why multitask helps:
- It “teaches” the model general edit patterns (rename, refactor, fix build) that overlap with comment fixes.
- It provides dense self-supervision from logs (edit histories) beyond sparse “comment → edit” pairs.

### 5.4 Confidence thresholds, recall@X, and why precision targets changed

- **📄 From the source:** Each prediction has a probability/confidence; they pick a threshold to hit a target **precision**, then measure **recall@X** on held-out data.  
- **📄 From the source:** They reduced target precision from **70% → 50% → 40%** as UX improved (especially with reviewer preview), increasing coverage without hurting satisfaction.

**🧠 Engineering knowledge:** In workflow tools, “precision” is not only correctness; it’s also:
- Does the diff match intent and style?
- Does it compile and tests pass?
- Is it safe under concurrent edits?

### 5.5 Post-processing safety filters (trust protection)

- **📄 From the source:** They introduced serving-time heuristics to reduce common bad patterns:
  - Filter edits “spread out” too far from the comment (e.g., >5 lines away)
  - Filter “promise to do it later” TODO-style non-fixes
  - Filter delete-only edits in scope (trust-damaging)

**🧠 Engineering knowledge:** These are cheap guardrails that often dominate user trust more than +1 point on offline metrics.

### 5.6 UX architecture: V1 author-only vs V2 reviewer-in-the-loop

- **📄 From the source:** V1: author clicks to preview; no reviewer preview.  
  - Funnel (V1, illustrative from Table 1): 34.3% confident predictions → 10.7% previewed → 4.9% applied.  
- **📄 From the source:** V2: reviewer preview while typing + suggestions shown inline (better discoverability).  
  - Funnel (V2): 49.0% confident predictions → 33.1% accepted by reviewer → 7.5% applied by author.

**🧠 Engineering knowledge:** This is a powerful pattern: move ML assistance “upstream” to where intent is authored (the reviewer comment) and let humans filter it before it burdens others.

## 6. Scaling & performance math

- **📄 From the source:** Acceptance is **7.5% of all reviewer comments** (V2) resolved via applied ML edits.  
- **📄 From the source:** Authors need ~**60 minutes** median active shepherding time between sending changes for review and submitting (as cited in the paper).

**💭 Assumption / hypothetical (clearly labeled):**
- Suppose Google has $C$ reviewer comments/year and average time saved per applied suggestion is $s$ minutes.
- Annual time saved $\approx 0.075 \cdot C \cdot s$ minutes.
- If $C = 10{,}000{,}000$ comments/year and $s = 2$ minutes, then saved time $\approx 0.075 \cdot 10^7 \cdot 2 = 1.5 \times 10^6$ minutes $\approx 25{,}000$ hours/year.

**🧠 Engineering knowledge:** The real bottleneck is rarely model FLOPs; it’s:
- Latency vs reviewer typing speed (they reduced trigger delays and optimized inference)
- Backend cost vs “coverage”
- Human attention: suggestions must appear at the right time/place

## 7. Design decisions & alternatives

| Choice | What Google did | Why it’s reasonable | Alternative | Tradeoffs |
| --- | --- | --- | --- | --- |
| Output format | 📄 Diff-like patch | Minimizes unrelated churn; easy apply | Full-file rewrite | More tokens, more risk, harder review |
| UI control | 📄 Reviewer preview (V2) | Better trust + allows lower thresholds | Author-only suggestions | Higher burden on author; lower trust |
| Model strategy | 📄 Multitask DIDACT (T5) | Learns shared edit skills | Single-task fine-tune on PR data | Less generalization; data sparsity |
| Gating | 📄 Threshold + heuristics | Protects trust | Show everything | Suggestion spam + trust collapse |

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
| --- | --- | --- | --- | --- |
| Wrong edit (semantic bug) | User thumbs-down/bug report; A/B metric drop | Trust loss; possible bug | Revert; disable suggestion for pattern | Stricter gating; targeted data; offline curated eval |
| Patch doesn’t apply cleanly | 3-way merge needed | Friction; lower acceptance | Merge UI; let user adapt | Compute suggestion closer to latest snapshot; conflict-aware rebasing |
| Over-eager “delete” suggestions | Heuristic filter | Avoids catastrophic trust loss | N/A (don’t show) | Keep “trust guardrails” even if recall drops |
| Comment not actionable (question/discussion) | Low confidence; classifier | Spam if shown | Don’t show | Eligibility filters + comment-type detection |
| Latency misses reviewer | Funnel metrics (preview rate down) | Lower adoption | Optimize inference; reduce trigger delay | On-device caching; batching; fast models; async prefetch |

## 9. Critical evaluation

- **Strengths**
  - **📄 From the source:** Demonstrated **real production impact** with clear online metrics.
  - **📄 From the source:** The representation (inline comment + diff target) is simple and tool-friendly.
  - **🧠 Engineering knowledge:** Reviewer-in-the-loop is a strong safety and UX move.

- **Weaknesses / open questions**
  - **📄 From the source:** They can share only limited methodological details; reproducibility outside Google is constrained.
  - **🧠 Engineering knowledge:** Patch correctness is not the same as *intent correctness*; scaling to “design feedback” comments is much harder.
  - **🧠 Engineering knowledge:** Risk of feedback loops: reviewers may adapt comment phrasing (“prompt engineering”) to elicit edits, potentially shifting review culture.

- **Improvements (hypothetical)**
  - **💭 Assumption / hypothetical:** Add lightweight semantic checks (build/test subset, static analysis) before surfacing suggestions for certain languages or change types.
  - **💭 Assumption / hypothetical:** Learn a “comment type” router: style nit → rules-based; mechanical refactor → ML patch; deep design question → no suggestion.

## 10. Interview angle (Staff / Principal)

### How to present this design in an interview

- **Start with the funnel:** shown → previewed → applied (online success metric beats offline accuracy).  
- **Explain the representation:** inline comment + diff target is the key abstraction that makes this “LLM in IDE” shippable.  
- **Call out trust controls:** precision thresholds, heuristic filters, reviewer preview, and 3-way merge.

### Follow-up questions with model answers

- **Q:** Why not just generate “advice text” instead of code edits?  
  **A:** **📄/🧠:** Edits are directly actionable and reduce time; advice still requires manual coding and context switching. Patches also make reviewability and apply-ability first-class.

- **Q:** How do you pick the confidence threshold?  
  **A:** **📄:** Use held-out validation to map threshold → precision, then pick a target precision. **🧠:** In production you optimize acceptance rate and trust, not raw precision.

- **Q:** What’s the biggest production risk?  
  **A:** **🧠:** Rare high-severity failures (unsafe deletes, subtle logic bugs) that destroy trust; mitigate with conservative filters and staged rollout/A-B tests.

## 11. Key insights & reusable patterns

- **📄:** “Inline annotation + predict edit” is a reusable pattern for many software tasks (build repair, lint fixes, refactors).  
- **🧠:** Put humans in the loop at the **right point** (reviewer preview), then you can trade model precision for coverage safely.  
- **🧠:** Build “trust guardrails” (filters) first; they often beat model improvements for adoption.

## 12. Common misconceptions

- **“If offline accuracy is high, adoption will be high.”**  
  **🧠:** Adoption is dominated by UX placement, latency, discoverability, and trust.

- **“You can just fine-tune on PRs and ship.”**  
  **🧠:** Production needs gating, conflict handling, monitoring, and careful rollout.

## 13. Revision cheat sheet

- **Representation:** code snapshot + inline reviewer comment → diff-like patch.  
- **Training:** multitask DIDACT (T5) on billions of examples; code review is a slice.  
- **Gating:** confidence threshold for target precision + heuristic safety filters.  
- **UX evolution:** V1 author-only → V2 reviewer preview + inline display + 3-way merge.  
- **Impact metric:** acceptance rate (% comments resolved by applied ML edit).

## 14. Self-test questions

<details><summary>Answer</summary>

**Q1.** Why inline the comment into the code instead of giving it separately?  
**A1.** **📄/🧠:** It anchors the instruction to the exact location, uses the same token stream as code, and simplifies pruning/context-window logic.

**Q2.** What’s the main reason V2 improves acceptance vs V1?  
**A2.** **📄:** Reviewer preview + better discoverability (no click-to-view) increases quality and reduces friction; it also allows lower precision thresholds while keeping trust.

**Q3.** Why do they use heuristic filters even if it reduces recall?  
**A3.** **📄/🧠:** Preventing trust-destroying errors (e.g., large deletions) can be worth far more than showing more suggestions.

</details>

## References

- Google Research. **Resolving code review comments with ML** (2023).  
- Frömmgen et al. **Resolving Code Review Comments with Machine Learning** (ICSE-SEIP’24).  
- Maniatis & Tarlow. **Large sequence models for software development activities** (DIDACT) (2023).

