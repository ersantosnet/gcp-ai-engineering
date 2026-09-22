# 🏷️ Lesson 02.2: High-Cardinality Categorical & Cross-Fitted Target Encoding

> **Theme:** Scikit-Learn — P1


> ⏱️ **Estimated Time:** 25–35 mins | 📊 **Level:** Intermediate | 💰 **Cost:** 100% Free (Runs Locally via `uv`)

## 💡 Why This Matters

In real-world machine learning, subtle mistakes like fitting preprocessors before splitting data or optimizing the wrong decision threshold can silently ruin production accuracy. **Lesson 02.2: High-Cardinality Categorical & Cross-Fitted Target Encoding** gives you an intuitive, mathematical, and leakage-free blueprint using modern **Scikit-Learn 1.9** pipelines that you can trust in production.

## 🎯 Learning Objectives

By completing **Lesson 02.2: High-Cardinality Categorical & Cross-Fitted Target Encoding**, you will be able to:
1. **Understand the Core Architecture:** Explain the intuition, execution model, and real-world use cases behind **Lesson 02.2: High-Cardinality Categorical & Cross-Fitted Target Encoding**.
2. **Write Production-Grade Code:** Implement and run the complete working examples (`demo.py` / `demo.ipynb`) following best-practice guardrails.
3. **Diagnose & Optimize Performance:** Avoid common anti-patterns (such as data leakage, memory bottlenecks, or uncalibrated outputs) and validate results on held-out exercises.

## 🛠️ Required Resources & Prerequisites

- **Local Python Environment (100% Free — No Cloud Account Required):**
  - Python `3.11+` and `uv` virtual environment (`workshops/machine-learning/.venv/bin/python`).
  - Core packages pre-configured in `pyproject.toml`: `scikit-learn>=1.9`, `pandas`, `numpy`, `scipy`, and `matplotlib`.
- **Optional Cloud Deployment (Module 08 MLOps Only):**
  - A Google Cloud Project with **Vertex AI** enabled if deploying custom prediction containers.

---

## 1. Theoretical Foundations: Cardinality, Rare Categories & Target Leakage

Categorical variables fall into three structural regimes:
1. **Ordinal Categories** (`"bronze" < "silver" < "gold" < "platinum"`): Possess an intrinsic monotonic rank. Must be encoded with explicit category ordering via `OrdinalEncoder(categories=[...])`.
2. **Low-to-Medium Nominal Categories** ($K \le 30$, e.g., `region`, `payment_method`): Best represented as orthogonal binary vectors via `OneHotEncoder(handle_unknown="infrequent_if_exist", min_frequency=...)`.
3. **High-Cardinality Nominal Categories** ($K \in [100, 10^5]$, e.g., `zip_code`, `merchant_id`, `diagnosis_code`): One-hot encoding explodes dimensionality and starves trees of split density.

```mermaid
flowchart TD
    CAT["High-Cardinality Feature (merchant_id, K=400)"] --> NAIVE["❌ Naive In-Fold GroupBy Mean<br/>E[y | c] on Full Train Set"]
    NAIVE --> LEAK["Severe Target Leakage!<br/>Rare categories (n=1) memorize y_train (AUC=0.99 train, 0.61 test)"]
    CAT --> TE["✅ Scikit-Learn TargetEncoder(cv=5, smooth='auto')"]
    TE --> CF["1. Internal 5-Fold Out-of-Fold Cross-Fitting"]
    TE --> EB["2. Empirical Bayes Shrinkage:<br/>S_c = λ_c · ȳ_c + (1 - λ_c) · ȳ_global"]
    CF & EB --> GEN["Unbiased Generalization on Test Set"]
```

