# 🧠 Lesson 04.5: Neural Networks & Multi-Layer Perceptrons (`MLPClassifier`, `MLPRegressor`)

> **Theme:** Scikit-Learn — P2: Supervised Learning


> ⏱️ **Estimated Time:** 25–35 mins | 📊 **Level:** Intermediate | 💰 **Cost:** 100% Free (Runs Locally via `uv`)

## 💡 Why This Matters

In real-world machine learning, subtle mistakes like fitting preprocessors before splitting data or optimizing the wrong decision threshold can silently ruin production accuracy. **Lesson 04.5: Neural Networks & Multi-Layer Perceptrons (`MLPClassifier`, `MLPRegressor`)** gives you an intuitive, mathematical, and leakage-free blueprint using modern **Scikit-Learn 1.9** pipelines that you can trust in production.

## 🎯 Learning Objectives

By completing **Lesson 04.5: Neural Networks & Multi-Layer Perceptrons (`MLPClassifier`, `MLPRegressor`)**, you will be able to:
1. **Understand the Core Architecture:** Explain the intuition, execution model, and real-world use cases behind **Lesson 04.5: Neural Networks & Multi-Layer Perceptrons (`MLPClassifier`, `MLPRegressor`)**.
2. **Write Production-Grade Code:** Implement and run the complete working examples (`demo.py` / `demo.ipynb`) following best-practice guardrails.
3. **Diagnose & Optimize Performance:** Avoid common anti-patterns (such as data leakage, memory bottlenecks, or uncalibrated outputs) and validate results on held-out exercises.

## 🛠️ Required Resources & Prerequisites

- **Local Python Environment (100% Free — No Cloud Account Required):**
  - Python `3.11+` and `uv` virtual environment (`workshops/machine-learning/.venv/bin/python`).
  - Core packages pre-configured in `pyproject.toml`: `scikit-learn>=1.9`, `pandas`, `numpy`, `scipy`, and `matplotlib`.
- **Optional Cloud Deployment (Module 08 MLOps Only):**
  - A Google Cloud Project with **Vertex AI** enabled if deploying custom prediction containers.

---

## 1. Theoretical Foundations: Universal Approximation & Backpropagation

A linear model ($\hat{y} = \sigma(W x + b)$) can only partition $\mathbb{R}^p$ with a single flat hyperplane, famously failing on non-linear parity problems like **XOR**. A **Multi-Layer Perceptron (`MLPClassifier`, `MLPRegressor`)** stacks $L$ hidden affine transformations interleaved with non-linear element-wise activation functions $g(\cdot)$:

$$h^{(1)} = g\big(W^{(1)} x + b^{(1)}\big), \qquad h^{(2)} = g\big(W^{(2)} h^{(1)} + b^{(2)}\big), \qquad \hat{y} = f_{\text{out}}\big(W^{(L)} h^{(L-1)} + b^{(L)}\big)$$

