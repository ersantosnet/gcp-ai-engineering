# ⚖️ Lesson 03.2: Bias-Variance Trade-Off & Regularized Regression

> **Theme:** Scikit-Learn — P2


> ⏱️ **Estimated Time:** 25–35 mins | 📊 **Level:** Intermediate | 💰 **Cost:** 100% Free (Runs Locally via `uv`)

## 💡 Why This Matters

In real-world machine learning, subtle mistakes like fitting preprocessors before splitting data or optimizing the wrong decision threshold can silently ruin production accuracy. **Lesson 03.2: Bias-Variance Trade-Off & Regularized Regression** gives you an intuitive, mathematical, and leakage-free blueprint using modern **Scikit-Learn 1.9** pipelines that you can trust in production.

## 🛠️ Required Resources & Prerequisites

- **Local Python Environment (100% Free — No Cloud Account Required):**
  - Python `3.11+` and `uv` virtual environment (`workshops/machine-learning/.venv/bin/python`).
  - Core packages pre-configured in `pyproject.toml`: `scikit-learn>=1.9`, `pandas`, `numpy`, `scipy`, and `matplotlib`.
- **Optional Cloud Deployment (Module 08 MLOps Only):**
  - A Google Cloud Project with **Vertex AI** enabled if deploying custom prediction containers.

---

## 🎯 Learning Objectives
1. Decompose expected out-of-sample generalization error into **Squared Bias**, **Variance**, and **Irreducible Noise** ($\sigma_\epsilon^2$).
2. Understand how **multicollinearity** inflates the condition number $\kappa(\mathbf{X}^T\mathbf{X})$ and causes ordinary least squares coefficients to explode in variance.
3. Compare **$L_2$ Tikhonov Regularization (`Ridge`)**, **$L_1$ Sparse Soft-Thresholding (`Lasso`)**, and combined **`ElasticNetCV`**.
4. Diagnose underfitting vs overfitting empirically using Scikit-Learn's **`LearningCurveDisplay`** and **`ValidationCurveDisplay`**.

---

## 🧠 Mathematical Intuition: Bias-Variance & Spectral Shrinkage

For any point $\mathbf{x}_0$ with true target $Y = f(\mathbf{x}_0) + \epsilon$ (where $\mathbb{E}[\epsilon]=0, \text{Var}(\epsilon)=\sigma_\epsilon^2$), the expected squared prediction error across training realizations $\mathcal{D}$ decomposes as:

$$\mathbb{E}_{\mathcal{D}, \epsilon}\left[(Y - \hat{f}_{\mathcal{D}}(\mathbf{x}_0))^2\right] = \underbrace{\left(\mathbb{E}_{\mathcal{D}}[\hat{f}_{\mathcal{D}}(\mathbf{x}_0)] - f(\mathbf{x}_0)\right)^2}_{\text{Bias}^2 \text{ (Underfitting / Model Rigidity)}} + \underbrace{\mathbb{E}_{\mathcal{D}}\left[\left(\hat{f}_{\mathcal{D}}(\mathbf{x}_0) - \mathbb{E}_{\mathcal{D}}[\hat{f}_{\mathcal{D}}(\mathbf{x}_0)]\right)^2\right]}_{\text{Variance (Overfitting / Sensitivity to }\mathcal{D}\text{)}} + \underbrace{\sigma_\epsilon^2}_{\text{Irreducible Noise}}$$

```mermaid
flowchart TD
    OLS["Unregularized OLS: w_hat = (X^T X)^(-1) X^T y<br/>Zero Bias (if linear), High Variance under Collinearity"] --> REG{"Regularization Penalty R(w)"}
    REG -- "L2 Penalty: α ||w||₂²" --> RIDGE["Ridge Regression<br/>w_ridge = (X^T X + αI)^(-1) X^T y<br/>Shrinks correlated weights together<br/>Never zeroes out features"]
    REG -- "L1 Penalty: α ||w||₁" --> LASSO["Lasso Regression<br/>Soft-Thresholding S_α(z)<br/>Diamond constraint corners on axes<br/>Produces exact 0s (Feature Selection)"]
    REG -- "Hybrid: α ρ ||w||₁ + ½ α(1-ρ) ||w||₂²" --> ENET["ElasticNet / ElasticNetCV<br/>Groups correlated features (L2)<br/>while pruning pure noise features (L1)"]
```

