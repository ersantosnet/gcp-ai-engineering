# 🔍 Lesson 07.3: Model Explainability — Impurity Bias, Permutation Importance, PDP & ICE

> **Theme:** Scikit-Learn — P4: Preprocessing, Pipelines & Metrics


> ⏱️ **Estimated Time:** 25–35 mins | 📊 **Level:** Intermediate | 💰 **Cost:** 100% Free (Runs Locally via `uv`)

## 💡 Why This Matters

In real-world machine learning, subtle mistakes like fitting preprocessors before splitting data or optimizing the wrong decision threshold can silently ruin production accuracy. **Lesson 07.3: Model Explainability — Impurity Bias, Permutation Importance, PDP & ICE** gives you an intuitive, mathematical, and leakage-free blueprint using modern **Scikit-Learn 1.9** pipelines that you can trust in production.

## 🎯 Learning Objectives

By completing **Lesson 07.3: Model Explainability — Impurity Bias, Permutation Importance, PDP & ICE**, you will be able to:
1. **Understand the Core Architecture:** Explain the intuition, execution model, and real-world use cases behind **Lesson 07.3: Model Explainability — Impurity Bias, Permutation Importance, PDP & ICE**.
2. **Write Production-Grade Code:** Implement and run the complete working examples (`demo.py` / `demo.ipynb`) following best-practice guardrails.
3. **Diagnose & Optimize Performance:** Avoid common anti-patterns (such as data leakage, memory bottlenecks, or uncalibrated outputs) and validate results on held-out exercises.

## 🛠️ Required Resources & Prerequisites

- **Local Python Environment (100% Free — No Cloud Account Required):**
  - Python `3.11+` and `uv` virtual environment (`workshops/machine-learning/.venv/bin/python`).
  - Core packages pre-configured in `pyproject.toml`: `scikit-learn>=1.9`, `pandas`, `numpy`, `scipy`, and `matplotlib`.
- **Optional Cloud Deployment (Module 08 MLOps Only):**
  - A Google Cloud Project with **Vertex AI** enabled if deploying custom prediction containers.

---

## 1. Executive Summary & Architectural Motivation

Deploying a high-accuracy ensemble (`HistGradientBoosting` or `RandomForest`) without rigorous post-hoc explainability invites regulatory rejection and catastrophic feature engineering errors. Two major failure modes occur when practitioners rely on naive explainability defaults:

1. **The Mean Decrease in Impurity (MDI) High-Cardinality Trap**: Calling `rf.feature_importances_` computes the sum of Gini/Entropy reductions across all internal splits **on the training set**. High-cardinality continuous or ID-like noise features offer thousands of candidate split thresholds, allowing trees to reduce training impurity by memorizing noise. Consequently, `feature_importances_` routinely ranks pure random noise as the #1 most important feature!
2. **Partial Dependence Cancellation (The Flat PDP Illusion)**: A **Partial Dependence Plot (PDP)** plots the marginal average prediction $\bar{f}_S(x_S) = \frac{1}{N}\sum_{i=1}^N \hat{f}(x_S, x_{i, C})$ across the population. When a feature $x_1$ has a strong **positive** effect for cohort $A$ ($x_2 = +1$) and an equally strong **negative** effect for cohort $B$ ($x_2 = -1$), the global PDP averages them into a flat horizontal line, hiding a critical non-linear interaction. **Individual Conditional Expectation (ICE)** curves (`kind="both"`) plot each instance's counterfactual trajectory separately, immediately exposing heterogeneous effects.

---

## 2. Mathematical Foundations

### 2.1 Why MDI (`feature_importances_`) Overfits High Cardinality

For a decision tree $T$, the Mean Decrease in Impurity for feature $j$ is:

$$\text{MDI}(j) = \sum_{t \in T : v(t) = j} \frac{N_t}{N} \Delta I(t)$$

where $N_t$ is the number of **training samples** reaching node $t$ and $\Delta I(t)$ is the Gini/Entropy drop. Because $\Delta I(t) \ge 0$ is evaluated *in-sample*, any feature with $U$ unique values provides $U-1$ split candidates. Even if $X_j \perp Y$, expected maximum in-sample impurity gain scales as $\mathcal{O}(\sqrt{\log U / N_t})$, inflating high-cardinality features deep in the tree.

### 2.2 Held-Out Permutation Importance

Given a fitted estimator $\hat{f}$ and an **untouched validation/test split** $(X_{\text{test}}, y_{\text{test}})$ with baseline score $S_0 = S(\hat{f}(X_{\text{test}}), y_{\text{test}})$, **Permutation Importance** randomly permutes column $j$ across $R$ independent trials ($r = 1, \dots, R$):

$$I_j = S_0 - \frac{1}{R} \sum_{r=1}^R S\left(\hat{f}(X_{\text{test}}^{\pi_{j, r}}), y_{\text{test}}\right)$$

If feature $j$ was merely memorized on the training split (like a random ID hash), shuffling it on $X_{\text{test}}$ causes zero degradation ($\mathbb{E}[I_j] = 0$).

