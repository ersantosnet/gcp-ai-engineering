# ⚡ Lesson 05.2: Modern Gradient Boosting (`HistGradientBoosting`)

> **Theme:** Scikit-Learn — P2: Supervised Learning


> ⏱️ **Estimated Time:** 25–35 mins | 📊 **Level:** Intermediate | 💰 **Cost:** 100% Free (Runs Locally via `uv`)

## 💡 Why This Matters

In real-world machine learning, subtle mistakes like fitting preprocessors before splitting data or optimizing the wrong decision threshold can silently ruin production accuracy. **Lesson 05.2: Modern Gradient Boosting (`HistGradientBoosting`)** gives you an intuitive, mathematical, and leakage-free blueprint using modern **Scikit-Learn 1.9** pipelines that you can trust in production.

## 🎯 Learning Objectives

By completing **Lesson 05.2: Modern Gradient Boosting (`HistGradientBoosting`)**, you will be able to:
1. **Understand the Core Architecture:** Explain the intuition, execution model, and real-world use cases behind **Lesson 05.2: Modern Gradient Boosting (`HistGradientBoosting`)**.
2. **Write Production-Grade Code:** Implement and run the complete working examples (`demo.py` / `demo.ipynb`) following best-practice guardrails.
3. **Diagnose & Optimize Performance:** Avoid common anti-patterns (such as data leakage, memory bottlenecks, or uncalibrated outputs) and validate results on held-out exercises.

## 🛠️ Required Resources & Prerequisites

- **Local Python Environment (100% Free — No Cloud Account Required):**
  - Python `3.11+` and `uv` virtual environment (`workshops/machine-learning/.venv/bin/python`).
  - Core packages pre-configured in `pyproject.toml`: `scikit-learn>=1.9`, `pandas`, `numpy`, `scipy`, and `matplotlib`.
- **Optional Cloud Deployment (Module 08 MLOps Only):**
  - A Google Cloud Project with **Vertex AI** enabled if deploying custom prediction containers.

---

## 1. Theoretical Foundations: Functional Gradient Descent & Histogram Binning

Unlike Random Forests (which build deep, independent trees in parallel to reduce **variance**), **Gradient Boosted Decision Trees (GBDT)** build shallow, constrained trees **sequentially** (`max_leaf_nodes=31`) to reduce **bias**.

At iteration $m$, given the current additive ensemble prediction $F_{m-1}(x_i)$ and a differentiable loss function $\mathcal{L}(y_i, F(x_i))$ (such as binary log-loss or squared error), GBDT computes the **negative functional gradient (pseudo-residuals)** $g_{im}$ and second-order Hessian $h_{im}$:

$$g_{im} = -\left[ \frac{\partial \mathcal{L}(y_i, F(x_i))}{\partial F(x_i)} \right]_{F = F_{m-1}}, \qquad h_{im} = \left[ \frac{\partial^2 \mathcal{L}(y_i, F(x_i))}{\partial F(x_i)^2} \right]_{F = F_{m-1}}$$

A new regression tree $h_m(x)$ is fitted to predict these pseudo-residuals, and the model updates with shrinkage (`learning_rate` $\eta \in (0, 1]$):

$$F_m(x) = F_{m-1}(x) + \eta \, h_m(x)$$

### Why 256-Bin Histograms (`HistGradientBoosting`) Beat Exact Split Finding
Traditional `GradientBoostingClassifier` sorts every continuous feature ($O(N \log N)$ per feature per depth) to evaluate every unique float value as a split point. Inspired by **LightGBM**, `HistGradientBoostingClassifier` and `HistGradientBoostingRegressor` quantize continuous features into **at most 255 integer quantile bins** (`max_bins=255`) once before training, reserving **1 dedicated bin for `NaN` missing values** (256 bins total, fitting into a single `uint8` byte per feature value!):
* **Complexity Collapse**: Split finding drops from $O(N \log N)$ to $O(\text{bins}) = O(256)$, accelerating training by **10x to 50x** on medium-to-large tabular datasets ($N > 10,000$).
* **Histogram Subtraction Trick**: The histogram of a right child node is computed in $O(256)$ simply by subtracting the left child's 256-bin gradient/hessian histogram from the parent node's histogram.

```mermaid
flowchart LR
    subgraph BINNING["1. uint8 Quantization (max_bins=255 + 1 NaN Bin)"]
        RAW["Raw Tabular Data<br/>(Floats, NaNs, Categories)"] --> HIST["256-Bin Gradient/Hessian<br/>Histograms (O(256) Split Scan)"]
    end

    subgraph ROUTING["2. Native Split Capabilities"]
        HIST --> NAN["Native NaN Routing<br/>(Learn Optimal Left/Right Branch for Missing)"]
        HIST --> CAT["Native Categorical Subset Splits<br/>(Fisher Exact Partitioning via from_dtype)"]
        HIST --> MONO["Monotonic Constraints<br/>(monotonic_cst = [+1, -1, 0])"]
    end

    NAN & CAT & MONO --> HGB["HistGradientBoosting<br/>Classifier / Regressor"]
```