### 1. Why Collinearity Breaks OLS (`Ridge` to the Rescue)
Via Singular Value Decomposition $\mathbf{X} = \mathbf{U}\boldsymbol{\Sigma}\mathbf{V}^T$ with singular values $\sigma_1 \ge \sigma_2 \ge \dots \ge \sigma_d$:
- **OLS Estimator**: $\hat{\mathbf{w}}_{\text{OLS}} = \sum_{j=1}^{d} \frac{\mathbf{u}_j^T \mathbf{y}}{\sigma_j} \mathbf{v}_j$ with covariance $\text{Cov}(\hat{\mathbf{w}}_{\text{OLS}}) = \sigma_\epsilon^2 (\mathbf{X}^T\mathbf{X})^{-1} = \sigma_\epsilon^2 \sum_{j=1}^{d} \frac{1}{\sigma_j^2}\mathbf{v}_j\mathbf{v}_j^T$.
- When two features are nearly collinear, $\sigma_d \to 0$ and $\frac{1}{\sigma_d^2} \to \infty$, causing massive oscillating positive/negative weights that cancel in-sample but fail out-of-sample.
- **Ridge ($L_2$) Estimator**: Adds $\alpha \mathbf{I}$ to $\mathbf{X}^T\mathbf{X}$, multiplying each singular component by the shrinkage factor $\frac{\sigma_j^2}{\sigma_j^2 + \alpha}$:
  $$\hat{\mathbf{w}}_{\text{Ridge}} = (\mathbf{X}^T\mathbf{X} + \alpha \mathbf{I})^{-1}\mathbf{X}^T\mathbf{y} = \sum_{j=1}^{d} \frac{\sigma_j}{\sigma_j^2 + \alpha} (\mathbf{u}_j^T \mathbf{y}) \mathbf{v}_j$$
  Directions with tiny singular values ($\sigma_j^2 \ll \alpha$) are aggressively damped toward zero!

### 2. Why `Lasso` ($L_1$) Produces Exact Zeros
In orthonormal coordinates, coordinate descent updates each weight $w_j$ via the **Soft-Thresholding Operator**:
$$\hat{w}_j^{\text{Lasso}} = \mathcal{S}_\alpha(\hat{w}_j^{\text{OLS}}) = \text{sign}(\hat{w}_j^{\text{OLS}}) \cdot \max\left(0, |\hat{w}_j^{\text{OLS}}| - \alpha\right)$$
Any feature whose unregularized correlation magnitude $|\hat{w}_j^{\text{OLS}}|$ falls below $\alpha$ is set to **exact `0.0`**.

### 3. `ElasticNetCV`: Best of Both Worlds
When a group of $k$ features are highly correlated (e.g., `cpu_load_1m`, `cpu_load_5m`), `Lasso` arbitrarily picks one feature at random and zeroes the rest. `ElasticNet` combines $L_1$ (`l1_ratio` = $\rho$) and $L_2$ ($1-\rho$) penalties so correlated predictors share weight smoothly while irrelevant noise predictors are zeroed out.

---

## 🛠️ Scikit-Learn Implementation Patterns

