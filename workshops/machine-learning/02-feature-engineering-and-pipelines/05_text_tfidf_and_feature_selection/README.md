# 📝 Lesson 02.5: Multi-Modal Text (`TfidfVectorizer`), Custom Estimators & Feature Selection

> **Theme:** Scikit-Learn — P4


> ⏱️ **Estimated Time:** 25–35 mins | 📊 **Level:** Intermediate | 💰 **Cost:** 100% Free (Runs Locally via `uv`)

## 💡 Why This Matters

In real-world machine learning, subtle mistakes like fitting preprocessors before splitting data or optimizing the wrong decision threshold can silently ruin production accuracy. **Lesson 02.5: Multi-Modal Text (`TfidfVectorizer`), Custom Estimators & Feature Selection** gives you an intuitive, mathematical, and leakage-free blueprint using modern **Scikit-Learn 1.9** pipelines that you can trust in production.

## 🎯 Learning Objectives

By completing **Lesson 02.5: Multi-Modal Text (`TfidfVectorizer`), Custom Estimators & Feature Selection**, you will be able to:
1. **Understand the Core Architecture:** Explain the intuition, execution model, and real-world use cases behind **Lesson 02.5: Multi-Modal Text (`TfidfVectorizer`), Custom Estimators & Feature Selection**.
2. **Write Production-Grade Code:** Implement and run the complete working examples (`demo.py` / `demo.ipynb`) following best-practice guardrails.
3. **Diagnose & Optimize Performance:** Avoid common anti-patterns (such as data leakage, memory bottlenecks, or uncalibrated outputs) and validate results on held-out exercises.

## 🛠️ Required Resources & Prerequisites

- **Local Python Environment (100% Free — No Cloud Account Required):**
  - Python `3.11+` and `uv` virtual environment (`workshops/machine-learning/.venv/bin/python`).
  - Core packages pre-configured in `pyproject.toml`: `scikit-learn>=1.9`, `pandas`, `numpy`, `scipy`, and `matplotlib`.
- **Optional Cloud Deployment (Module 08 MLOps Only):**
  - A Google Cloud Project with **Vertex AI** enabled if deploying custom prediction containers.

---

## 1. Theoretical Foundations: Sublinear TF-IDF & Automated Feature Selection

Real-world enterprise records rarely contain *only* structured numbers: support tickets, clinical notes, and transaction memos contain high-signal unstructured text alongside numeric telemetry.

```mermaid
flowchart TD
    RAW["Multi-Modal DataFrame<br/>(Structured Numeric + Ticket Text + 20 Noise Features)"] --> CT["ColumnTransformer"]
    CT -->|"1D Column 'ticket_text'"| TFIDF["TfidfVectorizer(ngram_range=(1,2), sublinear_tf=True)"]
    CT -->|"('ticket_text')"| CUSTOM["Custom TextStatsExtractor<br/>(BaseEstimator, TransformerMixin)"]
    CT -->|"Numeric Columns"| NUM["StandardScaler()"]
    TFIDF & CUSTOM & NUM --> CONCAT["Combined High-Dimensional Matrix (p > 80 features)"]
    CONCAT --> SEL["Automated Feature Selection:<br/>SelectFromModel(L1) or RFECV"]
    SEL --> EST["Downstream Estimator (LogisticRegression)"]
```

### Sublinear TF-IDF Weighting
Standard Term Frequency $\text{tf}(t, d)$ weights a word occurring $10$ times in a document $10\times$ more heavily than a single occurrence. Setting **`sublinear_tf=True`** replaces raw counts with $1 + \ln(\text{tf}(t, d))$:

$$
\text{tfidf}(t, d) = \big(1 + \ln \text{tf}(t, d)\big) \cdot \left(\ln \frac{1 + N}{1 + \text{df}(t)} + 1\right)
$$

