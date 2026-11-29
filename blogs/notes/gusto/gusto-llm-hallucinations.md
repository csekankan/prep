# Tackling AI Hallucinations in LLM Apps — Explained
> **Source:** [Tackling AI Hallucinations in LLM Apps](https://engineering.gusto.com/tackling-ai-hallucinations-in-llm-apps-6d46692f8cac) · Gusto Engineering (Medium) · Denis Kazakov · 2025-02-17
> **Concept:** 16-rag-and-agents
> **Related sources used:** none
> **Access notes:** The original is a Medium-hosted Gusto Engineering post; web tools were disabled, so I used the locally cached Freedium mirror text (first line of the cache has the mirror URL). Images were not captured, so diagrams below are reconstructed from the article’s descriptions (no extra Gusto numbers invented).
> **Reading time:** ~55 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)
📄 From the source: Gusto is exploring LLMs (ChatGPT, Claude, LLaMA) for customer-support style question answering, where users ask natural-language questions like “How do I add a contractor?” and expect an accurate answer grounded in internal docs.

📄 From the source: The risk is that LLMs sometimes produce irrelevant text or **hallucinate** (make things up). For support and compliance-sensitive domains, surfacing hallucinations to customers is unacceptable, so we need a way to estimate when an LLM output is likely reliable.

📄 From the source: In “traditional ML”, we often have a prediction plus a confidence score, and we can pick a **threshold** to trade off:
- **Recall**: show more “good” predictions (don’t hide helpful answers).
- **Precision**: show fewer “bad” predictions (don’t show wrong answers).

📄 From the source: People commonly visualize that tradeoff with **ROC** curves or **precision–recall** curves. But LLM outputs are free-form text, not a simple class label with a built-in confidence score—so at first glance, those tools seem inapplicable.

📄 From the source: The key reminder is what a GPT-style LLM actually does while generating text:
- It has a finite **vocabulary** of tokens \(T\).
- At each output position \(i\), it computes a probability distribution over tokens \(P(T_i \mid \text{context})\).
- Intuitively, the model’s “knowledge” is reflected in these contextual token probabilities.

📄 From the source: So the question becomes: can token probabilities (specifically, **token log-probabilities**) tell us something about hallucinations?

📄 From the source: The post looks to machine-translation research and uses a simple hypothesis: **when hallucinating, the model is less confident**, and that lack of confidence is visible in token log-probabilities.

📄 From the source: It proposes **Seq-Logprob** as an “LLM confidence” score: take the average of the generated sequence’s token log-probabilities (for the tokens the model actually produced).

📄 From the source: Example sequence: “the boy went to the playground”, with token logprobs
\([-0.25, -0.1, -0.15, -0.3, -0.2, -0.05]\).
Compute confidence as the mean:

```python
llm_confidence = np.mean([-0.25, -0.1, -0.15, -0.3, -0.2, -0.05]) # -0.175
```

📄 From the source: Why this is attractive:
- It’s a high-quality heuristic, reported as strong in translation literature (the less confident, the more likely an inadequate output).
- It’s “free” because many APIs can return logprobs as a by-product of generation (the post points to OpenAI API logprobs).

📄 From the source: With an LLM confidence score, we can bring back a familiar ML control knob:
- Collect logprob-based confidence scores and understand the output score distribution.
- Monitor the bottom end (low confidence outputs).
- Choose a decision boundary to:
  - Reject poor-quality responses automatically,
  - Route low-confidence responses to an expert (human-in-the-loop),
  - Or ask for more info / revise prompt to make the LLM more confident.

📄 From the source: Important caveat: **confidence distributions are sensitive to prompt changes**, so the boundary must be calibrated for the prompt (and re-calibrated when prompts change).

📄 From the source: In the author’s testing, low-confidence responses tended to be vague, overly broad, more likely to make things up, and less likely to follow prompt guidelines (like including sources or avoiding unnecessary conversation). High-confidence responses were typically more precise and on-target.

📄 From the source: The post includes a small case study:
- 1000 support questions were run through Gusto’s question-answering LLM service.
- The system recorded each output’s confidence score.
- Customer support experts labeled each output as “good quality” or “bad quality” (binary).
- The case study observed a **69% relative difference between the most confident and least confident LLM responses** (the figure is referenced, but the post text does not provide additional numeric details).

📄 From the source: With those labels, the post treats “confidence thresholding” like a classifier operating on the score:
- By sweeping the threshold, you can plot a **precision–recall curve** for the LLM system.
- That gives a way to tune the system to “limit poor-quality responses from surfacing to customers,” analogous to classic ML systems.