```python
import numpy as np
from sklearn.linear_model import ElasticNetCV, LassoCV, RidgeCV
from sklearn.model_selection import LearningCurveDisplay, ValidationCurveDisplay
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

# 1. Built-in Leave-One-Out / K-Fold Cross-Validated Regularized Estimators
ridge_pipe = make_pipeline(
    StandardScaler(),
    RidgeCV(alphas=np.logspace(-3, 3, 50), scoring="neg_root_mean_squared_error")
)

lasso_pipe = make_pipeline(
    StandardScaler(),
    LassoCV(alphas=np.logspace(-3, 1, 50), cv=5, max_iter=5000, random_state=42)
)

enet_pipe = make_pipeline(
    StandardScaler(),
    ElasticNetCV(
        l1_ratio=[0.1, 0.5, 0.7, 0.9, 0.95, 0.99],
        alphas=np.logspace(-3, 1, 40),
        cv=5,
        max_iter=5000,
        random_state=42,
    )
)
```

---

## ⚠️ Production Pitfalls & Best Practices

1. **Never Penalty-Shrink Unstandardized Features**:
   - Regularization penalties ($\alpha \sum w_j^2$ or $\alpha \sum |w_j|$) are **not scale-invariant**. If feature $A$ is measured in dollars and feature $B$ in millions of dollars, $w_B$ is $10^6\times$ larger than $w_A$, so `Ridge`/`Lasso` will crush $w_B$ first purely due to units. Always precede `Ridge`, `Lasso`, and `ElasticNet` with `StandardScaler()`.
2. **Reading `LearningCurveDisplay`**:
   - **High Bias (Underfitting)**: Both training score and validation score plateau quickly at a poor level with a narrow gap. Adding more training rows will **not** help; you must increase model capacity (e.g., polynomial/spline interactions or non-linear estimators).
   - **High Variance (Overfitting)**: Training score is near-perfect while validation score lags behind with a wide gap. Increasing regularization $\alpha$, pruning noisy features (`Lasso`/`ElasticNet`), or collecting more training samples closes the gap.

---

## Official Scikit-Learn Documentation References

> **Grounded Theme Source Partition**: Scikit-Learn — P2 (`e0e1812b-...`) & P4 (`cfcd4add-...`)

### Key Grounded Engineering Notes (Scikit-Learn 1.8 / 1.9)
- **Built-In Generalized Cross-Validation (`RidgeCV`) vs Coordinate Descent (`ElasticNetCV`)**: `RidgeCV(scoring=None)` uses analytical Leave-One-Out (LOO) Generalized Cross-Validation in a single matrix decomposition pass, making $\alpha$ tuning nearly as fast as fitting a single Ridge model.

### Official User Guide Links
- [Ridge regression, Lasso, and Elastic-Net](https://scikit-learn.org/stable/modules/linear_model.html#ridge-regression-and-classification)
- [Validation curves and Learning curves](https://scikit-learn.org/stable/modules/learning_curve.html)

### Primary API Reference Links
- [`sklearn.linear_model.RidgeCV`](https://scikit-learn.org/stable/modules/generated/sklearn.linear_model.RidgeCV.html)
- [`sklearn.linear_model.LassoCV`](https://scikit-learn.org/stable/modules/generated/sklearn.linear_model.LassoCV.html)
- [`sklearn.linear_model.ElasticNetCV`](https://scikit-learn.org/stable/modules/generated/sklearn.linear_model.ElasticNetCV.html)
- [`sklearn.model_selection.LearningCurveDisplay`](https://scikit-learn.org/stable/modules/generated/sklearn.model_selection.LearningCurveDisplay.html)
- [`sklearn.model_selection.ValidationCurveDisplay`](https://scikit-learn.org/stable/modules/generated/sklearn.model_selection.ValidationCurveDisplay.html)

### Official Scikit-Learn Gallery (`auto_examples`)
- [Lasso and Elastic Net for Sparse Signals](https://scikit-learn.org/stable/auto_examples/linear_model/plot_lasso_and_elasticnet.html)
- [Plotting Learning Curves and Checking Models' Scalability](https://scikit-learn.org/stable/auto_examples/model_selection/plot_learning_curve.html)
