# 📉 Lesson 03.1: Loss Surfaces, Robust Regression & Gradient Descent

> **Theme:** Scikit-Learn — P2: Supervised Learning


> ⏱️ **Estimated Time:** 25–35 mins | 📊 **Level:** Intermediate | 💰 **Cost:** 100% Free (Runs Locally via `uv`)

## 💡 Why This Matters

In real-world machine learning, subtle mistakes like fitting preprocessors before splitting data or optimizing the wrong decision threshold can silently ruin production accuracy. **Lesson 03.1: Loss Surfaces, Robust Regression & Gradient Descent** gives you an intuitive, mathematical, and leakage-free blueprint using modern **Scikit-Learn 1.9** pipelines that you can trust in production.

## 🛠️ Required Resources & Prerequisites

- **Local Python Environment (100% Free — No Cloud Account Required):**
  - Python `3.11+` and `uv` virtual environment (`workshops/machine-learning/.venv/bin/python`).
  - Core packages pre-configured in `pyproject.toml`: `scikit-learn>=1.9`, `pandas`, `numpy`, `scipy`, and `matplotlib`.
- **Optional Cloud Deployment (Module 08 MLOps Only):**
  - A Google Cloud Project with **Vertex AI** enabled if deploying custom prediction containers.

---

## 🎯 Learning Objectives
1. Formulate and compare the four foundational regression loss functions: **Squared Error ($L_2$)**, **Absolute Error ($L_1$)**, **Huber Loss**, and **Pinball (Quantile) Loss**.
2. Understand why $L_2$ minimizes the **conditional mean** $\mathbb{E}[Y|X]$ while $L_1$ and Pinball losses estimate **conditional quantiles** $Q_\tau(Y|X)$.
3. Implement **Batch and Mini-Batch Gradient Descent** from scratch in NumPy for both smooth ($L_2$, Huber) and subgradient ($L_1$, Pinball) objectives.
4. Benchmark Scikit-Learn's `SGDRegressor`, `HuberRegressor`, and `QuantileRegressor` on outlier-corrupted production telemetry.

---

## 🧠 Mathematical Intuition & Loss Geometry

Every supervised regression model optimizes an empirical risk objective over residuals $r_i = y_i - \hat{y}_i$:

$$\hat{\boldsymbol{\theta}} = \arg\min_{\boldsymbol{\theta}} \frac{1}{N} \sum_{i=1}^{N} \mathcal{L}(y_i, \mathbf{x}_i^T \boldsymbol{\theta}) + \alpha \mathcal{R}(\boldsymbol{\theta})$$

```mermaid
flowchart TD
    R["Residual r = y - y_hat"] --> Q{"Outlier Corruptions?"}
    Q -- "Clean Gaussian Noise" --> L2["L2 Loss (MSE)<br/>L(r) = ½ r²<br/>Gradient: -r (Unbounded)<br/>Estimator: E[Y|X]"]
    Q -- "Heavy-Tailed Outliers" --> H["Huber Loss (ε-threshold)<br/>Quadratic for |r| ≤ ε<br/>Linear for |r| > ε<br/>Bounded Gradient: ±ε"]
    Q -- "Strict Median / Spikes" --> L1["L1 Loss (MAE)<br/>L(r) = |r|<br/>Subgradient: -sign(r)<br/>Estimator: Median(Y|X)"]
    Q -- "Asymmetric Risk / SLAs" --> PB["Pinball Loss (Quantile τ)<br/>L_τ(r) = max(τr, (τ-1)r)<br/>Estimator: τ-th Quantile Q_τ(Y|X)"]
```

### 1. Squared Error ($L_2$ / MSE)
$$\mathcal{L}_{L_2}(r) = \frac{1}{2} r^2, \quad \frac{\partial \mathcal{L}_{L_2}}{\partial \hat{y}} = -r$$
- **Pros**: Strictly convex, infinitely differentiable ($C^\infty$), and possesses a closed-form Normal Equation $\hat{\boldsymbol{\theta}} = (\mathbf{X}^T\mathbf{X})^{-1}\mathbf{X}^T\mathbf{y}$.
- **Cons**: Because the gradient scales linearly with $|r|$, a single $10\sigma$ outlier exerts **$100\times$ the loss** and **$10\times$ the gradient pull** of a typical observation, rotating the entire hyperplane toward the anomaly.

### 2. Absolute Error ($L_1$ / MAE)
$$\mathcal{L}_{L_1}(r) = |r|, \quad \frac{\partial \mathcal{L}_{L_1}}{\partial \hat{y}} = -\text{sign}(r)$$
- **Pros**: Gradient magnitude is capped at $\pm 1$ regardless of how far an outlier lies from the hyperplane. Minimizing $L_1$ yields the **conditional median** $Q_{0.5}(Y|X)$.
- **Cons**: Non-differentiable kink at $r = 0$; constant gradient step size causes oscillation around the minimum without learning rate decay or linear programming (`QuantileRegressor(quantile=0.5)`).

