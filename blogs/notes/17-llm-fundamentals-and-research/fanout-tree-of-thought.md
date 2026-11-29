# Tree-of-Thoughts (ToT) — Explained

> **Source:** [Tree of thought — Fanout](https://fanout.sh/ai-engineering/lessons/tree-of-thought) · Fanout · n.d.  
> **Related sources used:** [Yao et al., 2023 — Tree of Thoughts](https://arxiv.org/abs/2305.10601) · [Wei et al., 2022 — Chain-of-Thought](https://arxiv.org/abs/2201.11903) · [Wang et al., 2022 — Self-Consistency](https://arxiv.org/abs/2203.11171) · [Inference scaling laws (test-time compute)](https://arxiv.org/abs/2408.00724) · [Repeated sampling scaling (Large Language Monkeys)](https://arxiv.org/abs/2407.21787)
> **Access notes:** Fanout’s lesson page includes a short summary and a “Key ideas” bullet list; videos are gated. This note uses only that text as **📄 From the source** and derives all deeper details from the cited papers (labelled 🧠).  
> **Reading time:** ~70–90 min · **Level:** Beginner → Advanced

## TL;DR (5 bullets max)

- 📄 From the source: Tree-of-Thought (ToT) explores a branching tree of intermediate “thoughts”, evaluates partial states, and searches (BFS/DFS) instead of committing to one chain.
- 🧠 Engineering knowledge (Yao et al.): ToT is a general inference framework defined by 4 choices: **thought decomposition**, **thought generation**, **state evaluation**, and **search algorithm**.
- 🧠 Engineering knowledge: On problems with strong search structure (planning, puzzles), ToT can beat single-chain CoT because it can **backtrack** and avoid early wrong turns.
- 🧠 Engineering knowledge: The cost is multiplicative: ToT spends **many model calls** (generate + evaluate) to buy reliability; you need gating and compute budgeting.
- 🧠 Engineering knowledge: ToT is part of a broader theme: **inference-time scaling** (spend more test-time compute via sampling/search to improve accuracy when training is fixed).

## 1. Prerequisites — concepts you need first

- **Chain-of-thought (CoT)**  
  🧠 Engineering knowledge: A single, linear sequence of reasoning steps produced left-to-right (Wei et al.). It’s “one path”.

- **Search (BFS/DFS)**  
  🧠 Engineering knowledge:
  - BFS expands all nodes at depth \(d\) before \(d+1\).
  - DFS follows one branch deeply, then backtracks.

- **Heuristic evaluation**  
  🧠 Engineering knowledge: A fast scoring function for partial solutions (“how promising is this state?”). In ToT, the evaluator can be the LM itself or an external verifier.

- **Test-time compute**  
  🧠 Engineering knowledge: Extra inference-time tokens/calls to improve quality (self-consistency, best-of-N, tree search).

## 2. The problem

- **Context and requirements (functional + non-functional)**  
  📄 From the source: CoT is a “single path”; ToT explores a tree and can evaluate and backtrack.  
  🧠 Engineering knowledge: Many tasks are **combinatorial**: early choices constrain later possibilities, and greedy left-to-right generation can trap the model.

- **Previous architecture and why it broke**  
  🧠 Engineering knowledge: With CoT, once a model makes an early wrong assumption, it often:
  - keeps building on it (error propagation),
  - cannot reconsider alternatives (no backtracking),
  - returns a plausible but wrong final answer.

- **Why ToT is necessary**  
  🧠 Engineering knowledge: Humans often solve such tasks by exploring alternatives, evaluating them, and backtracking. ToT imports this “deliberate search” into LM inference.

## 3. The solution at a glance

```mermaid
flowchart TD
  S0["State s0\n(problem + empty thoughts)"] --> G["Generate k candidate thoughts\n(G)"]
  G --> S1["State s1"] & S2["State s2"] & S3["State s3"]
  S1 --> V1["Evaluate state\n(V)"]
  S2 --> V2["Evaluate state\n(V)"]
  S3 --> V3["Evaluate state\n(V)"]
  V1 -->|keep top-b| NEXT["Search step\n(BFS / DFS)"]
  V2 -->|prune| PRUNE["Prune"]
  V3 -->|keep top-b| NEXT
  NEXT --> G
```

🧠 Engineering knowledge: ToT alternates between (1) generating candidate next steps (“thoughts”) and (2) evaluating which partial solutions are worth expanding.

## 4. How it works — step by step

### Running example: Game of 24 (worked by hand)

📄 From the source (Fanout key idea): ToT decomposes reasoning into coherent “thought” units and searches.  
🧠 Engineering knowledge (Yao et al. use Game of 24 as a core benchmark): You are given 4 numbers and must combine them with \(+,-,\times,\div\) (using each number once) to make 24.

We’ll use:

**Numbers:** \([1, 3, 4, 6]\)  
**Goal:** 24  

One solution is:
\[
6 \div (1 - 3/4) = 6 \div (1/4) = 24
\]

### 4.1 Define the ToT state and “thought”

🧠 Engineering knowledge:

- **State** \(s\): remaining numbers + expressions built so far.  
  Example: \(s = \{1,3,4,6\}\).

- **Thought** \(z_i\): one “move” combining two numbers into one new number, producing a new state.  
  Example thought: “Compute \(3/4 = 0.75\)”.

### 4.2 Thought generation (G): propose multiple next moves

🧠 Engineering knowledge: From state \(\{1,3,4,6\}\), possible next moves include:

- pick (3,4): \(3/4=0.75\), \(4/3\approx1.333\), \(3+4=7\), \(4-3=1\), \(3\times4=12\)
- pick (1,6): \(6-1=5\), \(6/1=6\), \(6+1=7\), \(6\times1=6\)
- ...

ToT asks the model to generate **k** candidate thoughts rather than just one.

### 4.3 State evaluation (V): score partial states

🧠 Engineering knowledge: You need a heuristic to choose which states to expand. Common options:

- **LM self-evaluation** (prompt the model: “How promising is this state?”)
- **rule-based** (e.g., “can we still reach 24 given remaining numbers?”)
- **verifier model / value function**

💭 Assumption / hypothetical: For Game of 24, a simple heuristic is “can we form \(1 - 3/4\) style fractions that make division reach 24?”

### 4.4 Search: BFS vs DFS on this example

We’ll show a small DFS-style trace with backtracking.

#### Branch A (good path)

State \(s_0=\{1,3,4,6\}\)

1. Thought: \(3/4 = 0.75\) → state \(s_1=\{1, 0.75, 6\}\)
2. Thought: \(1 - 0.75 = 0.25\) → state \(s_2=\{0.25, 6\}\)
3. Thought: \(6 / 0.25 = 24\) → success

#### Branch B (a plausible dead end)

State \(s_0=\{1,3,4,6\}\)

1. Thought: \(6 + 4 = 10\) → state \(\{1,3,10\}\)
2. Thought: \(10 \times 3 = 30\) → state \(\{1,30\}\)
3. Thought: \(30 \pm 1 = 29 \text{ or } 31\) → fail

CoT often follows a single branch like B and gets stuck. ToT can:
- evaluate “this looks unpromising” earlier,
- backtrack and try branch A.

### 4.5 A tiny ToT tree (visual)

```mermaid
flowchart TD
  S0["s0: {1,3,4,6}"] --> A1["3/4=0.75\ns1:{1,0.75,6}"]
  S0 --> B1["6+4=10\ns1:{1,3,10}"]
  A1 --> A2["1-0.75=0.25\ns2:{0.25,6}"]
  A2 --> A3["6/0.25=24\nDONE"]
  B1 --> B2["10*3=30\ns2:{1,30}"]
  B2 --> B3["30±1 !=24\nDEAD END"]
```

## 5. Deep dive — internals

### 5.1 📄 From the source: Fanout “Key ideas”

📄 From the source (Fanout key ideas):
- CoT is a single chain; ToT generalizes to a search over a tree of thoughts.
- Thoughts are coherent units larger than tokens; they can be evaluated.
- ToT can use BFS/DFS style search with pruning based on evaluation.

### 5.2 The ToT framework (Yao et al.): the four design knobs

🧠 Engineering knowledge (Yao et al.):

1. **Thought decomposition**  
   Decide what one “thought” is (a line of algebra; a crossword fill; a paragraph plan). Too small → hard to evaluate; too big → hard to generate diverse candidates.

2. **Thought generation \(G(p_\theta, s, k)\)**  
   Generate \(k\) candidate next thoughts from state \(s\). You can:
   - sample multiple candidates from the LM,
   - or propose a set via a prompt template.

3. **State evaluation \(V(s)\)**  
   Score partial solutions:
   - LM-as-judge (“rate 0–1”),
   - self-consistency style voting (“is this on track?”),
   - external verifier (deterministic checks).

4. **Search algorithm**  
   - **BFS**: expand best states level-by-level; good when you want breadth.
   - **DFS**: explore deep with backtracking; good when solutions are sparse and evaluation is decent.

### 5.3 Relation to CoT and self-consistency

🧠 Engineering knowledge:

- **CoT** = \(k=1\), no explicit search, one path.
- **Self-consistency** = sample \(N\) full paths, aggregate answers (no partial-state evaluation).
- **ToT** = sample branches *at each step*, evaluate *partial states*, and backtrack.

So ToT can be seen as “structured, stepwise best-of-N with pruning”.

### 5.4 Where the quality really comes from

🧠 Engineering knowledge: In ToT, quality depends critically on:

- the **evaluator** (bad evaluation prunes good paths),
- the **branching factor** \(k\) (too small → miss solutions; too large → cost explosion),
- the **depth** (number of thought steps),
- and the **diversity** of generated thoughts (avoid mode collapse).

### 5.5 Why ToT connects to inference-time scaling

🧠 Engineering knowledge:

Inference-time scaling is the idea: with a fixed trained model, you can improve performance by spending more compute at inference (sampling/search/verification).

Relevant empirical work shows:
- repeated sampling can improve “coverage” a lot when there’s verification (e.g., coding/proofs) (Large Language Monkeys),
- tree-search and compute-optimal inference strategies can yield better cost–accuracy tradeoffs than naïve best-of-N in some regimes (Inference scaling laws).

ToT is a concrete instance of this family: allocate test-time compute adaptively over a search tree instead of a single chain.

## 6. Scaling & performance math

### 6.1 Cost comparison: CoT vs ToT (back-of-envelope)

💭 Assumption / hypothetical:
- CoT: 1 completion, ~300 tokens output
- ToT setup:
  - depth \(d=3\) thought steps,
  - branching \(k=5\) candidates per step,
  - keep top \(b=2\) states per depth (beam width),
  - evaluator uses ~60 tokens per candidate state evaluation

Approximate LM calls/tokens:

- **Generation**: at each depth, for each kept state, generate \(k\) thoughts.  
  Candidates \(\approx b \cdot k\) per level. Over \(d\) levels: \(d \cdot b \cdot k\).

- **Evaluation**: evaluate each candidate → similar count.

So total “units” scale like:
\[
O(d \cdot b \cdot k)
\]
times (generation tokens + evaluation tokens).

Even with modest values (3·2·5 = 30 candidates), ToT can be **tens of times** more expensive than one CoT pass.

### 6.2 When the extra cost is worth it

🧠 Engineering knowledge:
- Worth it when:
  - errors are costly,
  - tasks have a search structure,
  - evaluation is reasonably accurate,
  - you can gate ToT to only “hard” queries.

## 7. Design decisions & alternatives

| Approach | Compute | Strength | Weakness | When to use |
|---|---|---|---|---|
| CoT | low | simple | no backtracking | baseline reasoning |
| Self-consistency | medium–high | reduces variance | no partial pruning | when answer stable under sampling |
| ToT (BFS/DFS) | high | backtracking + pruning | evaluator quality critical | puzzles/planning, high-stakes |
| Verified/executed reasoning | medium | checkable | tool/runtime complexity | math/logic/coding with verifiers |

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| Bad evaluator prunes good path | low success on eval set | worse than CoT | adjust evaluator; increase breadth | calibrate evaluator; add deterministic checks |
| Cost explosion | tool/call budgets | latency/cost spikes | cap depth/branching | hard budgets + gating |
| Mode collapse in thought generation | low diversity metrics | wasted search | increase sampling diversity | prompts that encourage diversity |
| Search loops | repeated states | runaway | visited-state cache | canonicalize states |

## 9. Critical evaluation

- **Strengths**  
  🧠 ToT makes LLM inference more like classical problem solving: explore alternatives, evaluate, backtrack.

- **Weaknesses**  
  🧠 Cost and evaluator brittleness. If your evaluator is noisy or exploitable, ToT can over-optimize the wrong signal.

- **Improvements**  
  🧠 Combine ToT with:
  - deterministic verifiers when possible,
  - compute-optimal allocation strategies (more compute only on hard instances),
  - caching of partial states.

## 10. Interview angle (Staff / Principal)

### How to present ToT in an interview

Frame ToT as:
- an inference-time algorithmic wrapper around an LLM,
- with explicit knobs (branching, depth, evaluator),
- and explicit costs and safety risks.

### Follow-up questions with model answers

1. **Why is ToT more powerful than CoT?**  
   🧠 Because it can explore and backtrack; it’s not forced to commit to one left-to-right chain.

2. **What’s the main risk of ToT in production?**  
   🧠 Cost and evaluator errors. A bad evaluator can prune correct solutions; high compute can violate SLOs.

3. **How would you deploy ToT safely?**  
   🧠 Gate it to hard queries, cap depth/branching, add verifiers, and measure cost–accuracy tradeoffs on a representative eval set.

### Common mistakes

- Using ToT everywhere (cost blowup).
- Treating LM self-evaluation as ground truth (it can be inconsistent or exploitable).
- Forgetting caching/state deduplication (search loops).

## 11. Key insights & reusable patterns

- ToT = “generate multiple next steps” + “evaluate partial states” + “search with pruning”.
- The evaluator is the fulcrum: invest in making it accurate and robust.
- ToT is an instance of a general principle: **spend test-time compute to buy reliability**.

## 12. Common misconceptions

- “ToT is just a longer CoT.”  
  🧠 ToT changes the algorithm: branching + evaluation + backtracking, not just more tokens.

- “More branches always helps.”  
  🧠 Without a good evaluator, more branches can just add noise and cost.

## 13. Revision cheat sheet

- **State**: partial solution.
- **Thought**: coherent next step (bigger than a token).
- **Generator**: propose \(k\) next thoughts.
- **Evaluator**: score/prune.
- **Search**: BFS/DFS/beam.

## 14. Self-test questions

<details><summary>Q1: Name the four ToT design knobs from Yao et al.</summary>
🧠 Thought decomposition, thought generation, state evaluation, search algorithm.
</details>

<details><summary>Q2: Why can ToT beat CoT on combinatorial problems?</summary>
🧠 Because it can explore multiple alternatives and backtrack from dead ends instead of committing to one chain.
</details>

<details><summary>Q3: What is the biggest practical cost of ToT?</summary>
🧠 It can require many LM calls (generate + evaluate) across many states, making latency/cost much higher than CoT.
</details>

## References

- Fanout. [Tree of thought](https://fanout.sh/ai-engineering/lessons/tree-of-thought).
- Yao et al. [Tree of Thoughts: Deliberate Problem Solving with Large Language Models](https://arxiv.org/abs/2305.10601) (2023).
- Wei et al. [Chain-of-Thought Prompting Elicits Reasoning in Large Language Models](https://arxiv.org/abs/2201.11903) (2022).
- Wang et al. [Self-Consistency Improves Chain of Thought Reasoning in Language Models](https://arxiv.org/abs/2203.11171) (2022).
- Chen et al. [Inference Scaling Laws: An Empirical Analysis of Compute-Optimal Inference for LLM Problem-Solving](https://arxiv.org/abs/2408.00724) (2024).
- Mendenhall et al. [Scaling Inference Compute with Repeated Sampling (“Large Language Monkeys”)](https://arxiv.org/abs/2407.21787) (2024).
