# 🔍 Lesson 01.3: Structured EDA, Schema Auditing & Missingness Diagnostics (MCAR, MAR, MNAR)

> **Theme:** Scikit-Learn — P4: Preprocessing, Pipelines & Metrics


> ⏱️ **Estimated Time:** 25–35 mins | 📊 **Level:** Intermediate | 💰 **Cost:** 100% Free (Runs Locally via `uv`)

## 💡 Why This Matters

In real-world machine learning, subtle mistakes like fitting preprocessors before splitting data or optimizing the wrong decision threshold can silently ruin production accuracy. **Lesson 01.3: Structured EDA, Schema Auditing & Missingness Diagnostics (MCAR, MAR, MNAR)** gives you an intuitive, mathematical, and leakage-free blueprint using modern **Scikit-Learn 1.9** pipelines that you can trust in production.

## 🎯 Learning Objectives

By completing **Lesson 01.3: Structured EDA, Schema Auditing & Missingness Diagnostics (MCAR, MAR, MNAR)**, you will be able to:
1. **Understand the Core Architecture:** Explain the intuition, execution model, and real-world use cases behind **Lesson 01.3: Structured EDA, Schema Auditing & Missingness Diagnostics (MCAR, MAR, MNAR)**.
2. **Write Production-Grade Code:** Implement and run the complete working examples (`demo.py` / `demo.ipynb`) following best-practice guardrails.
3. **Diagnose & Optimize Performance:** Avoid common anti-patterns (such as data leakage, memory bottlenecks, or uncalibrated outputs) and validate results on held-out exercises.

## 🛠️ Required Resources & Prerequisites

- **Local Python Environment (100% Free — No Cloud Account Required):**
  - Python `3.11+` and `uv` virtual environment (`workshops/machine-learning/.venv/bin/python`).
  - Core packages pre-configured in `pyproject.toml`: `scikit-learn>=1.9`, `pandas`, `numpy`, `scipy`, and `matplotlib`.
- **Optional Cloud Deployment (Module 08 MLOps Only):**
  - A Google Cloud Project with **Vertex AI** enabled if deploying custom prediction containers.

---

## 1. Theoretical Foundations: Rubin's Missingness Taxonomy

When a feature column $X_j$ contains `NaN` entries, let $M_j \in \lbrace 0, 1\rbrace$ denote the binary missingness indicator ($M_j = 1$ if $X_j$ is missing). Donald Rubin's statistical taxonomy classifies the data-generating process into three regimes:

```mermaid
flowchart TD
    MISS["Missing Indicator M_j ∈ {0, 1}"] --> TEST["Can Observed Features X_obs Predict M_j?<br/>(Cross-Validated LogisticRegression ROC-AUC)"]
    TEST -->|"ROC-AUC ≈ 0.50"| MCAR_CHECK["Is M_j Independent of Unobserved True Value X_mis?"]
    MCAR_CHECK -->|"Yes: P(M given X_obs, X_mis) = P(M)"| MCAR["1. MCAR (Missing Completely at Random)<br/>Safe for SimpleImputer / KNNImputer"]
    MCAR_CHECK -->|"No: Depends on X_mis itself"| MNAR["3. MNAR (Missing Not at Random)<br/>Requires MissingIndicator(add_indicator=True)"]
    TEST -->|"ROC-AUC > 0.65"| MAR["2. MAR (Missing at Random)<br/>Conditional on X_obs: Use IterativeImputer (MICE) + Indicator"]
```

1. **MCAR (Missing Completely at Random)**:
   $$P(M = 1 \mid X_{\text{obs}}, X_{\text{mis}}) = P(M = 1)$$
   Example: A random packet drop in a telemetry router. Listwise deletion (`dropna`) reduces statistical power ($n$) but **does not bias** parameter estimates.
2. **MAR (Missing at Random)**:
   $$P(M = 1 \mid X_{\text{obs}}, X_{\text{mis}}) = P(M = 1 \mid X_{\text{obs}})$$
   Example: Younger borrowers with shorter credit history (`age`, observed) are less likely to have a recorded debt-to-income ratio (`dti`). Listwise deletion biases the sample toward older borrowers! Multivariate imputation (`IterativeImputer`) conditioned on $X_{\text{obs}}$ restores unbiasedness.
3. **MNAR (Missing Not at Random)**:
   $$P(M = 1 \mid X_{\text{obs}}, X_{\text{mis}}) \text{ depends directly on the unobserved value } X_{\text{mis}}$$
   Example: High-risk applicants or ultra-high-income earners intentionally omit self-reported income or debt fields. Here, **$M_j = 1$ is itself a powerful predictive feature** that must be preserved via `MissingIndicator` or `SimpleImputer(add_indicator=True)`.

---

## 2. Diagnostic Scikit-Learn Workflow

To distinguish **MCAR** from **MAR/MNAR** empirically before imputation:
1. Extract binary indicators $M$ using `sklearn.impute.MissingIndicator(features="missing-only")`.
2. For each column $j$ with missing values, train a cross-validated classifier (e.g., `LogisticRegression` or `HistGradientBoostingClassifier`) using fully observed features $X_{\text{obs}}$ to predict $M_j$:
   - If $\text{ROC-AUC}(X_{\text{obs}} \to M_j) \approx 0.50$, the missingness is orthogonal to observed covariates (consistent with **MCAR** or pure unobserved **MNAR**).
   - If $\text{ROC-AUC}(X_{\text{obs}} \to M_j) \gg 0.60$, the missingness depends strongly on observed covariates (**MAR**).
3. Compare target event rates $P(y=1 \mid M_j=1)$ vs. $P(y=1 \mid M_j=0)$: a statistically significant shift confirms that adding a binary missingness indicator will improve downstream predictive accuracy.

---

## 3. Production Pitfalls & Engineering Checklist

1. **Hidden Sentinel Values Masking as Valid Numbers**: Legacy databases often encode missing values as `-999`, `-1`, `99999`, or `0`. Fitting a linear model or scaler before converting sentinels to `np.nan` corrupts mean/variance estimates.
2. **Calling `df.dropna()` in Production Inference**: In real-time serving, you cannot "drop" a customer's API request because an optional field is null! Every production pipeline must handle `np.nan` deterministically.

---

## Official Scikit-Learn Documentation References

> **Theme:** Scikit-Learn — P4: Preprocessing, Pipelines & Metrics
### Key Grounded Engineering Notes (Scikit-Learn 1.8 / 1.9)
- **MCAR, MAR & MNAR Missingness Diagnostics**: Under Missing Not At Random (MNAR), the probability of a missing entry depends on the unobserved value itself. Appending binary missingness flags (`MissingIndicator` or `add_indicator=True`) allows downstream estimators to model informative missingness directly.

### Official User Guide Links
- [Imputation of missing values](https://scikit-learn.org/stable/modules/impute.html)
- [Visualizations & Display Objects](https://scikit-learn.org/stable/visualizations.html)

### Primary API Reference Links
- [`sklearn.impute.MissingIndicator`](https://scikit-learn.org/stable/modules/generated/sklearn.impute.MissingIndicator.html)
- [`sklearn.impute.SimpleImputer`](https://scikit-learn.org/stable/modules/generated/sklearn.impute.SimpleImputer.html)
- [`sklearn.feature_selection.mutual_info_classif`](https://scikit-learn.org/stable/modules/generated/sklearn.feature_selection.mutual_info_classif.html)

### Official Scikit-Learn Gallery (`auto_examples`)
- [Imputing missing values before building an estimator](https://scikit-learn.org/stable/auto_examples/impute/plot_missing_values.html)
