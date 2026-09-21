# 🏗️ Lesson 02.4: Heterogeneous Pipelines, `ColumnTransformer` & Pandas Output Preservation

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