📄 From the source: Conclusion:
1. A logprob-based confidence score can be effective at separating poor vs good outputs (and capturing hallucinations).
2. You can implement better UX patterns—like expert verification—automatically using the confidence score.

## 📖 Keywords used in this note
| Term | Gist (what it means here) |
|---|---|
| Hallucination | An LLM generating plausible-sounding but incorrect or made-up information. |
| LLM | Large Language Model that generates text token-by-token (examples named in the post: ChatGPT, Claude, LLaMA). |
| GPT | A common transformer-based LLM architecture that predicts the next token distribution given context. |
| Token | The unit an LLM predicts (often sub-words); the model generates a sequence of tokens. |
| Vocabulary \(T\) | The fixed set of tokens the model can output. |
| Context | The prompt plus previously generated tokens the model conditions on. |
| Next-token distribution | \(P(T_i \mid \text{context})\), a probability distribution over the vocabulary for position \(i\). |
| Logits | 🧠 Engineering knowledge: Raw scores (one per token) produced by the model before converting to probabilities. |
| Softmax | 🧠 Engineering knowledge: Function that turns logits into a probability distribution over tokens. |
| Log-probability (logprob) | The log of the probability assigned to the selected token at a position (typically \(\log p\), often negative). |
| Token logprob | The per-token logprob for each generated token in the output sequence. |
| Seq-Logprob | 📄 From the source: Average of token logprobs across the generated sequence, used as a confidence score. |
| Sequence-level confidence | A single scalar computed from per-token logprobs (mean in the post; other variants discussed as engineering knowledge). |
| Decision boundary / threshold | A cutoff on the confidence score used to accept, reject, or route an answer. |
| Precision | Fraction of surfaced answers that are truly “good quality.” |
| Recall | Fraction of all truly “good quality” answers that are surfaced. |
| Precision–recall (PR) curve | Plot of precision vs recall as you sweep the confidence threshold. |
| ROC curve | Plot of true positive rate vs false positive rate as you sweep a threshold (mentioned in the post). |
| Binary label | “Good quality” vs “bad quality” annotation used to evaluate the filter. |
| Expert-in-the-loop | A workflow where humans verify or edit outputs (suggested for low-confidence cases). |
| Calibration | Picking (and re-picking) thresholds so a score meaningfully separates good/bad outputs for the current prompt/model. |
| Prompt sensitivity | 📄 From the source: Confidence score distributions can shift when prompts change. |
| Question answering (QA) service | An LLM-based system that answers support questions (the post’s case study setting). |
| “Free” score | 📄 From the source: Logprobs can be obtained as a by-product of generation in some APIs. |
| COMET | 📄 From the source: A reference-based MT metric; the post quotes research comparing Seq-Logprob to it. |
| N-gram model | A classic language model that estimates next-token probability from recent context; used as an analogy in the post. |

## TL;DR (5 bullets max)
- **Seq-Logprob (mean token logprob) is a practical “confidence score”** you can compute from an LLM response.
- **Low confidence correlates with higher hallucination risk** (hypothesis supported by MT literature, and observed in the post’s QA case study).
- **Confidence thresholding lets you trade precision vs recall**, like classic ML systems, using a PR curve.
- **Operationally, thresholds must be calibrated** because confidence distributions shift with prompt changes.
- **Product pattern: expert verification** for low-confidence outputs avoids showing risky answers while still helping users.

## 1. Prerequisites — concepts you need first

### Tokens and next-token prediction
**What it is:** LLMs generate output as tokens, predicting one token at a time from a vocabulary \(T\).
**Why it matters here:** “Confidence” in this post comes from the probability the model assigns to the token it chose at each step.
**How it works (tiny example):** If the context is “How do I add a”, the model assigns probabilities to possible next tokens like `contractor`, `user`, `payment`. The chosen token’s probability becomes one logprob number for that step.

### Logits → softmax → probabilities → logprobs
**What it is:** 🧠 Engineering knowledge: models output **logits** (scores) for each token; **softmax** converts them to probabilities; **logprob** is \(\log(p)\) for the selected token.
**Why it matters here:** Seq-Logprob is built from per-token logprobs. If you don’t know where logprobs come from, the metric feels like magic.
**How it works (worked numbers):** 💭 Assumption / hypothetical:
1. The model produces logits (higher = more preferred). Suppose the next token candidates are:

| Candidate token | Logit |
|---|---:|
| `contractor` | 2.0 |
| `employee` | 1.0 |
| `invoice` | 0.0 |