### Empirical Bayes Shrinkage & Out-of-Fold `TargetEncoder`
If a merchant appears only $n_c = 2$ times in training and both transactions are fraudulent ($\bar{y}_c = 1.0$), naive target encoding assigns $1.0$. Scikit-Learn's **`TargetEncoder(cv=5, smooth="auto")`** solves both **rare-category variance** and **self-target leakage**:
1. **Empirical Bayes Shrinkage (`smooth="auto"`)**: Blends the category mean $\bar{y}_c$ with the global prior $\bar{y}_{\text{global}}$ using the within-category variance $\sigma_c^2$ and global variance $\tau^2$:
   $$\hat{S}_c = \lambda_c \bar{y}_c + (1 - \lambda_c) \bar{y}_{\text{global}}, \quad \lambda_c = \frac{n_c}{n_c + m}$$
2. **Internal Cross-Fitting (`cv=5`)**: When calling `fit_transform(X_train, y_train)`, `TargetEncoder` splits `X_train` into 5 internal folds and encodes fold $k$ using statistics learned **only on the other 4 folds**, preventing downstream models from putting $100\%$ weight on the target-encoded feature!

---

## 2. Production Pitfalls & Engineering Checklist

1. **Calling `fit(X_train, y_train).transform(X_train)` Instead of `fit_transform(X_train, y_train)`**:
   In Scikit-Learn's `TargetEncoder`, `.fit_transform(X_train, y_train)` performs out-of-fold cross-fitting, whereas calling `.fit(X_train, y_train)` followed by `.transform(X_train)` uses the full-training mapping (designed only for transforming `X_test`)! Always let `Pipeline` call `fit_transform` automatically during training.
2. **Crashing on Unseen Categories in Production**: Always configure `OneHotEncoder(handle_unknown="infrequent_if_exist", min_frequency=10)` and `OrdinalEncoder(handle_unknown="use_encoded_value", unknown_value=-1)`.

---

## Official Scikit-Learn Documentation References

> **Grounded Theme Source Partition**: Scikit-Learn — P1 (`ab0f0742-...`) & P4

### Key Grounded Engineering Notes (Scikit-Learn 1.8 / 1.9)
- **CRITICAL PITFALL — `TargetEncoder.fit(X, y).transform(X)` Skips Cross-Fitting!**: Calling `.fit(X_train, y_train)` followed by `.transform(X_train)` uses the global target means learned on the entire training set (intended only for unseen test data `X_test`), causing severe target leakage! You **must** call `TargetEncoder.fit_transform(X_train, y_train)` (or wrap `TargetEncoder` in a `Pipeline`, whose `.fit()` calls `.fit_transform()` on intermediate steps).
- **Continuous & Multiclass `TargetEncoder`**: Supports `target_type='continuous'` (1 column per feature) and `target_type='multiclass'` ($n_{\text{features}} \times n_{\text{classes}}$ output columns).

### Official User Guide Links
- [Encoding categorical features (OneHotEncoder, OrdinalEncoder, TargetEncoder)](https://scikit-learn.org/stable/modules/preprocessing.html#encoding-categorical-features)
- [Target Encoder Cross-Fitting & Smoothing](https://scikit-learn.org/stable/modules/preprocessing.html#target-encoder)

### Primary API Reference Links
- [`sklearn.preprocessing.TargetEncoder`](https://scikit-learn.org/stable/modules/generated/sklearn.preprocessing.TargetEncoder.html)
- [`sklearn.preprocessing.OneHotEncoder`](https://scikit-learn.org/stable/modules/generated/sklearn.preprocessing.OneHotEncoder.html)
- [`sklearn.preprocessing.OrdinalEncoder`](https://scikit-learn.org/stable/modules/generated/sklearn.preprocessing.OrdinalEncoder.html)

### Official Scikit-Learn Gallery (`auto_examples`)
- [Comparing Target Encoder with Other Encoders](https://scikit-learn.org/stable/auto_examples/preprocessing/plot_target_encoder.html)
- [Target Encoder's Internal Cross-Fitting](https://scikit-learn.org/stable/auto_examples/preprocessing/plot_target_encoder_cross_val.html)
