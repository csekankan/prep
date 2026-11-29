# Chain-of-thought (CoT) — Explained

> **Source:** [Chain of thought — Fanout](https://fanout.sh/ai-engineering/lessons/chain-of-thought) · Fanout · n.d.  
> **Related sources used:** [Wei et al., 2022 — Chain-of-Thought Prompting](https://arxiv.org/abs/2201.11903) · [Kojima et al., 2022 — Zero-shot reasoners (Zero-shot-CoT)](https://arxiv.org/abs/2205.11916) · [Wang et al., 2022 — Self-Consistency](https://arxiv.org/abs/2203.11171) · [Lyu et al., 2023 — Faithful CoT](https://arxiv.org/abs/2301.13379) · [Paul et al., 2024 — Measuring faithfulness of CoT](https://arxiv.org/abs/2402.13950) · [Narang et al., 2020 — WT5?! (post-hoc explanations)](https://arxiv.org/abs/2004.14546)  
> **Access notes:** The Fanout lesson page is publicly accessible but contains only a short summary (no detailed notes). All implementation detail and evidence beyond that summary is from the papers above (labelled 🧠).  
> **Reading time:** ~55–70 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

**📄 From the source (public summary page):** Fanout defines **chain-of-thought prompting** as asking a model to “show its work”. The public summary claims this boosts accuracy on multi-step problems because it turns some of the model’s latent computation into **explicit intermediate tokens** that the model can condition on. It also notes the idea evolved from a prompting trick into a **training target** for dedicated reasoning models.

**📄 Access limitation:** The full lesson page on `learn.fanout.ai` is gated; only the short public summary above is accessible. This note therefore covers:
- every point in that public summary, and
- **🧠 the core ideas** from the primary Chain-of-Thought paper the lesson cites (clearly labeled below).

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| **Chain-of-thought (CoT)** | Prompting/training technique that elicits intermediate reasoning steps to improve multi-step problem solving. |
| **Prompting** | Conditioning a model’s behavior via instructions/examples in the input context. |
| **Intermediate tokens** | Generated “steps” that become part of the context for later decoding, influencing the final answer. |
| **Test-time compute** | Extra inference-time computation (more tokens, more samples) to improve accuracy. |
| **Reasoning model** | A model trained (explicitly or implicitly) to produce better multi-step reasoning, often using CoT-like targets. |

## TL;DR (5 bullets max)

- 📄 From the source: Chain-of-thought prompting asks the model to “show its work”; accuracy on multi-step problems often jumps because intermediate tokens let the model condition on its own reasoning.
- 🧠 Engineering knowledge: **Few-shot CoT** (Wei et al.) demonstrates step-by-step solutions; **Zero-shot-CoT** (Kojima et al.) uses a trigger like “Let’s think step by step”; both increase *test-time compute* (more tokens devoted to reasoning).
- 🧠 Engineering knowledge: **Self-consistency** (Wang et al.) samples multiple CoT paths and majority-votes the final answer; it’s a cheap-ish reliability amplifier when per-sample accuracy \(p > 0.5\).
- 🧠 Engineering knowledge: CoT improves accuracy but is not necessarily **faithful**: the written chain may not causally drive the answer (Paul et al.); “faithful CoT” often requires external execution/verification (Lyu et al.).
- 🧠 Engineering knowledge: For production, treat CoT as a **quality dial** with clear budgets (tokens, latency) and guardrails (verification, tool use, logging).

## 1. Prerequisites — concepts you need first

All of these are 🧠 Engineering knowledge. Each one uses the same tiny problem the rest of the note uses:

> “A store has 14 apples. It sells 6, then gets a delivery of 9. How many apples now?” (correct answer: 17)

### 1.1 Tokens and next-token prediction

**What it is.** An LLM never “thinks of an answer” as a whole. It reads text as **tokens** (word pieces like `apple`, `s`, `14`). Then it predicts **one next token at a time**, appends it, and repeats. This loop is called **autoregressive generation**.

**Why it matters here.** Every token the model writes becomes input for the next prediction. If the model writes `14 - 6 = 8`, the token `8` is now in the text. The next steps can “read” it instead of recomputing it.

**Tiny example.**

```text
Input so far:  "... How many apples now? Answer:"
Step 1 → model predicts " 17"   (or " 23" if it shortcut 14 + 9)
Step 2 → model predicts "."     → stop
```

The answer came from **one** prediction. There was no room for intermediate work.

### 1.2 Why “more tokens” means “more thinking”

**What it is.** In a Transformer, producing one token runs the input through a fixed stack of layers (for example 32 layers). That costs roughly the same compute every time, about \(2 \times\) (number of parameters) floating-point operations per token.

**Why it matters.** A hard multi-step problem may need more computation than one pass through the layers allows. Writing steps out as tokens buys extra passes. Each written step is also stored, so later tokens can look back at it through **attention** (the mechanism that lets a token read earlier tokens).

**Picture it:**

```text
Direct answer:   [question] → pass → "17?"                       (1 pass, nothing stored)
Chain of thought:[question] → pass → "14-6=8" → pass → "8+9=17" → pass → "Answer: 17"
                                       ↑ stored, re-readable ↑
```

This is the core mechanical reason chain-of-thought (CoT) helps. The model gets a **scratchpad** plus **more serial compute**.

### 1.3 Prompting: zero-shot vs few-shot

**What it is.** A *prompt* is the text you give the model. **Zero-shot** means you give only an instruction. **Few-shot** means you also include a few solved examples (called *exemplars*) so the model copies their format and style.

**Why it matters.** CoT can be triggered both ways. Few-shot CoT shows solved examples **with steps** (Wei et al., 2022). Zero-shot CoT just adds “Let’s think step by step” (Kojima et al., 2022). Neither changes the model’s weights; both are pure **inference-time** tricks.

**Concrete prompts:**

```text
ZERO-SHOT (direct):
  Q: A store has 14 apples. It sells 6, then gets 9. How many now?
  A:

ZERO-SHOT CoT:
  Q: A store has 14 apples. It sells 6, then gets 9. How many now?
  A: Let's think step by step.

FEW-SHOT CoT (one exemplar shown, then the real question):
  Q: Tom has 5 pens. He loses 2 and buys 4. How many pens?
  A: He starts with 5. Losing 2 leaves 5 - 2 = 3. Buying 4 gives 3 + 4 = 7. The answer is 7.
  Q: A store has 14 apples. It sells 6, then gets 9. How many now?
  A:
```

The model copies the exemplar pattern: steps first, then “The answer is …”.

### 1.4 Decoding: logits, softmax, greedy, temperature, top-p

**What it is.** For each next token, the model outputs a raw score per vocabulary token, called a **logit**. **Softmax** turns these scores into probabilities. **Decoding** is the rule for picking a token from those probabilities.

**Worked numbers** (💭 illustrative). Suppose after “Answer:” the top three candidates have these logits:

| Token | Logit | \(e^{\text{logit}}\) | Softmax probability |
|---|---|---|---|
| `17` | 3.0 | 20.09 | 20.09 / 30.20 = **0.665** |
| `23` | 2.0 | 7.39 | **0.245** |
| `8` | 1.0 | 2.72 | **0.090** |

- **Greedy decoding** always picks the top token (`17`). It is deterministic: the same prompt gives the same output every time.
- **Temperature \(T\)** divides the logits by \(T\) before softmax.
  - \(T = 0.5\) gives logits 6, 4, 2 and probabilities ≈ 0.867 / 0.117 / 0.016, which is *sharper*.
  - \(T = 2\) gives logits 1.5, 1.0, 0.5 and probabilities ≈ 0.506 / 0.307 / 0.186, which is *flatter* and more random.
- **Top-p (nucleus) sampling** with \(p = 0.9\) keeps the smallest set of top tokens whose probabilities add up to at least 0.9. Here \(0.665 + 0.245 = 0.91\), so `{17, 23}` is kept. It renormalises them to 0.731 / 0.269 and samples from that.

**Why it matters.** Self-consistency (Section 4.4) *needs* sampling (temperature > 0). With greedy decoding, every one of the N runs would produce the identical chain, and voting would be pointless.

### 1.5 Test-time compute

**What it is.** Compute spent **while answering** (inference), as opposed to compute spent training the model. You can spend more by writing longer reasoning, sampling several answers, or searching over alternatives (tree-of-thought).

**Worked cost** (💭 illustrative token counts):

| Method | Output tokens per question | Relative cost/latency |
|---|---|---|
| Direct answer | ~5 | 1× |
| Single CoT | ~60 | ~12× |
| Self-consistency, N = 5 | ~5 × 60 = 300 | ~60× (latency ~12× if the 5 runs are parallel) |

**Why it matters.** CoT is not free accuracy. It is a **quality dial you pay for** in tokens, money, and time to first answer.

### 1.6 Majority voting (why sampling several answers helps)

**What it is.** Ask the same question N times with sampling on, then take the most common final answer.

**Worked math.** Suppose each sampled chain is right with probability \(p = 0.6\), independently.

- With N = 3, the majority is right if at least 2 of 3 are right: \(p^3 + 3p^2(1-p) = 0.216 + 0.432 = 0.648\).
- With N = 5, at least 3 of 5 must be right: \(10(0.6^3)(0.4^2) + 5(0.6^4)(0.4) + 0.6^5 = 0.346 + 0.259 + 0.078 = 0.683\).

So accuracy climbs from 0.60 to 0.65 to 0.68.

**Two caveats.**
1. If \(p < 0.5\) on a yes/no answer, voting makes things *worse*.
2. With free-form answers, wrong answers usually **disagree with each other** (23, 8, 15…), while right answers agree (17, 17). So plurality voting can still win even when \(p < 0.5\). This is why self-consistency works well on math.

### 1.7 Faithfulness vs plausibility

**What it is.**
- A **plausible** explanation *reads* correctly.
- A **faithful** explanation is *actually how* the answer was produced.

CoT text can be plausible without being faithful.

**Tiny example.** The model writes: “14 − 6 = 8. 8 + 9 = 17. Answer: 17.”

Now test it. Edit the chain to say “8 + 9 = 18” and let the model continue.
- If it still answers **17**, the written steps were not driving the answer. They were decoration.
- If it switches to **18**, the answer really depended on the chain.

Researchers use this kind of intervention to measure faithfulness (Paul et al., 2024). Narang et al. (2020) showed models can generate convincing explanations after the fact.

**Why it matters.** Never treat CoT text as an audit log of the model’s “real reasoning”. For anything high-stakes, verify the answer independently, for example by running the arithmetic in code (Faithful CoT, Lyu et al., 2023).

## 2. The problem

- **Context and requirements (functional + non-functional)**  
  📄 From the source: Accuracy on multi-step problems improves when the model is asked to “show its work” via chain-of-thought.  
  🧠 Engineering knowledge: The underlying requirement is: “Make the model reliably execute multi-step latent computation and not ‘jump’ to a wrong shortcut.”

- **Previous architecture and why it broke**  
  🧠 Engineering knowledge: Baseline prompting often asks directly for the final answer. For multi-step tasks, this encourages:
  - shallow pattern matching,
  - premature commitment to an early mistake,
  - no scratchpad for intermediate quantities.

- **Why CoT (and friends) are necessary**  
  🧠 Engineering knowledge: Many tasks need an internal working memory: intermediate values, subgoals, constraints. CoT externalizes that memory into tokens the model can attend to.

## 3. The solution at a glance

```mermaid
flowchart TD
  Q["Question"] --> P0["Direct prompt\n(answer only)"]
  Q --> P1["CoT prompt\n(#quot;show your work#quot;)"]

  P0 --> A0["Answer"]
  P1 --> R["Reasoning tokens\n(chain of thought)"]
  R --> A1["Answer conditioned\non reasoning tokens"]

  P1 --> SC["Self-consistency\n(sample N chains)"]
  SC --> MV["Aggregate\n(majority vote)"]
  MV --> A2["Final answer"]
```

🧠 Engineering knowledge: CoT is a prompting + decoding pattern. Self-consistency adds sampling + aggregation. Both are inference-time levers (no training required).

## 4. How it works — step by step

### Running example (we’ll trace it end-to-end)

We’ll use a tiny arithmetic word problem where errors are common without careful intermediate steps.

**Problem:** “A store has 14 apples. It sells 6, then gets a delivery of 9. How many apples now?”

Correct answer is \(14 - 6 + 9 = 17\).

### 4.1 Direct prompting (no CoT)

🧠 Engineering knowledge: With direct prompting, the model may respond “23” (e.g., incorrectly doing \(14 + 9\)) or “8” (e.g., \(14 - 6\)) because it doesn’t externalize the full operation sequence.

### 4.2 Few-shot CoT (Wei et al., 2022)

📄 From the source (Fanout): “Ask a model to show its work…”  
🧠 Engineering knowledge (Wei et al.): Provide exemplars in the prompt where answers include intermediate steps. The model learns the pattern “produce reasoning steps → then final answer”.

### 4.3 Zero-shot-CoT (Kojima et al., 2022)

🧠 Engineering knowledge (Kojima et al.): You can often elicit reasoning without exemplars by adding a “trigger” like:
- “Let’s think step by step.”

The paper also uses a two-stage pattern: first generate reasoning, then extract a final formatted answer.

### 4.4 Self-consistency (Wang et al., 2022)

🧠 Engineering knowledge (Wang et al.): Replace greedy decoding with:
1) sample multiple diverse CoT solutions,  
2) pick the most consistent final answer via majority vote (or more general marginalization).

