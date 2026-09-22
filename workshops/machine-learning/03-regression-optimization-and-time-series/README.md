# 📈 Module 03: Regression, Optimization & Classical Time Series


> ⏱️ **Estimated Time:** 25–35 mins | 📊 **Level:** Intermediate | 💰 **Cost:** 100% Free (Runs Locally via `uv`)

## 💡 Why This Matters

In real-world machine learning, subtle mistakes like fitting preprocessors before splitting data or optimizing the wrong decision threshold can silently ruin production accuracy. **Module 03: Regression, Optimization & Classical Time Series** gives you an intuitive, mathematical, and leakage-free blueprint using modern **Scikit-Learn 1.9** pipelines that you can trust in production.

## 🎯 Learning Objectives

By completing **Module 03: Regression, Optimization & Classical Time Series**, you will be able to:
1. **Understand the Core Architecture:** Explain the intuition, execution model, and real-world use cases behind **Module 03: Regression, Optimization & Classical Time Series**.
2. **Write Production-Grade Code:** Implement and run the complete working examples (`demo.py` / `demo.ipynb`) following best-practice guardrails.
3. **Diagnose & Optimize Performance:** Avoid common anti-patterns (such as data leakage, memory bottlenecks, or uncalibrated outputs) and validate results on held-out exercises.

## 🛠️ Required Resources & Prerequisites

- **Local Python Environment (100% Free — No Cloud Account Required):**
  - Python `3.11+` and `uv` virtual environment (`workshops/machine-learning/.venv/bin/python`).
  - Core packages pre-configured in `pyproject.toml`: `scikit-learn>=1.9`, `pandas`, `numpy`, `scipy`, and `matplotlib`.
- **Optional Cloud Deployment (Module 08 MLOps Only):**
  - A Google Cloud Project with **Vertex AI** enabled if deploying custom prediction containers.

---

Welcome to **Module 03** of the Scikit-Learn Mastery Workshop! While ordinary least squares (OLS) linear regression is often the first algorithm taught in introductory courses, real-world tabular regression rarely satisfies Gauss-Markov assumptions. Production targets suffer from **extreme outliers**, **high-dimensional multicollinearity**, **strictly positive or zero-inflated skewness**, and **temporal autocorrelation**.

In this module, you will master the mathematical and algorithmic machinery required to build resilient, well-regularized, and statistically sound regression and forecasting pipelines in Scikit-Learn.

---

## 🗺️ Module Architecture & Learning Progression

```mermaid
flowchart LR
    subgraph L1["03.1 Loss Surfaces & GD"]
        A1["L2 (MSE) vs L1 (MAE)"] --> A2["Huber & Pinball (Quantile)"]
        A2 --> A3["NumPy GD & SGDRegressor"]
    end

    subgraph L2["03.2 Bias-Variance & Regularization"]
        B1["Bias² + Variance + Noise"] --> B2["Ridge (L2) & Lasso (L1)"]
        B2 --> B3["ElasticNetCV & Learning Curves"]
    end

    subgraph L3["03.3 GLMs & Target Transforms"]
        C1["Exponential Dispersion Family"] --> C2["Poisson, Gamma & Tweedie"]
        C2 --> C3["TransformedTargetRegressor"]
    end

    subgraph L4["03.4 Classical Time Series"]
        D1["Trend + Seasonality + Noise"] --> D2["Lag & Rolling Window Features"]
        D2 --> D3["Periodic Splines & TimeSeriesSplit"]
    end

    L1 --> L2 --> L3 --> L4
```

---

## 📚 Lesson Catalog

