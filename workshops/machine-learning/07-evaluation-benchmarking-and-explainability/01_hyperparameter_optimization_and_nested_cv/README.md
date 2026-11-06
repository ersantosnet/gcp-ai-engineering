# 🎯 Lesson 07.1: Hyperparameter Optimization, Successive Halving & Nested Cross-Validation

> **Theme:** Scikit-Learn — P1


> ⏱️ **Estimated Time:** 25–35 mins | 📊 **Level:** Intermediate | 💰 **Cost:** 100% Free (Runs Locally via `uv`)

## 💡 Why This Matters

In real-world machine learning, subtle mistakes like fitting preprocessors before splitting data or optimizing the wrong decision threshold can silently ruin production accuracy. **Lesson 07.1: Hyperparameter Optimization, Successive Halving & Nested Cross-Validation** gives you an intuitive, mathematical, and leakage-free blueprint using modern **Scikit-Learn 1.9** pipelines that you can trust in production.

## 🎯 Learning Objectives

By completing **Lesson 07.1: Hyperparameter Optimization, Successive Halving & Nested Cross-Validation**, you will be able to:
1. **Understand the Core Architecture:** Explain the intuition, execution model, and real-world use cases behind **Lesson 07.1: Hyperparameter Optimization, Successive Halving & Nested Cross-Validation**.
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

Hyperparameter optimization (HPO) is one of the most computationally expensive and statistically error-prone stages of the machine learning lifecycle. Two pervasive anti-patterns plague industry ML pipelines:
1. **Combinatorial Grid Explosion**: Evaluating every Cartesian product in `GridSearchCV` wastes up to 80% of compute budget evaluating unimportant hyperparameter dimensions while coarsely missing optimal regions of sensitive parameters (such as learning rate).
2. **Winner's Curse (Selection Optimism Bias)**: Reporting `search.best_score_` from a single cross-validation loop as the expected production performance leaks information from the validation folds into the model selection decision. When dozens of candidates are evaluated on a finite dataset, the winning candidate is systematically the one whose stochastic variance aligned favorably with the validation folds.

This lesson introduces **Continuous Distribution Sampling (`RandomizedSearchCV`)**, **Multi-Fidelity Tournament Elimination (`HalvingRandomSearchCV` & `HalvingGridSearchCV`)**, and **Unbiased Nested Cross-Validation**.

---

## 2. Mathematical & Algorithmic Foundations

### 2.1 Why `RandomizedSearchCV` Dominates `GridSearchCV`

Suppose a model has $d$ hyperparameters, where only $1$ hyperparameter (e.g., learning rate $\eta$) strongly governs loss $L(\theta)$, while $d-1$ hyperparameters have marginal effect.
* In a $k \times k$ grid of $2$ parameters ($k^2 = 25$ evaluations with $k=5$), `GridSearchCV` only explores **5 distinct values** of the critical parameter $\eta$.
* `RandomizedSearchCV` drawing $n_{\text{iter}} = 25$ independent samples from continuous distributions (`scipy.stats.loguniform(1e-3, 1e0)`) explores **25 distinct values** of $\eta$ with probability $1$.

For scale parameters spanning multiple orders of magnitude ($\eta \in [10^{-3}, 10^0]$, regularization $\lambda \in [10^{-4}, 10^2]$), uniform sampling over-samples the upper range (90% of `[0.001, 1.0]` lies in `[0.1, 1.0]`). Instead, always sample log-uniformly:

$$\log_{10}(\eta) \sim \mathcal{U}(\log_{10} a, \log_{10} b) \implies f(\eta) = \frac{1}{\eta (\ln b - \ln a)}$$

---

### 2.2 Multi-Fidelity Successive Halving (`HalvingRandomSearchCV`)

Why train a terrible hyperparameter configuration (e.g., $\eta = 0.99$, `max_depth = 1`) on 100% of the training set across 5 folds? **Successive Halving (SHA)** frames hyperparameter tuning as a tournament across $R$ rounds:

