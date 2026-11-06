# 🧩 Folder 04 challenges — Gradient Descent and Optimization

> Every notebook ends with two 🧩 challenges. Each one asks you to extend an optimizer or autograd engine you built
> from scratch, to answer a question the notebook left open, or to prove correctness against library baselines with
> exact bit-for-bit or tight numerical parity assertions.
> The folder closes with a 🎯 **Mini-Project: Optimizer Bake-off on a Tiny MLP** that pits the four major modern optimizers
> against each other across learning-rate schedules and seeds.

**How to work on them**

1. Try each challenge on your own first (about 30–60 minutes each). Every building block you need is in the notebook.
2. Stuck? Open **💡 Hints**. They point you at the right tool without giving the answer away.
3. Then check your work. Each notebook has a runnable reference script in [`solutions/`](solutions/), and the
   **🔎 What the reference solution finds** boxes summarize what each script measures, so you can compare numbers
   without reading its code.
4. Finish with the [🎯 Mini-Project: Optimizer Bake-off](#-mini-project--optimizer-bake-off-on-a-tiny-mlp), and grade yourself with its rubric.

## Overview and how to run the reference solutions

| Notebook | 🧩 Challenge 1 | 🧩 Challenge 2 | Reference solution | Runtime |
| :---: | :--- | :--- | :--- | :---: |
| 01 ⚡ | Heavy-ball momentum vs plain GD | Newton's method on Rosenbrock | [`01_solutions.py`](solutions/01_solutions.py) | ≈ 5 s |
| 02 | Polyak–Ruppert averaging from scratch | Mini-batch GD batch-size sweep & critical batch size | [`02_solutions.py`](solutions/02_solutions.py) | ≈ 5 s |
| 03 | Autograd `sigmoid` verification against PyTorch & JAX | Forward mode autodiff with Dual numbers vs `jax.jacfwd` | [`03_solutions.py`](solutions/03_solutions.py) | ≈ 15 s |
| 04 | Optimizer Zoo float64 parity & decoupled AdamW | `CpuMuon` from scratch with exact bfloat16 parity | [`04_solutions.py`](solutions/04_solutions.py) | ≈ 20 s |
| 05 ⚡ | `OneCycleLR` from scratch | Online loss spike detector with automatic rollback | [`05_solutions.py`](solutions/05_solutions.py) | ≈ 20 s |
| 06 ⚡ | Automated pre-flight `TrainingDoctor` | 8 Seeded training bugs & Mystery Curve Quiz | [`06_solutions.py`](solutions/06_solutions.py) | ≈ 10 s |
| 🎯 | Mini-Project: Optimizer Bake-off | | [`mini_project_reference.py`](solutions/mini_project_reference.py) | ≈ 2 min |

```bash
cd learning
# Run any individual solution:
uv run --offline python 04-gradient-descent/challenges/solutions/01_solutions.py
# Or verify all solutions at once:
for s in 04-gradient-descent/challenges/solutions/*.py; do
    echo "=== Running $s ==="
    FAST_MODE=1 uv run --offline python "$s" || exit 1
done
```

---

## 01 · Derivatives and Downhill Intuition

[Open notebook](../01_derivatives_and_downhill_intuition.ipynb) · [Reference solution](solutions/01_solutions.py)

### 🧩 Challenge 1 — Heavy-ball momentum (Polyak) vs plain gradient descent

> On ill-conditioned quadratic bowls with condition number $\kappa \in \lbrace 10, 100, 1{,}000\rbrace$, implement Polyak's heavy-ball momentum
> $\theta_{t+1} = \theta_t - \eta \nabla L(\theta_t) + \mu (\theta_t - \theta_{t-1})$ with optimal hyperparameters
> $\eta^* = 4/(\sqrt{\lambda_{\max}} + \sqrt{\lambda_{\min}})^2$ and $\mu^* = ((\sqrt{\kappa}-1)/(\sqrt{\kappa}+1))^2$.
> Prove that the number of steps required to shrink error by $10^6$ grows as $O(\sqrt{\kappa})$ for momentum, compared to $O(\kappa)$ for plain gradient descent.

<details><summary>💡 Hints</summary>

- Rotate a diagonal Hessian $A = R \operatorname{diag}(1, \kappa) R^T$ with angle $30^\circ$ to create an anisotropic quadratic bowl.
- For plain GD, the optimal learning rate is $\eta_{\text{GD}} = 2/(\lambda_{\min} + \lambda_{\max})$, with contraction factor $\rho = (\kappa-1)/(\kappa+1)$.
- Measure exact iteration counts to reach $\Vert\theta - \theta^*\Vert < 10^{-6} \Vert\theta_0 - \theta^*\Vert$.

</details>

<details><summary>🔎 What the reference solution finds</summary>

- For $\kappa = 10, 100, 1{,}000$, plain GD requires 68, 687, and 6,904 steps (scaling linearly with $\kappa$).
- Heavy-ball momentum requires 22, 69, and 220 steps (scaling with $\sqrt{\kappa}$).
- At $\kappa = 1{,}000$, Polyak momentum converges **31.4× faster** than optimal fixed-step gradient descent.

</details>

### 🧩 Challenge 2 — Newton's method on the Rosenbrock valley

> Implement classical Newton's method $\theta_{t+1} = \theta_t - [H(\theta_t)]^{-1} \nabla L(\theta_t)$.
> Demonstrate that Newton's method solves any 2D quadratic bowl in exactly 1 step, and converges on the non-convex Rosenbrock function
> $f(x, y) = (1-x)^2 + 100(y-x^2)^2$ from $(-1.2, 1.0)$ in under 10 steps, whereas plain gradient descent requires tens of thousands of steps.

<details><summary>💡 Hints</summary>

- Compute the analytic $2 \times 2$ Hessian matrix of the Rosenbrock function.
- Invert the Hessian at each step using `np.linalg.solve(H, grad)`.
- For gradient descent, find the largest stable learning rate $\eta \le 2/\lambda_{\max}(\theta^*)$ that doesn't diverge.

</details>

<details><summary>🔎 What the reference solution finds</summary>

- On quadratic bowls, Newton's method error drops to $0.00\text{e}+00$ on step 1.
- On Rosenbrock from $(-1.2, 1.0)$, Newton's method reaches the global optimum $(1, 1)$ within $10^{-6}$ in **6 steps** exhibiting quadratic convergence.
- Plain gradient descent with tuned $\eta = 0.0015$ requires **22,906 steps** — over **3,800× more steps** than Newton's method.

</details>

---

## 02 · Gradient Descent for Linear and Logistic Regression

[Open notebook](../02_gd_for_linear_and_logistic_regression.ipynb) · [Reference solution](solutions/02_solutions.py)

### 🧩 Challenge 1 — Polyak–Ruppert averaging from scratch

> Add online iterate averaging $\bar{w}_t = \bar{w}_{t-1} + (w_t - \bar{w}_{t-1})/t$ to a constant-learning-rate SGD loop.
> Prove exact numerical parity against `SGDRegressor(average=True, learning_rate="constant", shuffle=False)` to $10^{-12}$,
> and measure how much averaging lowers the asymptotic noise floor on California Housing.

<details><summary>💡 Hints</summary>

- Maintain a running average vector initialized at 0. Update both $w_t$ and $\bar{w}_t$ in a single sequential loop.
- Use left-to-right float summation to match scikit-learn's Cython inner loop.
- Compare the loss gap $L(\theta) - L^*$ of the final iterate $w_T$ versus the averaged iterate $\bar{w}_T$.

</details>

<details><summary>🔎 What the reference solution finds</summary>

- The from-scratch iterate average matches `SGDRegressor.coef_` within $3.77 \times 10^{-15}$ and `intercept_` to $0.00\text{e}+00$.
- On California Housing under constant $\eta = 0.01$, the last iterate oscillates with a loss gap of $0.006069$.
- Polyak–Ruppert iterate averaging achieves a loss gap of $0.000070$ — an **86.8× reduction in the asymptotic noise floor**.

</details>

### 🧩 Challenge 2 — The batch-size sweep & critical batch size

> For linear regression on California Housing, sweep batch sizes $B \in \lbrace 1, 4, 16, 64, 256, 1024, N\rbrace$ with a tuned learning rate
> per batch size. Record steps, rows read, and wall-clock time to reach a loss gap of $10^{-3}$, and identify the critical batch size $B^*$.

<details><summary>💡 Hints</summary>

- For small $B$, gradient noise dominates: learning rates must be scaled down to maintain stability.
- Near full batch $B \to N$, gradient variance is negligible and $\eta$ approaches $2/\lambda_{\max} \approx 0.85$.
- The critical batch size $B^*$ is the point where increasing $B$ stops yielding proportional reductions in iteration count.

</details>

<details><summary>🔎 What the reference solution finds</summary>

- $B=1$ (SGD) takes 111,200 steps (111,200 rows read).
- $B=64$ takes 442 steps (28,288 rows read).
- $B=1024$ takes 49 steps (48,384 rows read), within $1.4\times$ the steps of full batch GD ($B=N$, 36 steps, 594,432 rows read).
- $B^* \approx 256\text{--}1024$ represents the critical batch size: beyond this, larger batches waste compute without reducing step count.

</details>

---

## 03 · Autograd from Scratch

[Open notebook](../03_autograd_from_scratch.ipynb) · [Reference solution](solutions/03_solutions.py)

### 🧩 Challenge 1 — Sigmoid op verification & MLP training

> Implement a custom `sigmoid` operation on both scalar `Value` and vectorized float64 `Tensor` with hand-derived backward closures
> $\partial \sigma/\partial x = \sigma(1 - \sigma)$. Verify against PyTorch and JAX on 100 random straight-line computational graphs,
> verify `Tensor.sigmoid` using finite differences, and train a 2-layer MLP on two-moons to $\ge 95$% accuracy.

<details><summary>💡 Hints</summary>

- Implement `Value.sigmoid()` using `math.exp` and attach `out._backward = lambda: ...`.
- For `Tensor.sigmoid()`, handle vectorized numpy arrays and implement `log_softmax`, `pick`, and `mean` reductions.
- Compare gradients with `torch.sigmoid` and `jax.nn.sigmoid` using `learnkit.check`.

</details>

<details><summary>🔎 What the reference solution finds</summary>

- `Value.sigmoid` matches PyTorch and JAX across 100 random graphs with maximum gradient difference $< 1.45 \times 10^{-13}$.
- `Tensor.sigmoid` matches central finite differences with relative error $1.44 \times 10^{-9}$.
- The vectorized `Tensor` autograd engine trains a 2-layer MLP on two-moons from loss $0.7716 \to 0.1113$, reaching **96.7% test accuracy**.

</details>

### 🧩 Challenge 2 — Forward mode with Dual numbers vs `jax.jacfwd`

> Implement a `Dual(val, tan)` number type supporting basic arithmetic and elementary functions ($\exp$, $\tanh$, $\sigma$).
> Compute the complete Jacobian of a vector function $f: \mathbb{R}^n \to \mathbb{R}^m$ column-by-column in $n$ forward passes,
> verify against `jax.jacfwd` within $10^{-12}$, and evaluate forward vs reverse mode computational complexity.

<details><summary>💡 Hints</summary>

- Dual numbers enforce $\varepsilon^2 = 0$: $(u + u'\varepsilon)(v + v'\varepsilon) = uv + (uv' + u'v)\varepsilon$.
- To compute column $j$ of the Jacobian, seed input $x_j$ with tangent $1.0$ and all other inputs with tangent $0.0$.
- Evaluate pass counts: forward mode requires $n$ passes; reverse mode requires $m$ passes.

</details>

<details><summary>🔎 What the reference solution finds</summary>

- The Dual number Jacobian matches `jax.jacfwd` within $1.67 \times 10^{-16}$.
- For neural network scalar losses ($n = 10^9, m = 1$), reverse mode requires **1 pass** vs forward mode's **$10^9$ passes**.
- For parametric trajectories ($n = 1, m = 10^3$), forward mode requires **1 pass** vs reverse mode's **$1{,}000$ passes**.

</details>

---

## 04 · The Optimizer Zoo

[Open notebook](../04_optimizer_zoo.ipynb) · [Reference solution](solutions/04_solutions.py)

### 🧩 Challenge 1 — Parity checks & AdamW decoupled weight decay

> Implement SGD+Nesterov, coupled L2 Adam, decoupled AdamW, Lion, and SOAP from scratch.
> Verify 10-step float64 numerical parity ($\le 10^{-12}$) against `torch.optim.SGD` and `torch.optim.AdamW`.
> Demonstrate why coupled L2 Adam penalizes weights with large historical gradients less than decoupled AdamW.

<details><summary>💡 Hints</summary>

- In PyTorch SGD with Nesterov, the buffer update is $b_{t+1} = \mu b_t + g_{t+1}$ and the update step is $g_{t+1} + \mu b_{t+1}$.
- In AdamW, parameter update is $p \leftarrow p(1 - \eta \lambda) - \eta \hat{m}_t / (\sqrt{\hat{v}_t} + \varepsilon)$.
- Construct a two-parameter gradient where dimension 0 is $100.0$ and dimension 1 is $0.01$.

</details>

<details><summary>🔎 What the reference solution finds</summary>

- `SgdNesterovFromScratch` matches `torch.optim.SGD` to machine precision ($0.00\text{e}+00$ difference over 10 steps).
- `AdamWFromScratch` matches `torch.optim.AdamW` within $5.55 \times 10^{-17}$ over 10 steps.
- Under coupled Adam, large-gradient parameters escape weight decay because $\lambda w$ is divided by $\sqrt{v_t} \approx 100$. Under AdamW, decay is uniformly applied.

</details>

### 🧩 Challenge 2 — `CpuMuon` from scratch with exact bfloat16 bit parity

> Implement `CpuMuon` from scratch with EMA momentum, Nesterov lerp, and quintic Newton–Schulz iteration.
> Verify exact bit-for-bit equality (`learnkit.assert_equal`) against `torch.optim.Muon` in `bfloat16` over 50 steps on `CharMLP`.
> Quantify why float32 Newton–Schulz is ~5–7× faster on CPU and analyze the noise amplification in low-rank null spaces.

<details><summary>💡 Hints</summary>

- Newton–Schulz coefficients are $a = 3.4445, b = -4.7750, c = 2.0315$.
- Muon applies LR scaling $\eta \times 0.2 \sqrt{\max(r, c)}$ for `"match_rms_adamw"`.
- When the batch size is $B=64$, a $(128, 128)$ weight matrix gradient has rank $\le 64$. Rounding errors in bfloat16 populate the null space and are magnified by Newton–Schulz.

</details>

<details><summary>🔎 What the reference solution finds</summary>

- `CpuMuon` in bfloat16 matches `torch.optim.Muon` **bit-for-bit across all 32,768 parameters** after 50 training steps.
- Float32 Newton–Schulz runs in ~8 ms/step on CPU vs ~46 ms/step for bfloat16.
- The share of the Newton–Schulz update inside the gradient null space is $6.4 \times 10^{-6}$ in float32, but grows to **0.097 in bfloat16** due to roundoff amplification.

</details>

---

## 05 · Learning-Rate Schedules, Batch Size, and Stability

[Open notebook](../05_lr_schedules_batch_size_and_stability.ipynb) · [Reference solution](solutions/05_solutions.py)

### 🧩 Challenge 1 — OneCycleLR from scratch

> Implement Leslie Smith's 1cycle policy from scratch: cosine LR ramp-up to peak $\eta_{\max}$ with momentum cycling from $\beta_{\max} \to \beta_{\min}$,
> followed by cosine annealing to $\eta_{\min}$. Verify exact parity against `torch.optim.lr_scheduler.OneCycleLR` and train `CharMLP`.

<details><summary>💡 Hints</summary>

- Two-phase 1cycle uses cosine annealing for both learning rate and momentum/$\beta_1$.
- As learning rate increases during phase 1, momentum decreases to stabilize rapid traversal of flat regions.
- Compare learning rate and $\beta_1$ values against PyTorch's scheduler at every step.

</details>

<details><summary>🔎 What the reference solution finds</summary>

- The from-scratch 1cycle trace matches `torch.optim.lr_scheduler.OneCycleLR` with $0.00\text{e}+00$ maximum difference across all 1,500 steps.
- On `CharMLP` for 1,500 steps, 1cycle achieves $2.0722$ nats/char, matching standard warmup + cosine decay ($2.0660$ nats/char).

</details>

### 🧩 Challenge 2 — Online spike detector with automatic rollback

> Implement an automated in-memory checkpoint rollback mechanism that monitors training loss against a moving median.
> When an injected $512\times$ outlier gradient spike occurs, roll back to the last confirmed clean checkpoint, skip the offending batch,
> and resume training without divergence.

<details><summary>💡 Hints</summary>

- Store lightweight in-memory model and optimizer state snapshots via `io.BytesIO`.
- Flag a loss spike if $L_t > 1.3 \times \operatorname{median}(L_{t-50:t})$.
- Identify the batch with the largest gradient norm since the last checkpoint, add it to a skip set, and restore model state.

</details>

<details><summary>🔎 What the reference solution finds</summary>

- Unprotected training suffers severe loss spikes and ends at validation loss $2.4930$.
- Gradient clipping ($1.0$) attenuates spikes but fails to eliminate them (13 spikes, validation loss $2.4831$).
- Automatic rollback identifies all injected outlier batches, eliminates residual spikes, and achieves **validation loss $2.0725$**.

</details>

---

## 06 · Debugging Training Runs

[Open notebook](../06_debugging_training_runs.ipynb) · [Reference solution](solutions/06_solutions.py)

### 🧩 Challenge 1 — Automated pre-flight `TrainingDoctor`

> Implement `TrainingDoctor` containing four essential pre-flight diagnostic methods:
> 1. `overfit_one_batch`: checks model capacity by training on a single batch to near-zero loss.
> 2. `scan_for_nonfinite`: scans parameter weights and gradients for NaNs and Infs.
> 3. `grad_norm_by_layer`: computes per-layer gradient Frobenius norms to detect vanishing or exploding gradients.
> 4. `dead_relu_fraction`: uses forward hooks to measure the proportion of permanently zeroed neurons.

<details><summary>💡 Hints</summary>

- Register PyTorch forward hooks on `nn.ReLU` modules to track batch activations.
- Check that gradients and weights remain finite after every backward call.
- Run `TrainingDoctor` across all 8 seeded training bugs from the notebook.

</details>

<details><summary>🔎 What the reference solution finds</summary>

- Catches Bug 1 (sum reduction scales loss to $73.30$ vs $2.29$ mean).
- Catches Bug 3 (LR=5.0 triggers exploding loss and non-finite values).
- Catches Bug 7 (exploding gradient norms $> 1.8 \times 10^4$ across 10 layers, resolved to $6.52$ with Kaiming initialization).
- Catches Bug 8 (negative bias init causes 100% dead ReLUs, resolved to 0% with zero bias initialization).

</details>

### 🧩 Challenge 2 — The Mystery Curve Quiz

> Match each mystery loss curve from the clinic to its underlying root cause.

<details><summary>🔎 Answers to the Mystery Curve Quiz</summary>

1. **Curve A:** Bug 3 — Learning rate 100× too large (loss oscillates and explodes to NaN within 10 steps).
2. **Curve B:** Bug 1 — Loss reduction `'sum'` instead of `'mean'` (initial loss is $\approx 64\times$ higher than $\ln(10) \approx 2.302$).
3. **Curve C:** Bug 2 — Shuffled labels (training loss reaches $0.0$, but validation accuracy never exceeds 10% random chance).
4. **Curve D:** Bug 4 — Missing `model.eval()` with Dropout and BatchNorm (noisy validation curves and 15% accuracy drop).
5. **Curve E:** Bug 8 — Dead ReLUs (loss stuck flat at $\ln(10) \approx 2.302$ with 100% inactive hidden units).
6. **Curve F:** Bug 7 — Exploding gradients from improper initialization gain (gradient norms explode exponentially with depth).
7. **Curve G:** Bug 6 — Data leakage (validation loss tracks training loss perfectly due to contaminated splits).
8. **Curve H:** Bug 5 — Softmax along dimension 0 (probabilities sum to 1 across batch items instead of classes).

</details>

---

## 🎯 Mini-Project — Optimizer Bake-off on a Tiny MLP

### The Brief

You are an AI platform engineer evaluating optimizer defaults for training small character-level language models.
Using `CharMLP` on Tiny Shakespeare, execute a rigorous comparative bake-off across:
- **4 Optimizers:** SGD + Nesterov momentum, Adam, AdamW, and Muon (+ AdamW for embeddings/head).
- **3 Learning Rate Schedules:** Constant, Linear Warmup + Cosine Decay, and Warmup-Stable-Decay (WSD).
- **3 Random Seeds (42, 43, 44):** Initializing weights and controlling batch order across all contenders.

### Deliverables & Requirements

1. **Clean Validation / Test Separation:** Split Tiny Shakespeare into 90% train, 5% validation (for tuning learning rates), and 5% held-out test (for final reporting).
2. **Fair Tuning Protocol:** Tune peak learning rate for each (optimizer, schedule) pair on a 4-point grid using an independent tuning seed (`seed=0`).
3. **Statistical Reporting:** Report mean held-out test loss (nats/char) and wall-clock training time with **95% Student-t confidence intervals**.
4. **Paired Difference Analysis:** Compute paired per-seed differences between the winning optimizer and all competitors to show statistical significance.
5. **Architectural Analysis:** Analyze why float32 Newton–Schulz is preferred on CPU over bfloat16, measuring null-space noise amplification.
6. **Decision Memo:** Write a one-page engineering recommendation justifying the default optimizer for production workloads.

### Reference Implementation

The complete reference solution is implemented in [`solutions/mini_project_reference.py`](solutions/mini_project_reference.py).
Run it with:

```bash
uv run --group deep-learning python 04-gradient-descent/challenges/solutions/mini_project_reference.py
```

### Evaluation Rubric

| Criterion | Poor (0–1 pts) | Satisfactory (2–3 pts) | Excellent (4–5 pts) |
| :--- | :--- | :--- | :--- |
| **Experimental Rigor** | Tuned on the test set; inconsistent seeds across optimizers | Separate validation tuning set; consistent seed pairing | Independent tuning seed; strict test set freeze; paired seed comparisons |
| **Statistical Analysis** | Reports single-run numbers without variance estimates | Reports sample standard deviation or naive bootstrap | Reports 95% Student-t confidence intervals; demonstrates why naive percentile bootstrap fails on small sample sizes ($N=3$) |
| **Hardware & Numerical Understanding** | Treats optimizers as black boxes without profiling | Notes timing differences between AdamW and Muon | Analyzes Newton–Schulz bfloat16 vs float32 CPU execution; explains null space error amplification in low-rank gradients |
| **Engineering Decision Memo** | Vague preference based on final loss alone | Recommends optimizer citing sample efficiency | Actionable recommendation balancing sample efficiency, wall-clock throughput, hyperparameter sensitivity, and memory footprint |
