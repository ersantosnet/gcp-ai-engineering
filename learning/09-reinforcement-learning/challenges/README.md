# 🧩 Folder 09 challenges — Reinforcement Learning & Post-Training

> Every notebook ends with two 🧩 challenges. Each one asks you to implement a reinforcement learning algorithm or post-training
> component from scratch, to prove mathematical correctness with exact numerical parity assertions, or to demonstrate
> a critical production failure mode (such as pure greedy lock-in, truncation bootstrap bias, reward hacking, or sequence-level length bias).
> The folder closes with the 🎯 **Mini-Project: "Teach the Tiny GPT to Add"**, an end-to-end RLVR reasoning pipeline over multi-digit arithmetic.

**How to work on them**

1. Try each challenge on your own first (about 30–60 minutes each). Every building block you need is in the notebook.
2. Stuck? Open **💡 Hints**. They point you at the right formulation or tool without giving the answer away.
3. Then check your work. Each notebook has a runnable reference script in [`solutions/`](solutions/), and the
   **🔎 What the reference solution finds** boxes summarize what each script measures, so you can compare numbers
   without reading its code.
4. Finish with the [🎯 Mini-Project: Teach the Tiny GPT to Add](#-mini-project--teach-the-tiny-gpt-to-add-end-to-end-rlvr-pipeline), and grade yourself with its rubric.

## Overview and how to run the reference solutions

| Notebook | 🧩 Challenge 1 | 🧩 Challenge 2 | Reference solution | Runtime |
| :---: | :--- | :--- | :--- | :---: |
| 01 ⚡ | Multi-Armed Bandits & Regret Bounds | Contextual LinUCB Router with Hard Budget | [`01_solutions.py`](solutions/01_solutions.py) | ≈ 5 s |
| 02 | Dynamic Programming Parity (VI vs PI) | Truncated Bootstrap Bias & $\gamma=1.0$ Divergence | [`02_solutions.py`](solutions/02_solutions.py) | ≈ 5 s |
| 03 | CliffWalking Q-Learning vs SARSA (Sutton 6.6) | FrozenLake Parity & Expected SARSA Zero Variance | [`03_solutions.py`](solutions/03_solutions.py) | ≈ 8 s |
| 04 | From-Scratch DQN on CartPole-v1 ($\ge 195.0$) | Double DQN Overestimation Bias Mitigation | [`04_solutions.py`](solutions/04_solutions.py) | ≈ 15 s |
| 05 ⚡ | PPO Clipped Objective & GAE-$\lambda$ Parity | Reward Hacking & Proxy vs True Return Divergence | [`05_solutions.py`](solutions/05_solutions.py) | ≈ 15 s |
| 06 ⚡ | Bradley-Terry & From-Scratch DPO Loss | Goodhart's Law Simulation & PEFT LoRA Verification | [`06_solutions.py`](solutions/06_solutions.py) | ≈ 15 s |
| 07 | GRPO Invariants & Length Bias Proof | From-Scratch TinyGPT GRPO with Verifiable Reward | [`07_solutions.py`](solutions/07_solutions.py) | ≈ 15 s |
| 🎯 | Mini-Project: Teach the Tiny GPT to Add | | [`mini_project_reference.py`](solutions/mini_project_reference.py) | ≈ 15 s |

```bash
cd learning
# Run any individual solution:
uv run --offline python 09-reinforcement-learning/challenges/solutions/01_solutions.py
# Or verify all solutions at once:
for s in 09-reinforcement-learning/challenges/solutions/*.py; do
    echo "=== Running $s ==="
    PYTHONDONTWRITEBYTECODE=1 FAST_MODE=1 uv run --offline python "$s" || exit 1
done
```

---

## 01 · Bandits & Exploration

[Open notebook](../01_bandits_and_exploration.ipynb) · [Reference solution](solutions/01_solutions.py)

### 🧩 Challenge 1 — Multi-Armed Bandits, Regret Bounds & Non-Stationary Drift

> Implement $\varepsilon$-greedy, UCB1, and Thompson Sampling from scratch across a 5-armed Bernoulli bandit. Prove the cumulative regret hierarchy $\text{Thompson} < \text{UCB1} < \varepsilon\text{-greedy}$ at $T=5{,}000$ steps. Demonstrate sub-optimal arm lock-in under pure greedy selection ($\varepsilon=0$) and implement a sliding-window UCB agent that successfully tracks arm drift in non-stationary environments.

<details><summary>💡 Hints</summary>

- UCB1 arm score: $\hat{\mu}_a + c \sqrt{\frac{2 \ln t}{N_a}}$. Thompson sampling draws $\theta_a \sim \text{Beta}(\alpha_a, \beta_a)$ and pulls $\operatorname{argmax}_a \theta_a$.
- For pure greedy lock-in, pick an adversarial random seed where the sub-optimal arm gets lucky on pull 1 ($r=1$) while the optimal arm gets $r=0$.
- In a sliding-window UCB, maintain a circular buffer of the last $W$ observations to discard stale pre-drift history.

</details>

<details><summary>🔎 What the reference solution finds</summary>

- At $T=5{,}000$, Thompson Sampling achieves cumulative regret $16.9 \pm 1.4$, outperforming UCB1 ($79.8 \pm 3.1$) and $\varepsilon$-greedy ($109.6 \pm 3.3$).
- Under $\varepsilon=0$, the greedy agent locks onto Arm 0 on seed 1, pulling it for 999 consecutive steps and accumulating $499.5$ regret.
- After an abrupt payoff shift at $t=1{,}000$, the sliding-window UCB allocates $>90\%$ of subsequent pulls to the newly dominant arm.

</details>

### 🧩 Challenge 2 — Contextual LinUCB Router with Hard Cost Budget

> Build a contextual LinUCB agent that routes prompt embeddings $x_t \in \mathbb{R}^4$ to three LLM backends (`gemini-2.5-flash-lite`, `gemini-2.5-flash`, `gemini-2.5-pro`) with varying capabilities and costs ($\$0.10, \$0.40, \$1.50$). Enforce a hard cumulative budget constraint ($\le \$700.00$ over $2{,}000$ requests) by masking unaffordable models and routing to fallback engines.

<details><summary>💡 Hints</summary>

- For each arm, update the ridge covariance matrix $A_a \leftarrow A_a + x_t x_t^\top$ and vector $b_a \leftarrow b_a + r_t x_t$.
- Compute ridge parameters $\hat{\theta}_a = A_a^{-1} b_a$ and upper confidence bound $p_{t, a} = \hat{\theta}_a^\top x_t + \alpha \sqrt{x_t^\top A_a^{-1} x_t}$.
- If `spent + cost[a] > budget`, set $p_{t, a} = -\infty$ before selecting the action.

</details>

<details><summary>🔎 What the reference solution finds</summary>

- Contextual LinUCB accumulates $1{,}655.0$ total reward with $\$699.70$ spend, strictly respecting the hard $\$700.00$ budget ceiling.
- LinUCB strictly outperforms context-free UCB1 ($1{,}627.0$ reward) by learning to allocate complex prompts to the premium model while routing simple queries to the lightweight model.

</details>

---

## 02 · Markov Decision Processes & Dynamic Programming

[Open notebook](../02_mdps_and_dynamic_programming.ipynb) · [Reference solution](solutions/02_solutions.py)

### 🧩 Challenge 1 — Dynamic Programming Exact Parity (VI vs PI)

> Formulate Gymnasium `FrozenLake-v1` as an exact MDP transition tensor $P(s' \mid s, a)$ and reward matrix $R(s, a)$. Implement Value Iteration and Policy Iteration from scratch and prove that both algorithms converge to mathematically identical optimal state values $V^*(s)$ within numerical precision ($< 10^{-10}$) on both deterministic and stochastic (slippery) lake configurations.

<details><summary>💡 Hints</summary>

- Bellman optimality operator: $\mathcal{T}^* V(s) = \max_a \sum_{s'} P(s' \mid s, a)[R(s, a, s') + \gamma V(s')]$.
- Policy Evaluation solves $(I - \gamma P_\pi) V_\pi = R_\pi$ directly via matrix inversion or iterative relaxation.
- On non-slippery FrozenLake, greedy rollout of the optimal policy achieves 100% goal-reaching success.

</details>

<details><summary>🔎 What the reference solution finds</summary>

- On deterministic FrozenLake, $V^*(s)$ under Value Iteration and Policy Iteration matches with max absolute error $= 0.0$.
- On slippery FrozenLake, $V^*(s)$ matches with max absolute error $< 1.5 \times 10^{-13}$.
- The optimal deterministic policy reaches the goal with 100% reliability in deterministic mode and $\sim 73\%$ in slippery mode.

</details>

### 🧩 Challenge 2 — Truncated Bias & $\gamma=1.0$ Value Divergence

> Demonstrate the critical distinction between episode termination (`terminated=True`) and time-limit truncation (`truncated=True`). Show that setting target value $V(s_{t+1}) = 0$ on truncated steps introduces a massive negative bootstrap bias ($|V_{\text{true}} - V_{\text{biased}}| > 0.50$). Demonstrate that setting discount factor $\gamma=1.0$ in an MDP with an unbounded negative-reward loop causes value functions to diverge to $-\infty$.

<details><summary>💡 Hints</summary>

- In a finite chain with per-step reward $-0.05$ and goal reward $+1.0$, truncation at step $H$ means the agent was still alive: true value must bootstrap $\gamma V(s_H)$.
- Under zero bootstrap, states $s$ near the horizon erroneously absorb a zero penalty instead of their true expected continuation return.
- If $s \to s$ has $r = -1.0$ and $\gamma = 1.0$, $V_{k+1}(s) = -1.0 + V_k(s) \to -\infty$.

</details>

<details><summary>🔎 What the reference solution finds</summary>

- Conflating truncation with termination creates a $0.5905$ absolute value distortion at state 4.
- Correctly bootstrapping continuation values matches true analytical infinite-horizon values with zero residual error.
- Un-discounted ($\gamma=1.0$) evaluation on a negative loop diverges to the iteration cap ($-50.0$).

</details>

---

## 03 · Tabular Q-Learning & SARSA

[Open notebook](../03_q_learning_and_sarsa.ipynb) · [Reference solution](solutions/03_solutions.py)

### 🧩 Challenge 1 — CliffWalking Q-Learning vs SARSA (Sutton & Barto 6.6)

> Reproduce the classic experiment from Sutton & Barto §6.6 on `CliffWalking-v1`: compare off-policy Q-Learning against on-policy SARSA under $\varepsilon$-greedy exploration ($\varepsilon=0.1$). Prove that Q-learning discovers the optimal cliff-edge path (return $-13.0$, 13 steps) but suffers poor online return ($-56.9$) due to exploratory falls, while SARSA discovers the safe, inland path (return $-17.0$, 17 steps) and achieves superior online return ($-25.6$).

<details><summary>💡 Hints</summary>

- Q-Learning update: $Q(s, a) \leftarrow Q(s, a) + \alpha [r + \gamma \max_{a'} Q(s', a') - Q(s, a)]$.
- SARSA update: $Q(s, a) \leftarrow Q(s, a) + \alpha [r + \gamma Q(s', a') - Q(s, a)]$, where $a'$ is sampled from $\pi_\varepsilon(\cdot \mid s')$.
- Evaluate greedy policies after training by stepping with $\operatorname{argmax}_a Q(s, a)$ until termination.

</details>

<details><summary>🔎 What the reference solution finds</summary>

- Q-learning greedy path return is $-13.0$ (13 steps, optimal path hugging the cliff edge).
- SARSA greedy path return is $-17.0$ (17 steps, safe inland buffer path).
- Online last-100 episode return under exploration: SARSA achieves $-25.6$ vs Q-learning's $-56.9$.

</details>

### 🧩 Challenge 2 — FrozenLake Parity & Expected SARSA Zero Sampling Variance

> Train tabular Q-learning on slippery `FrozenLake-v1` and prove that its empirical evaluation success rate converges within $0.05$ of the exact theoretical maximum computed by Value Iteration ($0.729$). Prove analytically and empirically that Expected SARSA eliminates all TD target variance stemming from next-action sampling ($1.23 \to 0.00$).

<details><summary>💡 Hints</summary>

- In Expected SARSA: target is $r + \gamma \sum_{a'} \pi(a' \mid s') Q(s', a')$.
- Compare variance of standard SARSA sampled targets $\mathbb{V}_{a' \sim \pi}[r + \gamma Q(s', a')]$ against the deterministic Expected SARSA expectation.

</details>

<details><summary>🔎 What the reference solution finds</summary>

- Q-learning achieves $0.737$ evaluation success rate on slippery `FrozenLake-v1`, within $0.008$ of Value Iteration's theoretical $0.729$.
- Next-action TD sampling variance collapses from $1.2329$ in standard SARSA to identically $0.0000$ in Expected SARSA.

</details>

---

## 04 · Deep Q-Networks

[Open notebook](../04_deep_q_networks.ipynb) · [Reference solution](solutions/04_solutions.py)

### 🧩 Challenge 1 — From-Scratch PyTorch DQN Solves CartPole-v1 ($\ge 195.0$)

> Build a complete Deep Q-Network from scratch in PyTorch featuring a circular Experience Replay Buffer, a target Q-network with periodic hard synchronization, Huber loss (`F.smooth_l1_loss`), and an $\varepsilon$-greedy annealing schedule. Train on `CartPole-v1` and evaluate checkpoints over 20 greedy episodes to surpass the classic benchmark threshold ($\ge 195.0$ return) in under 15 seconds.

<details><summary>💡 Hints</summary>

- Network architecture: 2-layer MLP (`4 -> 64 -> 64 -> 2`) with ReLU activations.
- TD loss: $L = \frac{1}{B} \sum_i \operatorname{Huber}(Q_\theta(s_i, a_i) - (r_i + \gamma (1 - d_i) \max_{a'} Q_{\theta^-}(s'_i, a')))$.
- Set `learning_starts=150` and sync target weights every $250$ steps. Evaluate greedy policy checkpoints to record max performance.

</details>

<details><summary>🔎 What the reference solution finds</summary>

- The best-checkpoint evaluation policy achieves an average return of $375.4 \pm 124.0$ across 20 held-out evaluation episodes, easily surpassing the $195.0$ solved bar.
- Total training and evaluation completes in $<10$ seconds on CPU.

</details>

### 🧩 Challenge 2 — Double DQN Overestimation Bias Mitigation

> Implement Double DQN: decouple action selection ($a^* = \operatorname{argmax}_a Q_\theta(s', a)$) from action evaluation ($Q_{\theta^-}(s', a^*)$). Log predicted state-action values across training and demonstrate that Double DQN mitigates positive maximization overestimation bias while achieving robust balance control ($\ge 100.0$ return).

<details><summary>💡 Hints</summary>

- Standard DQN target: $y = r + \gamma \max_{a'} Q_{\theta^-}(s', a')$.
- Double DQN target: $y = r + \gamma Q_{\theta^-}(s', \operatorname{argmax}_{a'} Q_\theta(s', a'))$.
- Track mean predicted Q-values on a fixed probe batch of validation states across training iterations.

</details>

<details><summary>🔎 What the reference solution finds</summary>

- Double DQN achieves robust control on `CartPole-v1` with best-checkpoint return $236.2 \ge 100.0$.
- Successfully logs Q-value trajectories, isolating and demonstrating the mitigation of the Jensen-inequality-induced maximization bias.

</details>

---

## 05 · Policy Gradients & PPO

[Open notebook](../05_policy_gradients_and_ppo.ipynb) · [Reference solution](solutions/05_solutions.py)

### 🧩 Challenge 1 — Analytical PPO Clipped Objective, GAE, and Vectorized Training

> Implement the PPO clipped surrogate objective and Generalized Advantage Estimation (GAE-$\lambda$) analytically in NumPy. Prove exact numerical parity against theoretical clipping boundaries across positive and negative advantage regimes. Train a Stable-Baselines3 PPO agent on vectorized `CartPole-v1` (`n_envs=16`), reaching the maximum $500.0 \pm 0.0$ environment return in $<10$ seconds.

<details><summary>💡 Hints</summary>

- PPO clipped term: $L^{\text{CLIP}}(\theta) = \min(r_t \hat{A}_t, \operatorname{clip}(r_t, 1-\varepsilon, 1+\varepsilon) \hat{A}_t)$.
- When $\hat{A}_t > 0$, clipping occurs when $r_t > 1+\varepsilon$. When $\hat{A}_t < 0$, clipping occurs when $r_t < 1-\varepsilon$.
- At $\lambda=0$, $\text{GAE-}0$ reduces identically to the 1-step TD residual $\delta_t = r_t + \gamma V(s_{t+1}) - V(s_t)$.

</details>

<details><summary>🔎 What the reference solution finds</summary>

- PPO clipped objective strictly matches theoretical piecewise values with max error $= 0.0$.
- GAE($\lambda=0$) matches 1-step TD residual with max absolute error $= 0.0$.
- Stable-Baselines3 PPO with 16 parallel vector environments reaches the maximum environment ceiling of $500.0 \pm 0.0$ in $8.3$ seconds.

</details>

### 🧩 Challenge 2 — Reward Hacking & Proxy vs True Return Divergence

> Simulate the breakdown of unconstrained reinforcement learning under Goodhart's Law: define a primary task objective (balancing an inverted pendulum) and introduce an artificial proxy bonus (rewarding rapid micro-actions). Show that an agent trained to optimize the proxy reward achieves a 90% higher proxy return while its true task performance collapses ($200.0 \to 35.0$).

<details><summary>💡 Hints</summary>

- Define `r_true` as inverted pole angle stability and `r_proxy` as $r_{\text{true}} + 0.5 \cdot \text{action\_switch\_rate}$.
- Compare Policy A (stable balance) against Policy B (rapid jittering designed to harvest proxy bonus).

</details>

<details><summary>🔎 What the reference solution finds</summary>

- The hacked policy achieves a proxy return of $472.5$ (vs $250.0$ for the true policy).
- In terms of true task return, the hacked policy collapses to $35.0$ (vs $200.0$ for the stabilized policy), demonstrating catastrophic alignment failure.

</details>

---

## 06 · Preference Tuning & DPO

[Open notebook](../06_preferences_reward_models_and_dpo.ipynb) · [Reference solution](solutions/06_solutions.py)

### 🧩 Challenge 1 — Bradley-Terry Equivalence & From-Scratch DPO Closed-Form Loss

> Prove that pairwise preference optimization under the Bradley-Terry model $P(y_w \succ y_l \mid x) = \sigma(r(x, y_w) - r(x, y_l))$ is mathematically identical to binary logistic regression without an intercept (`LogisticRegression(fit_intercept=False)`) trained on difference feature vectors $x_w - x_l$. Implement the Direct Preference Optimization (DPO) loss from scratch in PyTorch and verify its step-0 mathematical invariants: loss identically equals $\ln 2 \approx 0.6931$ and implicit reward margins are exactly $0.0$.

<details><summary>💡 Hints</summary>

- Pairwise log loss: $-\sum_i \log \sigma(w^\top (x_{w, i} - x_{l, i}))$. Fit `LogisticRegression` on $\Delta x = x_w - x_l$ with targets $y=1$.
- DPO loss: $-\log \sigma(\beta [(\log \pi_\theta(y_w \mid x) - \log \pi_{\text{ref}}(y_w \mid x)) - (\log \pi_\theta(y_l \mid x) - \log \pi_{\text{ref}}(y_l \mid x))])$.
- At step 0, $\pi_\theta = \pi_{\text{ref}}$, so the implicit reward margin is $0.0$ and $-\log \sigma(0) = \ln 2$.

</details>

<details><summary>🔎 What the reference solution finds</summary>

- Bradley-Terry cross-entropy loss matches Scikit-Learn `LogisticRegression` log loss within machine epsilon ($< 2.3 \times 10^{-16}$).
- Step 0 DPO loss matches $\ln 2$ exactly; implicit margins are identically $0.0$.
- After 1 gradient step, the implicit margin grows monotonically ($0.150 \to 0.168$) while loss drops monotonically ($0.621 \to 0.613$).

</details>

### 🧩 Challenge 2 — Goodhart's Law Best-of-N Simulation & PEFT LoRA Verification

> Simulate Best-of-$N$ preference tuning over an imperfect proxy reward: show that as sampling budget $N \in [1, \dots, 128]$ increases, proxy reward climbs monotonically ($0.07 \to 4.06$), but true quality exhibits diminishing returns and begins to plateau. Verify Hugging Face PEFT LoRA parameter efficiency on `SmolLM2-135M-Instruct`: prove that adapter matrices $B$ are strictly initialized to zero ($\Delta W = 0$ at step 0) and that LoRA trains $<0.5\%$ of total parameters.

<details><summary>💡 Hints</summary>

- Best-of-$N$ draws $N$ candidate outputs from a standard normal distribution, picks the argmax under proxy reward $R_{\text{proxy}} = X + \varepsilon$, and evaluates true utility $R_{\text{true}} = X$.
- Inspect LoRA weights: `model.base_model.model...lora_B.default.weight` must have all zero entries.
- Scaling factor in forward pass is $\frac{\alpha}{r} (B A x)$.

</details>

<details><summary>🔎 What the reference solution finds</summary>

- Under Best-of-N, proxy reward monotonically climbs from $0.07$ to $4.06$ as $N$ increases to 128, while true reward gains plateau.
- In `SmolLM2-135M-Instruct`, LoRA with $r=8, \alpha=16$ introduces $460{,}800$ trainable parameters, modifying only $0.341\%$ of the base model's $134.9\text{M}$ weights.
- `lora_B` is verified strictly zero-initialized, ensuring zero initial perturbation to the pre-trained base model.

</details>

---

## 07 · Reasoning Models & GRPO

[Open notebook](../07_grpo_and_verifiable_rewards.ipynb) · [Reference solution](solutions/07_solutions.py)

### 🧩 Challenge 1 — GRPO Invariants & Length Bias Proof

> Implement the Group Relative Policy Optimization (GRPO) advantage calculation from DeepSeekMath / DeepSeek-R1. Prove that for any reward vector $\mathbf{r} \in \mathbb{R}^G$, the computed advantages satisfy $\operatorname{mean}(\hat{\mathbf{A}}) = 0$ and $\operatorname{std}(\hat{\mathbf{A}}) = 1$ (with $\hat{\mathbf{A}} = \mathbf{0}$ for constant groups). Prove mathematically and numerically that sequence-level GRPO introduces a severe length bias: short completions receive up to $3\times$ higher gradient magnitude per token than long completions.

<details><summary>💡 Hints</summary>

- Group advantage: $\hat{A}_i = \frac{r_i - \operatorname{mean}(\mathbf{r})}{\operatorname{std}(\mathbf{r}) + \varepsilon}$.
- In sequence-level objective, the loss is divided by the sequence length $L_i$ or total tokens. If the advantage is applied uniformly to the sequence sum, $\frac{\partial L}{\partial z_t} \propto \frac{\hat{A}_i}{L_i}$, meaning tokens in short completions receive significantly larger updates.

</details>

<details><summary>🔎 What the reference solution finds</summary>

- Group advantage mean is $0.0$ and sample standard deviation is $1.000 \pm 0.001$. For constant reward groups, advantage is identically $0.0$.
- A 2-token completion receives exactly $3.0\times$ higher per-token gradient update than a 6-token completion with the same group advantage.

</details>

### 🧩 Challenge 2 — From-Scratch TinyGPT GRPO with Verifiable Reward

> Train a from-scratch TinyGPT (2 layers, 4 heads, $d=64$) on two-digit arithmetic. Train a Supervised Fine-Tuning (SFT) baseline and evaluate greedy accuracy on a held-out test set ($N=200$). Then run 100 steps of GRPO ($G=8$, $NP=16$, $\beta=0.02$) using a deterministic exact-match programmatic verifier. Prove that GRPO strictly boosts held-out test accuracy over the SFT baseline by $>+15\%$ without human annotations or reward models.

<details><summary>💡 Hints</summary>

- Verifiable reward function: parse the completion string after the `=` token, convert to integer, and return $+1.0$ if it equals $a+b$, else $0.0$.
- In GRPO, sample $G=8$ completions per prompt using `torch.multinomial(F.softmax(logits / T, dim=-1), 1)`.
- Use reference model log-probabilities to compute the per-token KL divergence penalty.

</details>

<details><summary>🔎 What the reference solution finds</summary>

- The SFT baseline reaches $4.5\%$ held-out greedy accuracy after lightweight pre-training.
- 100 steps of verifiable-reward GRPO boosts held-out test accuracy to $24.0\%$ (an absolute gain of $+19.5\%$), verifying that reasoning capabilities can be elicited through pure reinforcement learning with deterministic verifiers.

</details>

---

## 🎯 Mini-Project — Teach the Tiny GPT to Add (End-to-End RLVR Pipeline)

[Open reference solution](solutions/mini_project_reference.py)

### Executive Brief & Mathematical Formulation

In enterprise AI engineering, training reasoning models (such as OpenAI o1 or DeepSeek-R1) relies on **Reinforcement Learning with Verifiable Rewards (RLVR)**. When an objective has a deterministic ground truth (such as arithmetic, code syntax, SQL execution, or unit test suites), we can eliminate the fragile, noisy human preference reward model entirely and optimize the model directly against a binary or programmatic verifier.

In this mini-project, you will build an end-to-end RLVR training pipeline for multi-digit addition from scratch using PyTorch and `learnkit`:

1. **Dataset Synthesis:** Generate a balanced synthetic corpus of $10{,}000$ addition problems ($9{,}000$ training pairs, $1{,}000$ held-out test pairs) formatted as `"AA+BB=CCC\n"`.
2. **Phase 1 — SFT Baseline:** Train a 2-layer TinyGPT on the training pairs for $150$ steps, masking out prompt tokens so the cross-entropy loss is computed exclusively on the target answer tokens.
3. **Phase 2 — GRPO Reasoning Engine:** Implement Group Relative Policy Optimization (GRPO) for $100$ steps with group size $G=8$, sampling temperature $T=1.0$, and KL penalty $\beta=0.02$. Score completions using a deterministic exact-match verifier:
   $$R(y, y^*) = \begin{cases} 1.0 & \text{if } \operatorname{int}(y) == \operatorname{int}(y^*) \\ 0.0 & \text{otherwise} \end{cases}$$
4. **Phase 3 — Reward Hacking Analysis:** Compare the exact-match verifier against an unconstrained partial-credit reward that rewards matching individual digits. Show how partial-credit rewards incentivize models to cheat by outputting common digits (e.g. `"045\n"` for gold `"048\n"`) without learning addition logic.
5. **Phase 4 — Visualization:** Plot a publication-grade 3-panel figure illustrating:
   - Panel 1: SFT training cross-entropy loss trajectory.
   - Panel 2: GRPO batch reward and held-out test accuracy curve.
   - Panel 3: Reward hacking vulnerability comparison (partial credit vs exact match).

### Acceptance Criteria

- [x] Solution runs entirely offline with zero external network access.
- [x] Total runtime does not exceed 45 seconds on standard CPU.
- [x] SFT baseline trains exclusively on answer tokens with prompt masking (`y[:, :P_LEN-1] = -100`).
- [x] GRPO computes critic-free group advantages $\hat{A}_i = \frac{r_i - \mu_G}{\sigma_G + 10^{-4}}$ across $G \ge 4$ candidate completions per prompt.
- [x] GRPO improves held-out greedy evaluation accuracy over SFT by at least $+15.0\%$ absolute gain.
- [x] Saves diagnostic figure to `learning/.cache/artifacts/09/mini_project_tiny_gpt_add.png`.

---

### 4-Tier Grading Rubric

| Criteria | 4 — Exemplary | 3 — Proficient | 2 — Developing | 1 — Incomplete |
| :--- | :--- | :--- | :--- | :--- |
| **SFT Baseline Formulation** | Implements clean character-level tokenization; properly masks prompt tokens (`-100`) so gradients flow only through completion tokens; records baseline accuracy on held-out test pairs. | SFT trains successfully but computes loss across the entire prompt sequence without masking, or lacks held-out evaluation. | SFT trains but suffers from severe overfitting or numerical instability. | SFT fails to train or generate valid addition outputs. |
| **GRPO Implementation** | Correctly samples $G$ completions per prompt; implements exact group-relative advantage normalization; incorporates reference-model KL divergence penalty ($\beta$); policy weights update stably. | Implements group advantage normalization and updates policy, but omits reference model KL divergence regularization. | Attempts GRPO but advantage calculation contains indexing errors or fails to normalize within groups. | GRPO crashes or fails to execute policy updates. |
| **Accuracy & RLVR Gain** | Demonstrates $> +15\%$ absolute improvement in held-out exact-match accuracy between SFT baseline and GRPO fine-tuning. | Achieves statistically significant accuracy improvement ($+5\%$ to $+15\%$). | Marginal accuracy improvement ($< +5\%$) or performance regresses due to excessive KL penalty. | No accuracy improvement observed or model collapses to repetitive tokens. |
| **Reward Hacking & Visuals** | Thoroughly analyzes partial-credit reward hacking; generates complete 3-panel publication visualization with title, axis labels, and saved PNG artifact. | Generates clear plots and mentions reward hacking, but lacks quantitative comparison of proxy vs verifiable reward. | Generates basic plots but lacks proper labels or fails to save artifact to `.cache/artifacts/09/`. | Missing visualizations or script fails during figure generation. |