1. **Round $0$**: Sample $N_0$ candidate configurations and evaluate each on a small resource budget $r_0$ (either a subsample of rows `resource="n_samples"` or boosting trees `resource="max_iter"`).
2. **Round $k$**: Rank all surviving candidates by validation score, promote only the top $1 / \text{factor}$ fraction ($N_k = \lfloor N_{k-1} / \text{factor} \rfloor$), and multiply their resource budget by $\text{factor}$ ($r_k = r_{k-1} \cdot \text{factor}$).
3. **Final Round**: Only the elite survivors are evaluated on the full resource budget $r_{\max}$.

```mermaid
flowchart LR
    subgraph R0["Round 0 (Budget r0 = 250 rows)"]
        C0["27 Candidate Configs<br/>Fast Low-Fidelity CV"]
    end

    subgraph R1["Round 1 (Budget r1 = 750 rows)"]
        C1["Top 9 Survivors<br/>(factor = 3)"]
    end

    subgraph R2["Round 2 (Budget r2 = 2,250 rows)"]
        C2["Top 3 Finalists<br/>Full-Fidelity CV"]
    end

    subgraph WINNER["Champion Selection"]
        W["Best Estimator<br/>Refit on 100% Training Set"]
    end

    R0 -->|"Eliminate bottom 2/3"| R1
    R1 -->|"Eliminate bottom 2/3"| R2
    R2 -->|"Select #1"| WINNER
```

---

### 2.3 Nested Cross-Validation & The Winner's Curse

When you evaluate $M$ hyperparameter candidates $\lbrace\theta_1, \dots, \theta_M\rbrace$ via $K$-fold cross-validation, each candidate yields a noisy empirical score $\hat{S}(\theta_m) = S(\theta_m) + \epsilon_m$. Taking the maximum across $M$ candidates introduces positive selection bias:

$$\mathbb{E}\left[\max_{m \in \lbrace 1,\dots,M\rbrace} \hat{S}(\theta_m)\right] > \max_{m \in \lbrace 1,\dots,M\rbrace} \mathbb{E}\left[\hat{S}(\theta_m)\right]$$

**Nested Cross-Validation** eliminates this bias using two decoupled loops:
* **Inner Loop ($K_{\text{inner}}$-fold)**: Runs inside `GridSearchCV` / `HalvingRandomSearchCV` exclusively on the outer training fold $D_{\text{train}}^{(i)}$ to select the optimal hyperparameter $\hat{\theta}^{*(i)}$.
* **Outer Loop ($K_{\text{outer}}$-fold)**: Evaluates the inner search object on the completely untouched outer test fold $D_{\text{test}}^{(i)}$.

```mermaid
flowchart TD
    DATA["Full Dataset D"] --> OUTER["Outer StratifiedKFold (k_out = 5)"]
    OUTER --> FOLD1["Outer Fold i:<br/>Train_out (80%) | Test_out (20%)"]
    FOLD1 -->|"Pass Train_out only"| INNER["Inner HalvingRandomSearchCV (k_in = 3)<br/>Tunes Hyperparameters & Refits Best Model"]
    INNER -->|"Predict on untouched Test_out"| EVAL["Unbiased Outer Score S_i"]
    EVAL --> AGG["Nested CV Estimate:<br/>Mean(S_1 ... S_5) +/- Std"]
```

---

## 3. Production Scikit-Learn Patterns

