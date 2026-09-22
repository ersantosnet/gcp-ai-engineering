# 🏗️ Lesson 02.4: Heterogeneous Pipelines, `ColumnTransformer` & Pandas Output Preservation

> **Theme:** Scikit-Learn — P1


> ⏱️ **Estimated Time:** 25–35 mins | 📊 **Level:** Intermediate | 💰 **Cost:** 100% Free (Runs Locally via `uv`)

## 💡 Why This Matters

In real-world machine learning, subtle mistakes like fitting preprocessors before splitting data or optimizing the wrong decision threshold can silently ruin production accuracy. **Lesson 02.4: Heterogeneous Pipelines, `ColumnTransformer` & Pandas Output Preservation** gives you an intuitive, mathematical, and leakage-free blueprint using modern **Scikit-Learn 1.9** pipelines that you can trust in production.

## 🎯 Learning Objectives

By completing **Lesson 02.4: Heterogeneous Pipelines, `ColumnTransformer` & Pandas Output Preservation**, you will be able to:
1. **Understand the Core Architecture:** Explain the intuition, execution model, and real-world use cases behind **Lesson 02.4: Heterogeneous Pipelines, `ColumnTransformer` & Pandas Output Preservation**.
2. **Write Production-Grade Code:** Implement and run the complete working examples (`demo.py` / `demo.ipynb`) following best-practice guardrails.
3. **Diagnose & Optimize Performance:** Avoid common anti-patterns (such as data leakage, memory bottlenecks, or uncalibrated outputs) and validate results on held-out exercises.

## 🛠️ Required Resources & Prerequisites

- **Local Python Environment (100% Free — No Cloud Account Required):**
  - Python `3.11+` and `uv` virtual environment (`workshops/machine-learning/.venv/bin/python`).
  - Core packages pre-configured in `pyproject.toml`: `scikit-learn>=1.9`, `pandas`, `numpy`, `scipy`, and `matplotlib`.
- **Optional Cloud Deployment (Module 08 MLOps Only):**
  - A Google Cloud Project with **Vertex AI** enabled if deploying custom prediction containers.

---

## 1. Architectural Foundations: Single-Object Production DAGs

In production MLOps (e.g., Vertex AI Prediction Endpoints or FastAPI microservices), **your model artifact must accept a raw Pandas DataFrame and output predictions in a single `.predict(df)` call**. If feature scaling, missing value imputation, or one-hot encoding live in separate Jupyter notebook cells outside the serialized estimator, you are guaranteed to suffer **training-serving skew** and **cross-validation leakage**.

```mermaid
flowchart LR
    DF["Raw DataFrame X<br/>(float64, int64, category, object)"] --> CT["ColumnTransformer<br/>.set_output(transform='pandas')"]
    CT -->|"make_column_selector(dtype_include=np.number)"| NUM_PIPE["Pipeline('num')<br/>IterativeImputer(add_indicator=True) ➔<br/>PowerTransformer()"]
    CT -->|"Low-Card Nominal Columns"| OHE_PIPE["Pipeline('cat_low')<br/>SimpleImputer('most_frequent') ➔<br/>OneHotEncoder(infrequent_if_exist)"]
    CT -->|"High-Card ID Columns"| TE_PIPE["Pipeline('cat_high')<br/>TargetEncoder(cv=5, smooth='auto')"]
    NUM_PIPE & OHE_PIPE & TE_PIPE --> MERGE["Named Pandas DataFrame<br/>(Zero Anonymous NumPy Arrays!)"]
    MERGE --> CLF["HistGradientBoostingClassifier / Ridge"]
```

### Key Scikit-Learn Pipeline Mechanisms
1. **`make_column_selector(dtype_include=..., pattern=...)`**:
   Dynamically routes columns by data type (`np.number`, `"object"`, `"category"`) or regex pattern at `.fit()` time rather than brittle hard-coded integer indices.
2. **`.set_output(transform="pandas")`**:
   Introduced in modern Scikit-Learn (`>=1.2`), calling `pipeline.set_output(transform="pandas")` forces every transformer in the DAG (`ColumnTransformer`, `SimpleImputer`, `OneHotEncoder`, `PowerTransformer`) to emit a fully indexed `pd.DataFrame` with human-readable column prefixes (`num__income`, `cat_low__region_eu`, etc.).
3. **`verbose_feature_names_out=False`** (optional):
   Controls whether `ColumnTransformer` prefixes output columns with the branch name (`num__age`) or preserves concise names (`age`).

---

## 2. Production Pitfalls & Engineering Checklist

1. **Setting `sparse_output=True` (Default) inside `OneHotEncoder` When Using `set_output(transform='pandas')`**:
   Pandas output requires dense arrays (`sparse_output=False` in `OneHotEncoder`), otherwise `ColumnTransformer` raises a `ValueError: Sparse data was passed, but dense data is required`.
2. **Forgetting `remainder='drop'` vs `remainder='passthrough'`**:
   By default, `ColumnTransformer` sets `remainder="drop"`, silently discarding any column not matched by a branch! Explicitly verify `preprocessor.get_feature_names_out()` during unit tests.

---

## Official Scikit-Learn Documentation References

> **Grounded Theme Source Partition**: Scikit-Learn — P1 (`ab0f0742-...`) & P4

### Key Grounded Engineering Notes (Scikit-Learn 1.8 / 1.9)
- **DataFrame Container Preservation (`set_output(transform='pandas' | 'polars')`)**: Configuring `set_output(transform='polars')` or `'pandas'` preserves column names and types across multi-branch `ColumnTransformer` DAGs, enabling seamless downstream inspection and native `categorical_features='from_dtype'` in `HistGradientBoosting`.
- **Transforming Validation Sets (`Pipeline(transform_input=...)`)**: In Scikit-Learn 1.6+, `Pipeline(..., transform_input=['eval_set'])` automatically transforms routed validation sets through all preceding pipeline preprocessing steps before passing them to the final estimator.

### Official User Guide Links
- [Pipelines and composite estimators (ColumnTransformer & set_output)](https://scikit-learn.org/stable/modules/compose.html)

### Primary API Reference Links
- [`sklearn.compose.ColumnTransformer`](https://scikit-learn.org/stable/modules/generated/sklearn.compose.ColumnTransformer.html)
- [`sklearn.compose.make_column_selector`](https://scikit-learn.org/stable/modules/generated/sklearn.compose.make_column_selector.html)
- [`sklearn.pipeline.Pipeline`](https://scikit-learn.org/stable/modules/generated/sklearn.pipeline.Pipeline.html)

### Official Scikit-Learn Gallery (`auto_examples`)
- [Column Transformer with Mixed Types](https://scikit-learn.org/stable/auto_examples/compose/plot_column_transformer_mixed_types.html)
- [Introducing the set_output API](https://scikit-learn.org/stable/auto_examples/miscellaneous/plot_set_output.html)
