# ⏳ Lesson 03.4: Classical Time Series Decomposition & Forecasting with Scikit-Learn

> **Theme:** Scikit-Learn — P2


> ⏱️ **Estimated Time:** 25–35 mins | 📊 **Level:** Intermediate | 💰 **Cost:** 100% Free (Runs Locally via `uv`)

## 💡 Why This Matters

In real-world machine learning, subtle mistakes like fitting preprocessors before splitting data or optimizing the wrong decision threshold can silently ruin production accuracy. **Lesson 03.4: Classical Time Series Decomposition & Forecasting with Scikit-Learn** gives you an intuitive, mathematical, and leakage-free blueprint using modern **Scikit-Learn 1.9** pipelines that you can trust in production.

## 🛠️ Required Resources & Prerequisites

- **Local Python Environment (100% Free — No Cloud Account Required):**
  - Python `3.11+` and `uv` virtual environment (`workshops/machine-learning/.venv/bin/python`).
  - Core packages pre-configured in `pyproject.toml`: `scikit-learn>=1.9`, `pandas`, `numpy`, `scipy`, and `matplotlib`.
- **Optional Cloud Deployment (Module 08 MLOps Only):**
  - A Google Cloud Project with **Vertex AI** enabled if deploying custom prediction containers.

---

## 🎯 Learning Objectives
1. Decompose temporal signals into **Trend ($T_t$)**, **Seasonality ($S_t$)**, and **Stationary Remainder ($R_t$)** ($Y_t = T_t + S_t + R_t$).
2. Understand why **ordinal calendar integers** (`hour=23` vs `hour=0`) break linear and distance models, and encode smooth cyclic periodicity using **`SplineTransformer(extrapolation="periodic")`** and **Fourier $\sin/\cos$ harmonics**.
3. Engineer **strictly causal lag and rolling-window features** ($Y_{t-1}, Y_{t-24}, \text{RollingMean}_{24}(Y_{t-1})$) without look-ahead target leakage.
4. Validate temporal pipelines using forward-chaining **`TimeSeriesSplit(n_splits=..., gap=...)`**.

---

## 🧠 Mathematical Intuition: Reducing Time Series to Tabular Regression

Scikit-Learn estimators (`Ridge`, `HistGradientBoostingRegressor`, `PoissonRegressor`) assume rows are conditionally independent given the feature vector $\mathbf{x}_t$. To forecast $Y_{t+h}$ accurately with tabular ML, we explicitly embed the temporal state into $\mathbf{x}_t$:

$$Y_t = \underbrace{\beta_{\text{trend}} \cdot t}_{\text{Secular Trend } T_t} + \underbrace{\sum_{m=1}^{M} w_m B_m(t \bmod P)}_{\text{Periodic B-Splines } S_t} + \underbrace{\sum_{k \in \mathcal{L}} \phi_k Y_{t-k} + \gamma \bar{Y}_{t-1:t-W}}_{\text{Autoregressive and Rolling State}} + \epsilon_t$$

```mermaid
flowchart LR
    RAW["Raw Time Series Y_t & Timestamp t"] --> SPLIT["Chronological Split / TimeSeriesSplit(gap=h)<br/>Strictly Past -> Future"]
    SPLIT --> FE["Causal Feature Engineering"]
    FE --> C1["Cyclic Calendar Encoding<br/>SplineTransformer(extrapolation='periodic')<br/>or Sin/Cos Harmonics"]
    FE --> C2["Causal Autoregressive State<br/>Lags: y.shift(1), y.shift(24)<br/>Rolling: y.shift(1).rolling(24).mean()"]
    FE --> C3["Trend & Exogenous Covariates<br/>Linear time index t, Temperature, Promo"]
    C1 & C2 & C3 --> MODEL["Ridge / HistGradientBoostingRegressor"]
```

### 1. Why Ordinal Cyclical Features Fail (`23:00` $\to$ `00:00` Cliff)
If you pass `hour_of_day` $\in \lbrace 0, 1, \dots, 23\rbrace$ as a raw number into `Ridge`, the model predicts a jump of $23 \times \beta_{\text{hour}}$ between `23:00` and `00:00`, even though they are only **1 hour apart**!
- **Fourier Harmonics**: $\sin\left(\frac{2\pi \cdot \text{hour}}{24}\right), \cos\left(\frac{2\pi \cdot \text{hour}}{24}\right)$ maps the cycle onto the unit circle, but a single harmonic only captures a pure symmetric sine wave.
- **Periodic B-Splines (`SplineTransformer(extrapolation="periodic")`)**: Places localized piecewise cubic basis functions around the cycle $\lbrace 0, \dots, 24\rbrace$ that smoothly wrap values and derivatives across the `24 == 0` boundary, capturing sharp morning/evening rush-hour peaks!