> **CRITICAL `ColumnTransformer` Rule for `TfidfVectorizer`**:
> `TfidfVectorizer` expects a **1D iterable of strings** (`pd.Series`), NOT a 2D DataFrame! When specifying a `TfidfVectorizer` branch inside `ColumnTransformer`, pass the column name as a **scalar string** `"ticket_text"` instead of a single-element list `["ticket_text"]`.

### Custom Transformers (`BaseEstimator`, `TransformerMixin`)
To integrate domain-specific feature engineering into `Pipeline` and `GridSearchCV`:
1. Subclass `BaseEstimator` and `TransformerMixin`.
2. Store all `__init__` parameters with identical attribute names (never mutate them in `__init__`).
3. Implement `fit(self, X, y=None)` (setting at least one trailing-underscore attribute like `self.n_features_in_ = ...` so `check_is_fitted` succeeds), `transform(self, X)`, and `get_feature_names_out(self, input_features=None)`.

### Model-Based (`SelectFromModel`) vs Recursive (`RFECV`) Selection
- **`SelectFromModel(LogisticRegression(l1_ratio=1.0, solver='saga', C=0.2))`**: Single-pass selection retaining only features with non-zero $L_1$ (Lasso) coefficients or tree importances above a threshold.
- **`RFECV(estimator, step=..., cv=5, scoring='roc_auc')`**: Iteratively fits the model, prunes the weakest features, and selects the exact subset cardinality $k^*$ that maximizes cross-validated accuracy.

---

## Official Scikit-Learn Documentation References

> **Grounded Theme Source Partition**: Scikit-Learn — P4 (`cfcd4add-...`) & P5

### Key Grounded Engineering Notes (Scikit-Learn 1.8 / 1.9)
- **Scikit-Learn 1.6+ Custom Estimator Contract (`__sklearn_tags__` & `check_is_fitted`)**: Custom transformers must declare input/output capabilities via `__sklearn_tags__(self)` returning a modified `super().__sklearn_tags__()` dataclass (`tags.input_tags.string = True`) rather than the deprecated `_more_tags()` dict.
- **Out-of-Core Streaming Text Classification (`HashingVectorizer` + `partial_fit`)**: Because `HashingVectorizer` is completely stateless (applying the MurmurHash3 trick to map tokens directly to $2^b$ columns without storing an in-memory vocabulary), it pairs with `SGDClassifier.partial_fit(classes=...)` to train on unbounded text streams in constant RAM.

### Official User Guide Links
- [Text feature extraction (TfidfVectorizer, HashingVectorizer)](https://scikit-learn.org/stable/modules/feature_extraction.html#text-feature-extraction)
- [Feature selection (SelectFromModel, RFECV)](https://scikit-learn.org/stable/modules/feature_selection.html)
- [Developing scikit-learn estimators (__sklearn_tags__)](https://scikit-learn.org/stable/developers/develop.html)

### Primary API Reference Links
- [`sklearn.feature_extraction.text.TfidfVectorizer`](https://scikit-learn.org/stable/modules/generated/sklearn.feature_extraction.text.TfidfVectorizer.html)
- [`sklearn.feature_extraction.text.HashingVectorizer`](https://scikit-learn.org/stable/modules/generated/sklearn.feature_extraction.text.HashingVectorizer.html)
- [`sklearn.feature_selection.SelectFromModel`](https://scikit-learn.org/stable/modules/generated/sklearn.feature_selection.SelectFromModel.html)
- [`sklearn.feature_selection.RFECV`](https://scikit-learn.org/stable/modules/generated/sklearn.feature_selection.RFECV.html)

### Official Scikit-Learn Gallery (`auto_examples`)
- [Out-of-core classification of text documents](https://scikit-learn.org/stable/auto_examples/applications/plot_out_of_core_classification.html)
- [Recursive feature elimination with cross-validation](https://scikit-learn.org/stable/auto_examples/feature_selection/plot_rfe_with_cross_validation.html)