2. Softmax converts logits to probabilities:
- Compute \(Z = e^{2}+e^{1}+e^{0} \approx 7.39 + 2.72 + 1.00 = 11.11\)
- \(p(\texttt{contractor}) = 7.39/11.11 \approx 0.665\)
- \(p(\texttt{employee}) = 2.72/11.11 \approx 0.245\)
- \(p(\texttt{invoice}) = 1.00/11.11 \approx 0.090\)

3. If the model actually outputs `contractor`, the API can return its **logprob**:
- \(\log p(\texttt{contractor}) = \log(0.665) \approx -0.408\)

Interpretation you should keep in mind:
- 🧠 Engineering knowledge: logprobs are usually negative because probabilities are in \((0,1]\).
- A logprob closer to 0 (e.g., \(-0.05\)) means “the model thought this token was very likely.”
- A very negative logprob (e.g., \(-3\)) means “the model thought this token was unlikely.”

### Precision, recall, and thresholding
**What it is:** Precision measures “how many shown answers are correct”; recall measures “how many correct answers we show.”
**Why it matters here:** The post’s core claim is: a confidence threshold can control how many low-quality outputs reach users.
**How it works (tiny example):** 💭 Assumption / hypothetical:
- If we only show answers when confidence ≥ threshold, raising the threshold usually increases precision (fewer bad answers shown) but decreases recall (we hide more good answers too).

### Confidence score calibration under prompt changes
**What it is:** A score’s distribution can shift when prompts change (or the model, temperature, tool outputs, etc. change).
**Why it matters here:** 📄 From the source: the decision boundary is “sensitive to prompt changes,” so you must calibrate accordingly.
**How it works (tiny example):** 💭 Assumption / hypothetical:
- If you add “always include citations” to your prompt, token choices may become harder (lower logprobs) and the same numeric threshold could reject too many good answers.

### Human-in-the-loop (expert verification) patterns
**What it is:** A workflow where a human reviews or edits outputs before they reach users.
**Why it matters here:** 📄 From the source: low-confidence outputs can be routed to experts instead of being shown directly.
**How it works (tiny example):** A low-confidence answer is held, an agent UI asks an expert to approve/edit, then the approved answer is delivered (or the system falls back to a safer response).

## 2. The problem
- **Context (use case):** 📄 From the source: LLM-based customer support question answering over internal documentation, at “thousands of questions daily” scale (no traffic numbers beyond that qualitative statement).
- **Core risk:** 📄 From the source: hallucinations and irrelevant answers can harm trust and user experience.
- **Constraint:** You want ML-like control over output quality, but LLMs don’t directly provide a single “confidence” score like many classifiers.
- **Goal:** Provide a practical, measurable signal that correlates with reliability so the system can:
  - avoid showing likely-bad answers,
  - and still show as many good answers as possible.

## 3. The solution at a glance

```mermaid
flowchart TD
  U["User question"] --> S["LLM QA service"]
  S --> L["LLM generation (returns tokens + token logprobs)"]
  L --> C["Seq-Logprob scorer (mean token logprob)"]
  C --> D{"Confidence ≥ threshold?"}
  D -->|"Yes"| A["Show answer to user"]
  D -->|"No"| H["Expert verification or safe fallback"]
```

📄 From the source: The central idea is to compute **Seq-Logprob** for each generated answer, learn what “low confidence” looks like for your prompt, and then use a threshold to decide whether to show, reject, or route the answer for human review.

## 4. How it works — step by step

### Running example (concrete)
💭 Assumption / hypothetical running example: A user asks:
> “How do I add a contractor in Gusto?”

The LLM QA service produces a drafted answer. Along the way, we collect token logprobs and compute a sequence-level confidence score.

### Numbered flow
1. **Receive question.** The user sends a support question to the QA service.
2. **Generate answer with logprobs enabled.** 📄 From the source: logprobs can be obtained via the OpenAI API (and similarly in other systems that expose token probabilities).
3. **Compute Seq-Logprob.** 📄 From the source: average the token logprobs across the generated sequence.
4. **Apply threshold.** 📄 From the source: compare to a calibrated decision boundary.
5. **Choose UX path.**
   - If high confidence: show answer.
   - If low confidence: reject, ask for more info, or route to expert verification (human-in-the-loop).
6. **(Offline) Evaluate and tune.** 📄 From the source: label outputs as good/bad with experts, then build a PR curve by sweeping thresholds.

### Sequence diagram (accept vs verify)
```mermaid
sequenceDiagram
  participant U as User
  participant Q as QAService
  participant M as LLM
  participant G as ConfidenceGate
  participant E as Expert

  U->>Q: Ask support question
  Q->>M: Generate answer, request token logprobs
  M->>Q: Answer text + token logprobs
  Q->>G: Compute Seq-Logprob and compare threshold
  G->>Q: Decision accept or verify
  Q->>U: If accept, show answer
  Q->>E: If verify, request review
  E->>Q: Approve or edit answer
  Q->>U: Deliver approved answer or fallback
```