---

## 2. Three Superpowers of `HistGradientBoosting`

1. **Native Missing Value (`NaN`) Routing**:
   * Instead of requiring `SimpleImputer` (which distorts variance), `HistGradientBoosting` evaluates sending all `NaN` rows to the left child vs. the right child at every split and records whichever direction maximizes gain. Even if `NaN` values were absent during training, unseen `NaN` values at inference time are automatically routed to the child with the larger sample count.
2. **Native Categorical Splitting (`categorical_features="from_dtype"`)**:
   * One-Hot Encoding high-cardinality categorical features creates sparse, deep, unbalanced trees. When passed a Pandas DataFrame with `dtype="category"` columns and `categorical_features="from_dtype"`, `HistGradientBoosting` sorts categories by their mean gradient $\frac{\sum g_i}{\sum h_i}$ at each split node and finds the optimal subset partition in $O(K \log K)$ without one-hot explosion!
3. **Domain & Regulatory Monotonic Constraints (`monotonic_cst`)**:
   * In credit risk, pricing, or healthcare, domain laws require that increasing a feature (e.g., `income`) must **never decrease** the predicted credit approval probability (`monotonic_cst=+1`), while increasing `debt_to_income` must **never increase** approval probability (`monotonic_cst=-1`). Setting `monotonic_cst=[+1, -1, 0, ...]` enforces exact mathematical monotonicity across every tree split, preventing noisy reversals in sparse regions of feature space.

---

## 3. Scikit-Learn Implementation Patterns

```python
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier, HistGradientBoostingRegressor

# Ensure categorical columns use pandas 'category' dtype
df["merchant_tier"] = df["merchant_tier"].astype("category")

# Fit HistGradientBoostingClassifier with native NaNs, native categories, and monotonic constraints
clf = HistGradientBoostingClassifier(
    max_iter=200,
    max_leaf_nodes=31,
    learning_rate=0.08,
    categorical_features="from_dtype",
    monotonic_cst=[1, -1, 0, 0],  # +1: non-decreasing, -1: non-increasing, 0: unconstrained
    early_stopping=True,
    random_state=42,
)
clf.fit(df[["income", "debt_ratio", "volatility", "merchant_tier"]], y)
```

---

## 4. Production Pitfalls & Engineering Best Practices

1. **Pitfall: One-Hot Encoding Before `HistGradientBoosting`**:
   * Expanding a 100-level categorical column into 100 binary columns dilutes feature histograms and degrades tree split quality. Convert categoricals to `pd.Categorical` (`astype("category")`) and let `categorical_features="from_dtype"` perform native optimal subset partitioning.
2. **Pitfall: Controlling Complexity via `max_depth` Instead of `max_leaf_nodes`**:
   * `HistGradientBoosting` grows trees **leaf-wise (best-first)** rather than level-wise. Its primary complexity dial is `max_leaf_nodes` (default `31`) and `min_samples_leaf` (default `20`), not `max_depth`.
3. **Pitfall: Extrapolation Outside Training Support**:
   * Like all tree models, `HistGradientBoostingRegressor` outputs piecewise-constant step functions and **cannot extrapolate linear trends** beyond the minimum/maximum feature values seen during training.

---

## Official Scikit-Learn Documentation References

> **Theme:** Scikit-Learn — P2: Supervised Learning
### Key Grounded Engineering Notes (Scikit-Learn 1.8 / 1.9)
- **Feature Interaction Constraints (`interaction_cst`)**: Alongside `monotonic_cst=[1, -1, ...]`, `HistGradientBoostingClassifier` supports `interaction_cst=[{0, 1}, {2, 3}]` (or `'pairwise'` / `'no_interactions'`), restricting which features are permitted to split along the same root-to-leaf path for regulatory compliance and domain modularity.
- **Native Missing Values & Fisher-Optimal Categorical Splits**: `categorical_features='from_dtype'` sorts categories by target gradient/Hessian statistics at each split in $\mathcal{O}(K \log K)$ without one-hot explosion.

### Official User Guide Links
- [Histogram-Based Gradient Boosting (Native Categoricals, Monotonic & Interaction Constraints)](https://scikit-learn.org/stable/modules/ensemble.html#histogram-based-gradient-boosting)

### Primary API Reference Links
- [`sklearn.ensemble.HistGradientBoostingClassifier`](https://scikit-learn.org/stable/modules/generated/sklearn.ensemble.HistGradientBoostingClassifier.html)
- [`sklearn.ensemble.HistGradientBoostingRegressor`](https://scikit-learn.org/stable/modules/generated/sklearn.ensemble.HistGradientBoostingRegressor.html)

### Official Scikit-Learn Gallery (`auto_examples`)
- [Categorical Feature Support in Gradient Boosting](https://scikit-learn.org/stable/auto_examples/ensemble/plot_gradient_boosting_categorical.html)
- [Monotonic Constraints in HistGradientBoosting](https://scikit-learn.org/stable/auto_examples/ensemble/plot_monotonic_constraints.html)
