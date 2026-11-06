# 🏆 Lesson 07.2: Multi-Model Benchmarking, Bootstrap Confidence Intervals & Subgroup Slice Auditing

> **Theme:** Scikit-Learn — P4: Preprocessing, Pipelines & Metrics


> ⏱️ **Estimated Time:** 25–35 mins | 📊 **Level:** Intermediate | 💰 **Cost:** 100% Free (Runs Locally via `uv`)

## 💡 Why This Matters

In real-world machine learning, subtle mistakes like fitting preprocessors before splitting data or optimizing the wrong decision threshold can silently ruin production accuracy. **Lesson 07.2: Multi-Model Benchmarking, Bootstrap Confidence Intervals & Subgroup Slice Auditing** gives you an intuitive, mathematical, and leakage-free blueprint using modern **Scikit-Learn 1.9** pipelines that you can trust in production.

## 🎯 Learning Objectives

By completing **Lesson 07.2: Multi-Model Benchmarking, Bootstrap Confidence Intervals & Subgroup Slice Auditing**, you will be able to:
1. **Understand the Core Architecture:** Explain the intuition, execution model, and real-world use cases behind **Lesson 07.2: Multi-Model Benchmarking, Bootstrap Confidence Intervals & Subgroup Slice Auditing**.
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

In production machine learning, selecting a champion model solely because its point-estimate validation accuracy or ROC-AUC is `0.003` higher than a simpler baseline is a classic engineering blunder:
1. **Point Estimates Ignore Sampling Variance**: On a test set of $N=1,000$ rows, a `0.004` ROC-AUC gap frequently falls well inside the **95% Bootstrap Confidence Interval**, meaning the complex ensemble is statistically indistinguishable from a regularized linear model.
2. **Operational Latency SLAs**: A Support Vector Machine or large Random Forest may achieve slightly higher ROC-AUC than `LogisticRegression` or `HistGradientBoostingClassifier`, yet violate a 5ms real-time p99 latency budget. Mapping the **Pareto Frontier** between inference latency and predictive power exposes which models are dominated.
3. **Simpson's Paradox & Subgroup Blindness**: A model with an impressive global `0.89` ROC-AUC can suffer catastrophic False Negative Rates (`FNR > 0.45`) or severe miscalibration on an under-represented demographic or high-value enterprise slice.

---

## 2. Mathematical & Statistical Foundations

### 2.1 Non-Parametric Bootstrap Confidence Intervals

Let $D_{\text{test}} = \lbrace(x_i, y_i)\rbrace_{i=1}^N$ be the held-out evaluation dataset, and let $M(D_{\text{test}})$ be any evaluation functional (e.g., ROC-AUC, PR-AUC, F1, or Brier Score). Because the analytical sampling distribution of complex rank metrics on correlated model predictions is intractable, we draw $B$ independent **bootstrap resamples** $D^{*(1)}, \dots, D^{*(B)}$, each of size $N$ sampled **with replacement** from $D_{\text{test}}$:

$$\text{CI}_{0.95}(M) = \left[ \text{Quantile}_{0.025}\left(\lbrace M(D^{*(b)})\rbrace_{b=1}^B\right), \quad \text{Quantile}_{0.975}\left(\lbrace M(D^{*(b)})\rbrace_{b=1}^B\right) \right]$$

To test whether Model $A$ significantly outperforms Model $B$ on the exact same test instances, we compute the **paired bootstrap difference** on every resample $b$:

$$\Delta^{(b)} = M_A(D^{*(b)}) - M_B(D^{*(b)})$$

If $0 \notin \text{CI}_{0.95}(\Delta)$, Model $A$'s advantage is statistically significant at $\alpha = 0.05$.

---

### 2.2 The Latency–Performance Pareto Frontier

Each candidate model $m \in \mathcal{M}$ is characterized by a bi-objective vector:
* Maximize predictive utility $u_m = \text{ROC-AUC}(m)$
* Minimize inference latency $c_m = \text{Latency}_{\text{ms/1k}}(m)$

Model $m$ lies on the **Pareto Frontier** if and only if no other model $m' \in \mathcal{M}$ dominates it:

