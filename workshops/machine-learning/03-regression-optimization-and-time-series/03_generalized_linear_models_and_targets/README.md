# 📊 Lesson 03.3: Generalized Linear Models (GLMs) & Non-Normal Target Distributions

## 🎯 Learning Objectives
1. Understand why Gaussian OLS fails on **non-negative counts**, **right-skewed monetary severities**, and **zero-inflated revenue/claim targets** (predicting negative values and violating homoscedasticity).
2. Master the **Tweedie Exponential Dispersion Family** ($\text{Var}(Y|X) = \phi \mu^p$) across `PoissonRegressor` ($p=1$), `GammaRegressor` ($p=2$), and `TweedieRegressor` ($1 < p < 2$).
3. Contrast log-link GLMs ($\ln(\mathbb{E}[Y|X]) = \mathbf{x}^T\boldsymbol{\beta}$) with target transformations (`TransformedTargetRegressor(func=np.log1p, inverse_func=np.expm1)`).
4. Quantify and correct **Jensen's Inequality retransformation bias** ($\mathbb{E}[e^Z] > e^{\mathbb{E}[Z]}$) when forecasting total portfolio sums.

---

## 🧠 Mathematical Intuition: Exponential Dispersion & Link Functions

A **Generalized Linear Model (GLM)** generalizes linear regression through three components:
1. **Linear Predictor**: $\eta_i = \mathbf{x}_i^T \boldsymbol{\beta} + \beta_0$
2. **Invertible Link Function $g(\cdot)$**: Connects the conditional mean $\mu_i = \mathbb{E}[Y_i | \mathbf{x}_i]$ to the linear predictor via $g(\mu_i) = \eta_i \iff \mu_i = g^{-1}(\eta_i)$. Using the **log-link** $g(\mu) = \ln(\mu)$ guarantees $\hat{\mu}_i = \exp(\mathbf{x}_i^T\boldsymbol{\beta} + \beta_0) > 0$ for any input!
3. **Variance Function $V(\mu)$**: In the **Tweedie family**, conditional variance scales as a power $p$ of the mean:
   $$\text{Var}(Y_i | \mathbf{x}_i) = \phi \, \mu_i^p$$

```mermaid
flowchart TD
    T["Target Domain & Support of Y"] --> P0{"Tweedie Power p"}
    P0 -- "p = 0 (Y ∈ ℝ)" --> GAUSS["Normal / OLS<br/>Var(Y) = φ (Constant)<br/>Identity Link: μ = Xβ<br/>Minimizes Squared Error"]
    P0 -- "p = 1 (Y ∈ {0, 1, 2, ...})" --> POIS["PoissonRegressor<br/>Var(Y) = φ μ<br/>Log Link: μ = exp(Xβ)<br/>Event / Incident Counts"]
    P0 -- "1 < p < 2 (Y ≥ 0, Point Mass at 0)" --> TWEED["TweedieRegressor(power=1.5)<br/>Compound Poisson-Gamma<br/>Log Link: μ = exp(Xβ)<br/>Zero-Inflated LTV / Insurance Claims"]
    P0 -- "p = 2 (Y > 0 Strictly Positive)" --> GAMMA["GammaRegressor<br/>Var(Y) = φ μ² (Constant CV)<br/>Log Link: μ = exp(Xβ)<br/>Cloud Spend / Claim Severity / Latency"]
```

### GLM Log-Link (`exp(E[Xβ])`) vs `TransformedTargetRegressor` (`exp(E[ln Y])`)
When you transform the target via $Z = \ln(Y)$ and fit OLS (`TransformedTargetRegressor`), your model estimates $\hat{z} = \mathbb{E}[\ln(Y) | X]$. Simply exponentiating $\hat{y} = \exp(\hat{z})$ estimates the **conditional geometric mean (median)**, NOT the arithmetic mean $\mathbb{E}[Y|X]$!
By **Jensen's Inequality**, for any strictly convex function $f(z) = e^z$ with residual variance $\sigma_z^2 > 0$:
$$\mathbb{E}[Y | X] = \mathbb{E}\left[e^{Z} \mid X\right] = e^{\mathbb{E}[Z|X] + \frac{1}{2}\sigma_z^2} > e^{\mathbb{E}[Z|X]}$$
Consequently:
- Naive `TransformedTargetRegressor(func=np.log1p, inverse_func=np.expm1)` **systematically under-predicts the total sum** $\sum \hat{y}_i < \sum y_i$ by a factor of $e^{-\sigma_z^2 / 2}$ unless a **Duan Smearing / Half-Variance correction** is applied.
- By contrast, log-link GLMs (`PoissonRegressor`, `GammaRegressor`, `TweedieRegressor`) directly solve the score equations $\sum_i \frac{y_i - \mu_i}{\mu_i^{p-1}} \mathbf{x}_i = \mathbf{0}$, which guarantees **unbiased calibration of the conditional arithmetic mean** $\mathbb{E}[Y|X]$ without retransformation bias!

---

## 🛠️ Scikit-Learn Implementation Patterns

```python
import numpy as np
from sklearn.compose import TransformedTargetRegressor
from sklearn.linear_model import GammaRegressor, PoissonRegressor, TweedieRegressor
from sklearn.metrics import mean_gamma_deviance, mean_poisson_deviance, mean_tweedie_deviance
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

# 1. Count Regression (e.g., Hourly API Error Counts)
poisson_pipe = make_pipeline(
    StandardScaler(),
    PoissonRegressor(alpha=0.1, max_iter=500)
)

# 2. Strictly Positive Right-Skewed Cost/Duration Regression (Y > 0)
gamma_pipe = make_pipeline(
    StandardScaler(),
    GammaRegressor(alpha=0.1, max_iter=500)
)

# 3. Zero-Inflated Continuous Revenue / Insurance Loss (Y >= 0 with exact 0.0s)
tweedie_pipe = make_pipeline(
    StandardScaler(),
    TweedieRegressor(power=1.5, link="log", alpha=0.1, max_iter=500)
)

# 4. Log-Target Wrapper for Any Scikit-Learn Estimator
log_target_ridge = TransformedTargetRegressor(
    regressor=make_pipeline(StandardScaler(), Ridge(alpha=1.0)),
    func=np.log1p,
    inverse_func=np.expm1,
)
```

---

## ⚠️ Production Pitfalls & Best Practices

1. **Evaluating Skewed Targets with Mean Deviance**:
   - Do not rely solely on $R^2$ or MSE when $Y$ follows a Poisson, Gamma, or Tweedie distribution! Because variance grows as $\mu^p$, a single high-mean enterprise customer dominates MSE. Always evaluate using `mean_poisson_deviance`, `mean_gamma_deviance`, or `mean_tweedie_deviance(y_true, y_pred, power=p)`.
2. **Handling Exposure / Observation Window Length in `PoissonRegressor`**:
   - If customer $i$ was observed for $E_i$ days and generated $C_i$ events, model the **rate** $y_i = C_i / E_i$ and pass `sample_weight=E_i` to `poisson_pipe.fit(X, y_rate, poissonregressor__sample_weight=E)`. This is mathematically identical to adding a log-exposure offset $\ln(E_i)$!
3. **Guard Against `y <= 0` in `GammaRegressor`**:
   - `GammaRegressor` requires **strictly positive targets** ($y_i > 0$). If your target includes exact zeros ($y_i = 0$, such as customer spend where non-buyers spend $\$0.00$), use `TweedieRegressor(power=1.5, link="log")` which natively supports $y_i \ge 0$.
