# 04 · Gradient Descent and Optimization

> **Core question:** *How does a model actually learn — how do we find parameters that minimize a loss, quickly and stably?*

**Status:** ✅ Complete — 7 notebooks (three ⚡ express, one ☁️) · last verified 2026-10-19 · [roadmap §5](../roadmap.md#folder-04-gradient-descent-and-optimization)

> [!WARNING]
> **NotebookLM Grounding Unavailable:** Could not authenticate with NotebookLM (`notebooklm auth` / Chrome session expired). Falling back to Tier 1 installed library source inspection (PyTorch 2.14.1, Scikit-Learn 1.9.1, Optax 0.2.8, JAX 0.11.2) and Tier 2 (Official Documentation & Primary Research Papers). Run `notebooklm login --browser-cookies 'chrome::Profile 1' --account erisantos@google.com` to restore Tier 1 NotebookLM grounding.

## The idea in 60 seconds

Machine learning models do not solve for their parameters with algebra. Except for basic linear regression,
every deep network, LLM, embedding model, and logistic classifier learns by **taking downhill steps**.

1. You compute the **gradient** — a vector pointing in the direction of steepest ascent of the loss.
2. You take a step in the opposite direction, scaled by a **learning rate**.
3. You repeat this millions of times across mini-batches of data.

In practice, the geometry of high-dimensional loss surfaces makes naive gradient descent fail. Valleys are narrow
and ill-conditioned (eigenvalue ratios $\kappa = \lambda_{\max}/\lambda_{\min} \gg 1$), gradients oscillate wildly,
and saddle points trap first-order updates. Modern optimization solves this through **momentum**, **per-parameter adaptive learning rates**
(Adam, AdamW), **sign updates** (Lion), and **matrix orthogonalization** (Muon).

In this folder, you build this entire stack from the ground up:
- Start with directional derivatives, Taylor expansions, and condition numbers on quadratic bowls.
- Derive batch, mini-batch, and streaming stochastic gradient descent (SGD) from scratch, reproducing scikit-learn to floating-point roundoff.
- Build a reverse-mode automatic differentiation engine (`Value` and `Tensor`) with computational graphs and topological sorting.
- Implement the modern Optimizer Zoo: SGD+Nesterov, Adam, AdamW, Lion, SOAP, and **Muon** (Newton–Schulz orthogonalization).
- Master learning-rate schedules (warmup, cosine, WSD, 1cycle), batch-size scaling limits, and mixed-precision stability.
- Run an interactive clinic debugging the **8 most common training run failures** using automated diagnostics.
- Scale optimization across distributed GCP infrastructure with BigQuery ML and Vertex AI Vizier.

## Concept map

```mermaid
flowchart LR
    A["01 ⚡ Derivatives & Downhill Intuition<br/>(Taylor expansion, condition number, zig-zag)"] --> B["02 GD for Linear & Logistic Regression<br/>(Batch vs mini-batch, noise floor, Polyak-Ruppert)"]
    B --> C["03 Autograd from Scratch<br/>(Reverse-mode graph, Value & Tensor, dual numbers)"]
    C --> D["04 Optimizer Zoo<br/>(Momentum, AdamW, Lion, SOAP, Muon)"]
    D --> E["05 ⚡ LR Schedules & Stability<br/>(Warmup, cosine, WSD, 1cycle, fp16/bf16 amp)"]
    E --> F["06 ⚡ Debugging Training Runs<br/>(8 seeded bugs, TrainingDoctor diagnostics)"]
    F --> G["07 ☁️ Scale on GCP Optimization<br/>(BigQuery ML GLM strategies & Vertex AI Vizier)"]
    D --> H["🎯 Mini-Project: Optimizer Bake-off<br/>(4 optimizers × 3 schedules × 3 seeds on CharMLP)"]
    E --> H
```

## Why an AI engineer cares

1. **Optimizer choices directly govern training throughput and GPU cluster bills.**
   - In standard LLM pre-training, AdamW requires **8 bytes of optimizer state per parameter** (float32 first and second moments),
     consuming 56 GB of GPU VRAM for a 7B model before activations or weights are loaded.
   - Modern matrix optimizers like **Muon** replace elementwise second moments with 5 steps of quintic Newton–Schulz orthogonalization
     on 2D hidden weights, delivering equivalent or superior sample efficiency with lower memory overhead and faster convergence.
2. **Learning rate schedules and warmups prevent irreversible representation collapse.**
   - Without warmup, early stochastic gradients with uncalibrated variance destabilize LayerNorm and attention projections,
     causing gradient norms to explode or loss spikes that corrupt in-flight checkpoints.
   - Warmup-Stable-Decay (**WSD**) schedules decouple the exploratory training phase from the annealing phase, allowing engineering teams
     to extend pre-training runs indefinitely without having to commit to a fixed step horizon upfront.
3. **Training bugs are silent and fail to throw exceptions.**
   - A missing `model.eval()` during validation causes batch normalization to use mini-batch statistics instead of running population estimates,
     degrading reported validation accuracy by 15% without any runtime error.
   - Forgetting `optimizer.zero_grad()` accumulates gradients across steps, silently inflating effective learning rates and causing numerical instability.
   - The pre-flight `TrainingDoctor` suite (overfit-one-batch, non-finite scanner, layerwise gradient norm auditing, and dead ReLU detection)
     catches all 8 common bugs before expensive distributed training jobs are submitted.

## Express Track vs Full Track

- **⚡ Express Track (Notebooks 01 → 05 → 06, ~75 min):** Covers the core mechanical intuition of gradient descent,
  production learning rate schedules / stability recipes, and the complete debugging clinic for broken training runs.
- **Full Track (Notebooks 01–07 + Mini-Project, ~6 hours):** End-to-end mastery from Taylor approximations and autodiff graph compilation
  to implementing Muon Newton–Schulz orthogonalization and tuning distributed hyperparameters on Vertex AI.

## Notebooks

| # | Notebook | What you build | ⏱️ Time | FAST_MODE CPU run | Prerequisites |
| :---: | :--- | :--- | :---: | :---: | :--- |
| 1 ⚡ | [`01_derivatives_and_downhill_intuition.ipynb`](01_derivatives_and_downhill_intuition.ipynb) | Directional derivatives, quadratic bowls, condition number $\kappa = \lambda_{\max}/\lambda_{\min}$, zig-zagging dynamics, central finite differences vs analytic gradients, and stability limit $\eta < 2/\lambda_{\max}$ | 45 min | ≈ 15 s | Python, basic calculus & linear algebra |
| 2 | [`02_gd_for_linear_and_logistic_regression.ipynb`](02_gd_for_linear_and_logistic_regression.ipynb) | Batch, mini-batch, and streaming SGD from scratch on California Housing; exact parity with scikit-learn `SGDRegressor` / `SGDClassifier` across constant, invscaling, and optimal schedules; Polyak–Ruppert iterate averaging; out-of-core learning with `HashingVectorizer` and `partial_fit` | 60 min | ≈ 30 s | Notebook 01, Scikit-Learn basics |
| 3 | [`03_autograd_from_scratch.ipynb`](03_autograd_from_scratch.ipynb) | Micrograd-style scalar `Value` and vectorized float64 `Tensor` reverse-mode autograd engine with topological sorting, broadcasting support (`unbroadcast`), custom activations (`sigmoid`, `tanh`, `relu`), and forward-mode dual numbers; train a 2-layer MLP to >=95% accuracy on two-moons | 60 min | ≈ 45 s | Notebook 01, NumPy broadcasting |
| 4 | [`04_optimizer_zoo.ipynb`](04_optimizer_zoo.ipynb) | Complete Optimizer Zoo from scratch: SGD with Polyak/Nesterov momentum, coupled L2 Adam vs decoupled AdamW, Lion sign optimizer, SOAP eigenbasis preconditioning, and `CpuMuon` Newton–Schulz orthogonalization matching `torch.optim.Muon` bit-for-bit in bfloat16 | 75 min | ≈ 45 s | Notebooks 01–03, PyTorch fundamentals |
| 5 ⚡ | [`05_lr_schedules_batch_size_and_stability.ipynb`](05_lr_schedules_batch_size_and_stability.ipynb) | LR schedules (constant, linear warmup + cosine decay, WSD, 1cycle policy), gradient noise scale and critical batch size $B^*$, gradient clipping, mixed-precision numerical stability (fp32 vs bf16 vs fp16 + GradScaler), and automated loss spike rollback | 60 min | ≈ 1.5 min | Notebook 04, PyTorch training loops |
| 6 ⚡ | [`06_debugging_training_runs.ipynb`](06_debugging_training_runs.ipynb) | The "Eight Seeded Bugs" diagnostic clinic on TinyMLP / Fashion-MNIST: loss reduction mismatch, shuffled labels, runaway learning rates, missing `eval()` with BatchNorm/Dropout, wrong softmax dimension, partition leakage, exploding gradients, and dead ReLUs; automated `TrainingDoctor` suite | 60 min | ≈ 1 min | Notebooks 04 & 05 |
| 7 ☁️ | [`07_scale_on_gcp_optimization.ipynb`](07_scale_on_gcp_optimization.ipynb) | Scale optimization to Google Cloud: BigQuery ML GLM optimizer strategies (`AUTO_STRATEGY`, `BATCH_GRADIENT_DESCENT`, `NORMAL_EQUATION`), `LEARN_RATE_STRATEGY=LINE_SEARCH`, inspecting iteration metrics with `ML.TRAINING_INFO`, and Bayesian hyperparameter tuning jobs with Vertex AI Vizier | 50 min | not run in CI (cloud) | GCP billing-enabled project |

**🎯 Mini-project — "Optimizer bake-off":** Train `CharMLP` on Tiny Shakespeare across 4 optimizers (SGD+Nesterov, Adam, AdamW, Muon) × 3 schedules (constant, warmup+cosine, WSD) × 3 seeds. Report mean ± 95% Student-t confidence intervals of test loss and wall-clock training time, analyze bfloat16 vs float32 Newton–Schulz null-space noise amplification, and write a production recommendation memo. Full details in [`challenges/README.md`](challenges/README.md).

## How to run

```bash
cd learning
uv sync --group deep-learning --group jax
uv run --group dev jupyter lab --ip 127.0.0.1 --port 8888 --no-browser
```

To run all challenge solutions and verify parity:

```bash
for s in 04-gradient-descent/challenges/solutions/*.py; do
    echo "=== Running $s ==="
    FAST_MODE=1 uv run --offline python "$s" || exit 1
done
```

## Glossary

| Term | Meaning with Concrete Evidence | Notebook |
| :--- | :--- | :---: |
| **Condition Number ($\kappa$)** | Ratio of largest to smallest Hessian eigenvalue $\lambda_{\max}/\lambda_{\min}$. On raw California features, $\kappa \approx 5.6 \times 10^{10}$, causing gradient descent to oscillate and diverge unless standardized. | 01, 02 |
| **Polyak–Ruppert Averaging** | Running arithmetic mean of iterates $\bar{w}_t = \bar{w}_{t-1} + (w_t - \bar{w}_{t-1})/t$. Lowers the asymptotic noise floor of constant-LR SGD by over **86×** on California housing. | 02 |
| **Dual Number** | Hypercomplex number $a + b\varepsilon$ where $\varepsilon^2 = 0$. Computes exact directional derivatives and Jacobians in a single forward pass without building a computational graph. | 03 |
| **Decoupled Weight Decay** | Regularization that subtracts $\eta \lambda w$ directly from parameters rather than adding $\lambda w$ to the gradient. In AdamW, ensures uniform shrinkage regardless of historical gradient scale. | 04 |
| **Newton–Schulz Iteration** | Quintic matrix iteration approximating $U V^T$ (polar decomposition) using matrix multiplies: $X_{k+1} = a X_k + (b A + c A^2) X_k$ where $A = X_k X_k^T$. Replaces elementwise second moments in Muon. | 04, 05 |
| **Critical Batch Size ($B^*$)** | The transition threshold where gradient noise scale limits parallel efficiency. Below $B^*$, doubling batch size halves required optimization steps; above $B^*$, returns diminish sharply. | 02, 05 |
| **WSD Schedule** | Warmup-Stable-Decay schedule. Maintains peak learning rate for the vast majority of steps, enabling mid-run training extensions before applying a short final cosine/linear decay. | 05 |
| **Dead ReLU** | Neurons whose pre-activation is persistently negative ($z \le 0$), permanently outputting zero activation and zero gradient ($\partial L/\partial w = 0$). Detected via forward hooks in `TrainingDoctor`. | 06 |

## Common Misconceptions

- ❌ **"L2 regularization and weight decay are identical in modern optimizers."**
  → ✅ Only in plain SGD without momentum. In adaptive optimizers (Adam), coupled L2 regularization adds $\lambda w$ to the gradient,
  causing parameters with large gradients to have their regularization divided by $\sqrt{v_t}$ and attenuated. AdamW decouples weight decay,
  applying uniform proportional decay $w \leftarrow w(1 - \eta \lambda)$ regardless of gradient magnitude (proven in Notebook 04).
- ❌ **"Reverse-mode autograd is always faster than forward-mode autograd."**
  → ✅ Reverse-mode is dramatically faster when computing gradients of a scalar loss ($f: \mathbb{R}^n \to \mathbb{R}$, 1 pass vs $n$ passes).
  However, for functions with few inputs and many outputs ($f: \mathbb{R} \to \mathbb{R}^m$, such as parametric trajectory generation),
  forward-mode dual numbers require only 1 forward pass whereas reverse-mode requires $m$ backward passes (demonstrated in Notebook 03).
- ❌ **"A model that successfully drives training loss to zero is guaranteed to be bug-free."**
  → ✅ Overfitting a single batch only proves model capacity and gradient backpropagation. In Notebook 06, a model with completely shuffled
  random labels still achieves 0.0001 training loss via brute-force memorization, while validation accuracy remains locked at 10% random chance.

## Official Documentation & Primary Paper Links

| Topic | Official Documentation / Primary Paper |
| :--- | :--- |
| **PyTorch `torch.optim`** | [PyTorch Optimizers Documentation](https://pytorch.org/docs/stable/optim.html) · Includes SGD, Adam, AdamW, and Muon (`torch.optim.Muon`) |
| **PyTorch Autograd Mechanics** | [Autograd Mechanics Note](https://pytorch.org/docs/stable/notes/autograd.html) · Graph construction, in-place version counters, and `torch.autograd.gradcheck` |
| **PyTorch Automatic Mixed Precision** | [PyTorch AMP Documentation](https://pytorch.org/docs/stable/amp.html) · `torch.autocast` and `torch.amp.GradScaler` |
| **JAX Automatic Differentiation** | [JAX Autodiff Cookbook](https://docs.jax.dev/en/latest/notebooks/autodiff_cookbook.html) · `jax.grad`, `jax.jvp`, `jax.vjp`, `jax.jacfwd`, and `jax.jacrev` |
| **Scikit-Learn Stochastic Gradient Descent** | [Scikit-Learn SGD User Guide](https://scikit-learn.org/stable/modules/sgd.html) · `SGDRegressor`, `SGDClassifier`, and learning rate schedules |
| **BigQuery ML GLM Optimizers** | [BigQuery ML CREATE MODEL (GLM)](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-create-glm) · `OPTIMIZE_STRATEGY`, `LEARN_RATE_STRATEGY`, and `ML.TRAINING_INFO` |
| **AdamW Paper** | Loshchilov & Hutter (2017), [*Decoupled Weight Decay Regularization*](https://arxiv.org/abs/1711.05101) |
| **Lion Optimizer Paper** | Chen et al. (2023), [*Symbolic Discovery of Optimization Algorithms*](https://arxiv.org/abs/2302.06675) |
| **SOAP Optimizer Paper** | Vyas et al. (2024), [*SOAP: Improving and Stabilizing Shampoo with Eigenbasis Preconditioning*](https://arxiv.org/abs/2405.15659) |
| **Muon Optimizer** | Jordan et al. (2024), [*Muon: An Optimizer for Hidden Layers in Neural Networks*](https://github.com/KellerJordan/modded-nanogpt) |
| **Super-Convergence & 1cycle** | Smith (2018), [*A Disciplined Approach to Neural Network Hyper-parameters: Part 1*](https://arxiv.org/abs/1803.09820) |

## Grounding

| Tier | Source | What it grounds |
| :--- | :--- | :--- |
| **Tier 1** | Installed Library Source & APIs | Exact method signatures, parameters, and behaviors for PyTorch 2.14.1 (`torch.optim.Muon`, `torch.amp.GradScaler`, `torch.autograd`), Scikit-Learn 1.9.1 (`SGDRegressor`, `ColumnTransformer`, `StandardScaler`), Optax 0.2.8, and JAX 0.11.2 |
| **Tier 2** | Official Docs & Primary Papers | PyTorch official documentation, JAX autodiff guide, BigQuery ML reference documentation, Loshchilov & Hutter (AdamW), Chen et al. (Lion), Vyas et al. (SOAP), Keller Jordan et al. (Muon) |
| **Tier 3** | Pre-training Memory | General software engineering design patterns, instructional scaffolding, and pedagogical visualization layouts |

## Go deeper in this repository

- [`workshops/machine-learning/`](../../workshops/machine-learning/) — Traditional applied machine learning pipelines and Scikit-Learn standards.
- [`workshops/agent-platform-mlops/`](../../workshops/agent-platform-mlops/) — Production MLOps, model registries, and automated hyperparameter tuning on Google Cloud.