## 5. Deep dive — internals

### 5.1 Token logprobs: what you actually get back
In simple terms: **Each output token comes with a numeric “how likely was this token?” score**, if your model/provider exposes it.

🧠 Engineering knowledge: Many LLM APIs can return, for each generated token:
- the chosen token,
- the logprob of that token under the model at that step,
- sometimes the top-\(k\) alternative tokens and their logprobs.

Concrete sketch (what “token logprobs” look like):

| Position | Token | Logprob (chosen token) | Notes |
|---:|---|---:|---|
| 1 | `To` | -0.05 | confident token |
| 2 | ` add` | -0.12 | still confident |
| 3 | ` a` | -0.08 | common continuation |
| 4 | ` contractor` | -0.90 | rarer or uncertain token |

💭 Assumption / hypothetical: the numbers above are illustrative only; the post does not provide token-level logprobs for its QA answers (only the short toy sentence example).

### 5.2 Seq-Logprob confidence: mean logprob as a sequence score
In simple terms: **Average the per-token logprobs to get one scalar confidence value per response.**

📄 From the source: The metric is:
- take logprobs for the generated tokens in the output,
- compute their mean.

Why the mean works (intuition):
- 🧠 Engineering knowledge: Logprob is additive for independent events; for a token sequence, the joint log-likelihood is \(\sum_i \log p(t_i \mid \text{context}_i)\).
- Taking the mean \(\frac{1}{n}\sum_i \log p_i\) normalizes for length, so long answers don’t automatically get “worse” just because they contain more tokens.

Worked example using the blog’s own numbers:

📄 From the source: For “the boy went to the playground”, token logprobs are:
\([-0.25, -0.1, -0.15, -0.3, -0.2, -0.05]\)

| Token position | Logprob |
|---:|---:|
| 1 | -0.25 |
| 2 | -0.10 |
| 3 | -0.15 |
| 4 | -0.30 |
| 5 | -0.20 |
| 6 | -0.05 |
| **Mean (Seq-Logprob)** | **-0.175** |

📄 From the source: The post uses this mean as the “LLM confidence” score (higher / closer to 0 = more confident).

### 5.3 A worked numeric example: tokens → score → threshold decision
In simple terms: **You can turn token logprobs into a single “accept / verify” decision with a threshold.**

💭 Assumption / hypothetical example (not from Gusto): Suppose an answer produces 6 tokens with logprobs:
- Tokens: `["Go", " to", " Payroll", " settings", " and", " click"]`
- Logprobs: \([-0.10,\ -0.15,\ -0.20,\ -0.35,\ -0.12,\ -0.18]\)

Compute two common sequence scores:
- **Mean Seq-Logprob** (the post’s metric):
  - \(\text{mean} = (-0.10-0.15-0.20-0.35-0.12-0.18)/6 = -1.10/6 \approx -0.183\)
- **Min-token logprob** (a stricter variant):
  - \(\text{min} = -0.35\)

Now choose a threshold:
- 💭 Assumption / hypothetical: Let threshold \(= -0.30\) for the mean score.
- Decision: \(-0.183 \ge -0.30\) → **accept**.

If we had a shakier answer:
- Logprobs: \([-0.10,\ -0.25,\ -0.40,\ -1.20,\ -0.35,\ -0.80]\)
- Mean \(= -3.10/6 \approx -0.517\)
- \(-0.517 < -0.30\) → **route to expert verification / reject / ask follow-up**.

Why show both mean and min?
- 📄 From the source: the post uses mean.
- 🧠 Engineering knowledge: “mean” is a smooth signal; “min” catches a single extremely unlikely step (sometimes useful if one hallucinated entity causes a sharp drop).

### 5.4 Why confidence correlates with hallucination (and where it can fail)
In simple terms: **Hallucinations often happen when the model is guessing**, and guessing tends to look like low probability tokens.

📄 From the source: The post’s hypothesis (citing MT literature) is: when hallucinating, the model is not confident, and token logprobs capture that.

🧠 Engineering knowledge: Common reasons low confidence may correlate with “bad” outputs:
- The prompt/context is underspecified, so many continuations compete.
- The model is forced to follow constraints (citations, format), increasing entropy.
- The model is generating domain-specific proper nouns (IDs, names), which may be low probability.

