# Reasoning models with human feedback — Explained

> **Source:** [Reasoning models with human feedback — Fanout](https://fanout.sh/ai-engineering/lessons/reasoning-models-with-human-feedback) · Fanout (AI Engineering course) · (page does not show a publish date)
> **Related sources used:** [InstructGPT / RLHF (Ouyang et al., 2022)](https://arxiv.org/abs/2203.02155) · [PPO (Schulman et al., 2017)](https://arxiv.org/abs/1707.06347) · [DPO (Rafailov et al., 2023)](https://arxiv.org/abs/2305.18290) · [DeepSeekMath / GRPO (2024)](https://arxiv.org/abs/2402.03300) · [DeepSeek-R1 (2025)](https://arxiv.org/abs/2501.12948)
> **Access notes:** Fanout’s lesson page was only partially accessible via fetch (it exposed a short text intro; the rest appears to be video/JS-gated). This note therefore uses that intro as the only `📄 From the source:` material and relies on the primary papers above for the full technical deep dive.
> **Reading time:** ~55–75 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

**📄 From the source (public summary page):** Fanout frames “reasoning models + human feedback” as the transition from *prompting for better reasoning* to *training models that reason better by default*. The public summary emphasizes: (a) supervised fine-tuning (SFT) to teach desired behaviors, (b) preference-based training (RLHF/DPO-style) to align outputs with human preferences, and (c) the special challenge of **verifiable reasoning** where you can sometimes compute correctness automatically (math/code), which enables different reward strategies.

**📄 Access limitation:** The detailed lesson page on `learn.fanout.ai` is gated; only the public summary is accessible. This note therefore covers:
- every claim made on the public summary page, and
- **🧠 the core ideas** from the primary papers it cites (e.g., RLHF/DPO and verifiable-reward training), clearly labeled in the deep dive.

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| **SFT (Supervised Fine-Tuning)** | Train the model on instruction/response pairs to imitate desired behavior. |
| **RLHF** | Use human preference signals to train a reward model and optimize the policy model accordingly. |
| **DPO** | A direct preference optimization method that updates the model using paired preferences without explicit RL rollouts. |
| **Reward model (RM)** | A model that scores candidate responses, trained from preference data. |
| **Preference data** | Human (or model) comparisons of outputs (“A is better than B”). |
| **Verifiable reward** | A reward that can be computed automatically (unit tests, exact answers), useful for reasoning tasks. |
| **Policy model** | The model being trained/updated (the “agent” in RL terms). |
| **KL penalty** | A regularizer that discourages drifting too far from a reference model during alignment. |

## TL;DR (5 bullets max)

- **📄 From the source:** SFT teaches “assistant format,” RLHF (reward model + PPO) teaches “judgment,” and the modern shift for reasoning models is RL against **verifiable rewards** (math checkers, unit tests).
- **🧠 Engineering knowledge:** Preference tuning is “optimize *relative* quality” (pairwise rankings), while verifiable-reward RL is “optimize *objective correctness*” (pass/fail from a checker).
- **🧠 Engineering knowledge:** PPO-based RLHF is powerful but operationally heavy (policy + reference + reward model + value model); DPO is much simpler (policy + reference, offline).
- **🧠 Engineering knowledge:** GRPO keeps PPO’s “online RL” flavor but drops the value model by using a **group baseline** (normalize rewards within a sampled group).
- **🧠 Engineering knowledge:** The dominant production risk is **reward hacking**; verifiers reduce it when “correctness” is machine-checkable, but don’t solve subjective tasks (writing, open-ended advice).

## 1. Prerequisites — concepts you need first

### Pretraining (next-token prediction)

- **What it is**: train on huge corpora to predict the next token \(x_{t+1}\) given the prefix \(x_{\le t}\).
- **Why you need it here**: pretraining creates broad language ability and “knowledge priors”, but it does not optimize for “being a helpful assistant”, following formatting constraints, or being safe. (🧠)
- **How it works (high level)**: maximize likelihood of the training text; the model learns statistical patterns and some emergent reasoning.
- **Worked example (💭)**: a pretrained model might produce a plausible explanation for \(17\times 19\) but miss required formatting like `\\boxed{...}` because pretraining never enforced that contract.

### Supervised fine-tuning (SFT)

- **What it is**: train on curated instruction→response pairs (demonstrations) to imitate desired outputs.
- **Why you need it here**: SFT teaches *format*, tone, refusals, and tool-call structure—foundational behaviors needed before preference/RL training makes sense. (🧠)
- **How it works**: standard supervised learning on “prompt, ideal answer” pairs.
- **Worked example (💭)**: show the model examples that always end math answers with `\\boxed{}`; after SFT, it reliably follows the format even on new arithmetic prompts.

### Preference data

- **What it is**: for the same prompt, collect comparisons like “completion A is better than completion B”.
- **Why you need it here**: many quality judgments are relative (helpful vs verbose, safe vs unsafe) and hard to encode as a single “ground truth” answer. Preferences capture these tradeoffs. (🧠)
- **How it works**: humans (or trusted graders) rank/compare outputs; you store (prompt, chosen, rejected).
- **Worked example (💭)**: two answers both compute \(17\times 19\) correctly, but one violates safety policy or ignores formatting; the rater prefers the compliant one.

### Reward model (RM)

- **What it is**: a model \(r_\phi(x, y)\) that scores a completion \(y\) for prompt \(x\), trained from preference comparisons.
- **Why you need it here**: RLHF often needs a differentiable reward signal to optimize against; the RM generalizes preference labels to unseen prompts. (🧠)
- **How it works**: train RM so \(r(x, y^+) > r(x, y^-)\) for preferred vs rejected; commonly via Bradley–Terry / logistic loss.
- **Worked example (💭)**: given two tutor responses, the RM assigns a higher score to the one that is correct, concise, and follows formatting.

### Policy vs reference policy

- **What it is**: the **policy** \(\pi_\theta\) is the model you update; the **reference policy** \(\pi_{\text{ref}}\) is a frozen anchor (often the SFT checkpoint).
- **Why you need it here**: without an anchor, optimization can drift into weird modes (reward hacking, verbosity, unsafe content). (🧠)
- **How it works**: optimize reward while penalizing divergence from \(\pi_{\text{ref}}\) (typically with a KL term).
- **Worked example (💭)**: if the RM accidentally rewards long “confident” answers, KL-regularization helps prevent the model from becoming excessively verbose.

### KL divergence (intuition)

- **What it is**: a measure of how different two output distributions are, often used as a “don’t move too far” penalty.
- **Why you need it here**: alignment optimization is unstable; KL helps keep updates conservative and preserves instruction-following behavior learned during SFT. (🧠)
- **How it works**: add \(\beta \mathrm{KL}(\pi_\theta \Vert \pi_{\text{ref}})\) to the objective (exact form depends on algorithm).
- **Worked example (💭)**: if the policy starts producing new tokens that were rare under the reference, KL grows and the optimizer pushes back.

### Advantage (intuition)

- **What it is**: \(A = R - b\), “how much better than baseline was this outcome”, used to reduce variance in policy-gradient updates.
- **Why you need it here**: RL methods like PPO/GRPO rely on advantage estimates to decide which sampled responses to reinforce. (🧠)
- **How it works**: compute reward for sampled trajectories, subtract a baseline (value function or batch mean), update policy proportional to \(A\).
- **Worked example (💭)**: if one sampled solution passes unit tests (high reward) and another fails (low reward), the passing one gets positive advantage.

### On-policy-ish RL vs offline preference optimization

- **What it is**: PPO/GRPO typically sample from (a recent) policy and then update (on-policy-ish), while DPO optimizes a fixed preference dataset offline.
- **Why you need it here**: the data/infra requirements differ: RL requires rollouts and careful stability controls; DPO is simpler but depends on preference dataset quality. (🧠)
- **How it works (high level)**: RL iterates sample→score→update; DPO does supervised-style updates using (chosen, rejected) pairs.
- **Worked example (💭)**: if you have unit tests (verifiable reward), RL rollouts are natural; if you only have human comparisons, DPO can be a lower-ops option.

### Verifier / verifiable reward

- **What it is**: a programmatic grader that returns an objective score (unit tests, exact-answer checker, compiler+tests).
- **Why you need it here**: reasoning tasks (math/code) often have *checkable correctness*, enabling scalable training signals without a learned reward model that can be gamed. (🧠)
- **How it works**: run the candidate solution through the verifier, compute reward, and train to maximize it.
- **Worked example (💭)**: for `is_prime(n)`, the reward is 1 if all unit tests pass, else 0; for arithmetic, reward is 1 if the final boxed answer is correct.

## 2. The problem

### Context and requirements

- **Goal:** turn a pretrained next-token predictor into an assistant that is:
  - **Helpful:** answers the question well, follows instructions
  - **Harmless:** avoids unsafe content
  - **Honest:** avoids confident hallucinations, is calibrated
  - **Reasoning-capable:** solves multi-step problems reliably

### Why pretraining alone is insufficient

- **🧠 Engineering knowledge:** Pretraining optimizes likelihood on internet text. That objective rewards *plausibility*, not *helpfulness*, and it includes many undesirable patterns (toxicity, misinformation, verbosity, etc.).
- **🧠 Engineering knowledge:** Pretrained models also often fail at “format” requirements (structured outputs, tool schemas) because pretraining does not enforce those constraints.

### Why SFT alone is insufficient

- **🧠 Engineering knowledge:** SFT teaches “what good looks like” on the curated dataset. But:
  - It can be brittle outside the dataset distribution.
  - It struggles with subtle tradeoffs (helpfulness vs safety, concision vs completeness).
  - It provides no direct pressure to “prefer A over B” when both are plausible but one is clearly better.

### Why reasoning models need something beyond “human demonstrations”

- **📄 From the source:** “the modern turn: RL against verifiable rewards (math checks, unit tests) is what produced the o1/R1 class of reasoning models.”
- **🧠 Engineering knowledge:** For reasoning tasks, it is expensive to collect high-quality *process* demonstrations at scale (step-by-step proofs, code reasoning). If you can define a reliable verifier, you can scale training signal without labeling full trajectories.

## 3. The solution at a glance

### One high-level diagram

```mermaid
flowchart TD
  P["Pretrained LM (next-token predictor)"] --> SFT["SFT on demonstrations (format + basic behavior)"]

  SFT --> Prefs["Collect preference data (A vs B)"]
  Prefs --> RM["Train reward model (pairwise Bradley–Terry)"]
  RM --> PPO["RLHF: PPO/GRPO optimize policy + KL to reference"]

  SFT --> DPO["Preference tuning without RL: DPO (offline)"]

  SFT --> VerifData["Prompts with verifiers (math checker, unit tests)"]
  VerifData --> VerifRL["RL with verifiable rewards (often GRPO-style)"]

  PPO --> Deploy["Deploy policy"]
  DPO --> Deploy
  VerifRL --> Deploy
```

### One-paragraph explanation

`📄 From the source:` Fanout frames the progression as: pretraining → SFT (teach the assistant format) → RLHF (teach judgment via preferences + PPO) → modern reasoning models trained with RL against verifiable rewards.  
`🧠 Engineering knowledge:` In practice you pick among three families depending on what signal you can get reliably: (a) demonstrations (SFT), (b) relative judgments (preferences → RM + PPO, or DPO), and (c) objective correctness signals (verifiable rewards → RL without a neural RM).

## 4. How it works — step by step

### Running example (used throughout)

We will train a “**Math-and-Code Tutor**” assistant that must:

- **Math prompt:** “Compute \(17\times 19\). Provide the final answer inside `\\boxed{}`.”
- **Code prompt:** “Write `is_prime(n)` in Python. It must pass unit tests.”

We will use the same prompt to illustrate:

- SFT (teach formatting and basic correctness)
- RM training (humans pick the better answer)
- PPO RLHF (optimize against the RM)
- DPO (optimize directly from preferences)
- GRPO (optimize from sampled groups with a group baseline)
- Verifiable reward RL (unit tests / exact-answer checker)

### Step-by-step flows

#### A) Pretraining → SFT

1. **Pretraining:** model learns general text continuation. It might answer correctly, but formatting is inconsistent.
2. **SFT dataset:** examples like:
   - Input: “Compute \(17\times 19\), box the answer.”
   - Output: “\(\boxed{323}\)”
3. **Train with cross-entropy:** maximize \(\log \pi_\theta(y\mid x)\) on these examples.
4. **Result:** model learns the “assistant persona” and formatting constraints, but may still be suboptimal on preference tradeoffs.

#### B) Preference collection → reward model

1. For a prompt \(x\), sample completions \(y_1, y_2, \dots\).
2. Humans rank them (or do pairwise comparisons).
3. Train an RM \(r_\phi(x,y)\) so that preferred outputs get higher scores.

#### C) RLHF with PPO (reward model + KL to reference)

1. Freeze a reference policy \(\pi_{\text{ref}}\) (usually SFT).
2. Roll out the current/old policy to sample \(y\).
3. Score \(y\) with the RM to get reward.
4. Run PPO updates on \(\pi_\theta\), using a value model to compute advantages, and a KL penalty to avoid reward-model exploitation / collapse.

#### D) DPO (preference tuning without an RL loop)

1. Use the same preference dataset \((x, y_w, y_l)\).
2. Train the policy with a classification-like loss that increases the (reference-adjusted) log-probability of \(y_w\) over \(y_l\).

#### E) GRPO (group-relative policy optimization)

1. For each prompt \(q\), sample a group of \(G\) outputs from the old policy.
2. Score each output (with an RM **or** with a verifier).
3. Normalize rewards within the group to form advantages.
4. Update the policy with a PPO-like clipped objective **without training a value model**.

#### F) RL with verifiable rewards (reasoning models)

1. Use prompts where correctness is machine-checkable:
   - Math: parse boxed answer; compare to ground truth.
   - Code: run unit tests; reward pass/fail or fraction passed.
2. Train with RL (often GRPO-style) using those rewards.
3. Result: models learn to spend more tokens (“test-time compute” style) if that increases verified correctness.

### Sequence diagram (RLHF vs verifiable reward RL)

```mermaid
sequenceDiagram
  participant U as Prompt dataset
  participant P as Policy πθ
  participant R as Reference πref (frozen)
  participant RM as Reward model rφ (optional)
  participant V as Value model Vψ (PPO only)
  participant G as Verifier/Grader (optional)

  U->>P: sample completion y
  alt "Preference-based RLHF"
    P->>RM: (x,y) -> reward
    RM-->>P: scalar r
    P->>V: estimate V(x, y_prefix)
    V-->>P: baselines/advantages
  else "Verifiable reward RL"
    P->>G: run checks (tests / exact match)
    G-->>P: scalar reward
  end
  P->>R: compute KL(πθ || πref) term
  P-->>P: update policy (PPO/GRPO objective)
```

## 5. Deep dive — internals

### 5.1 Pretraining vs SFT vs preference tuning (what changes, operationally)

In simple terms: pretraining teaches the model “language”; SFT teaches it “how we want answers formatted and behaved”; preference/RL training teaches it “what humans prefer (or what a verifier rewards)”—but each stage adds new failure modes and ops requirements.

| Stage | Training signal | What improves | Typical failure mode |
|---|---|---|---|
| **Pretraining** | next-token loss | broad knowledge, fluency | unhelpful/unsafe, poor instruction following |
| **SFT** | supervised demos | instruction following, format, refusals | overfitting to styles, narrow coverage |
| **Preference/RL** | preferences or reward | alignment, reasoning quality | reward hacking, instability, drift |

#### Pretraining

`🧠 Engineering knowledge:`

- **Data:** trillions of tokens; broad distribution.
- **Objective:** next-token cross entropy.
- **What it buys you:** general linguistic competence + broad knowledge + some emergent reasoning.
- **What it does *not* optimize:** instruction-following, safety policies, calibrated refusals, “judge-like” quality.

#### SFT (instruction tuning)

`📄 From the source:` “SFT teaches the format.”  
`🧠 Engineering knowledge:`

- **Data:** prompts + ideal responses (demonstrations).
- **Objective:** maximize \(\log \pi_\theta(y\mid x)\) on the demonstration.
- **What it buys you:** predictable style/format; improved helpfulness; tool schemas.
- **Limitations:** hard to encode nuanced tradeoffs; expensive to get perfect demonstrations; can overfit style rather than quality.

#### Preference tuning (alignment via comparisons)

`📄 From the source:` “RLHF … teaches judgment.”  
`🧠 Engineering knowledge:`

- **Data:** \((x, y_w, y_l)\) where \(y_w\) is preferred.
- **Signal:** relative ranking is often cheaper than writing a perfect answer.
- **Algorithms:** classical RLHF = RM + PPO; simplified = DPO; on-policy group baseline = GRPO.

### 5.2 Reward model training with the Bradley–Terry (BT) loss

`📄 From the source (InstructGPT):` RM loss is a logistic loss on reward differences:

`📄 From the source:` \[
\mathcal{L}_{RM}(\phi)=-\mathbb{E}_{(x,y_w,y_l)\sim \mathcal{D}}\left[\log\sigma\left(r_\phi(x,y_w)-r_\phi(x,y_l)\right)\right]
\]

#### Intuition

`🧠 Engineering knowledge:`

- RM doesn’t need absolute “quality”; it learns a **preference score** where only differences matter.
- If \(r_\phi(x,y_w)\gg r_\phi(x,y_l)\), \(\sigma(\cdot)\approx 1\) and the loss is small.
- This is exactly the BT paired-comparison model: \(P(y_w \succ y_l \mid x)=\sigma(r_w-r_l)\).

#### Hand-worked numerical example (one preference pair)

`💭 Assumption / hypothetical:` For a given prompt \(x\), suppose the reward model outputs:

- \(r_\phi(x,y_w)=1.2\)
- \(r_\phi(x,y_l)=0.3\)

Compute:

- Difference: \(\Delta = 1.2-0.3=0.9\)
- Preference probability: \(\sigma(0.9)=\frac{1}{1+e^{-0.9}}\approx 0.711\)
- Loss: \(-\log(0.711)\approx 0.341\)

If the RM mistakenly assigns \(r_w < r_l\), then \(\Delta<0\), \(\sigma(\Delta)\) becomes < 0.5, and the loss grows quickly—pushing the model to swap ordering.

#### Practical details (why RMs are fragile)

`🧠 Engineering knowledge:`

- **Distribution shift:** once you update the policy, it generates texts the RM never saw; RM accuracy degrades.
- **Reward hacking:** the policy learns patterns that fool the RM (verbosity, certain hedges, “as an AI…”), raising RM score without real quality gain.
- **Calibration:** RMs are typically only meaningful up to an additive constant; you often normalize rewards (InstructGPT notes the invariance to shifts).

### 5.3 RLHF with PPO (policy, value model, advantages, clipped objective, KL penalty)

#### The core PPO clipped objective

`📄 From the source (PPO):` PPO maximizes:

`📄 From the source:` \[
L^{CLIP}(\theta)=\mathbb{E}_t\left[\min\left(r_t(\theta)\hat{A}_t,\; \text{clip}(r_t(\theta), 1-\epsilon, 1+\epsilon)\hat{A}_t\right)\right]
\]

where \(r_t(\theta)=\frac{\pi_\theta(a_t\mid s_t)}{\pi_{\theta_{old}}(a_t\mid s_t)}\).

#### In LLM RLHF, what are \(s_t, a_t\)?

`🧠 Engineering knowledge:`

- **State \(s_t\):** the prompt + already-generated prefix tokens.
- **Action \(a_t\):** the next token.
- **Episode:** one completion; often treated as a bandit-like episode (reward at end), though training spreads credit across tokens.

#### Advantage and value model

`🧠 Engineering knowledge:`

- You train a **value model** \(V_\psi(s_t)\) to predict expected reward from prefix \(s_t\).
- Advantage: \(\hat{A}_t \approx \hat{R}_t - V_\psi(s_t)\) (or GAE for lower variance).
- **Why:** subtracting a baseline doesn’t change the expected gradient but reduces variance a lot.

#### KL penalty to a reference model

`📄 From the source (InstructGPT):` PPO RL adds a per-token KL penalty to mitigate over-optimization.  
`🧠 Engineering knowledge:` A common reward shaping is:

\[
R = r_\phi(x,y) - \beta \cdot D_{KL}\left(\pi_\theta(\cdot\mid x)\;||\;\pi_{\text{ref}}(\cdot\mid x)\right)
\]

Often implemented approximately using token log-prob differences (e.g., \(\log\pi_\theta - \log\pi_{\text{ref}}\)).

#### Hand-worked PPO-clip example (single timestep)

`💭 Assumption / hypothetical:` One token decision at time \(t\):

- Old policy probability: \(\pi_{old}(a_t\mid s_t)=0.20\)
- New policy probability: \(\pi(a_t\mid s_t)=0.30\)
- Ratio: \(r_t = 0.30/0.20 = 1.50\)
- Advantage: \(\hat{A}_t = +2.0\)
- Clip \(\epsilon = 0.2\) so \(r_t\) is clipped to \(1.2\)

Compute unclipped vs clipped terms:

- Unclipped: \(r_t\hat{A}_t = 1.50\times 2.0 = 3.0\)
- Clipped: \(\text{clip}(r_t)\hat{A}_t = 1.2\times 2.0 = 2.4\)
- PPO term: \(\min(3.0, 2.4) = 2.4\)

Interpretation: the update is **capped**; PPO refuses to take full credit for making a token 1.5× more likely when that might be too aggressive.

#### Hand-worked KL penalty intuition

`💭 Assumption / hypothetical:` Suppose for the same token:

- \(\log \pi(a_t\mid s_t)=\log(0.30)\approx -1.204\)
- \(\log \pi_{ref}(a_t\mid s_t)=\log(0.25)\approx -1.386\)
- Difference: \(\log\pi - \log\pi_{ref} \approx 0.182\)

If we use a per-token penalty \(\beta(\log\pi - \log\pi_{ref})\) with \(\beta=0.1\), penalty \(\approx 0.0182\). Summed over many tokens, this becomes a meaningful “don’t drift” force.

#### Why PPO is operationally heavy (LLM context)

`🧠 Engineering knowledge:`

- You need:
  - **Policy model** (trainable)
  - **Reference model** (frozen)
  - **Reward model** (frozen) *unless using verifiers*
  - **Value model** (trainable) (same scale as policy in classic PPO RLHF)
  - Rollout infrastructure (sampling at scale) and replay/trajectory bookkeeping
- Stability issues:
  - reward hacking
  - KL coefficient tuning (too small → drift/hack; too large → no learning)
  - credit assignment with sparse end rewards

### 5.4 DPO (Direct Preference Optimization)

#### The key idea (intuition)

`📄 From the source (DPO):` DPO rewrites KL-regularized reward maximization so you can optimize the policy with a simple preference-classification loss.

`🧠 Engineering knowledge:`

- In RLHF, you want: “increase probability of preferred outputs, but don’t deviate too far from reference.”
- DPO bakes the “don’t deviate” part into a **reference-adjusted log-probability ratio**.

#### The DPO loss (from the paper)

`📄 From the source:` \[
\mathcal{L}_{DPO}(\theta)= -\mathbb{E}_{(x,y_w,y_l)\sim\mathcal{D}}
\left[\log \sigma\left(
\beta\log\frac{\pi_\theta(y_w\mid x)}{\pi_{ref}(y_w\mid x)}
\;-\;
\beta\log\frac{\pi_\theta(y_l\mid x)}{\pi_{ref}(y_l\mid x)}
\right)\right]
\]

#### Hand-worked DPO example (one preference pair)

`💭 Assumption / hypothetical:` For a prompt \(x\), suppose we know sequence log-probs (sum of token log-probs):

- \(\log \pi_\theta(y_w\mid x) = -5.0\)
- \(\log \pi_{ref}(y_w\mid x) = -5.5\)
- \(\log \pi_\theta(y_l\mid x) = -4.0\)
- \(\log \pi_{ref}(y_l\mid x) = -4.1\)
- \(\beta = 1.0\)

Compute reference-adjusted preferences:

- For winner: \(\Delta_w = \log\pi_\theta(y_w)-\log\pi_{ref}(y_w)=(-5.0)-(-5.5)=+0.5\)
- For loser: \(\Delta_l = \log\pi_\theta(y_l)-\log\pi_{ref}(y_l)=(-4.0)-(-4.1)=+0.1\)
- Margin: \(m = \beta(\Delta_w-\Delta_l)=0.4\)
- \(\sigma(m)=\sigma(0.4)\approx 0.598\)
- Loss: \(-\log(0.598)\approx 0.514\)

Interpretation: the policy currently boosts both sequences relative to the reference, but it boosts the winner *more*, so the loss is moderate. If the loser were boosted more, \(m\) would be negative and the loss would increase, pushing updates to flip that.

#### Where DPO shines / where it doesn’t

`🧠 Engineering knowledge:`

- **Pros:** simple, stable, no RL rollouts, no reward model training loop (beyond collecting preferences).
- **Cons:** it’s **offline** on the preference dataset; it won’t naturally explore “new better behaviors” beyond the dataset unless your dataset keeps up.
- **Cons:** for tasks with verifiers, RL can exploit search/exploration better than offline preference tuning.

### 5.5 GRPO (Group Relative Policy Optimization)

#### What GRPO changes vs PPO (from DeepSeekMath)

`📄 From the source (DeepSeekMath):`

- PPO uses a value function \(V_\psi\) to compute advantages.
- GRPO **drops the critic/value model** and uses a **group baseline** from sampled outputs for the same question.

They define (simplified) normalized outcome advantage:

`📄 From the source:` \[
\widetilde{r}_i = \frac{r_i - \text{mean}(\mathbf{r})}{\text{std}(\mathbf{r})}
\quad\Rightarrow\quad
\hat{A}_{i,t}=\widetilde{r}_i
\]

#### Intuition

`🧠 Engineering knowledge:`

- In LLM RL, reward is often only at the end; learning a per-token value function is hard/noisy.
- If you sample multiple answers for the same prompt, the **mean reward** is a natural baseline.
- Normalizing by std makes the advantage scale stable.

#### Hand-worked GRPO example (4 sampled answers)

`💭 Assumption / hypothetical:` For one math prompt \(q\), sample \(G=4\) answers, get rewards:

- \(r_1=1.0\) (correct)
- \(r_2=0.5\) (partially correct)
- \(r_3=0.2\) (wrong but close)
- \(r_4=-0.1\) (nonsense)

Compute group stats:

- Mean: \(\mu = (1.0+0.5+0.2-0.1)/4 = 0.4\)
- Std: \(\sigma = \sqrt{\frac{(0.6)^2+(0.1)^2+(-0.2)^2+(-0.5)^2}{4}}
=\sqrt{\frac{0.36+0.01+0.04+0.25}{4}}
=\sqrt{0.165}\approx 0.406\)

Normalized advantages:

- \(\widetilde{r}_1 = (1.0-0.4)/0.406 \approx +1.48\)
- \(\widetilde{r}_2 = (0.5-0.4)/0.406 \approx +0.25\)
- \(\widetilde{r}_3 = (0.2-0.4)/0.406 \approx -0.49\)
- \(\widetilde{r}_4 = (-0.1-0.4)/0.406 \approx -1.23\)

Update effect (informal): increase the likelihood of tokens in completion 1 strongly; completion 2 slightly; decrease completions 3 and 4.

#### Where GRPO sits in the design space

`🧠 Engineering knowledge:`

- Compared to PPO: less memory/compute (no value model), still does on-policy-ish exploration.
- Compared to DPO: needs rollouts (sampling many candidates), but can improve beyond the offline dataset because it explores.
- Compared to “verifier-only RL”: GRPO is a *policy optimization template*; the reward can be from an RM or from a verifier.

### 5.6 RL with verifiable rewards for reasoning models (DeepSeek-R1 / “o1-style”)

In simple terms: if you can automatically check correctness (unit tests, exact answers), you can train a reasoning model by rewarding outputs that pass the verifier—reducing dependence on a learned reward model.

```mermaid
flowchart TD
  P["Prompt"] --> S["Sample solution(s) from policy"]
  S --> V["Verifier (tests, grader)"]
  V --> R["Reward signal"]
  R --> U["Policy update (RL)"]
  U --> S
```

```text
Pseudo-loop (🧠):
for prompt in batch:
  y = sample(policy, prompt)
  r = verifier(prompt, y)   # 0/1 or scalar
  update(policy, y, r, kl_to_reference)
```

#### What “verifiable reward” looks like (from DeepSeek-R1)

`📄 From the source (DeepSeek-R1):` use rule-based rewards for math/coding/logical reasoning:

- **Accuracy reward:** checked by parsing boxed answers or running code against tests.
- **Format reward:** enforce reasoning/answer tags and structure.

`📄 From the source:` \(Reward_{rule}=Reward_{acc}+Reward_{format}\)

They explicitly note:

`📄 From the source:` they “abstain from applying neural reward models … to reasoning tasks” due to susceptibility to reward hacking.

#### Why this enables “reasoning models”

`🧠 Engineering knowledge:`

- If the reward is “did the answer verify?” then the model is incentivized to:
  - search longer (generate more tokens),
  - self-correct,
  - try alternative approaches,
  - and converge to outputs that pass the checker.
- This is a training-time analog of “test-time compute”: allocating more computation (tokens/samples) yields higher verified accuracy.

#### Test-time compute: what it means operationally

`🧠 Engineering knowledge:`

- **Longer completions:** allow multi-step reasoning and checking.
- **Sampling multiple candidates:** self-consistency / best-of-N, then pick the verified one.
- **Tool use:** run a python interpreter, solver, or unit tests during inference to verify candidate solutions.

## 6. Scaling & performance math

### 6.1 Where the cost comes from

`🧠 Engineering knowledge:`

- **PPO/GRPO costs** are dominated by:
  - **rollout generation** (sampling many tokens from a large model),
  - **reward evaluation** (RM forward pass or verifier execution),
  - **backprop updates** (policy grads; plus value grads for PPO),
  - and **multiple model copies** in memory (policy + reference + reward + value).
- **DPO costs** look like normal supervised training over preference pairs: no rollouts, no value model, no RM inference at train time (beyond dataset creation).

### 6.2 Memory math: PPO vs DPO vs GRPO on a 7B model

We’ll estimate GPU memory for training a 7B parameter transformer.

`💭 Assumption / hypothetical:` (simplified single-GPU accounting, ignoring ZeRO/FSDP sharding and activation checkpointing)

- Parameters: \(N=7\times 10^9\)
- Weight dtype: bf16/fp16 \(\Rightarrow\) 2 bytes/param
- Gradients: bf16/fp16 \(\Rightarrow\) 2 bytes/param
- Adam optimizer states in fp32: \(m\) and \(v\) are 4 bytes each \(\Rightarrow\) 8 bytes/param
- Optional fp32 “master weights”: 4 bytes/param (common in mixed-precision training)

Per **trainable** model memory (very rough):

- Weights: \(2N = 14\) GB
- Grads: \(2N = 14\) GB
- Adam states: \(8N = 56\) GB
- Master weights: \(4N = 28\) GB

Total \(\approx 14+14+56+28 = 112\) GB per trainable 7B model.

Now compare methods in terms of “how many big models must exist”:

#### PPO-based RLHF (classic)

`🧠 Engineering knowledge:`

- **Trainable:** policy \(\pi_\theta\) (≈112 GB)
- **Trainable:** value model \(V_\psi\) (often comparable size; ≈112 GB)
- **Frozen:** reference policy \(\pi_{ref}\) (weights only; ≈14 GB)
- **Frozen:** reward model \(r_\phi\) (weights only; size varies; could be smaller or similar)

`💭 Hypothetical if RM is also 7B:` RM weights ≈14 GB

Total rough memory footprint:

- \(112\) (policy) + \(112\) (value) + \(14\) (ref) + \(14\) (RM) \(=\) **252 GB** (not counting activations / KV caches / optimizer overheads).

This immediately implies **multi-GPU sharding** is required for full fine-tuning; in practice PPO RLHF commonly uses sharding + offload +/or PEFT to make it feasible.

#### DPO

`🧠 Engineering knowledge:`

- **Trainable:** policy \(\pi_\theta\) (≈112 GB)
- **Frozen:** reference \(\pi_{ref}\) (≈14 GB)
- **No value model**
- **No reward model in the training loop** (preferences are already in the dataset)

Total: \(112 + 14 =\) **126 GB** (again ignoring activations). Still heavy for single GPU, but roughly half of PPO.

#### GRPO (with RM rewards)

`🧠 Engineering knowledge:`

- **Trainable:** policy \(\pi_\theta\) (≈112 GB)
- **Frozen:** reference \(\pi_{ref}\) (≈14 GB) (for KL regularization)
- **Frozen:** reward model \(r_\phi\) (≈14 GB if 7B; could be smaller)
- **No value model**

Total (with hypothetical 7B RM): \(112+14+14=\) **140 GB**.

#### GRPO (with verifiable rewards)

`🧠 Engineering knowledge:`

- Same as GRPO, but **no RM** (the verifier is a program, not a model).

Total: \(112+14=\) **126 GB**, similar to DPO in “model copies,” but compute is dominated by rollouts + verifier runtime.

### 6.3 Compute scaling and bottlenecks (why verifiers change the game)

`🧠 Engineering knowledge:`

- With an RM, each candidate completion requires a **reward model forward pass**.
- With verifiers, you often pay:
  - execution time (compile/run tests),
  - sandboxing,
  - and queueing overhead (lots of small jobs).

`📄 From the source (DeepSeek-R1):` they mention asynchronous scheduling to overlap verifier execution with rollouts.

`🧠 Engineering knowledge:` At scale, typical bottlenecks become:

- **Rollout throughput** (tokens/sec from the policy)
- **Verifier throughput** (tests/sec)
- **Sequence length** (reasoning models generate long outputs → more tokens → higher cost)
- **Variance of rewards** (sparse pass/fail rewards can be high variance; group sampling helps)

## 7. Design decisions & alternatives

### 7.1 Which algorithm when? (practical decision table)

`🧠 Engineering knowledge:`

- **If you can write gold outputs cheaply:** do SFT (plus evals).
- **If you can get pairwise preferences but not verifiers:** DPO is the simplest strong baseline; PPO RLHF if you need online exploration and can afford complexity.
- **If you have verifiers:** GRPO-style RL is attractive (no neural RM, less reward hacking).

### 7.2 PPO vs DPO vs GRPO (tradeoffs)

| Method | Needs reward model? | Needs value model? | Online exploration? | Stability | Infra complexity |
| --- | --- | --- | --- | --- | --- |
| SFT | No | No | No | High | Low |
| PPO RLHF | Yes | Yes | Yes | Medium/Hard | High |
| DPO | No (during training) | No | No | High | Medium |
| GRPO (RM reward) | Yes | No | Yes | Medium | High |
| GRPO (verifier reward) | No | No | Yes | Medium/High | High (verifier infra) |

`🧠 Engineering knowledge:` DPO can be seen as “KL-regularized preference learning” without rollouts, while GRPO is “PPO-like RL” without a value model.

### 7.3 Alternatives worth knowing (briefly)

`🧠 Engineering knowledge:`

- **RFT / rejection sampling fine-tuning:** sample many candidates, keep the best by a scorer (human/RM/verifier), then SFT on winners.
- **Process reward models:** reward intermediate reasoning steps (hard to build; can reduce sparse-reward variance).
- **Constitutional AI / self-critique loops:** generate critiques and revisions; often combined with preference tuning.

## 8. Failure scenarios & operations

### 8.1 Failure table (alignment + reasoning)

| Failure | Detection | Impact | Recovery | Prevention |
| --- | --- | --- | --- | --- |
| **Reward hacking (RM-based)** | RM score increases but human eval stagnates; degenerate patterns (verbosity, hedging) | Worse real quality; drift to “RM exploits” | Roll back; re-train RM with adversarial data; increase KL | Strong evals; adversarial preference collection; ensemble RMs; KL constraints |
| **Reward hacking (verifier-based)** | Passes tests but wrong spec; exploits flaky tests | Incorrect outputs in prod | Tighten tests/verifiers; add hidden tests | Stronger specs, hidden tests, metamorphic tests |
| **Mode collapse** | Diversity metrics drop; same answer everywhere | Unhelpful, repetitive | Increase KL / entropy bonus; adjust sampling | KL constraint; entropy regularization; data diversity |
| **Over-optimization / drift** | KL spikes; regression on general tasks | Loses general usefulness | Lower LR; increase KL; multi-objective mix | KL targets; mix in pretraining loss (PPO-ptx style) |
| **Sparse reward instability** | High variance; training oscillates | Slow/unstable learning | Larger batch; group baselines; reward shaping | GRPO group normalization; curriculum; reward smoothing |
| **Verifier bottleneck** | GPU idle; verifier queue backs up | Wasted compute, slow iterations | Parallelize verifiers; async scheduling | Efficient sandboxing; caching; batching; overlap compute |
| **Spec gaming** | Outputs satisfy format but not content | Illusory improvements | Re-specify; add semantic checks | Better verifiers; richer reward signals |

### 8.2 Observability and evals (what you measure)

`🧠 Engineering knowledge:`

- **Quality:** task success rate, human preference win-rate, benchmark metrics.
- **Safety:** red-team pass rate, policy compliance.
- **Drift:** KL to reference, distributional shift metrics.
- **Reasoning:** verified accuracy, pass@k, self-consistency gains.
- **Cost:** tokens generated per correct answer, verifier CPU-seconds per update, queue latency.

## 9. Critical evaluation

`🧠 Engineering knowledge:`

- **Strength:** RLHF and its variants can align models to “what humans want” beyond imitation.
- **Weakness:** learned reward models are attack surfaces; alignment becomes “optimize the judge.”
- **Verifiers help** when correctness is formalizable (math/coding), but:
  - lots of valuable tasks are subjective,
  - verifiers can be incomplete (spec holes),
  - and scaling verifiers is an infra challenge.
- **Hidden assumption:** “human preference labels represent the right objective.” In reality, labelers disagree; policies become aligned to a particular group’s judgments (InstructGPT explicitly notes this).

## 10. Interview angle (Staff / Principal)

### 10.1 How to present this design in an interview

`🧠 Engineering knowledge:` Frame it as a system with three coupled components:

- **Signal design:** demonstrations vs preferences vs verifiers (what objective can you trust?)
- **Optimization method:** SFT vs DPO vs PPO/GRPO (how do you use the signal?)
- **Production safety:** evals + anti-hacking controls + rollback (how do you keep it honest?)

Then trace one example end-to-end (like the running example in this note) and quantify cost.

### 10.2 Follow-up questions with model answers

1. **Why does PPO need a value model, and why is that painful for LLM RLHF?**  
   `Answer:` The value model reduces gradient variance by providing a baseline (advantages). For LLMs, rewards are often sparse and only at the end, making per-token value learning hard; plus it doubles training memory/compute because the value model is large.

2. **What is the purpose of the KL penalty to a reference model?**  
   `Answer:` It prevents the policy from drifting into regions where the reward model is inaccurate (reducing reward hacking), preserves diversity, and protects general capabilities.

3. **When would you pick DPO over PPO RLHF?**  
   `Answer:` When you have a strong offline preference dataset and want a simpler, more stable pipeline without expensive rollouts/value models; DPO is often a strong baseline for alignment without heavy RL infra.

4. **Why does GRPO help?**  
   `Answer:` It removes the value model by using group-relative baselines (normalize rewards within a sampled group), reducing memory/compute while still allowing online exploration.

5. **What is reward hacking, concretely?**  
   `Answer:` The policy finds outputs that score high under the reward function but are low-quality for the real objective—e.g., verbose hedging that fools an RM, or exploiting missing unit tests.

## 11. Key insights & reusable patterns

`🧠 Engineering knowledge:`

- **Alignment = objective + optimizer + constraints.** Most failures are “bad objective” (hacked) or “missing constraint” (drift).
- **Pairwise preferences naturally fit BT / logistic losses.** This is the common core of RM training and DPO.
- **If you can verify correctness, do it.** Verifiers are the strongest antidote to neural reward hacking (for that domain).
- **Group baselines are a cheap critic.** Sampling multiple candidates lets you estimate “better than average” without a learned value model.

## 12. Common misconceptions

- **“RLHF teaches reasoning.”**  
  `🧠` RLHF teaches “what the reward likes.” It can improve reasoning if the reward correlates with correct reasoning, but it can also teach superficial patterns that look good.

- **“DPO is just SFT on winners.”**  
  `🧠` DPO explicitly optimizes a *winner-vs-loser* margin relative to a reference, not just maximum likelihood on the winner.

- **“Verifiers eliminate reward hacking.”**  
  `🧠` They reduce it for well-specified tasks, but you can still hack incomplete tests/specs.

## 13. Revision cheat sheet

- **SFT:** imitate demonstrations \(\Rightarrow\) teaches format + baseline behavior.
- **RM training:** BT loss \(-\log\sigma(r_w-r_l)\).
- **PPO RLHF:** optimize clipped ratio objective with advantages + KL to reference; needs a value model.
- **DPO:** optimize \(-\log\sigma(\beta[(\log\pi-\log\pi_{ref})_w-(\log\pi-\log\pi_{ref})_l])\); no RL loop.
- **GRPO:** sample \(G\) outputs per prompt; advantages from within-group normalization; no value model.
- **Verifiable reward RL:** replace neural RM with checkers/tests; enables scaling reasoning with less reward hacking (domain-limited).

## 14. Self-test questions

<details><summary>What does the Bradley–Terry model assume about preferences?</summary>
It assumes the probability that humans prefer \(y_1\) over \(y_2\) is \(\sigma(r(x,y_1)-r(x,y_2))\) for some latent reward function \(r\), i.e., only reward differences matter.
</details>

<details><summary>In PPO-clip, why do we take min(unclipped, clipped)?</summary>
To form a pessimistic surrogate objective that stops benefiting from pushing the probability ratio too far away from 1 in the direction that would over-improve the objective, improving stability.
</details>

<details><summary>Why is the KL penalty to a reference policy especially important in RM-based RLHF?</summary>
Because the reward model is only accurate near the distribution it was trained on (typically around the SFT policy). Without KL, the policy drifts into out-of-distribution regions where the RM can be exploited.
</details>

<details><summary>What problem does GRPO solve compared to PPO in LLM RL?</summary>
It removes the need for a learned value function (critic) by estimating the baseline from group rewards, reducing memory/compute and avoiding difficulties of token-level value learning with sparse end rewards.
</details>

<details><summary>Why do verifiable rewards matter for “reasoning models”?</summary>
They let you scale training signal without human-written reasoning trajectories: you can reward correctness directly (tests, exact answers), encouraging exploration, self-correction, and longer “thinking” when it improves verified accuracy.
</details>

## ✅ Source coverage map

| Source | Access | What we covered | Where in this note |
|---|---|---|---|
| 📄 Fanout public summary | Public | Reasoning models as “training, not just prompting”, and the role of human feedback + verifiable rewards | `## 📰 The blog in plain English`, `## 2`, `## 5` |
| 📄 Fanout lesson page (`learn.fanout.ai`) | Gated | Not directly accessible, so we rely on the public summary + primary papers listed in references | **Access notes** (top) + this map |
| 📄 RLHF / InstructGPT (Ouyang et al., 2022) | Public | Core idea: SFT + reward model + PPO to align model behavior with human preferences | `### 5.2 RLHF`, `### 5.3 Reward models`, `### 5.4 PPO stability` |
| 📄 DPO (Rafailov et al., 2023) | Public | Core idea: optimize preference pairs directly (chosen vs rejected) without explicit RL rollouts | `### 5.5 DPO` |
| 📄 Verifiable reward training (reasoning models) | Public | Core idea: use unit tests/exact graders as scalable reward signals for math/code reasoning | `### 5.6 RL with verifiable rewards ...` |

## References

- Fanout lesson: [Reasoning models with human feedback — Fanout](https://fanout.sh/ai-engineering/lessons/reasoning-models-with-human-feedback)
- Fanout course overview (for lesson placement): [AI Engineering Course overview — Fanout](https://fanout.sh/ai-engineering/overview)
- RLHF / InstructGPT: [Ouyang et al., 2022 — Training language models to follow instructions with human feedback](https://arxiv.org/abs/2203.02155)
- PPO: [Schulman et al., 2017 — Proximal Policy Optimization Algorithms](https://arxiv.org/abs/1707.06347)
- DPO: [Rafailov et al., 2023 — Direct Preference Optimization](https://arxiv.org/abs/2305.18290)
- GRPO: [Shao et al., 2024 — DeepSeekMath](https://arxiv.org/abs/2402.03300)
- Verifiable reward RL / reasoning: [DeepSeek-R1 report](https://arxiv.org/abs/2501.12948)