### Why Non-Linear Activations (`activation="relu"`) Are Essential
If $g(z)$ were linear ($g(z) = z$), then $W^{(2)}(W^{(1)} x + b^{(1)}) + b^{(2)} = (W^{(2)} W^{(1)}) x + \tilde{b}$—a 100-layer linear network mathematically collapses into a **single-layer linear model**!
1. **Rectified Linear Unit (`activation="relu"`, Default)**: $g(z) = \max(0, z)$. Its derivative is simply $\mathbb{I}(z > 0) \in \lbrace 0, 1\rbrace$, preventing the **vanishing gradient problem** that plagues deep `logistic` ($\sigma'(z) \le 0.25$) and `tanh` networks.
2. **Output Layer Activations**:
   * Binary Classification: Logistic Sigmoid $\sigma(z) = \frac{1}{1 + e^{-z}}$.
   * Multiclass Classification: Softmax $\text{Softmax}(z)_k = \frac{e^{z_k}}{\sum_j e^{z_j}}$.
   * Regression (`MLPRegressor`): Identity $f_{\text{out}}(z) = z$.

---

## 2. Solvers (`adam` vs. `lbfgs` vs. `sgd`), $L_2$ Regularization (`alpha`) & Early Stopping

Scikit-Learn's `MLPClassifier` and `MLPRegressor` minimize Cross-Entropy or Squared Error plus an **$L_2$ Frobenius Weight Decay penalty** controlled by `alpha`:

$$\mathcal{L}_{\text{MLP}}(\Theta) = \frac{1}{N} \sum_{i=1}^N \ell(y_i, \hat{y}_i) + \frac{\alpha}{2 N} \sum_{l=1}^L \Vert W^{(l)}\Vert_F^2$$

### Choosing the Right Optimizer (`solver`)
* **`solver="adam"` (Adaptive Moment Estimation, Default)**: Tracks exponentially decaying first moments (momentum $m_t$) and second moments (per-parameter variance $v_t$) over mini-batches (`batch_size=200`). Best for medium-to-large datasets ($N \ge 2,000$).
* **`solver="lbfgs"` (Quasi-Newton Limited-Memory BFGS)**: Approximates the inverse Hessian matrix across the full batch. Converges **faster and to lower loss** than `adam` on **small tabular datasets ($N < 1,500$)**, though it does not support `early_stopping=True` or mini-batch `partial_fit`.
* **`early_stopping=True`**: Automatically carves out `validation_fraction=0.1` of training data, monitors out-of-sample `validation_scores_` after every epoch, and restores `best_loss_` weights when validation performance stops improving for `n_iter_no_change=10` epochs.

```mermaid
flowchart LR
    INPUT["Raw Tabular Features X"] --> SCALE["StandardScaler()<br/>(Zero Mean, Unit Variance<br/>Critical for Weight Gradients!)"]
    SCALE --> H1["Hidden Layer 1 (64 Units)<br/>h1 = ReLU(W1 * x + b1)"]
    H1 --> H2["Hidden Layer 2 (32 Units)<br/>h2 = ReLU(W2 * h1 + b2)"]
    H2 --> OUT["Output Layer<br/>Softmax / Sigmoid / Linear"]
    OUT --> LOSS["Cross-Entropy + (alpha / 2N) * ||W||_F^2<br/>Backpropagation via Adam + Early Stopping"]
```

---

## 3. Scikit-Learn Implementation Patterns

```python
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.neural_network import MLPClassifier, MLPRegressor

# Production MLP Pipeline with StandardScaler, ReLU, Weight Decay (alpha), and Early Stopping
mlp_clf = make_pipeline(
    StandardScaler(),
    MLPClassifier(
        hidden_layer_sizes=(64, 32),
        activation="relu",
        solver="adam",
        alpha=1e-2,              # L2 weight decay regularization
        learning_rate_init=1e-3,
        max_iter=300,
        early_stopping=True,     # Automatically halts training before overfitting
        validation_fraction=0.15,
        n_iter_no_change=12,
        random_state=42,
    ),
)
```

---

## 4. Production Pitfalls & Engineering Best Practices

1. **Pitfall: Training `MLPClassifier` on Unscaled Features**:
   * Because backpropagation gradients with respect to $W^{(1)}_{ij}$ are proportional to input magnitude $x_j$ ($\frac{\partial \mathcal{L}}{\partial W^{(1)}_{ij}} = \delta_i^{(1)} x_j$), unscaled features with values in `[1000, 50000]` saturate hidden units immediately and cause exploding/oscillating Adam steps. **Never fit an MLP without `StandardScaler` or `MinMaxScaler`!**
2. **Pitfall: Using Default `alpha=0.0001` Without `early_stopping=True` on Noisy Tabular Data**:
   * An over-parameterized `(100,)` MLP easily memorizes tabular noise. Increase `alpha` (`0.01` to `0.5`) and enable `early_stopping=True` so training halts at peak validation generalization.

---

## Official Scikit-Learn Documentation References

> **Theme:** Scikit-Learn — P2: Supervised Learning
### Key Grounded Engineering Notes (Scikit-Learn 1.8 / 1.9)
- **Why `StandardScaler` & `early_stopping=True` are Critical for `MLPClassifier`**: Unscaled features saturate sigmoid/tanh activations or destabilize Adam step sizes across layers, while `early_stopping=True` reserves `validation_fraction=0.1` to restore `best_loss_` weights before overfitting.

### Official User Guide Links
- [Neural network models (supervised) — Multi-layer Perceptron](https://scikit-learn.org/stable/modules/neural_networks_supervised.html)

### Primary API Reference Links
- [`sklearn.neural_network.MLPClassifier`](https://scikit-learn.org/stable/modules/generated/sklearn.neural_network.MLPClassifier.html)
- [`sklearn.neural_network.MLPRegressor`](https://scikit-learn.org/stable/modules/generated/sklearn.neural_network.MLPRegressor.html)

### Official Scikit-Learn Gallery (`auto_examples`)
- [Varying regularization in Multi-layer Perceptron](https://scikit-learn.org/stable/auto_examples/neural_networks/plot_mlp_alpha.html)
- [Compare Stochastic learning strategies for MLPClassifier](https://scikit-learn.org/stable/auto_examples/neural_networks/plot_mlp_training_curves.html)