$$\nexists m' \in \mathcal{M} \quad \text{such that} \quad u_{m'} \ge u_m \land c_{m'} \le c_m \land (u_{m'} > u_m \lor c_{m'} < c_m)$$

```mermaid
flowchart LR
    subgraph TOURNAMENT["6-Family Algorithm Tournament"]
        M1["LogisticRegression<br/>(Ultra-Low Latency)"]
        M2["HistGradientBoosting<br/>(High AUC, Fast Trees)"]
        M3["RandomForest<br/>(High AUC, Higher Latency)"]
        M4["RBF SVC / KNN / DecisionTree<br/>(Dominated Candidates)"]
    end

    subgraph BOOT["Statistical Rigor"]
        B1["Paired Bootstrap (B=300)<br/>95% CI on ROC-AUC & Brier"]
        B2["Pareto Frontier Filter<br/>(Eliminate Dominated Models)"]
    end

    subgraph SLICE["Subgroup Slice Audit"]
        S1["Slice by Segment / Cohort"]
        S2["Flag Slice FNR & Brier Disparity<br/>(>10% Degradation vs Global)"]
    end

    TOURNAMENT --> BOOT --> SLICE
```

---

### 2.3 Subgroup Slice Disparity Metrics

Given a partition of the population into mutually exclusive subgroups $G = \lbrace g_1, g_2, \dots, g_K\rbrace$ (e.g., customer tier, region, account tenure), we compute slice-specific **False Negative Rate (FNR)** and **Brier Calibration Loss**:

$$\text{FNR}(g_k) = \frac{\text{FN}_{g_k}}{\text{TP}_{g_k} + \text{FN}_{g_k}}, \qquad \text{Disparity}_{\text{FNR}} = \max_{k} \text{FNR}(g_k) - \min_{k} \text{FNR}(g_k)$$

---

## 3. Production Scikit-Learn Implementation Pattern

```python
import numpy as np
from sklearn.metrics import roc_auc_score

def paired_bootstrap_ci(
    y_true: np.ndarray,
    prob_a: np.ndarray,
    prob_b: np.ndarray,
    n_bootstraps: int = 300,
    seed: int = 42,
) -> dict[str, float]:
    rng = np.random.default_rng(seed)
    n = len(y_true)
    aucs_a, aucs_b, diffs = [], [], []
    for _ in range(n_bootstraps):
        idx = rng.integers(0, n, size=n)
        if len(np.unique(y_true[idx])) < 2:
            continue
        a = roc_auc_score(y_true[idx], prob_a[idx])
        b = roc_auc_score(y_true[idx], prob_b[idx])
        aucs_a.append(a)
        aucs_b.append(b)
        diffs.append(a - b)
    return {
        "auc_a_low": float(np.percentile(aucs_a, 2.5)),
        "auc_a_high": float(np.percentile(aucs_a, 97.5)),
        "diff_low": float(np.percentile(diffs, 2.5)),
        "diff_high": float(np.percentile(diffs, 97.5)),
    }
```

---

## 4. Production Pitfalls & Engineering Checklist

> [!IMPORTANT]
> **Always Bootstrap on Paired Indices**: When comparing two models via bootstrapping, sample the row indices `idx` **once per iteration** and evaluate both models on the identical resample `idx`. Independent resampling artificially inflates variance by conflating sample noise with model differences.

* **Warm-Up Before Timing Inference Latency**: Always execute 1–2 warm-up `predict_proba` calls before measuring wall-clock latency to avoid counting one-time CPU thread-pool initialization overheads.
* **Minimum Slice Sample Size**: Report slice sample sizes ($n_g$) alongside subgroup metrics so small-sample variance is not mistaken for structural model bias.

---

## Official Scikit-Learn Documentation References

> **Theme:** Scikit-Learn — P4: Preprocessing, Pipelines & Metrics
### Key Grounded Engineering Notes (Scikit-Learn 1.8 / 1.9)
- **Variance-Corrected Nadeau-Bengio Paired $t$-Test & `RocCurveDisplay.from_cv_results`**: Because $k$-fold training sets overlap by $\frac{k-2}{k-1}$, standard paired $t$-tests underestimate variance and inflate Type-I false positives. Apply the Nadeau-Bengio correction factor $\left(\frac{1}{K} + \frac{n_{\text{test}}}{n_{\text{train}}}\right)$ when testing paired fold differences.

### Official User Guide Links
- [Metrics and scoring: Multi-metric evaluation & Visualization](https://scikit-learn.org/stable/modules/model_evaluation.html)

### Primary API Reference Links
- [`sklearn.model_selection.cross_validate`](https://scikit-learn.org/stable/modules/generated/sklearn.model_selection.cross_validate.html)
- [`sklearn.metrics.RocCurveDisplay`](https://scikit-learn.org/stable/modules/generated/sklearn.metrics.RocCurveDisplay.html)
- [`sklearn.metrics.PrecisionRecallDisplay`](https://scikit-learn.org/stable/modules/generated/sklearn.metrics.PrecisionRecallDisplay.html)

### Official Scikit-Learn Gallery (`auto_examples`)
- [Statistical comparison of models using grid search (Nadeau-Bengio test)](https://scikit-learn.org/stable/auto_examples/model_selection/plot_grid_search_stats.html)
- [ROC Curve with Visualization API](https://scikit-learn.org/stable/auto_examples/miscellaneous/plot_roc_curve_visualization_api.html)
