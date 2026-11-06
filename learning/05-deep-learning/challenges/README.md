# 🧩 Folder 05 challenges — Deep Learning

> Every notebook ends with two 🧩 challenges. Each one asks you to extend a deep learning component you built
> from scratch, to answer a question the notebook left open, or to prove correctness against library baselines with
> exact bit-for-bit or tight numerical parity assertions.
> The folder closes with a 🎯 **Mini-Project: Ship a Small Vision Model** that trains a compact neural network,
> exports it to ONNX, benchmarks CPU inference latency, and publishes a structured Model Card.

**How to work on them**

1. Try each challenge on your own first (about 30–60 minutes each). Every building block you need is in the notebook.
2. Stuck? Open **💡 Hints**. They point you at the right tool without giving the answer away.
3. Then check your work. Each notebook has a runnable reference script in [`solutions/`](solutions/), and the
   **🔎 What the reference solution finds** boxes summarize what each script measures, so you can compare numbers
   without reading its code.
4. Finish with the [🎯 Mini-Project: Ship a Small Vision Model](#-mini-project--ship-a-small-vision-model), and grade yourself with its rubric.

## Overview and how to run the reference solutions

| Notebook | 🧩 Challenge 1 | 🧩 Challenge 2 | Reference solution | Runtime |
| :---: | :--- | :--- | :--- | :---: |
| 01 ⚡ | Numerical gradient verification & PyTorch autograd parity | Empirical parity vs `MLPClassifier` & failure mode inspection | [`01_solutions.py`](solutions/01_solutions.py) | ≈ 5 s |
| 02 ⚡ | 50-step float64 trajectory parity & safetensors round-trip | Cross-framework validation (Keras 3 / Flax) & PyTorch gotchas | [`02_solutions.py`](solutions/02_solutions.py) | ≈ 15 s |
| 03 | From-scratch normalization parity & analytical backward | Deep residual gradient flow & Pre-LN vs Post-LN stability | [`03_solutions.py`](solutions/03_solutions.py) | ≈ 5 s |
| 04 | 2D convolution from scratch (`im2col`/`col2im`) vs `nn.Conv2d` | Transfer learning: frozen linear probe vs fine-tuning sensitivity | [`04_solutions.py`](solutions/04_solutions.py) | ≈ 5 s |
| 05 | Variational Autoencoder (VAE) ELBO & posterior collapse | Reconstruction error vs `IsolationForest` anomaly detection | [`05_solutions.py`](solutions/05_solutions.py) | ≈ 5 s |
| 06 ⚡ | Deterministic checkpoint/resume & TensorBoard logging | Production ONNX export with dynamic batch shapes vs ONNX Runtime | [`06_solutions.py`](solutions/06_solutions.py) | ≈ 5 s |
| 🎯 | Mini-Project: Ship a Small Vision Model (Fashion-MNIST) | | [`mini_project_reference.py`](solutions/mini_project_reference.py) | ≈ 15 s |

```bash
cd learning
# Run any individual solution:
uv run --offline python 05-deep-learning/challenges/solutions/01_solutions.py
# Or verify all solutions at once:
for s in 05-deep-learning/challenges/solutions/*.py; do
    echo "=== Running $s ==="
    PYTHONDONTWRITEBYTECODE=1 FAST_MODE=1 uv run --offline python "$s" || exit 1
done
```

---

## 01 · Perceptrons to MLPs in NumPy

[Open notebook](../01_perceptrons_to_mlps_in_numpy.ipynb) · [Reference solution](solutions/01_solutions.py)

### 🧩 Challenge 1 — Numerical Gradient & PyTorch Autograd Verification

> Derive and implement the matrix backward pass for 2- and 3-layer NumPy MLPs with LeakyReLU ($\alpha = 0.01$)
> and GELU activations along with L2 weight decay ($\frac{\alpha}{n} W$). Verify that your analytical gradients
> match central finite differences with relative error $< 10^{-5}$ and match `torch.autograd` within $\text{atol} \le 10^{-10}$ in float64.

<details>
<summary>💡 Hints</summary>

- Central finite difference for parameter $\theta_i$: $\frac{L(\theta_i + \epsilon) - L(\theta_i - \epsilon)}{2\epsilon}$ with $\epsilon = 10^{-6}$.
- Use relative error $\frac{\Vert\nabla_{\text{num}} - \nabla_{\text{ana}}\Vert}{\Vert\nabla_{\text{num}}\Vert + \Vert\nabla_{\text{ana}}\Vert + 10^{-12}}$.
- When mapping between PyTorch and NumPy, remember that PyTorch `nn.Linear(in_f, out_f)` weights have shape `(out_f, in_f)`, whereas our NumPy convention uses $x W$ with shape `(in_f, out_f)`. Transpose accordingly!
</details>

<details>
<summary>🔎 What the reference solution finds</summary>

- For both 2-layer (`[2, 16, 3]`) and 3-layer (`[2, 16, 8, 3]`) architectures, central finite difference relative errors for all weights and biases are below $5 \times 10^{-9}$.
- Maximum absolute discrepancy between the NumPy manual backward pass and `torch.autograd` across all weight tensors and biases is $< 10^{-16}$, well within the $10^{-10}$ tolerance.
</details>

### 🧩 Challenge 2 — Empirical Parity & Gradient Failure Modes

> Train your NumPy MLP on non-linear datasets (`make_moons` and synthetic spirals) and verify that it matches
> Scikit-Learn's `MLPClassifier` within 5% accuracy. Then diagnose two classic gradient failure modes:
> 1. Sigmoid saturation: demonstrate that extreme inputs ($x = 20.0$) vanish the first-layer gradient by $> 10^{4}\times$ relative to the output layer.
> 2. Zero-initialization symmetry: prove that all hidden neurons receive bit-for-bit identical gradients and remain completely symmetric.

<details>
<summary>💡 Hints</summary>

- Sigmoid derivative is $\sigma(z)(1 - \sigma(z))$. When $|z| \gg 1$, $\sigma(z) \to 0$ or $1$, causing the local derivative to vanish to zero.
- With zero initialization ($W = 0, b = 0$), every neuron in a layer computes $z_j = 0$ and passes identical activation to the next layer. Check `np.std(W_grad, axis=1) == 0`.
</details>

<details>
<summary>🔎 What the reference solution finds</summary>

- On Two-Moons, NumPy MLP achieves 96.25% accuracy vs Scikit-Learn's 98.75%. On Spirals, both achieve $\ge 98.8$% accuracy.
- Under saturated sigmoid inputs, layer 1 gradient norm drops to $4.17 \times 10^{-4}$ while the output layer norm is $7.69$ (vanishing ratio of $5.42 \times 10^{-5} < 10^{-4}$).
- Under zero initialization, the standard deviation of gradients across all hidden neurons in each layer is exactly $0.0$.
</details>

---

## 02 · PyTorch Fundamentals

[Open notebook](../02_pytorch_fundamentals.ipynb) · [Reference solution](solutions/02_solutions.py)

### 🧩 Challenge 1 — 50-Step Float64 Trajectory Parity & Safetensors Round-Trip

> Build an identical 2-layer MLP in both NumPy and PyTorch in float64 with fixed weights and deterministic mini-batches.
> Run 50 SGD optimization steps and verify that the loss trajectories match within $\text{atol} \le 10^{-8}$ at every single step.
> Then save the trained model using HuggingFace `safetensors` and verify bit-for-bit identical logits upon reload.

<details>
<summary>💡 Hints</summary>

- Use `torch.set_default_dtype(torch.float64)` or explicitly declare tensors as `dtype=torch.float64`.
- For safetensors serialization, use `safetensors.torch.save_file(model.state_dict(), path)` and load with `safetensors.torch.load_file(path)`.
</details>

<details>
<summary>🔎 What the reference solution finds</summary>

- Across all 50 optimization steps, the maximum loss discrepancy between NumPy and PyTorch is $2.22 \times 10^{-16}$, demonstrating exact mathematical equivalence.
- The `safetensors` round-trip reload produces bit-for-bit identical logits (max difference $= 0.0$).
</details>

### 🧩 Challenge 2 — Cross-Framework Validation & PyTorch Gotchas

> Demonstrate cross-framework interoperability by exporting PyTorch weights into Keras 3 (running on PyTorch backend)
> and Flax NNX, confirming forward logit parity within $10^{-6}$.
> Then verify three essential PyTorch operational gotchas:
> 1. Float32 vs Float64 dtype mismatch exception using `learnkit.expect_failure`.
> 2. `model.train()` vs `model.eval()` mode behavior with `nn.Dropout`.
> 3. `torch.no_grad()` context preventing computation graph construction (`grad_fn is None`).

<details>
<summary>💡 Hints</summary>

- In Flax NNX, parameter tensors are wrapped in `nnx.Param`.
- `learnkit.expect_failure(RuntimeError, match="must have the same dtype")` verifies that feeding `float64` data into a `float32` model raises cleanly.
</details>

<details>
<summary>🔎 What the reference solution finds</summary>

- Keras 3 and Flax NNX match PyTorch forward logits within $1.19 \times 10^{-7}$ and cross-entropy losses within $2.98 \times 10^{-8}$.
- In training mode, dropout causes stochastic output divergence ($0.567$), whereas in eval mode the model is bit-for-bit deterministic.
</details>

---

## 03 · Initialization, Normalization, and Regularization

[Open notebook](../03_initialization_normalization_regularization.ipynb) · [Reference solution](solutions/03_solutions.py)

### 🧩 Challenge 1 — From-Scratch Normalization Parity & Analytical Backward

> Implement `BatchNorm1d`, `LayerNorm`, and `RMSNorm` entirely from scratch in PyTorch without using high-level
> normalization modules. Write the analytical backward pass for `BatchNorm1d` and `LayerNorm`, and verify that
> forward outputs and backward gradients match PyTorch's native modules within $\text{atol} \le 10^{-6}$.

<details>
<summary>💡 Hints</summary>

- BatchNorm gradient with respect to input $x$:
  $\frac{\partial L}{\partial x} = \frac{\gamma}{\sigma} \left( \frac{\partial L}{\partial \hat{x}} - \frac{1}{m}\sum \frac{\partial L}{\partial \hat{x}} - \frac{\hat{x}}{m}\sum \frac{\partial L}{\partial \hat{x}}\hat{x} \right)$.
- RMSNorm normalizes by root-mean-square: $\text{RMS}(x) = \sqrt{\frac{1}{d}\sum x_i^2 + \epsilon}$.
</details>

<details>
<summary>🔎 What the reference solution finds</summary>

- Analytical backward gradients for input, scale ($\gamma$), and shift ($\beta$) match PyTorch autograd within $2.38 \times 10^{-7}$ for BatchNorm and $1.19 \times 10^{-7}$ for LayerNorm.
- From-scratch RMSNorm matches official reference implementations within $1.19 \times 10^{-7}$.
</details>

### 🧩 Challenge 2 — Deep Residual Gradient Flow & Pre-LN vs Post-LN Stability

> Construct a 20-layer deep network and compare three architectural topologies:
> 1. Plain feedforward (no skip connections).
> 2. Post-LayerNorm residual network ($x_{l+1} = \text{LN}(x_l + F(x_l))$).
> 3. Pre-RMSNorm residual network ($x_{l+1} = x_l + F(\text{RMSNorm}(x_l))$).
> Compute the gradient norm ratio $\frac{\Vert\nabla W_1\Vert}{\Vert\nabla W_{20}\Vert}$ and demonstrate that Pre-RMSNorm maintains healthy gradient flow.

<details>
<summary>💡 Hints</summary>

- In plain deep networks without residual connections, gradients vanish exponentially with depth.
- In Pre-LN / Pre-RMSNorm architectures, the skip connection provides an unobstructed gradient highway directly from output to input.
</details>

<details>
<summary>🔎 What the reference solution finds</summary>

- Plain 20-layer network exhibits catastrophic gradient vanishing: $\frac{\Vert\nabla W_1\Vert}{\Vert\nabla W_{20}\Vert} = 1.34 \times 10^{-6}$.
- Post-LN experiences gradient attenuation in early layers (ratio $= 0.088$).
- Pre-RMSNorm maintains a healthy gradient norm ratio of $0.468$, preserving signal across all 20 layers.
</details>

---

## 04 · CNNs and Transfer Learning

[Open notebook](../04_cnns_and_transfer_learning.ipynb) · [Reference solution](solutions/04_solutions.py)

### 🧩 Challenge 1 — 2D Convolution from Scratch (`im2col`/`col2im`) vs `nn.Conv2d`

> Implement 2D convolution forward and backward passes using the vectorized `im2col` and `col2im` GEMM formulation
> in float64. Verify that forward activations, weight gradients, and input gradients match `torch.nn.functional.conv2d`
> and PyTorch autograd within $\text{atol} \le 10^{-10}$.

<details>
<summary>💡 Hints</summary>

- `im2col` extracts all sliding input patches of size $(C_{\text{in}}, K_h, K_w)$ into columns of shape $(C_{\text{in}} K_h K_w, H_{\text{out}} W_{\text{out}})$.
- Convolution forward pass reduces to a single matrix multiplication: $Y_{\text{col}} = W_{\text{row}} X_{\text{col}} + b$.
- The backward pass with respect to input unrolls via `col2im` by accumulating overlapping gradient patches.
</details>

<details>
<summary>🔎 What the reference solution finds</summary>

- Forward activations match `F.conv2d` to within $1.42 \times 10^{-14}$.
- Weight gradients, bias gradients, and input gradients match PyTorch autograd within $1.42 \times 10^{-14}$ (bias gradient matches with $0.0$ error).
</details>

### 🧩 Challenge 2 — Transfer Learning: Frozen Linear Probe vs Fine-Tuning Sensitivity

> Using a pretrained MobileNetV3-Small backbone on a two-class vision subset (Hymenoptera: Ants vs Bees):
> 1. Train a frozen-feature linear probe and verify validation accuracy $\ge 80$%.
> 2. Compare feature representation drift when fine-tuning with a calibrated learning rate ($\text{lr} = 10^{-4}$) versus a reckless learning rate ($\text{lr} = 2.0$).
> Measure the cosine similarity of backbone feature representations before and after fine-tuning.

<details>
<summary>💡 Hints</summary>

- Freeze backbone parameters via `for p in backbone.parameters(): p.requires_grad = False`.
- Cosine similarity between initial and fine-tuned feature vectors indicates how severely representation geometry was disrupted.
</details>

<details>
<summary>🔎 What the reference solution finds</summary>

- Frozen linear probe achieves 100% validation accuracy on the subset.
- Calibrated fine-tuning preserves feature representations with cosine similarity of $0.660$.
- Reckless fine-tuning causes catastrophic forgetting, collapsing feature cosine similarity down to $0.138$.
</details>

---

## 05 · Autoencoders and Representation Learning

[Open notebook](../05_autoencoders_and_representation_learning.ipynb) · [Reference solution](solutions/05_solutions.py)

### 🧩 Challenge 1 — Variational Autoencoder (VAE) ELBO & Posterior Collapse

> Implement a VAE on Fashion-MNIST with closed-form Gaussian KL divergence:
> $D_{\text{KL}} = -\frac{1}{2}\sum (1 + \log \sigma^2 - \mu^2 - \sigma^2)$.
> Verify that the closed-form calculation matches `torch.distributions.kl_divergence` within $10^{-6}$.
> Train the VAE to demonstrate ELBO improvement, and show that setting $\beta = 50.0$ forces posterior collapse ($D_{\text{KL}} \to 0$).

<details>
<summary>💡 Hints</summary>

- Reparameterization trick: $z = \mu + \sigma \odot \epsilon$ where $\epsilon \sim \mathcal{N}(0, I)$.
- In `Beta-VAE`, the loss is $\mathcal{L} = \text{ReconstructionLoss} + \beta D_{\text{KL}}$. An excessively high $\beta$ penalizes any deviation from the prior, zeroing out latent capacity.
</details>

<details>
<summary>🔎 What the reference solution finds</summary>

- Closed-form Gaussian KL matches `torch.distributions.kl_divergence` within $4.76 \times 10^{-7}$ in float64.
- Standard VAE validation ELBO improves steadily from $0.775$ to $0.666$.
- Setting $\beta = 50.0$ forces posterior collapse, suppressing mean KL divergence to $0.0185$ ($< 0.05$).
</details>

### 🧩 Challenge 2 — Reconstruction Error vs `IsolationForest` Anomaly Detection

> Train a standard convolutional autoencoder exclusively on normal classes (T-shirts, Trousers, Pullovers, Dresses)
> and hold out an anomalous class (Ankle Boots).
> Compute per-sample reconstruction Mean Squared Error (MSE) and evaluate anomaly detection ROC-AUC against
> a tabular Scikit-Learn `IsolationForest` baseline. Both methods must achieve $\text{ROC-AUC} \ge 0.70$.

<details>
<summary>💡 Hints</summary>

- Reconstruction error is $\text{MSE}(x, \hat{x}) = \frac{1}{D}\sum (x_i - \hat{x}_i)^2$. Anomalous out-of-distribution inputs yield significantly higher reconstruction error.
- Use `sklearn.metrics.roc_auc_score(y_true, scores)`.
</details>

<details>
<summary>🔎 What the reference solution finds</summary>

- Autoencoder reconstruction error achieves an anomaly detection ROC-AUC of $0.8445$.
- Scikit-Learn `IsolationForest` achieves an ROC-AUC of $0.8782$, confirming both models comfortably exceed the $0.70$ threshold.
</details>

---

## 06 · Training Loop Engineering, Checkpoints, and ONNX Export

[Open notebook](../06_training_loop_engineering_and_export.ipynb) · [Reference solution](solutions/06_solutions.py)

### 🧩 Challenge 1 — Deterministic Checkpoint/Resume & TensorBoard Logging

> Train a compact CNN for 30 steps with a step learning rate scheduler and TensorBoard logging.
> Save a complete checkpoint at step 10 (`state_dict` via `safetensors`, optimizer, scheduler, and RNG state via `torch.save`).
> Resume training in a fresh model instance from step 10 and verify that all 20 subsequent batch losses match the
> uninterrupted training run within $\text{atol} \le 10^{-6}$. Then verify all 30 scalar events using TensorBoard's `EventAccumulator`.

<details>
<summary>💡 Hints</summary>

- Deterministic resume requires restoring: model weights, optimizer state, LR scheduler state, and PyTorch RNG state (`torch.get_rng_state()` / `torch.set_rng_state()`).
- Always load extra state with `torch.load(path, weights_only=True)` to prevent arbitrary code execution.
- Use `EventAccumulator(str(log_dir)).Reload()` and inspect `.Scalars('loss/train')`.
</details>

<details>
<summary>🔎 What the reference solution finds</summary>

- Maximum loss discrepancy across all 20 post-resume steps is $0.00 \times 10^0$ (exact bit-for-bit floating-point match).
- TensorBoard `EventAccumulator` confirms exactly 30 logged scalar events corresponding to steps 0 through 29.
</details>

### 🧩 Challenge 2 — Production ONNX Export with Dynamic Shapes vs ONNX Runtime

> Demonstrate the danger of fixed-batch ONNX exports by verifying that exporting with a static shape rejects
> batch-size-8 inference in ONNX Runtime with an `InvalidArgument` exception.
> Then export with dynamic batch dimensions using `torch.onnx.export(..., dynamic_shapes={'x': {0: torch.export.Dim('batch')}})`
> and verify numerical logit parity against PyTorch within $\text{atol} \le 10^{-4}$ across batch sizes 1, 8, and 32.

<details>
<summary>💡 Hints</summary>

- Use `learnkit.expect_failure(ort.capi.onnxruntime_pybind11_state.InvalidArgument)` to catch fixed dimension rejections.
- In modern PyTorch 2.x, use `torch.export.Dim("batch", min=1, max=128)` to declare dynamic batch dimensions.
- Use `ort.InferenceSession(path, providers=['CPUExecutionProvider'])` to run inference.
</details>

<details>
<summary>🔎 What the reference solution finds</summary>

- Fixed-batch export raises `InvalidArgument: Got invalid dimensions for input: x index: 0 Got: 8 Expected: 1`.
- Dynamic ONNX export matches PyTorch logits across all batch sizes within $5.96 \times 10^{-8}$ (well within the $10^{-4}$ tolerance).
</details>

---

## 🎯 Mini-Project — Ship a Small Vision Model

[Reference solution](solutions/mini_project_reference.py)

In this capstone mini-project, you package, train, export, benchmark, and document a complete computer vision model
ready for production deployment.

### Deliverables

1. **`FashionCNN` Training Pipeline:** Train a compact CNN (conv layers, BatchNorm, adaptive pooling, linear classifier) on Fashion-MNIST with Adam and CosineAnnealingLR. Save weights using `safetensors`.
2. **Dynamic ONNX Export:** Export to ONNX with dynamic batch dimensions and verify that test logits match PyTorch within $\text{atol} \le 10^{-4}$ and predictions are bit-for-bit identical.
3. **CPU Latency Benchmarking:** Benchmark ONNX Runtime inference latency on CPU across batch sizes 1, 8, and 32. Measure mean, p50, and p95 latency across 100 warm iterations.
4. **Generalization Metrics with Confidence Intervals:** Report Test Accuracy and Macro F1 score accompanied by 95% bootstrap confidence intervals (1,000 bootstrap resamples).
5. **Production Model Card (`MODEL_CARD.md`):** Publish a structured production Model Card documenting model details, intended use, architecture summary, benchmarked latency, quantitative evaluation, and known operational limitations.
6. **Diagnostic Artifact Plot:** Generate and save a 4-panel diagnostic figure (`mini_project_vision_ship.png`) visualizing training/validation curves, confusion matrix, CPU latency scaling, and prediction confidence distributions.

### Grading Rubric

| Level | Criteria |
| :--- | :--- |
| **0 — Incomplete** | Model fails to achieve 75% test accuracy, ONNX export fails or lacks dynamic shapes, or no latency benchmarking is conducted. |
| **1 — Basic** | Model trains and exports to ONNX with dynamic batch dimensions. Parity is checked only on a single batch size; latency is reported without percentiles; Model Card is missing or a bare stub. |
| **2 — Proficient** | Complete end-to-end pipeline. Numerical parity ($\text{atol} \le 10^{-4}$) and prediction identity verified across test set. ONNX Runtime CPU latency reported with p50 and p95 across batch sizes 1, 8, and 32. Bootstrap 95% confidence intervals reported for accuracy and Macro F1. Structured Model Card published. |
| **3 — Exemplary** | All Proficient criteria met. 4-panel diagnostic visualization generated and saved. Detailed breakdown of hardware execution providers, memory footprints, failure mode analysis (e.g. confusion between Shirts and T-shirts), and concrete operational deployment guidelines in the Model Card. |