## 5. Deep dive — internals

### 5.1 What CoT is (and is not)

In simple terms: CoT is a way to get the model to spend more tokens on intermediate steps so it can reuse those steps as context, but it does **not** magically make the model truthful or correct.

| CoT is… | CoT is not… |
|---|---|
| An input/output format (prompting + decoding behavior) | A new model architecture |
| Extra “scratchpad” tokens the model can attend to | A guarantee of correctness |
| Often a test-time compute increase | A faithful human explanation by default |

- 📄 From the source: CoT “turns latent computation into explicit intermediate tokens the model can condition on.”  
- 🧠 Engineering knowledge: CoT is not a special model architecture; it is an **input/output format** (prompting) plus a **decoding choice** that tends to allocate more tokens to intermediate reasoning.

### 5.2 Why CoT can work: three mechanisms

🧠 Engineering knowledge (consistent with Wei et al. framing; details are still an active research area):

1. **Scratchpad / working memory**  
   Intermediate tokens store partial results (“after selling 6, remaining is 8”) that the model can attend to later.

2. **Decomposition into easier next-token predictions**  
   Predicting the next *reasoning step* may be easier than predicting the final answer directly, because the next step is locally constrained by the previous step.

3. **Implicit compute scaling**  
   More reasoning tokens means more forward-pass steps and more opportunities to correct course (but also more ways to go wrong).