🧠 Engineering knowledge: Ways the correlation can break (false positives/negatives):
- **False positive (low confidence but actually correct):** rare-but-correct facts can have low probability.
- **False negative (high confidence but wrong):** the model can be confidently wrong if its internal prior is wrong or if the prompt strongly biases it.

Quick “what you’ll observe” table (generic):

| Scenario | What Seq-Logprob tends to do | Why (intuition) |
|---|---|---|
| Underspecified question | Drops | Many plausible continuations compete |
| Hallucinated detail | Often drops | The model is “reaching” for an unlikely token sequence |
| Rare but correct entity | Drops (false positive risk) | Token(s) are rare in training distribution |
| Common but wrong pattern | Stays high (false negative risk) | The model’s prior strongly prefers that continuation |

Tiny numeric illustration of “one weird token hurts confidence”:
- 💭 Assumption / hypothetical: logprobs for a mostly-safe answer are \([-0.10, -0.12, -0.15, -0.18]\), mean \(\approx -0.138\).
- If the model hallucinates a specific policy name and that token comes out very unlikely (say \(-1.50\)), the new mean becomes \((-0.10-0.12-0.15-0.18-1.50)/5 \approx -0.410\), which can push the answer below a threshold.

### 5.5 Turning confidence into a “classifier”: precision, recall, PR curve
In simple terms: **Treat “confidence ≥ threshold” as the model’s prediction that the answer is good.**

📄 From the source: The post labels outputs as “good quality” or “bad quality” using customer support experts.

From there, you can define:
- Predicted good: confidence ≥ threshold → answer is surfaced.
- Predicted bad: confidence < threshold → answer is blocked or reviewed.

💭 Assumption / hypothetical confusion matrix at some threshold:

|  | Actually good | Actually bad |
|---|---:|---:|
| **Surfaced (≥ threshold)** | True positives | False positives |
| **Blocked (< threshold)** | False negatives | True negatives |

Then:
- Precision \(=\frac{TP}{TP+FP}\)
- Recall \(=\frac{TP}{TP+FN}\)

📄 From the source: By sweeping thresholds, you can plot a PR curve and choose a point that matches your product needs (e.g., very high precision for customer-facing support answers).

### 5.6 Expert verification UX: what “human-in-the-loop” looks like in product
In simple terms: **Low-confidence answers don’t have to be thrown away—they can be reviewed.**

📄 From the source: The post explicitly suggests “expert-in-the-loop verification for low-confidence responses.”

🧠 Engineering knowledge: A robust expert-verification pattern usually includes:
- **Queue + SLA:** low-confidence requests go to a review queue with an expected response time.
- **Triage UI:** show question, draft answer, and any supporting evidence (docs/snippets) if available.
- **Actions:** approve, edit, reject, or request more info.
- **Feedback loop:** use expert labels/edits to improve prompts, retrieval, or fine-tune a verifier later.

Reconstructed state machine (generic, not Gusto-specific):

```mermaid
flowchart LR
  A["Draft answer + confidence score"] --> B{"Confidence high?"}
  B -->|"Yes"| C["Auto-send to user"]
  B -->|"No"| D["Send to expert review queue"]
  D --> E{"Expert action"}
  E -->|"Approve"| F["Send approved answer"]
  E -->|"Edit"| G["Send edited answer"]
  E -->|"Reject"| H["Send safe fallback"]
  E -->|"Ask follow-up"| I["Request clarification from user"]
```

### 5.7 Case study mapping: how the post evaluated the idea
In simple terms: **Run real questions, record confidence, get human labels, then check whether score separates good from bad.**

📄 From the source: The case study procedure:
- sample size: 1000 support questions,
- record confidence scores (Seq-Logprob),
- collect expert labels good/bad,
- compare confidence distributions and build a PR curve.

Reconstructed evaluation pipeline (structure only, not extra Gusto details):

```mermaid
flowchart TD
  Q["1000 support questions"] --> R["LLM generates answers + token logprobs"]
  R --> S["Compute Seq-Logprob per answer"]
  S --> L["Experts label each answer: good vs bad"]
  L --> P["Sweep threshold → precision/recall points → PR curve"]
  P --> T["Pick operating threshold for production UX"]
```

💭 Assumption / hypothetical: What “sweep threshold” means in practice:

| Threshold | Surfaced answers | Precision | Recall |
|---:|---:|---:|---:|
| high (strict) | fewer | higher | lower |
| low (lenient) | more | lower | higher |

📄 From the source: Reported result (as written): **69% relative difference between the most confident and least confident LLM responses.**

What that means (carefully, without adding numbers):
- 📄 From the source: confidence differs meaningfully across outputs.
- 🧠 Engineering knowledge: “relative difference” could refer to a ratio or percent difference between summary statistics (e.g., means) of two groups. The post does not define the exact computation, so we cannot infer more.