### 3. Huber Loss (Smooth Hybrid)
$$
\mathcal{L}_\epsilon(r) = \begin{cases} \frac{1}{2} r^2 & \text{if } |r| \le \epsilon \cr \epsilon \left(|r| - \frac{1}{2}\epsilon\right) & \text{if } |r| > \epsilon \end{cases}
$$
- Combines **quadratic efficiency** near zero ($|r| \le \epsilon$, smooth gradient $-r$) with **linear outlier resistance** in the tails ($|r| > \epsilon$, clipped gradient $\pm \epsilon$).
- In Scikit-Learn, `HuberRegressor(epsilon=1.35)` simultaneously estimates scale $\sigma$ to achieves **95% asymptotic efficiency** on normal data while resisting gross outliers.

### 4. Pinball Loss (Asymmetric Quantile Regression)
$$
\mathcal{L}_\tau(r) = \max(\tau r, (\tau - 1) r) = \begin{cases} \tau |r| & \text{if } r \ge 0 \text{ (under-prediction)} \cr (1 - \tau) |r| & \text{if } r < 0 \text{ (over-prediction)} \end{cases}
$$
- When $\tau = 0.90$, under-predicting ($y > \hat{y}$) is penalized **$9\times$ more heavily** than over-predicting ($0.90$ vs $0.10$). Fitting `QuantileRegressor` at $\tau \in \lbrace 0.10, 0.50, 0.90\rbrace$ constructs non-parametric **80% prediction intervals** even under heteroscedastic noise.

---

## 🛠️ Scikit-Learn Implementation Patterns

```python
import numpy as np
from sklearn.linear_model import HuberRegressor, QuantileRegressor, SGDRegressor
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

# 1. Stochastic Gradient Descent with Huber loss (requires feature scaling!)
sgd_huber = make_pipeline(
    StandardScaler(),
    SGDRegressor(loss="huber", epsilon=1.35, max_iter=2000, tol=1e-4, random_state=42)
)

# 2. L-BFGS Optimized HuberRegressor with adaptive scale estimation
huber_model = make_pipeline(
    StandardScaler(),
    HuberRegressor(epsilon=1.35, alpha=0.01, max_iter=500)
)

# 3. Linear-Programming QuantileRegressor (HiGHS solver) for P10 / P50 / P90 intervals
q90_model = make_pipeline(
    StandardScaler(),
    QuantileRegressor(quantile=0.90, alpha=0.005, solver="highs")
)
```

---

## ⚠️ Production Pitfalls & Best Practices

1. **Unscaled Features Break `SGDRegressor`**:
   - Gradient descent steps along $\nabla_{\mathbf{w}} \mathcal{L} = -\frac{1}{B}\mathbf{X}_B^T \mathbf{r}$. If feature $x_1 \in [0, 10^5]$ and $x_2 \in [0, 1]$, the loss surface becomes an elongated ravine with huge condition number $\kappa(\mathbf{X}^T\mathbf{X})$. Always wrap `SGDRegressor` inside a `Pipeline` with `StandardScaler` or `RobustScaler`.
2. **Evaluating an $L_1$/Quantile Model with RMSE**:
   - Always align your evaluation metric with the training loss! A median model (`QuantileRegressor(quantile=0.5)`) will beat OLS on **MAE** (`mean_absolute_error`), whereas OLS is mathematically guaranteed to minimize in-sample **MSE** (`mean_squared_error`). Use `mean_pinball_loss(y_true, y_pred, alpha=tau)` when validating quantile models.
3. **Target Outliers vs Leverage Points (Feature Outliers)**:
   - `HuberRegressor` protects against vertical **target outliers** ($y_i$ corrupted), but extreme horizontal **leverage points** ($\mathbf{x}_i$ far from the centroid) can still tilt the fit unless `RobustScaler` or outlier filtering is applied to $\mathbf{X}$.

---

## Official Scikit-Learn Documentation References

> **Theme:** Scikit-Learn — P2: Supervised Learning
### Key Grounded Engineering Notes (Scikit-Learn 1.8 / 1.9)
- **Robust Regression (`HuberRegressor`) & Pinball Loss (`QuantileRegressor`)**: When target noise is heavy-tailed, OLS ($L_2$ loss) has an unbounded influence function. `HuberRegressor` transitions from quadratic ($L_2$) to linear ($L_1$) loss beyond $|r| > \epsilon \cdot \hat{\sigma}$, while `QuantileRegressor` minimizes asymmetric pinball loss to estimate conditional quantiles.

### Official User Guide Links
- [Linear Models: OLS, SGDRegressor, HuberRegressor & QuantileRegressor](https://scikit-learn.org/stable/modules/linear_model.html)
- [Stochastic Gradient Descent](https://scikit-learn.org/stable/modules/sgd.html)

### Primary API Reference Links
- [`sklearn.linear_model.SGDRegressor`](https://scikit-learn.org/stable/modules/generated/sklearn.linear_model.SGDRegressor.html)
- [`sklearn.linear_model.HuberRegressor`](https://scikit-learn.org/stable/modules/generated/sklearn.linear_model.HuberRegressor.html)
- [`sklearn.linear_model.QuantileRegressor`](https://scikit-learn.org/stable/modules/generated/sklearn.linear_model.QuantileRegressor.html)

### Official Scikit-Learn Gallery (`auto_examples`)
- [HuberRegressor vs Ridge on dataset with strong outliers](https://scikit-learn.org/stable/auto_examples/linear_model/plot_huber_vs_ridge.html)
- [Quantile regression](https://scikit-learn.org/stable/auto_examples/linear_model/plot_quantile_regression.html)