💭 Assumption / hypothetical: You can view CoT as allocating a larger fraction of the decoding budget to internal computation vs final output.

### 5.3 Self-consistency: a fully worked majority-vote example

In simple terms: self-consistency means “sample multiple chains, then vote on the final answer” to reduce variance when \(p > 0.5\).

Suppose you run the same Zero-shot-CoT prompt \(N=5\) times with sampling and get these final answers:

| Sample | Final answer |
|---:|---:|
| 1 | 17 |
| 2 | 17 |
| 3 | 8 |
| 4 | 17 |
| 5 | 23 |

- Sample 1: 17  
- Sample 2: 17  
- Sample 3: 8  
- Sample 4: 17  
- Sample 5: 23

Majority vote \(=\) 17 (appears 3/5 times).

#### When does majority vote help? (hand-worked math)

💭 Assumption / hypothetical: Each sampled chain is correct independently with probability \(p\). (In reality samples are correlated; this is a simplifying model.)

For \(N=5\), majority vote is correct if at least 3 samples are correct:

\[
\Pr(\text{MV correct})=\sum_{k=3}^{5} \binom{5}{k} p^k (1-p)^{5-k}
\]

Let \(p=0.6\):

- \(k=3\): \(\binom{5}{3} 0.6^3 0.4^2 = 10 \cdot 0.216 \cdot 0.16 = 0.3456\)
- \(k=4\): \(\binom{5}{4} 0.6^4 0.4^1 = 5 \cdot 0.1296 \cdot 0.4 = 0.2592\)
- \(k=5\): \(\binom{5}{5} 0.6^5 0.4^0 = 1 \cdot 0.07776 = 0.07776\)