## 6. Scaling & performance math
In simple terms: **Seq-Logprob is cheap; the main cost is still LLM generation and any human review capacity.**

📄 From the source: The post claims the score is “free” in the sense that logprobs are a by-product of generation (no extra model calls).

🧠 Engineering knowledge (lightweight cost model):
- Computing the mean of \(n\) logprobs is \(O(n)\) time and \(O(1)\) extra memory if streamed.
- The confidence gate adds negligible latency compared to an LLM call.

Where the real scaling costs live:
- **LLM tokens:** answer generation dominates compute and latency.
- **Expert review:** if your threshold is too strict, you create a human bottleneck.

💭 Assumption / hypothetical 10x/100x discussion:
- At 10× traffic, you likely keep the same gate logic, but you must ensure review queue staffing scales or you implement a “safe fallback” path for low-confidence answers.
- At 100×, you may need multi-tier gating: (1) cheap automatic reject (very low confidence), (2) automatic accept (high confidence), (3) selective review for the middle band.

## 7. Design decisions & alternatives

### Why Seq-Logprob is appealing
- 📄 From the source: It’s simple, strong in MT literature, and “free” as a by-product of generation.
- 🧠 Engineering knowledge: It doesn’t require reference answers, extra models, or complex instrumentation.

### Alternatives (when you might choose them)
All items below are 🧠 Engineering knowledge unless explicitly stated in the post.

| Approach | What it does | Pros | Cons | When to use |
|---|---|---|---|---|
| **Seq-Logprob (mean logprob)** | Uses average token logprob as confidence | Simple, no extra calls | Can miss “confidently wrong” outputs | First-line heuristic gate |
| **Min-token logprob** | Uses worst token confidence | Catches sharp uncertainty spikes | Too strict on rare tokens | When single-token mistakes are catastrophic |
| **Reference-based metrics (e.g., COMET)** | Compare to reference translation/answer | Strong evaluation signal | Needs references (not feasible online) | Offline evaluation, benchmarks |
| **Verifier model** | Train a classifier to judge answer quality | Can learn richer signals | Needs labeled data + deployment | Mature systems with labels |
| **Grounding checks** | Verify citations, retrieved evidence, or factual claims | Directly targets hallucinations | Needs retrieval and parsable evidence | RAG systems, compliance contexts |
| **Self-consistency / multiple samples** | Generate multiple answers and measure agreement | Reduces some errors | More LLM cost | High-stakes answers where latency/cost allows |

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| Prompt changed but threshold not recalibrated | Sudden jump in rejection/review rate or bad answers leaking | Poor UX or increased hallucinations | Recompute score distribution and update threshold | 📄 From the source: calibrate boundary per prompt; add change management + dashboards |
| Model version changed | Confidence distribution drift | Threshold becomes mis-tuned | Re-run calibration set and PR curve | Pin model versions; staged rollout |
| Logprobs not available (provider limitation) | Missing fields in responses | Cannot compute Seq-Logprob | Fall back to other heuristics or different provider/model | Choose models/APIs that expose logprobs |
| “Confidently wrong” hallucination | Bad answer with high confidence | Low recall of bad answers (safety gap) | Add grounding, verifiers, or stricter prompts | Combine confidence with evidence checks |
| Rare proper nouns cause low confidence | Many correct answers routed to review | Review bottleneck | Adjust threshold or scoring (e.g., length-normalized, exclude certain tokens) | Analyze false positives; targeted prompt fixes |
| Expert queue overload | Growing backlog, SLA misses | User waits too long | Auto-fallback responses; widen auto-accept band | Capacity planning; multi-tier gating |

## 9. Critical evaluation
- **Strength:** 📄 From the source: Seq-Logprob gives an immediate, measurable “confidence-like” signal, enabling PR-curve style thresholding for LLM systems.
- **Strength:** It supports a clean product decision: accept / block / verify.
- **Weakness (known limitation):** 🧠 Engineering knowledge: logprob is not a guarantee of factuality; models can be confidently wrong.
- **Hidden assumption:** 📄 From the source: low confidence aligns with low quality for this task; this must be validated per domain, prompt, and model.
- **Operational risk:** 📄 From the source: prompt sensitivity means frequent recalibration; without automation, thresholds can silently degrade.
- **Improvement ideas (generic):** 🧠 Engineering knowledge:
  - Combine confidence gating with grounding (citations + evidence checks).
  - Use expert labels to train a verifier model and reduce review load.
  - Track calibration drift metrics continuously, not just ad-hoc.