```mermaid
flowchart LR
    subgraph MDI["In-Sample Impurity (MDI)"]
        M1["Training Set Splits"] --> M2["High-Cardinality Noise ID<br/>Ranked #1 (False Signal!)"]
    end

    subgraph PERM["Held-Out Permutation Importance"]
        P1["Untouched Test Set X_test"] --> P2["Shuffle Column j (R=15 repeats)"]
        P2 --> P3["Noise ID Delta AUC = 0.000<br/>True Causal Features Ranked #1"]
    end

    subgraph PDP_ICE["Marginal Effect Explainability"]
        I1["Global PDP Average<br/>(Flat When Interactions Cancel)"] --> I2["Local ICE Trajectories<br/>(Reveals +Slope vs -Slope Subgroups)"]
    end

    MDI -.->|"Replace with"| PERM --> PDP_ICE
```

---

### 2.3 Partial Dependence (PDP) vs. Individual Conditional Expectation (ICE)

For a feature of interest $x_S$ and complement features $x_C$:
* **ICE Curve for Sample $i$**: Evaluates the model across a grid of values $g \in \mathcal{G}_S$ while holding sample $i$'s other features $x_{i, C}$ fixed:
  $$\hat{f}_{\text{ICE}}^{(i)}(g) = \hat{f}(g, x_{i, C})$$
* **Global PDP Curve**: The point-wise vertical average of all $N$ ICE curves:
  $$\hat{f}_{\text{PDP}}(g) = \frac{1}{N} \sum_{i=1}^N \hat{f}_{\text{ICE}}^{(i)}(g)$$

To quantify interaction heterogeneity when PDP is flat, we measure **ICE Slope Divergence**—comparing the average ICE slope $\frac{\partial \hat{f}_{\text{ICE}}^{(i)}}{\partial x_S}$ across conditioning regimes.

---

## 3. Production Scikit-Learn Implementation Pattern

```python
from sklearn.inspection import PartialDependenceDisplay, permutation_importance
from sklearn.impute import SimpleImputer

# 1. Held-out Permutation Importance (always on X_test, never X_train!)
perm_result = permutation_importance(
    estimator=fitted_model,
    X=X_test,
    y=y_test,
    scoring="roc_auc",
    n_repeats=15,
    random_state=42,
    n_jobs=-1,
)

# 2. Compute both Global PDP ("average") and Local ICE ("individual") grids
from sklearn.inspection import partial_dependence

pd_ice = partial_dependence(
    estimator=fitted_model,
    X=X_test,
    features=[0],
    kind="both",  # Returns dict with both 'average' (PDP) and 'individual' (ICE)
    grid_resolution=25,
)
```

---

## 4. Production Pitfalls & Engineering Checklist

> [!CAUTION]
> **Collinearity Dilution in Permutation Importance**: When two features $X_a$ and $X_b$ are strongly correlated ($r > 0.85$), permuting $X_a$ alone allows the tree ensemble to route predictions through $X_b$, making both features appear artificially unimportant. Always inspect feature correlation clusters (`scipy.cluster.hierarchy.ward`) or permute correlated feature groups jointly.

* **Centered ICE (`c-ICE`)**: Subtracting each curve's baseline prediction at the minimum grid point ($\hat{f}_{\text{c-ICE}}^{(i)}(g) = \hat{f}_{\text{ICE}}^{(i)}(g) - \hat{f}_{\text{ICE}}^{(i)}(g_{\min})$) anchors all curves at $0.0$ on the left axis, making slope divergence crystal clear.

---

## Official Scikit-Learn Documentation References

> **Theme:** Scikit-Learn — P4: Preprocessing, Pipelines & Metrics
### Key Grounded Engineering Notes (Scikit-Learn 1.8 / 1.9)
- **Why Impurity-Based Importance (`feature_importances_`) Lies**: Mean Decrease in Impurity (MDI) is computed on training splits and is heavily biased toward high-cardinality continuous/random ID features. Always audit models on held-out test data via `permutation_importance` and inspect heterogeneous interaction curves via `PartialDependenceDisplay.from_estimator(..., kind='both')` (PDP + ICE).

### Official User Guide Links
- [Inspection: Partial Dependence, ICE & Permutation Feature Importance](https://scikit-learn.org/stable/modules/inspection.html)

### Primary API Reference Links
- [`sklearn.inspection.permutation_importance`](https://scikit-learn.org/stable/modules/generated/sklearn.inspection.permutation_importance.html)
- [`sklearn.inspection.PartialDependenceDisplay`](https://scikit-learn.org/stable/modules/generated/sklearn.inspection.PartialDependenceDisplay.html)

### Official Scikit-Learn Gallery (`auto_examples`)
- [Permutation Importance vs Random Forest Feature Importance (MDI)](https://scikit-learn.org/stable/auto_examples/inspection/plot_permutation_importance.html)
- [Partial Dependence and Individual Conditional Expectation Plots](https://scikit-learn.org/stable/auto_examples/inspection/plot_partial_dependence.html)
