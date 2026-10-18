# 📋 Scikit-Learn 1.9 Applied ML Reference Cheatsheet (`machine-learning`)

> **Theme:** Scikit-Learn: Core & User Guides | Scikit-Learn: Preprocessing, Metrics & Inspection

---

## 1. Leakage-Free Estimator & Preprocessing Selection Matrix

| Scenario | Recommended Scikit-Learn Pattern | Why It Wins |
| :--- | :--- | :--- |
| **Heterogeneous Tabular Data (Numeric + Categorical + Missing)** | `HistGradientBoostingClassifier(categorical_features="from_dtype")` inside `Pipeline` | Native NaN handling and native categorical splits without one-hot memory explosion. |
| **Linear / Distance Models on Mixed Columns** | `ColumnTransformer` (`SimpleImputer(add_indicator=True)` + `RobustScaler`, `TargetEncoder(cv=5)`, `OneHotEncoder(handle_unknown="infrequent_if_exist")`) | Guarantees zero train-to-test leakage during `cross_validate` and preserves column names via `.set_output(transform="pandas")`. |
| **Asymmetric Business Cost / Imbalanced Classes** | `TunedThresholdClassifierCV(estimator, scoring=make_scorer(custom_net_profit))` + `CalibratedClassifierCV` | Optimizes the decision threshold directly on out-of-fold probabilities instead of hardcoding `0.50`. |
| **Feature Attribution on Correlated / High-Cardinality Features** | `sklearn.inspection.permutation_importance(pipe, X_test, y_test, n_repeats=10)` | Eliminates impurity-based (`feature_importances_`) high-cardinality noise inflation. |
| **Secure Production Model Serialization** | `skops.io.dump(pipe, "model.skops")` + `skops.io.get_untrusted_types()` allowlist check | Prevents arbitrary code execution (`pickle` / `joblib` CWE-502). |