```python
from scipy.stats import loguniform, randint
from sklearn.experimental import enable_halving_search_cv  # noqa: F401
from sklearn.model_selection import (
    HalvingRandomSearchCV,
    StratifiedKFold,
    cross_val_score,
)
from sklearn.ensemble import HistGradientBoostingClassifier

# 1. Define estimator and log-uniform / integer parameter distributions
base_clf = HistGradientBoostingClassifier(random_state=42)
param_distributions = {
    "learning_rate": loguniform(1e-2, 3e-1),
    "max_leaf_nodes": randint(7, 64),
    "min_samples_leaf": randint(5, 50),
    "l2_regularization": loguniform(1e-4, 10.0),
}

# 2. Inner CV loop: Successive Halving Tournament
inner_cv = StratifiedKFold(n_splits=3, shuffle=True, random_state=42)
halving_search = HalvingRandomSearchCV(
    estimator=base_clf,
    param_distributions=param_distributions,
    factor=3,
    resource="n_samples",
    min_resources=200,
    cv=inner_cv,
    scoring="roc_auc",
    random_state=42,
    n_jobs=-1,
)

# 3. Outer CV loop: Unbiased Generalization Estimation
outer_cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=100)
nested_auc_scores = cross_val_score(
    halving_search, X, y, cv=outer_cv, scoring="roc_auc", n_jobs=-1
)
```

---

## 4. Production Pitfalls & Engineering Checklist

> [!WARNING]
> **Never Deploy the Outer Loop Directly**: Nested Cross-Validation fits $K_{\text{outer}}$ distinct models (often selecting slightly different hyperparameters per outer fold). Its purpose is **evaluating the training + tuning procedure**. To produce your final production artifact, fit your `HalvingRandomSearchCV` pipeline once on the full training dataset after Nested CV confirms the pipeline meets business SLAs.

* **Minimum Resource Floor (`min_resources`)**: When using `resource="n_samples"` in `HalvingRandomSearchCV` for classification, ensure `min_resources` is large enough that every inner CV fold contains sufficient minority-class examples (e.g., $\ge 200$ rows).
* **Pipeline Wrapping**: Always wrap scalers, imputers, and target encoders inside a `Pipeline` *before* passing the estimator to `HalvingRandomSearchCV` so every inner fold fits transformations solely on its inner training split.

---

## Official Scikit-Learn Documentation References

> **Grounded Theme Source Partition**: Scikit-Learn — P1 (`ab0f0742-...`) & P4 (`cfcd4add-...`)

### Key Grounded Engineering Notes (Scikit-Learn 1.8 / 1.9)
- **Preventing Nested Parallelism & OpenMP/BLAS Thread Oversubscription**: Combining `GridSearchCV(n_jobs=-1)` (`joblib` worker processes) with estimators that spawn internal OpenMP/BLAS threads (`HistGradientBoosting`, `KMeans`, linear algebra routines) creates $N_{\text{workers}} \times N_{\text{threads}}$ CPU thrashing. Wrap outer searches with `threadpoolctl.threadpool_limits(limits=1)` or set `n_jobs=-1` only at the outermost CV level.

### Official User Guide Links
- [Tuning the hyper-parameters of an estimator (Grid, Randomized, Halving)](https://scikit-learn.org/stable/modules/grid_search.html)
- [Parallelism, resource management, and configuration](https://scikit-learn.org/stable/computing/parallelism.html)

### Primary API Reference Links
- [`sklearn.model_selection.HalvingRandomSearchCV`](https://scikit-learn.org/stable/modules/generated/sklearn.model_selection.HalvingRandomSearchCV.html)
- [`sklearn.model_selection.RandomizedSearchCV`](https://scikit-learn.org/stable/modules/generated/sklearn.model_selection.RandomizedSearchCV.html)
- [`sklearn.model_selection.GridSearchCV`](https://scikit-learn.org/stable/modules/generated/sklearn.model_selection.GridSearchCV.html)

### Official Scikit-Learn Gallery (`auto_examples`)
- [Nested versus non-nested cross-validation](https://scikit-learn.org/stable/auto_examples/model_selection/plot_nested_cross_validation_iris.html)
- [Comparison between grid search and successive halving](https://scikit-learn.org/stable/auto_examples/model_selection/plot_successive_halving_heatmap.html)