Sum \(= 0.3456 + 0.2592 + 0.07776 = 0.68256\).

So with \(p=0.6\), self-consistency boosts “final answer correctness” from **0.60 → 0.683** under this independence assumption.

Key takeaway:
- If \(p > 0.5\), majority vote can improve accuracy.
- If \(p < 0.5\), majority vote can make you more confidently wrong.

### 5.4 Test-time compute: what you actually pay

In simple terms: CoT and self-consistency improve accuracy by spending **more inference compute** (more tokens, more samples), so you must budget and gate them.

🧠 Engineering knowledge:

| Technique | Main “knob” | Rough cost multiplier (💭) | What it buys |
|---|---|---:|---|
| CoT | reasoning token count \(r\) | \(\approx\) output tokens increase | Better multi-step accuracy |
| Self-consistency | number of samples \(N\) | \(\approx N\times\) | More robust final answer |

- **CoT cost multiplier**: If the model emits an additional \(r\) reasoning tokens, you pay for:
  - decoding those \(r\) tokens (time),
  - storing larger KV cache (memory),
  - sometimes longer prompts (if you include exemplars).

- **Self-consistency cost multiplier**: If you sample \(N\) chains, your total cost is roughly \(N\) times the per-chain cost (unless you can batch the samples).

💭 Assumption / hypothetical: If one CoT completion costs 1 “unit”, self-consistency with \(N=8\) costs ~8 units. The win must be worth the latency/cost increase.