| Lesson | Title | Directory | Core Mathematical & Scikit-Learn Concepts |
| :---: | :--- | :--- | :--- |
| **03.1** | **Loss Surfaces & Gradient Descent** | [`01_loss_functions_and_gradient_descent`](./01_loss_functions_and_gradient_descent/README.md) | $L_2$ (MSE), $L_1$ (MAE), Huber ($\epsilon$-insensitive quadratic-linear), and Pinball (Quantile) losses; analytical gradients vs subgradients; NumPy batch/mini-batch Gradient Descent from scratch vs `SGDRegressor`, `HuberRegressor`, and `QuantileRegressor`. |
| **03.2** | **Bias-Variance & Regularized Regression** | [`02_bias_variance_and_regularized_regression`](./02_bias_variance_and_regularized_regression/README.md) | Expected squared error decomposition ($\text{Bias}^2 + \text{Variance} + \sigma^2$); singular value conditioning in `Ridge` ($L_2$), coordinate descent soft-thresholding in `Lasso` ($L_1$), combined penalty in `ElasticNetCV`, and diagnosing capacity via `LearningCurveDisplay` & `ValidationCurveDisplay`. |
| **03.3** | **GLMs & Non-Normal Target Distributions** | [`03_generalized_linear_models_and_targets`](./03_generalized_linear_models_and_targets/README.md) | Generalized Linear Models with log-link functions $g(\mu)=\ln(\mu)$; unit deviance minimization (`PoissonRegressor` for count events, `GammaRegressor` for skewed positive severities, `TweedieRegressor` for zero-inflated compound claims); and `TransformedTargetRegressor` with smearing correction for Jensen's inequality. |
| **03.4** | **Classical Time Series & Forecasting** | [`04_time_series_forecasting_with_sklearn`](./04_time_series_forecasting_with_sklearn/README.md) | Additive/multiplicative decomposition ($Y_t = T_t + S_t + R_t$); stationarity and autocorrelation; causal lag & rolling-window `FunctionTransformer` engineering; cyclic encoding with `SplineTransformer(extrapolation="periodic")`; and forward-chaining validation via `TimeSeriesSplit(gap=...)`. |

---

## 🎯 Key Engineering Takeaways

1. **Choose the Loss That Matches Your Error Cost**:
   - Use **Squared Error ($L_2$)** when predicting the conditional **mean** $\mathbb{E}[Y|X]$ under Gaussian noise.
   - Use **Absolute Error ($L_1$)** or **Huber Loss** when heavy-tailed outliers corrupt gradients.
   - Use **Pinball Loss (`QuantileRegressor`)** to estimate conditional prediction intervals (e.g., $P_{10}, P_{50}, P_{90}$) directly without parametric distributional assumptions.
2. **Regularization Controls the Bias-Variance Trade-off**:
   - Collinear features inflate the condition number $\kappa(X^TX)$, causing ordinary least squares weights to explode in variance. `Ridge` stabilizes matrix inversion $(X^TX + \alpha I)^{-1}$, while `Lasso` induces sparse feature selection via the $L_1$ diamond constraint.
3. **Model Skewed & Non-Negative Targets Natively**:
   - Applying `np.log1p(y)` and inverting with `np.expm1(y_pred)` estimates the **geometric mean** (median on log-normal scale), systematically under-predicting the arithmetic mean due to **Jensen's Inequality** ($\mathbb{E}[e^Z] > e^{\mathbb{E}[Z]}$). `PoissonRegressor`, `GammaRegressor`, and `TweedieRegressor` model $\mathbb{E}[Y|X]$ directly via log-links without transformation bias.
4. **Never Shuffle Time Series**:
   - Standard $K$-Fold cross-validation leaks future trend and rolling statistics into past folds. Always pair causal lag transformers with `TimeSeriesSplit` and an explicit `gap` matching your forecast horizon.

---

## 🚀 How to Work Through This Module

For each lesson folder (`01_...` through `04_...`):
1. **Read [`README.md`](./01_loss_functions_and_gradient_descent/README.md)** for the mathematical formulation, architectural diagrams, and production anti-patterns.
2. **Execute `demo.py`** from the terminal to inspect formatted diagnostic tables:
   ```bash
   python3 03-regression-optimization-and-time-series/01_loss_functions_and_gradient_descent/demo.py
   ```
3. **Explore `demo.ipynb`** for step-by-step data storytelling and visual interpretation.
4. **Complete `exercise.py`** by filling in the `# TODO` blocks and verifying that all `assert` checks pass, or compare against `solution.py`.