### 2. Preventing Look-Ahead Leakage in Rolling Windows
- **LEAKAGE BUG**: `df["roll_mean_24"] = df["y"].rolling(24).mean()` includes **`df["y"].iloc[t]`** (the current target $Y_t$ being predicted!) inside the 24-hour average!
- **CORRECT CAUSAL PATTERN**: Always shift by at least the forecast horizon $h$ (`df["y"].shift(h).rolling(24).mean()`) so only observations up to $t - h$ are visible when predicting $t$.

### 3. `TimeSeriesSplit` with `gap`
When forecasting $h$ steps ahead or using rolling features computed over a window, standard `KFold(shuffle=True)` leaks future target levels and post-shock regimes into training folds. `TimeSeriesSplit(n_splits=5, gap=24, test_size=168)` evaluates strictly on future windows separated from the training cutoff by a `24`-hour purge `gap`.

---

## 🛠️ Scikit-Learn Implementation Patterns

```python
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.linear_model import RidgeCV
from sklearn.model_selection import TimeSeriesSplit, cross_val_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import SplineTransformer, StandardScaler


def periodic_spline_transformer(period: int, n_splines: int = 12) -> SplineTransformer:
    """Creates a periodic B-spline basis that wraps smoothly at `period`."""
    knots = np.linspace(0, period, n_splines + 1).reshape(-1, 1)
    return SplineTransformer(
        knots=knots,
        degree=3,
        extrapolation="periodic",
        include_bias=False,
    )


# Combine periodic calendar splines with scaled autoregressive lag features
preprocessor = ColumnTransformer(
    transformers=[
        ("hour_spline", periodic_spline_transformer(24, n_splines=12), ["hour"]),
        ("dow_spline", periodic_spline_transformer(7, n_splines=7), ["day_of_week"]),
        ("lags_and_trend", StandardScaler(), ["time_idx", "lag_1", "lag_24", "roll_mean_24"]),
    ]
)

ts_pipeline = make_pipeline(preprocessor, RidgeCV(alphas=np.logspace(-2, 3, 30)))
tscv = TimeSeriesSplit(n_splits=5, gap=24, test_size=168)
```

---

## ⚠️ Production Pitfalls & Best Practices

1. **Tree Models Cannot Extrapolate Linear Trends**:
   - Decision trees (`RandomForest`, `HistGradientBoostingRegressor`) partition features via constant step functions ($x \le c$). If a time series has a strong upward secular trend ($T_t \to \infty$), any future timestamp $t > t_{\max}^{\text{train}}$ falls into the rightmost leaf and predicts a **flat horizontal line** capped at the maximum historical training value!
   - **Fix**: Either detrend / difference the target ($Z_t = Y_t - Y_{t-1}$) before fitting a tree model, or use a linear/GLM trend model (`Ridge` + periodic splines).
2. **Never Impute Lag `NaN`s with Global Mean**:
   - Shifting a series by 24 hours creates 24 initial `NaN` rows at the very start of the dataset. Drop those initial warm-up rows (`df.dropna()`) prior to training rather than imputing them with the future series mean.

---

## Official Scikit-Learn Documentation References

> **Grounded Theme Source Partition**: Scikit-Learn — P2 (`e0e1812b-...`) & P4 (`cfcd4add-...`)

### Key Grounded Engineering Notes (Scikit-Learn 1.8 / 1.9)
- **Preventing Look-Ahead Bias with `TimeSeriesSplit(gap=...)`**: Standard $k$-fold CV leaks future trends and rolling window targets into past training folds. `TimeSeriesSplit(n_splits=..., max_train_size=..., gap=...)` enforces causal chronological evaluation with an explicit purge buffer (`gap`) between train and test windows.

### Official User Guide Links
- [TimeSeriesSplit & Cross-validation of time series data](https://scikit-learn.org/stable/modules/cross_validation.html#time-series-split)

### Primary API Reference Links
- [`sklearn.model_selection.TimeSeriesSplit`](https://scikit-learn.org/stable/modules/generated/sklearn.model_selection.TimeSeriesSplit.html)
- [`sklearn.preprocessing.SplineTransformer`](https://scikit-learn.org/stable/modules/generated/sklearn.preprocessing.SplineTransformer.html)
- [`sklearn.ensemble.HistGradientBoostingRegressor`](https://scikit-learn.org/stable/modules/generated/sklearn.ensemble.HistGradientBoostingRegressor.html)

### Official Scikit-Learn Gallery (`auto_examples`)
- [Time-related feature engineering](https://scikit-learn.org/stable/auto_examples/applications/plot_cyclical_feature_engineering.html)
- [Lagged features for time series forecasting](https://scikit-learn.org/stable/auto_examples/applications/plot_time_series_lagged_features.html)
