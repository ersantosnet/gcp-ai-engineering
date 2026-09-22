# ⚙️ Module 02: Feature Engineering & Heterogeneous Pipelines


> ⏱️ **Estimated Time:** 25–35 mins | 📊 **Level:** Intermediate | 💰 **Cost:** 100% Free (Runs Locally via `uv`)

## 💡 Why This Matters

In real-world machine learning, subtle mistakes like fitting preprocessors before splitting data or optimizing the wrong decision threshold can silently ruin production accuracy. **Module 02: Feature Engineering & Heterogeneous Pipelines** gives you an intuitive, mathematical, and leakage-free blueprint using modern **Scikit-Learn 1.9** pipelines that you can trust in production.

## 🎯 Learning Objectives

By completing **Module 02: Feature Engineering & Heterogeneous Pipelines**, you will be able to:
1. **Understand the Core Architecture:** Explain the intuition, execution model, and real-world use cases behind **Module 02: Feature Engineering & Heterogeneous Pipelines**.
2. **Write Production-Grade Code:** Implement and run the complete working examples (`demo.py` / `demo.ipynb`) following best-practice guardrails.
3. **Diagnose & Optimize Performance:** Avoid common anti-patterns (such as data leakage, memory bottlenecks, or uncalibrated outputs) and validate results on held-out exercises.

## 🛠️ Required Resources & Prerequisites

- **Local Python Environment (100% Free — No Cloud Account Required):**
  - Python `3.11+` and `uv` virtual environment (`workshops/machine-learning/.venv/bin/python`).
  - Core packages pre-configured in `pyproject.toml`: `scikit-learn>=1.9`, `pandas`, `numpy`, `scipy`, and `matplotlib`.
- **Optional Cloud Deployment (Module 08 MLOps Only):**
  - A Google Cloud Project with **Vertex AI** enabled if deploying custom prediction containers.

---

Welcome to **Module 02** of the **Scikit-Learn Machine Learning & MLOps Workshop**! Raw enterprise data is never ready for direct optimization: it contains heavy-tailed numerical variables, high-cardinality categorical strings, non-random missing values, and unstructured free-text fields. Even worse, performing ad-hoc transformations in Pandas before cross-validation is the single largest source of **data leakage** and **training-serving skew** in production ML.

In this module, you will master Scikit-Learn's modern pipeline architecture—combining non-linear numerical transformations, cross-fitted target encoding, multivariate MICE imputation, `ColumnTransformer` DAGs with DataFrame output preservation (`set_output(transform="pandas")`), and hybrid tabular + `TfidfVectorizer` pipelines with automated feature selection.

---

## 🗺️ Module Architecture & Learning Flow

```mermaid
flowchart TD
    RAW["Raw Heterogeneous DataFrame<br/>(Numeric, High-Card Categorical, Missing, Text)"] --> SPLIT["Train / Test Split<br/>(Zero Leakage Boundary)"]

    subgraph CT["ColumnTransformer (set_output='pandas')"]
        direction TB
        NUM["Numerical Branch:<br/>SimpleImputer(add_indicator=True) ➔<br/>PowerTransformer / RobustScaler ➔<br/>SplineTransformer"]
        CAT["Categorical Branch:<br/>OneHotEncoder(infrequent_if_exist) &<br/>Cross-Fitted TargetEncoder"]
        TXT["Unstructured Text Branch:<br/>Custom TextStatsExtractor +<br/>TfidfVectorizer(ngram_range=(1,2))"]
    end

    SPLIT --> NUM
    SPLIT --> CAT
    SPLIT --> TXT

    NUM --> CONCAT["Unified Feature Matrix"]
    CAT --> CONCAT
    TXT --> CONCAT

    CONCAT --> SEL["Feature Selection:<br/>SelectFromModel(L1) / RFECV"]
    SEL --> EST["Downstream Estimator<br/>(Ridge / LogisticRegression / HistGBDT)"]
```

---

## 📚 Lesson Catalog

| Lesson | Topic | Directory | Key Scikit-Learn & Feature Engineering APIs |
| :---: | :--- | :--- | :--- |
| **02.1** | **Numerical Scaling, Power Transforms & Splines** | [`01_numerical_scaling_and_non_linear_features`](./01_numerical_scaling_and_non_linear_features/README.md) | `StandardScaler`, `RobustScaler`, `PowerTransformer` (Yeo-Johnson/Box-Cox), `QuantileTransformer`, `SplineTransformer`, `PolynomialFeatures` |
| **02.2** | **Categorical & Cross-Fitted Target Encoding** | [`02_categorical_and_target_encoding`](./02_categorical_and_target_encoding/README.md) | `OneHotEncoder(handle_unknown="infrequent_if_exist", min_frequency=...)`, `OrdinalEncoder`, `TargetEncoder(cv=5, smooth="auto")` |
| **02.3** | **Univariate, KNN & Multivariate (MICE) Imputation** | [`03_imputation_and_missing_indicators`](./03_imputation_and_missing_indicators/README.md) | `SimpleImputer(add_indicator=True)`, `MissingIndicator`, `KNNImputer`, `IterativeImputer` (MICE) |
| **02.4** | **Heterogeneous Pipelines & `ColumnTransformer`** | [`04_heterogeneous_pipelines_and_column_transformer`](./04_heterogeneous_pipelines_and_column_transformer/README.md) | `Pipeline`, `ColumnTransformer`, `make_column_selector`, `FunctionTransformer`, `set_output(transform="pandas")` |
| **02.5** | **Text (`TF-IDF`), Custom Estimators & Feature Selection** | [`05_text_tfidf_and_feature_selection`](./05_text_tfidf_and_feature_selection/README.md) | `TfidfVectorizer`, `BaseEstimator` + `TransformerMixin`, `SelectFromModel`, `RFECV`, `SequentialFeatureSelector` |

---

## 🎯 Key Engineering Takeaways

1. **Match Scalers to Distributional Geometry**: Use `RobustScaler` when outliers are present, `PowerTransformer` to stabilize variance and Gaussianize skewed distributions, and `SplineTransformer` (B-splines) instead of high-degree polynomials to prevent Runge's phenomenon at domain boundaries.
2. **Prevent Target Leakage in High-Cardinality Encoding**: Naive group-by target mean encoding memorizes rare categories. Scikit-Learn's `TargetEncoder` uses internal out-of-fold cross-fitting and empirical Bayes shrinkage (`smooth="auto"`) to prevent overfitting.
3. **Preserve Missingness Signal via `add_indicator=True`**: Combine `IterativeImputer` (MICE) or `SimpleImputer` with binary missingness indicators so downstream models can exploit $MAR$/$MNAR$ missingness patterns.
4. **Enforce Single-Object Deployment**: Package every numeric, categorical, text, and feature-selection step inside a single `Pipeline` + `ColumnTransformer` with `set_output(transform="pandas")` for end-to-end feature name traceability.