### 5.5 Faithfulness: why CoT is not automatically an “explanation”

In simple terms: a model can produce a plausible-looking chain-of-thought that is *not the real causal reason* it arrived at the answer.

```mermaid
flowchart LR
  Q["Question"] --> M["Model internal computation"]
  M --> A["Final answer"]
  M -.-> C["Written CoT (may be post-hoc)"]
```

📄 From the source (Fanout): CoT provides intermediate tokens the model can condition on.  
🧠 Engineering knowledge (Narang et al.; Paul et al.): Natural-language explanations can be post-hoc and non-causal. Paul et al. (2024) report that models do not reliably use intermediate reasoning steps when producing answers (they study this with causal mediation analysis across multiple LLMs).

Practical implication:
- **Do not treat raw CoT text as a proof.** Treat it as a debugging trace *at best*.

### 5.6 How to make reasoning more “checkable”

In simple terms: turn free-form reasoning into something executable (a program, queries, constraints) so you can verify it.

```mermaid
flowchart TD
  Q["Question"] --> G["Generate executable steps"]
  G --> X["Execute deterministically"]
  X --> V["Verify outputs / constraints"]
  V --> A["Answer + evidence"]
```

🧠 Engineering knowledge (Lyu et al., 2023):
- A common pattern for faithfulness is to move from “free-form text reasoning” to **a representation you can execute/verify**, e.g.:
  - generate a symbolic program (Python/Datalog),
  - execute it deterministically,
  - treat the executable chain as the explanation of the answer.

