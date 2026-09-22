---
description: Python package management via uv, Scikit-Learn 1.9 leakage-free Pipeline standards, Google ADK agent conventions, and Jupyter notebook best practices.
trigger: always_on
---

# 03 — Python, Machine Learning, & Data Engineering Standards

## 1. Python Environment & Dependency Management (`uv`)
- **Never run global `pip install`**.
- Use `uv` (`uv run python ...`, `uv add <pkg>`, `uv sync`) within the active workshop or demo project directory (e.g., `workshops/machine-learning/.venv/bin/python`).
- Always verify which `pyproject.toml` and `.venv` belong to the sub-project being edited before running scripts or tests.

## 2. Scikit-Learn 1.9+ Best Practices (`workshops/machine-learning/`)
- **Zero Data Leakage (`Pipeline` + `ColumnTransformer`):**
  - Never call `.fit()` or `.fit_transform()` on preprocessors (`StandardScaler`, `SimpleImputer`, `TargetEncoder`, `OneHotEncoder`) using the full dataset prior to `train_test_split` or outside a `Pipeline`.
- **Pandas DataFrame Preservation:**
  - Configure pipelines with `.set_output(transform="pandas")` or `sklearn.set_config(transform_output="pandas")` whenever downstream feature names or column inspection are needed.
- **Modern Estimators & Inspection:**
  - Prefer `HistGradientBoostingClassifier` / `HistGradientBoostingRegressor` (with native missing-value and categorical feature support `categorical_features="from_dtype"`) for tabular gradient boosting.
  - Use `TunedThresholdClassifierCV` for cost-sensitive or F1/recall decision-threshold optimization instead of manual post-hoc threshold loops.
  - Pair impurity-based tree feature importances (`feature_importances_`) with `sklearn.inspection.permutation_importance` evaluated on the held-out test set.
- **Official Documentation Links in Every Lecture `README.md`:**
  - Every lesson `README.md` under `workshops/machine-learning/` must include an `## Official Scikit-Learn 1.9 Documentation Links` table linking directly to the official `https://scikit-learn.org/stable/...` User Guide and API Reference pages covered in that lesson.

## 3. Google ADK (`workshops/google-adk-*` & `demos/`)
- Follow the `google-adk` package layout (`__init__.py` exporting `agent`, `agent.py` defining `root_agent`, and `.env.example` for environment configuration).
- Never commit real API keys, service account JSON files, or `.adk/` local session state databases.