## 10. Interview angle (Staff / Principal)

### How to present this design
Explain it as “bringing classical ML confidence thresholding to LLM outputs”:
- Define a numeric confidence score (Seq-Logprob).
- Calibrate thresholds using labeled data.
- Choose an operating point via PR curve.
- Build a tiered UX: auto-accept, expert verify, or safe fallback.

### Follow-up questions (with model answers)

**Q1: Why mean token logprob instead of total log-likelihood?**  
**A:** 🧠 Engineering knowledge: total log-likelihood scales with length; mean is length-normalized, better for comparing answers of different sizes.

**Q2: What are the key failure modes of logprob-based confidence?**  
**A:** It can be **confidently wrong** (false negatives for hallucinations), and it can penalize rare-but-correct tokens (false positives). You mitigate by combining with grounding/verifiers and by calibrating per task.

**Q3: How do you choose the threshold in production?**  
**A:** 📄 From the source: label outputs as good/bad, sweep thresholds to build a PR curve, then pick an operating point matching business risk tolerance (often high precision for customer-facing answers). Recalibrate when prompts change.

**Q4: How do you keep the threshold stable as prompts/models evolve?**  
**A:** Treat it like a model artifact: version prompts, run a calibration job on a held-out labeled set, monitor drift (score distribution + precision proxy metrics), and roll out thresholds with the prompt/model.

**Q5: How do you design expert verification so it scales?**  
**A:** Use multi-tier gating: only route borderline cases; send very low confidence to a safe fallback; enrich the review UI with evidence; and close the loop by collecting labels/edits to reduce future review volume.

**Q6: What metrics would you put on the dashboard?**  
**A:** Acceptance rate, expert-queue rate, false-positive/false-negative estimates (via sampling), score distribution percentiles, and user satisfaction / escalation rates (task-dependent).

### Common mistakes
- Treating a threshold as “set-and-forget” despite prompt sensitivity.
- Assuming logprob confidence equals factual correctness.
- Routing too many cases to humans without a capacity model.
- Not keeping labels: without labels you can’t maintain precision/recall guarantees.

## 11. Key insights & reusable patterns
- **Heuristic confidence from generation by-products** can unlock ML-style controls in LLM systems.
- **Calibrate the threshold like a model parameter**, not a constant.
- **Three-way routing (accept / verify / fallback)** is a robust UX pattern for uncertain model outputs.
- **PR curves apply beyond classifiers** whenever you have a scalar score and binary “good/bad” labels.

## 12. Common misconceptions
- “High confidence means correct.” (No—models can be confidently wrong.)
- “A single threshold works forever.” (No—prompt and model changes shift distributions.)
- “Confidence gating replaces grounding.” (It helps, but grounding targets factuality directly.)
- “Human-in-the-loop is too slow.” (It can be designed as a tiered, capacity-aware workflow.)

## 13. Revision cheat sheet
- **Seq-Logprob:** mean of generated-token logprobs, used as a confidence score.
- **Gate:** confidence ≥ threshold → show; else verify/reject/ask follow-up.
- **Evaluate:** label outputs good/bad → sweep threshold → PR curve → pick operating point.
- **Operate:** recalibrate when prompt/model changes; monitor distribution drift.
- **Remember:** confidence helps, but does not guarantee factuality.

## 14. Self-test questions

1) Why are token logprobs a reasonable proxy for “confidence”?  
<details><summary>Answer</summary>
📄 From the source: the hypothesis is that hallucinations correlate with low confidence, captured in token logprobs. 🧠 Engineering knowledge: low probability indicates the model sees many competing continuations, often a sign it is guessing.
</details>

2) Why is mean token logprob often preferred over the sum?  
<details><summary>Answer</summary>
🧠 Engineering knowledge: the sum becomes more negative for longer answers regardless of quality; the mean normalizes for length, making thresholds more transferable across varying output lengths.
</details>

3) How does changing the prompt affect your confidence threshold?  
<details><summary>Answer</summary>
📄 From the source: the confidence distribution is sensitive to prompt changes, so the decision boundary must be calibrated accordingly. Practically, prompts can shift token choice difficulty and change the score distribution.
</details>

4) In the confidence-gating confusion matrix, what does a “false positive” mean?  
<details><summary>Answer</summary>
💭 Assumption / hypothetical mapping: a false positive is an answer that passed the confidence threshold (surfaced) but was labeled “bad quality” by experts.
</details>

5) What does a PR curve tell you when using confidence as a filter?  
<details><summary>Answer</summary>
📄 From the source: it shows the tradeoff between surfacing many good answers (recall) and minimizing bad surfaced answers (precision) as you vary the confidence threshold.
</details>