This is a bridge from CoT to tool use and verification (and to Tree-of-Thoughts search).

## 6. Scaling & performance math

### 6.1 Latency/cost budget example

💭 Assumption / hypothetical:
- Direct answer: 50 output tokens
- CoT answer: 250 output tokens (includes reasoning)
- Self-consistency: \(N=8\) CoT samples

Then output tokens generated:
- Direct: 50
- CoT: 250 (5× more decoding)
- Self-consistency: \(8 \times 250 = 2000\) (40× more decoding than direct)

🧠 Engineering knowledge: This is why CoT/self-consistency must be gated:
- use it only for difficult queries,
- or only when confidence is low,
- or only after a cheap attempt fails.

### 6.2 Hidden scaling issue: correlation between samples

🧠 Engineering knowledge: Self-consistency assumes diversity. If your sampling temperature is too low (or the model is overconfident), samples become similar; you pay \(N\times\) cost for ~no new information.

## 7. Design decisions & alternatives

| Technique | What it buys | What it costs | When to use |
|---|---|---|---|
| Direct answer | fast | low accuracy on multi-step | easy tasks, tight SLOs |
| Few-shot CoT | better reasoning | longer prompt + more tokens | when you can curate exemplars |
| Zero-shot-CoT | quick win | unstable across domains | as baseline reasoning boost |
| Self-consistency | reliability boost | ~\(N\times\) cost | high-stakes, answer is stable |
| Verify/execute | checkable outputs | tool/runtime complexity | when correctness/audit matters |

## 8. Failure scenarios & operations

| Failure | Detection | User impact | Recovery | Prevention |
|---|---|---|---|---|
| “Confidently wrong” CoT | disagreement across samples; verifier fails | wrong answers with plausible rationale | fallback to tool/verification | self-consistency + checks |
| Sample collapse (no diversity) | low entropy; near-identical chains | wasted cost | increase temperature/top-p; change prompt | dynamic sampling controls |
| Prompt leakage (reveals policy) | logs / DLP detectors | security risk | redact; disable CoT display | separate hidden scratchpad |
| Overlong chains | token budget metrics | latency spikes | truncate; ask clarifying questions | enforce budgets + gating |

🧠 Engineering knowledge: If you show CoT to users, you must treat it as **potentially sensitive** (it can leak retrieved secrets or tool outputs). Many production systems keep reasoning hidden and only show final answers + citations.

## 9. Critical evaluation

- **Strengths**  
  🧠 CoT is a low-friction inference trick that can substantially improve multi-step performance with no training.

- **Weaknesses**  
  🧠 It’s expensive, can hallucinate intermediate steps, and isn’t necessarily faithful. Self-consistency raises cost quickly.

- **Improvements**  
  🧠 Combine CoT with verification:
  - executable reasoning (tool execution),
  - self-checking/verifiers,
  - search (Tree-of-Thoughts) when problem structure supports it.

## 10. Interview angle (Staff / Principal)

### How to present CoT in an interview

Explain it as an inference-time quality/cost trade:
- “CoT allocates more tokens to intermediate computation; self-consistency spends \(N\times\) compute to reduce variance.”
- “I gate it using confidence signals and verify with tools when correctness matters.”

### Follow-up questions with model answers

1. **Why does self-consistency help?**  
   🧠 It reduces variance: correct solutions often converge on the same final answer even if reasoning paths differ; errors are more scattered (Wang et al.).

2. **When does it fail?**  
   🧠 When samples are correlated (low diversity), when \(p<0.5\), or when the task has multiple valid answers (vote becomes ambiguous).

3. **How do you make reasoning auditable?**  
   🧠 Move from free-form rationales to checkable artifacts (programs, proofs, tool-executed steps) and log tool calls + citations.

### Common mistakes

