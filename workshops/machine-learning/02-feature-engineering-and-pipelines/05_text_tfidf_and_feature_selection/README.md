# 📝 Lesson 02.5: Multi-Modal Text (`TfidfVectorizer`), Custom Estimators & Feature Selection

## 1. Theoretical Foundations: Sublinear TF-IDF & Automated Feature Selection

Real-world enterprise records rarely contain *only* structured numbers: support tickets, clinical notes, and transaction memos contain high-signal unstructured text alongside numeric telemetry.

```mermaid
flowchart TD
    RAW["Multi-Modal DataFrame<br/>(Structured Numeric + Ticket Text + 20 Noise Features)"] --> CT["ColumnTransformer"]
    CT -->|"1D Column 'ticket_text'"| TFIDF["TfidfVectorizer(ngram_range=(1,2), sublinear_tf=True)"]
    CT -->|"['ticket_text']"| CUSTOM["Custom TextStatsExtractor<br/>(BaseEstimator, TransformerMixin)"]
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
- **`SelectFromModel(LogisticRegression(penalty='l1', solver='liblinear', C=0.2))`**: Single-pass selection retaining only features with non-zero $L_1$ (Lasso) coefficients or tree importances above a threshold.
- **`RFECV(estimator, step=..., cv=5, scoring='roc_auc')`**: Iteratively fits the model, prunes the weakest features, and selects the exact subset cardinality $k^*$ that maximizes cross-validated accuracy.