6) Name one reason a correct answer might have low Seq-Logprob.  
<details><summary>Answer</summary>
🧠 Engineering knowledge: it may contain rare-but-correct tokens (names, IDs) that the model assigns low probability even when they are accurate.
</details>

7) Name one reason an incorrect answer might have high Seq-Logprob.  
<details><summary>Answer</summary>
🧠 Engineering knowledge: the model can be confidently wrong if it has a strong prior toward a plausible continuation that’s factually incorrect, especially if the prompt nudges it.
</details>

## ✅ Source coverage map
| Source section / point | What it says (1 line) | Where covered in this note |
|---|---|---|
| Title / subtitle | Tackling hallucinations, token logprobs predict reliability | 📰 intro; TL;DR |
| Introduction | LLMs are powerful but risky and can hallucinate | 📰 paragraphs 1–2; §2 |
| To LLM or not to LLM? | Hallucinations can output irrelevant/made-up info | 📰; §2 |
| Why LLM? | Support QA over internal docs, thousands of questions daily | 📰; §2; §4 running example |
| Need high confidence | Must ensure LLM understands and answers accurately | 📰; §2 |
| ML Review (general) | Low-confidence ML outputs contain more errors | 📰; §1 precision/recall |
| Precision vs recall tradeoff | Balance showing good predictions and hiding bad ones | 📰; §1 thresholding; §5.5 |
| Threshold selection | Pick confidence threshold to balance needs | 📰; §5.5 |
| ROC / PR curves | Standard tools for threshold tradeoffs | 📰; §5.5; interview Qs |
| LLM outputs are text | Not a class label with built-in confidence | 📰; §2 framing |
| GPT intuition | GPT predicts next-token distribution | 📰; §1 tokens; §5.1 |
| GPT step 1 | Works with limited vocabulary \(T\) | 📰; Keywords; §1 tokens |
| GPT step 2 | Computes distribution \(P(T_i \mid context)\) each position | 📰; Keywords; §1 tokens |
| GPT step 3 / Figure 1 | “Knowledge” stored as contextual token probabilities | 📰; §5.4 intuition |
| Question posed | Learn from token logprobs? | 📰 transition; §5 |
| Translation literature guidance | Hypothesis: hallucination implies low confidence | 📰; §5.4 |
| Definition: Seq-Logprob | Average of logprobs from generation | 📰; Keywords; §5.2 |
| Toy example | “the boy went…” logprobs list and mean = -0.175 | 📰 includes code; §5.2 |
| Why it’s good (quality) | Quote: best heuristic, on par with COMET | 📰; §7 (alternatives) |
| Why it’s good (free) | Quote: obtained as by-product of generating | 📰; §6; §7 |
| LLM design pattern step 1 | Collect confidence scores, logprobs available via OpenAI API | 📰; §4 step 2; §5.1 |
| LLM design pattern step 2 | Monitor bottom end of distribution | 📰; §6 ops notes; §8 drift |
| LLM design pattern step 3 | Boundary can reject, verify, or gather more info | 📰; §3–§4; §5.6 |
| Prompt sensitivity | Confidence distribution shifts with prompt changes | 📰; §1 calibration; §8 |
| Observation: low confidence | Low-confidence answers are vague/broad, make stuff up | 📰; §5.4; misconceptions |
| Observation: guidelines | Low-confidence answers less likely to include sources/follow prompt | 📰; §5.4 |
| Observation: high confidence | Confident answers are precise and on-target | 📰; §5.4 |
| Case study setup | Run 1000 support questions, record scores | 📰; §5.7 |
| Expert labels | Support experts label outputs good vs bad | 📰; §5.5; §5.7 |
| Result (Figure 4) | 69% relative difference between most vs least confident responses | 📰; §5.7 |
| PR curve for LLM | Use labels + confidence to visualize PR curve | 📰; §5.5 |
| Effect | Limit poor-quality responses from surfacing | 📰; §3–§4 |
| Conclusion point 1 | Confidence score separates poor vs good, captures hallucinations | 📰 conclusion; TL;DR |
| Conclusion point 2 | Automate UX patterns like expert verification | 📰 conclusion; §5.6 |
| Reference [1] | NMT hallucination paper by Guerreiro et al. | References |
| Reference [3] | OpenAI logprobs cookbook link | References (not fetched) |

## References
- 📄 From the source: Nuno M. Guerreiro et al., “Looking for a Needle in a Haystack: A Comprehensive Study of Hallucinations in Neural Machine Translation.”
- 📄 From the source (not fetched in this note): `https://cookbook.openai.com/examples/using_logprobs`
