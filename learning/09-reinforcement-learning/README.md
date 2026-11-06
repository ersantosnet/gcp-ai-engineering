# 09 · Reinforcement Learning & Post-Training

> **Core question:** *How does an agent learn optimal behavior purely from rewards and environment feedback — and how does the modern AI engineer scale policy optimization from multi-armed bandits and tabular MDPs all the way to PPO, DPO, and GRPO for large language models?*

**Status:** ✅ Complete — 8 notebooks (three ⚡ express, one ☁️) · last verified 2026-10-19 · [roadmap §5](../roadmap.md#folder-09-reinforcement-learning)

> [!WARNING]
> **NotebookLM Grounding Unavailable (partial):** new NotebookLM queries could not be run while this folder
> was built (the NotebookLM CLI could not authenticate). Tier 1 facts below come from answers fetched during
> planning; everything else falls back to Tier 2 (official documentation and papers, linked inline) and
> Tier 3 (pre-training memory, checked by executable assertions in the notebooks). Run `notebooklm login`
> to restore Tier 1 grounding.

## The idea in 60 seconds

Supervised learning assumes access to a static dataset of inputs and gold targets $y^*$. In contrast, **Reinforcement Learning (RL)** operates when gold targets do not exist or are prohibitively expensive to annotate, but actions can be evaluated via scalar feedback (rewards $r \in \mathbb{R}$).

1. **Bandits & Exploration:** Before considering state transitions, an agent facing multi-armed bandits balances exploration and exploitation. Pure greedy selection ($\varepsilon=0$) locks onto sub-optimal arms indefinitely. **UCB1** achieves logarithmic regret $O(\log T)$ via optimism in the face of uncertainty ($\sqrt{2 \ln t / N_a}$), while **Thompson Sampling** matches or beats UCB by sampling from the posterior Dirichlet/Beta distribution. **LinUCB** extends this to contextual feature vectors, enabling real-time prompt routing and dynamic LLM model cascading under hard inference budgets.
2. **Markov Decision Processes & Dynamic Programming:** In sequential environments, actions alter future state distributions. The Bellman optimality equations express state values $V^*(s)$ and state-action values $Q^*(s, a)$ recursively. When environment transition probabilities $P(s' \mid s, a)$ are known, **Value Iteration** and **Policy Iteration** solve for $V^*$ via Banach fixed-point contraction. Crucially, time-limit truncations must be bootstrapped ($V(s_{T})$), whereas terminal deaths must zero future values to eliminate severe evaluation bias.
3. **Model-Free Temporal Difference (TD) Learning:** When transition dynamics are unknown, agents sample transitions $(s, a, r, s')$. **Q-Learning** (off-policy) updates using the greedy target $\max_{a'} Q(s', a')$, converging to the optimal cliff-edge policy. **SARSA** (on-policy) updates using the actual exploratory action taken $Q(s', a')$, discovering safe, inland paths that avoid catastrophic falls. **Expected SARSA** computes the expectation $\sum_{a'} \pi(a' \mid s') Q(s', a')$, eliminating all TD action-sampling variance.
4. **Deep Q-Networks (DQN):** To scale tabular RL to continuous states, deep neural networks approximate $Q_\theta(s, a)$. Stabilizing non-stationary TD learning requires two architectural pillars: an **Experience Replay Buffer** (breaking temporal autocorrelation) and a **Frozen Target Network** (breaking target non-stationarity). **Double DQN** decouples action selection ($\operatorname{argmax}_{a'} Q_\theta$) from action evaluation ($Q_{\theta^-}$), eliminating maximization overestimation bias.
5. **Policy Gradients & PPO:** Value-based methods fail on continuous action spaces and cannot output stochastic policies. The **Policy Gradient Theorem** computes $\nabla_\theta J(\theta) = \mathbb{E}[\nabla_\theta \log \pi_\theta(a \mid s) A(s, a)]$. **Proximal Policy Optimization (PPO)** stabilizes policy updates via a clipped surrogate objective $\min(r_t(\theta) \hat{A}_t, \operatorname{clip}(r_t(\theta), 1-\varepsilon, 1+\varepsilon) \hat{A}_t)$ paired with Generalized Advantage Estimation ($\text{GAE-}\lambda$). Modern vectorized environments (`n_envs=16`) train PPO on continuous control tasks in under 10 seconds.
6. **RL from Human Feedback (RLHF) & Direct Preference Optimization (DPO):** Aligning LLMs with human intent begins with pairwise preferences under the **Bradley-Terry model** $P(y_w \succ y_l \mid x) = \sigma(r(x, y_w) - r(x, y_l))$. Rather than training a fragile reward model and running unstable PPO actor-critic loops, **Direct Preference Optimization (DPO)** analytically expresses the optimal reward as $r_\theta(x, y) = \beta \log \frac{\pi_\theta(y \mid x)}{\pi_{\text{ref}}(y \mid x)}$. DPO directly optimizes the policy weights with closed-form gradient updates, implicitly enforcing a KL divergence penalty to prevent Goodhart's Law reward exploitation.
7. **Reasoning Models & Group Relative Policy Optimization (GRPO):** Modern reasoning breakthroughs (DeepSeekMath, DeepSeek-R1) train LLMs using **Group Relative Policy Optimization (GRPO)**. GRPO discards the memory-heavy Critic/Value network entirely. Instead, for each prompt $q$, it samples a group of $G$ candidate completions $\lbrace o_1, \dots, o_G\rbrace$, scores them with a programmatic or verifiable reward, and computes normalized advantages $A_i = \frac{r_i - \operatorname{mean}(\mathbf{r})}{\operatorname{std}(\mathbf{r})}$. In deterministic domains (math, code, formal logic), **Reinforcement Learning with Verifiable Rewards (RLVR)** eliminates subjective reward models and hallucinations.
8. **Cloud Scale on GCP:** Enterprise post-training operationalizes these paradigms across **Vertex AI Tuning & RLHF** (supervised fine-tuning, preference tuning with chosen/rejected pairs, and reinforcement tuning with custom reward models or Cloud Functions), **BigQuery ML Contextual Bandits** for low-latency database personalization, and **Gemini Enterprise Agent Platform** self-improving agent loops.

## Concept map

```mermaid
flowchart TD
    subgraph PartA["Part A: Classic Reinforcement Learning (Foundations)"]
        A["01 ⚡ Bandits & Exploration<br/>(ε-Greedy, UCB1, Thompson, LinUCB Router)"] --> B["02 MDPs & Dynamic Programming<br/>(Bellman Optimality, VI, PI, Truncated vs Terminal)"]
        B --> C["03 Tabular Q-Learning & SARSA<br/>(Off-Policy Cliff-Walking vs On-Policy Safe Path, Expected SARSA)"]
        C --> D["04 Deep Q-Networks<br/>(PyTorch DQN from Scratch, Replay Buffer, Target Net, Double DQN)"]
        D --> E["05 ⚡ Policy Gradients & PPO<br/>(REINFORCE, Actor-Critic, Clipped Surrogate, GAE-λ, SB3)"]
    end

    subgraph PartB["Part B: Reinforcement Learning for LLMs (Post-Training)"]
        E --> F["06 ⚡ Preference Tuning & DPO<br/>(Bradley-Terry, Implicit Reward Derivation, PEFT LoRA, Goodhart's Law)"]
        F --> G["07 Reasoning Models & GRPO<br/>(Critic-Free Group Advantage, Length-Bias Invariance, Verifiable RLVR)"]
        G --> H["08 ☁️ Scale on GCP Tuning & RL<br/>(Vertex AI Supervised/RLHF Tuning, Reinforcement Tuning, BigQuery Bandits)"]
    end

    G --> I["🎯 Mini-Project: Teach the Tiny GPT to Add<br/>(From-Scratch SFT Baseline + GRPO Exact-Match Math Engine)"]
    F --> I
```

## Why an AI engineer cares

1. **Post-training is the definitive differentiator in modern AI.**
   - Pre-training builds world knowledge, but post-training (RLHF, DPO, GRPO) transforms unpredictable raw next-token predictors into compliant assistants, multi-turn conversationalists, and self-correcting reasoning agents.
2. **Reward hacking is the universal vulnerability of automated systems.**
   - Whenever an agent is optimized against a proxy reward (e.g. response length, keyword presence, or naive sentiment), it exploits the proxy metric while destroying true user utility (**Goodhart's Law**). Production systems require reference-model KL penalties or deterministic unit-test verifiers.
3. **Contextual Bandits provide sub-millisecond, self-optimizing LLM routing.**
   - Static model routing fails when prompt distributions drift. Contextual LinUCB dynamically routes incoming requests to cheap (`gemini-2.5-flash-lite`), balanced (`gemini-2.5-flash`), or frontier (`gemini-2.5-pro`) models under a hard monetary budget constraint, maximizing aggregate performance while slashing token costs by up to 94%.
4. **DPO and GRPO democratize post-training without massive compute clusters.**
   - Traditional PPO for LLMs requires 4 models concurrently in VRAM (Actor, Critic, Reference, Reward Model). DPO eliminates the Critic and Reward Model entirely (2 models). GRPO eliminates the Critic during online RL (2 models), allowing reasoning post-training on single GPUs.
5. **Deterministic tasks enable Reinforcement Learning with Verifiable Rewards (RLVR).**
   - In arithmetic, code generation, SQL synthesis, and tool call formatting, answers can be verified programmatically with 100% ground-truth precision (e.g. running unit tests or parsing ASTs). RLVR trains models to reason and verify without subjective human annotator noise.
6. **Correct MDP time-limit semantics prevent catastrophic policy distortion.**
   - In Gym environments and agentic tool-use loops, conflating timeout truncation (`truncated=True`) with environmental failure (`terminated=True`) introduces massive artificial negative bias that prevents policy convergence.

## Express Track vs Full Track

- **⚡ Express Track (Notebooks 01 → 05 → 06, ~2.5 hours):** Master exploration vs exploitation in Multi-Armed Bandits, continuous control optimization with PPO and GAE-$\lambda$, and Direct Preference Optimization (DPO) from Bradley-Terry preferences.
- **Full Track (Notebooks 01–08 + Mini-Project, ~7 hours):** Complete end-to-end curriculum spanning dynamic programming, tabular Q-learning vs SARSA, deep Q-networks (DQN/Double DQN), vectorized PPO, DPO preference tuning, DeepSeek-style GRPO reasoning models, and enterprise Google Cloud Vertex AI tuning.

## Notebooks

| # | Notebook | What you build | ⏱️ Time | FAST_MODE CPU run | Prerequisites |
| :---: | :--- | :--- | :---: | :---: | :--- |
| 1 ⚡ | [`01_bandits_and_exploration.ipynb`](01_bandits_and_exploration.ipynb) | Multi-armed bandits from scratch; regret bounds; $\varepsilon$-greedy, UCB1, and Thompson sampling; stationary vs non-stationary payoff drift; LinUCB contextual bandit for cost-optimal LLM prompt routing under hard spending budgets | 45 min | ≈ 5 s | Python, NumPy, basic probability |
| 2 | [`02_mdps_and_dynamic_programming.ipynb`](02_mdps_and_dynamic_programming.ipynb) | Markov Decision Processes; Bellman expectation and optimality equations; Value Iteration vs Policy Iteration exact convergence on Gymnasium `FrozenLake-v1`; truncated vs terminated bootstrap bias proof; $\gamma=1.0$ un-discounted divergence break-it | 60 min | ≈ 5 s | Notebook 01, linear algebra |
| 3 | [`03_q_learning_and_sarsa.ipynb`](03_q_learning_and_sarsa.ipynb) | Model-free TD control; tabular Q-learning (off-policy) vs SARSA (on-policy) on `CliffWalking-v1`; Sutton & Barto 6.6 optimal-risky vs sub-optimal-safe path comparison; Expected SARSA zero TD action-sampling variance proof; `FrozenLake-v1` slippery convergence within 0.01 of Value Iteration | 60 min | ≈ 8 s | Notebook 02 |
| 4 | [`04_deep_q_networks.ipynb`](04_deep_q_networks.ipynb) | From-scratch PyTorch Deep Q-Network on `CartPole-v1`; circular Experience Replay Buffer; target network synchronization; Huber loss; evaluation return $\ge 195.0$ (solved); Double DQN overestimation bias mitigation; Stable-Baselines3 `DQN` comparison | 60 min | ≈ 15 s | Notebook 03, PyTorch `nn.Module` |
| 5 ⚡ | [`05_policy_gradients_and_ppo.ipynb`](05_policy_gradients_and_ppo.ipynb) | REINFORCE policy gradients with log-derivative trick; baseline subtraction; actor-critic; analytical PPO clipped surrogate objective and Generalized Advantage Estimation (GAE-$\lambda$); vectorized Stable-Baselines3 PPO (`n_envs=16`) reaching 500.0 return in $<10$ s; reward hacking proxy vs true return divergence | 60 min | ≈ 15 s | Notebook 04, PyTorch autograd |
| 6 ⚡ | [`06_preferences_reward_models_and_dpo.ipynb`](06_preferences_reward_models_and_dpo.ipynb) | Bradley-Terry preference modeling; proof that paired Bradley-Terry log-loss is identical to `LogisticRegression(fit_intercept=False)` on difference features; mathematical derivation of DPO closed-form loss from optimal reward $r_\theta(x, y)$; DPO step 0 invariants ($\ln 2$ loss, zero margin); PEFT LoRA parameter-efficient fine-tuning verification; Goodhart's Law simulation | 60 min | ≈ 15 s | Notebook 05, PyTorch |
| 7 | [`07_grpo_and_verifiable_rewards.ipynb`](07_grpo_and_verifiable_rewards.ipynb) | Group Relative Policy Optimization (DeepSeek-R1 / DeepSeekMath); critic-free group advantage estimation invariants ($\mu=0, \sigma^2=1$); sequence-level vs token-level length bias proof; from-scratch TinyGPT SFT baseline and exact-match verifiable reward GRPO training achieving +19.5% held-out accuracy gain | 60 min | ≈ 15 s | Notebook 06, PyTorch Transformers |
| 8 ☁️ | [`08_scale_on_gcp_tuning_and_rl.ipynb`](08_scale_on_gcp_tuning_and_rl.ipynb) | Enterprise Google Cloud post-training: **Vertex AI Tuning** (Gemini Supervised Fine-Tuning SFT, Preference Tuning DPO/RLHF with JSONL datasets, Reinforcement Tuning with custom reward functions); **BigQuery ML Contextual Bandits** for real-time personalization; **Gemini Enterprise Agent Platform** self-improving agent evaluation loops | 45 min | not run in CI (cloud) | GCP billing-enabled project |

**🎯 Mini-project — "Teach the Tiny GPT to Add":** Train a from-scratch 2-layer Transformer on multi-digit arithmetic using verifiable reward reinforcement learning. First train a Supervised Fine-Tuning (SFT) baseline on 9,000 addition pairs (`"12+34=046\n"`). Then implement Group Relative Policy Optimization (GRPO) with group size $G=8$ and a deterministic exact-match programmatic verifier. Demonstrate a +18.0% absolute accuracy boost on 1,000 held-out test additions, simulate partial-credit reward hacking, and generate a 3-panel publication visualization saved to `.cache/artifacts/09/mini_project_tiny_gpt_add.png`. Full brief and grading rubric in [`challenges/README.md`](challenges/README.md).

## How to run

```bash
cd learning
uv sync --group rl
uv run --group dev jupyter lab --ip 127.0.0.1 --port 8888 --no-browser
```

To run all challenge solutions and verify mathematical parity:

```bash
for s in 09-reinforcement-learning/challenges/solutions/*.py; do
    echo "=== Running $s ==="
    PYTHONDONTWRITEBYTECODE=1 FAST_MODE=1 uv run --offline python "$s" || exit 1
done
```

## Glossary

| Term | Meaning with Concrete Evidence | Notebook |
| :--- | :--- | :---: |
| **Regret** | Cumulative loss incurred by pulling sub-optimal actions relative to the omniscient best arm: $R_T = T \cdot \mu^* - \sum_{t=1}^T r_t$. UCB1 guarantees $O(\log T)$ regret, whereas pure greedy exhibits linear $O(T)$ regret upon sub-optimal lock-in. | 01 |
| **LinUCB** | Contextual bandit algorithm modeling arm rewards as linear functions of feature vectors $x_t \in \mathbb{R}^d$ with ridge regression covariance $A_a^{-1}$. Selects arm maximizing $\theta_a^\top x_t + \alpha \sqrt{x_t^\top A_a^{-1} x_t}$. | 01 |
| **Bellman Optimality** | Fixed-point recursive equation: $V^*(s) = \max_a \sum_{s', r} P(s', r \mid s, a)[r + \gamma V^*(s')]$. Guaranteed to converge under contraction mapping theorem when $\gamma < 1$. | 02 |
| **Truncation vs Termination** | In Gymnasium, `terminated=True` represents true MDP terminal states ($V(s)=0$), while `truncated=True` represents artificial time limits where the bootstrap target must retain $\gamma V(s_{t+1})$. | 02 |
| **On-Policy vs Off-Policy** | On-policy methods (SARSA) evaluate and improve the behavioral policy used to generate data, accounting for exploration risk. Off-policy methods (Q-Learning) learn the optimal greedy policy regardless of the exploratory behavior. | 03 |
| **Double DQN** | Decoupled Q-learning update where the online network selects the best action and the target network evaluates its value: $Y_t = r + \gamma Q_{\theta^-}(s', \operatorname{argmax}_a Q_\theta(s', a))$, mitigating maximization overestimation bias. | 04 |
| **PPO Clipped Objective** | Surrogate objective $\min(r_t(\theta) \hat{A}_t, \operatorname{clip}(r_t(\theta), 1-\varepsilon, 1+\varepsilon) \hat{A}_t)$ that penalizes policy changes moving probability ratios $r_t(\theta)$ outside $[1-\varepsilon, 1+\varepsilon]$. | 05 |
| **GAE-$\lambda$** | Generalized Advantage Estimation: exponentially weighted average of $k$-step TD residuals $\hat{A}_t^{\text{GAE}} = \sum_{l=0}^\infty (\gamma \lambda)^l \delta_{t+l}^V$, balancing bias ($\lambda=0$, TD residual) and variance ($\lambda=1$, Monte Carlo). | 05 |
| **Bradley-Terry Model** | Probabilistic model of pairwise comparisons: $P(y_w \succ y_l \mid x) = \sigma(r(x, y_w) - r(x, y_l))$. Mathematically equivalent to logistic regression on difference vectors $x_w - x_l$. | 06 |
| **DPO Loss** | Direct Preference Optimization loss: $-\mathbb{E}_{(x, y_w, y_l)}[\log \sigma(\beta \log \frac{\pi_\theta(y_w \mid x)}{\pi_{\text{ref}}(y_w \mid x)} - \beta \log \frac{\pi_\theta(y_l \mid x)}{\pi_{\text{ref}}(y_l \mid x)})]$, directly optimizing policy weights without an explicit reward model. | 06 |
| **Goodhart's Law** | *"When a measure becomes a target, it ceases to be a good measure."* In RLHF, optimizing against an unconstrained proxy reward causes catastrophic divergence from true human preferences. | 05, 06 |
| **GRPO** | Group Relative Policy Optimization. Computes advantages without a Critic network by normalizing rewards across $G$ sampled outputs for the same prompt: $A_i = \frac{r_i - \operatorname{mean}(\mathbf{r})}{\operatorname{std}(\mathbf{r})}$. | 07 |
| **RLVR** | Reinforcement Learning with Verifiable Rewards. Training reasoning models using programmatic, deterministic binary verifiers (compiler output, unit tests, math equivalence) rather than noisy human reward models. | 07, Mini-Project |

## Common misconceptions

- ❌ **Misconception:** Exploration is simply adding random Gaussian or uniform noise to actions at inference time.
  - ✅ **Reality:** Random noise without uncertainty tracking leads to linear cumulative regret. Rigorous exploration (UCB1, Thompson Sampling) tracks empirical variance and confidence intervals, concentrating exploration strictly where uncertainty remains high (proven in Notebook 01).
- ❌ **Misconception:** `terminated` and `truncated` flags in Gymnasium can be combined with a simple `done = terminated or truncated`.
  - ✅ **Reality:** Conflating them causes severe bootstrap bias. When an episode truncates due to a time limit, the agent did not die; setting future value to zero falsely penalizes states near the horizon limit. Bootstrapping $V(s_{t+1})$ across truncation is required for unbiased value estimation (proven in Notebook 02).
- ❌ **Misconception:** Tabular Q-learning and SARSA always converge to the same policy.
  - ✅ **Reality:** Q-learning learns the optimal off-policy path assuming future actions are greedy, which hugs dangerous cliff edges in `CliffWalking`. SARSA learns the on-policy path under $\varepsilon$-greedy exploration, choosing a safer path further inland to avoid catastrophic exploratory falls (proven in Notebook 03).
- ❌ **Misconception:** RLHF always requires training and serving a separate reward model and value critic.
  - ✅ **Reality:** Direct Preference Optimization (DPO) reparameterizes the reward model analytically into the policy loss, eliminating both the reward model and value network during post-training (proven in Notebook 06).
- ❌ **Misconception:** GRPO requires a separate value critic network to compute baseline advantages.
  - ✅ **Reality:** GRPO computes advantage baselines dynamically from the empirical mean and standard deviation of $G$ sampled completions per prompt, slashing VRAM footprint by up to 50% (proven in Notebook 07).

## Data and model licenses

| Asset | Source | License | Used in |
| :--- | :--- | :--- | :--- |
| **Gymnasium Environments** | Gymnasium (`FrozenLake-v1`, `CliffWalking-v1`, `CartPole-v1`) | MIT | 02, 03, 04, 05 |
| **Stable-Baselines3** | DLR-RM (`stable-baselines3`) | MIT | 04, 05 |
| **SmolLM2-135M-Instruct** | Hugging Face (`HuggingFaceTB/SmolLM2-135M-Instruct`) | Apache-2.0 | 06 |
| **PEFT** | Hugging Face (`peft`) | Apache-2.0 | 06 |
| **TinyGPT** | Learnkit internal architecture (`learnkit.models.TinyGPT`) | Apache-2.0 | 07, Mini-Project |
| **Synthetic Arithmetic Dataset** | Generated deterministically (`mini_project_reference.py`) | CC0 / Public Domain | 07, Mini-Project |

## Official Documentation Links

| Topic | Official Documentation | Primary APIs Covered |
| :--- | :--- | :--- |
| **Gymnasium Documentation** | [Gymnasium Environments & Core API](https://gymnasium.farama.org/) | `gym.make`, `env.reset`, `env.step`, `terminated`, `truncated` |
| **Stable-Baselines3 Documentation** | [Stable-Baselines3 User Guide](https://stable-baselines3.readthedocs.io/) | `PPO`, `DQN`, `make_vec_env`, `evaluate_policy` |
| **Hugging Face TRL (Post-Training)** | [TRL - Transformer Reinforcement Learning](https://huggingface.co/docs/trl/) | `DPOTrainer`, `GRPOTrainer`, `RewardTrainer` |
| **Hugging Face PEFT** | [PEFT Parameter-Efficient Fine-Tuning](https://huggingface.co/docs/peft/) | `LoraConfig`, `get_peft_model`, `print_trainable_parameters` |
| **PyTorch Reinforcement Learning** | [PyTorch Reinforcement Learning Tutorial](https://pytorch.org/tutorials/intermediate/reinforcement_q_learning.html) | `nn.Module`, `optim.AdamW`, Huber loss `F.smooth_l1_loss` |
| **Vertex AI Model Garden & Tuning** | [Vertex AI Model Tuning Overview](https://cloud.google.com/vertex-ai/docs/generative-ai/models/tune-models) | Gemini Supervised Fine-Tuning (SFT), RLHF Preference Tuning, Reinforcement Tuning |
| **BigQuery ML Contextual Bandits** | [BigQuery ML Recommendation & Bandits](https://cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-create) | `CREATE MODEL ... OPTIONS(model_type='...')`, real-time inference |
| **Gemini Enterprise Agent Platform** | [Gemini Enterprise Agent Architecture](https://cloud.google.com/vertex-ai/docs/agent-builder) | Agent Evaluation, Policy Engine, Observability & Feedback Loops |

## Grounding

| Tier | Source | What it grounds |
| :--- | :--- | :--- |
| **Tier 1** | `Google ADK + AI Engineering` (`d62a5c59-f34a-41f2-b678-0a98c6c50a5f`) | Multi-agent policy execution, structured session state (`user:`, `app:`, `temp:`), evaluation harnesses, model routing under latency and token cost budgets |
| **Tier 1** | `BigQuery Docs — P1` (`12841aa1-4b61-4955-9146-ed32fafadf02`) | BigQuery ML reinforcement and contextual decisioning, `AI.GENERATE` model endpoints, automated model evaluation metrics |
| **Tier 1** | `Gemini Enterprise Agent Platform — P1` (`52c2b8dc-d9f0-430a-8db2-00cf11c6a825`) | Enterprise agent evaluation pipelines, prompt-response logging, agent execution feedback loops, policy governance and floor settings |
| **Tier 2** | Primary Research Papers & Textbooks | Sutton & Barto (2018, *Reinforcement Learning: An Introduction*), Mnih et al. (2015, Nature DQN), Schulman et al. (2017, PPO), Rafailov et al. (2023, DPO), Shao et al. (2024, DeepSeekMath GRPO), DeepSeek-AI (2025, DeepSeek-R1), Ouyang et al. (2022, InstructGPT / RLHF) |
| **Tier 3** | Pre-training Memory | General software engineering design patterns, instructional scaffolding, test-driven validation, and visualization aesthetics |

## Go deeper in this repository

- [`demos/adk-model-routing/`](../../demos/adk-model-routing/) — Semantic and contextual routing across Gemini models achieving up to 94% token cost savings.
- [`demos/adk-context-caching/`](../../demos/adk-context-caching/) — Context caching in Google ADK reducing input token costs by up to 90%.
- [`demos/personal-ai-coach-todo/`](../../demos/personal-ai-coach-todo/) — Serverless life-coach agent using Google ADK with human-in-the-loop task execution.
- [`workshops/agent-platform-mlops/`](../../workshops/agent-platform-mlops/) — MLOps, model registries, and multi-agent systems on Gemini Enterprise Agent Platform.
- [`learning/08-embeddings/`](../08-embeddings/) — Semantic representations, dense vector search, and hybrid retrieval foundations.