- Treating CoT text as ground truth.
- Running self-consistency on every query (cost explosion).
- Ignoring prompt injection / secret leakage risks in reasoning traces.

## 11. Key insights & reusable patterns

- CoT is a **format** (reasoning tokens) + a **budget** (more decode).
- Self-consistency is **sampling + aggregation**; it works best when answers are stable and samples are diverse.
- Faithfulness requires **verification**, not just longer explanations.

## 12. Common misconceptions

- “If the reasoning looks correct, the answer must be correct.”  
  🧠 Not necessarily; models can produce plausible but incorrect chains.

- “CoT always improves.”  
  🧠 Gains depend on model scale, task type, and prompt stability (Wei et al. show emergence with scale).

## 13. Revision cheat sheet

- **Few-shot CoT**: exemplars include step-by-step reasoning.
- **Zero-shot-CoT**: add a trigger phrase; optionally use two-stage prompting.
- **Self-consistency**: sample \(N\) chains, majority vote the answer.
- **Faithfulness**: written chains may not be causal; use execution/verification for audit.

## 14. Self-test questions

<details><summary>Q1: What is the core mechanism CoT adds during inference?</summary>
🧠 It adds intermediate reasoning tokens that the model can attend to, turning “latent” computation into an explicit scratchpad.
</details>

<details><summary>Q2: For N=5 samples and per-sample correctness p=0.6, what’s the majority-vote correctness (under independence)?</summary>
🧠 \(\sum_{k=3}^{5}\binom{5}{k}0.6^k0.4^{5-k}=0.68256\).
</details>

<details><summary>Q3: Why is CoT not necessarily faithful?</summary>
🧠 Because the model can generate plausible rationales that do not causally determine the answer; empirical work finds models don’t reliably use their own reasoning steps (Paul et al., 2024).
</details>

## ✅ Source coverage map

| Source | Access | What we covered | Where in this note |
|---|---|---|---|
| 📄 Fanout public summary | Public | “Show your work”, intermediate tokens, prompting → training target for reasoning models | `## 📰 The blog in plain English`, `### 5.1`, `### 5.4` |
| 📄 Fanout lesson page (`learn.fanout.ai`) | Gated | Not directly accessible, so we rely on the public summary + primary papers below | **Access notes** (top) + this coverage map |
| 📄 Chain-of-Thought (Wei et al., 2022) | Public | Core idea: CoT prompting improves reasoning on arithmetic/commonsense/symbolic tasks, especially at scale | `### 5.2 📄 From the primary paper`, `### 5.4` |
| 🧠 Self-consistency (Wang et al., 2022) | Public | Core idea: sample multiple chains and vote to improve accuracy | `### 5.3` |
| 🧠 Faithfulness limits (Narang et al., 2020; Paul et al., 2024) | Public | Core idea: explanations can be post-hoc and non-causal | `### 5.5` |
| 🧠 Checkable reasoning (Lyu et al., 2023) | Public | Core idea: make reasoning executable/verifiable | `### 5.6` |

## References

- Fanout. [Chain of thought](https://fanout.sh/ai-engineering/lessons/chain-of-thought).
- Wei et al. [Chain-of-Thought Prompting Elicits Reasoning in Large Language Models](https://arxiv.org/abs/2201.11903) (2022).
- Kojima et al. [Large Language Models are Zero-Shot Reasoners](https://arxiv.org/abs/2205.11916) (2022).
- Wang et al. [Self-Consistency Improves Chain of Thought Reasoning in Language Models](https://arxiv.org/abs/2203.11171) (2022).
- Lyu et al. [Faithful Chain-of-Thought Reasoning](https://arxiv.org/abs/2301.13379) (2023).
- Paul et al. [Making Reasoning Matter: Measuring and Improving Faithfulness of Chain-of-Thought Reasoning](https://arxiv.org/abs/2402.13950) (2024).
- Narang et al. [WT5?! Training Text-to-Text Models to Explain their Predictions](https://arxiv.org/abs/2004.14546) (2020).
