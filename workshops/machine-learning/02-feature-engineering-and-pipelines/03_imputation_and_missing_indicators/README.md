# 🧩 Lesson 02.3: Univariate, Distance (`KNNImputer`) & Multivariate MICE (`IterativeImputer`) Imputation

> **Theme:** Scikit-Learn — P4: Preprocessing, Pipelines & Metrics


> ⏱️ **Estimated Time:** 25–35 mins | 📊 **Level:** Intermediate | 💰 **Cost:** 100% Free (Runs Locally via `uv`)

## 💡 Why This Matters

In real-world machine learning, subtle mistakes like fitting preprocessors before splitting data or optimizing the wrong decision threshold can silently ruin production accuracy. **Lesson 02.3: Univariate, Distance (`KNNImputer`) & Multivariate MICE (`IterativeImputer`) Imputation** gives you an intuitive, mathematical, and leakage-free blueprint using modern **Scikit-Learn 1.9** pipelines that you can trust in production.

## 🎯 Learning Objectives

By completing **Lesson 02.3: Univariate, Distance (`KNNImputer`) & Multivariate MICE (`IterativeImputer`) Imputation**, you will be able to:
1. **Understand the Core Architecture:** Explain the intuition, execution model, and real-world use cases behind **Lesson 02.3: Univariate, Distance (`KNNImputer`) & Multivariate MICE (`IterativeImputer`) Imputation**.
2. **Write Production-Grade Code:** Implement and run the complete working examples (`demo.py` / `demo.ipynb`) following best-practice guardrails.
3. **Diagnose & Optimize Performance:** Avoid common anti-patterns (such as data leakage, memory bottlenecks, or uncalibrated outputs) and validate results on held-out exercises.

## 🛠️ Required Resources & Prerequisites

- **Local Python Environment (100% Free — No Cloud Account Required):**
  - Python `3.11+` and `uv` virtual environment (`workshops/machine-learning/.venv/bin/python`).
  - Core packages pre-configured in `pyproject.toml`: `scikit-learn>=1.9`, `pandas`, `numpy`, `scipy`, and `matplotlib`.
- **Optional Cloud Deployment (Module 08 MLOps Only):**
  - A Google Cloud Project with **Vertex AI** enabled if deploying custom prediction containers.

---

## 1. Theoretical Foundations: Reconstructing Missing Values Without Destroying Signal

Once you have diagnosed whether missingness is **MCAR**, **MAR**, or **MNAR** (Lesson 01.3), you must select an imputation architecture that matches the feature correlation structure:

```mermaid
flowchart TD
    MISS["Incomplete Feature Matrix X_incomplete"] --> IND["Always Set add_indicator=True<br/>(Appends Binary M_j Columns for MNAR/MAR)"]
    IND --> CORR{"Are Features Strongly<br/>Correlated?"}
    CORR -->|"No (Independent / MCAR)"| SIMPLE["SimpleImputer(strategy='median', add_indicator=True)"]
    CORR -->|"Local Non-Linear Manifolds"| KNN["KNNImputer(n_neighbors=5, weights='distance', add_indicator=True)"]
    CORR -->|"Linear/Tree Multivariate Dependencies"| MICE["IterativeImputer(max_iter=10, add_indicator=True)<br/>(Chained Equations MICE)"]
```

### Mathematical Formulation of Imputers
1. **`SimpleImputer(strategy='median', add_indicator=True)`**:
   Replaces nulls in column $j$ with $\text{median}(X_{\text{train}, j})$. Fast ($O(n)$) and robust to skewness, but ignores cross-feature correlations—shrinking variance and attenuating pairwise correlations toward zero.
2. **`KNNImputer(n_neighbors=k, weights='distance')`**:
   Computes a nan-aware Euclidean distance $d_{ij} = \sqrt{\frac{\text{total features}}{\text{shared present features}} \sum_{m \in S_{ij}} (x_{im} - x_{jm})^2}$ and imputes missing entries as the distance-weighted average of the $k$ nearest training neighbors.
   > **Note**: Requires features to be scaled first (`StandardScaler` / `RobustScaler`)!
3. **`IterativeImputer` (MICE — Multivariate Imputation by Chained Equations)**:
   Models each incomplete feature $X_j$ as a function of all other features $X_{-j}$ iteratively for $t = 1, \dots, T$ rounds:
   $$\hat{X}_j^{(t)} = f_j\left(X_1^{(t)}, \dots, X_{j-1}^{(t)}, X_{j+1}^{(t-1)}, \dots, X_p^{(t-1)}\right)$$
   By default, Scikit-Learn uses `BayesianRidge()` as the regression estimator $f_j$.

---

## 2. Production Pitfalls & Engineering Checklist

1. **Omitting `add_indicator=True` Under MNAR**: Even if `IterativeImputer` accurately reconstructs the expected conditional value $\mathbb{E}[X_j \mid X_{-j}]$, under MNAR the *fact* that the user omitted the value carries orthogonal risk signal. Setting `add_indicator=True` automatically concatenates `MissingIndicator` columns to the imputed matrix.
2. **Running `KNNImputer` Before Scaling**: If one feature is in thousands and another is in $[0, 1]$, `KNNImputer` selects neighbors solely based on the large-scale feature.

---

## Official Scikit-Learn Documentation References

> **Theme:** Scikit-Learn — P4: Preprocessing, Pipelines & Metrics
### Key Grounded Engineering Notes (Scikit-Learn 1.8 / 1.9)
- **Multivariate Chained Equations (`IterativeImputer`) vs `KNNImputer`**: `IterativeImputer` models each feature with missing values as a function of other features in a round-robin cycle (`max_iter`), whereas `KNNImputer` computes nan-Euclidean distance weighted averages ($\mathcal{O}(N^2 d)$ inference cost).

### Official User Guide Links
- [Imputation of missing values (Univariate vs Multivariate MICE & KNN)](https://scikit-learn.org/stable/modules/impute.html)

### Primary API Reference Links
- [`sklearn.impute.SimpleImputer`](https://scikit-learn.org/stable/modules/generated/sklearn.impute.SimpleImputer.html)
- [`sklearn.impute.IterativeImputer`](https://scikit-learn.org/stable/modules/generated/sklearn.impute.IterativeImputer.html)
- [`sklearn.impute.KNNImputer`](https://scikit-learn.org/stable/modules/generated/sklearn.impute.KNNImputer.html)

### Official Scikit-Learn Gallery (`auto_examples`)
- [Imputing missing values before building an estimator](https://scikit-learn.org/stable/auto_examples/impute/plot_missing_values.html)
