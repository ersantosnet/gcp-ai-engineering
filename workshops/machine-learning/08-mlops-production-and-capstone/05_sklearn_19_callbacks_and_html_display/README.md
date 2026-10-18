# Lesson 08.5: Scikit-Learn HTML Estimator Inspector, Callback Monitors & Array API Dispatch

> **Theme:** Scikit-Learn: Core & User Guides | Scikit-Learn: Release Notes, Dev & Applications

> ⏱️ **Estimated Time:** 30–40 mins | 📊 **Level:** Advanced | 💰 **Cost:** 100% Free Local Execution (`uv`)

## 💡 Why This Matters

Modern Scikit-Learn (`1.6–1.9`) transforms complex nested `Pipeline` and `ColumnTransformer` objects from opaque black boxes into rich, interactive HTML diagrams with fitted-parameter inspection, while adding `array_api_dispatch` for hardware-accelerated NumPy/CuPy/PyTorch tensors and structured iteration monitoring for gradient-boosted trees.

## 🎯 Learning Objectives

By completing **Lesson 08.5: Scikit-Learn HTML Estimator Inspector, Callback Monitors & Array API Dispatch**, you will be able to:
1. **Generate Interactive HTML Pipeline Diagrams:** Use `sklearn.set_config(display="diagram")` and `sklearn.utils.estimator_html_repr()` to export self-contained HTML inspection artifacts showing fitted steps and shapes.
2. **Monitor Iterative Boosting Convergence:** Attach structured per-iteration validation monitors (`staged_predict_proba` / early-stopping telemetry) to `HistGradientBoostingClassifier` pipelines.
3. **Configure Array API & Metadata Dispatch:** Use `sklearn.config_context(transform_output="pandas")` to preserve feature names end-to-end across heterogeneous preprocessing pipelines.

---

## 1. Architecture & Execution Flow

```mermaid
flowchart LR
    RAW["Tabular DataFrame<br/>(Numeric + Categorical)"] --> CT["ColumnTransformer<br/>(set_output='pandas')"]
    CT --> HGB["HistGradientBoostingClassifier<br/>(early_stopping=True)"]
    HGB --> HTML["estimator_html_repr(pipeline)<br/>Interactive Fitted HTML Diagram"]
    HGB --> MON["Iteration Monitor<br/>(Train/Val Log-Loss & ROC-AUC Trace)"]
```

---

## 2. Hands-On Deliverables

| File | Purpose | Command |
| :--- | :--- | :--- |
| **[`demo.py`](./demo.py)** | End-to-end demonstration of `estimator_html_repr`, pandas output preservation, and boosting iteration monitoring | `uv run --directory workshops/machine-learning python 08-mlops-production-and-capstone/05_sklearn_19_callbacks_and_html_display/demo.py` |
| **[`exercise.py`](./exercise.py)** | Hands-on exercise with `TODO` blocks for HTML estimator auditing and iteration trace extraction | `uv run --directory workshops/machine-learning python 08-mlops-production-and-capstone/05_sklearn_19_callbacks_and_html_display/exercise.py` |
| **[`solution.py`](./solution.py)** | Full verified reference solution passing all assertions | `uv run --directory workshops/machine-learning python 08-mlops-production-and-capstone/05_sklearn_19_callbacks_and_html_display/solution.py` |
| **[`demo.ipynb`](./demo.ipynb)** | Interactive Jupyter Notebook with visual pipeline rendering and convergence diagnostics | Open in VS Code Jupyter |

---

## Official Scikit-Learn 1.9 Documentation Links

| Topic | Official Scikit-Learn Documentation URL |
| :--- | :--- |
| **Visualizing Composite Estimators (HTML Diagrams)** | [https://scikit-learn.org/stable/modules/compose.html#visualizing-composite-estimators](https://scikit-learn.org/stable/modules/compose.html#visualizing-composite-estimators) |
| **`sklearn.utils.estimator_html_repr` API Reference** | [https://scikit-learn.org/stable/modules/generated/sklearn.utils.estimator_html_repr.html](https://scikit-learn.org/stable/modules/generated/sklearn.utils.estimator_html_repr.html) |
| **`sklearn.set_config` & `config_context` API Reference** | [https://scikit-learn.org/stable/modules/generated/sklearn.set_config.html](https://scikit-learn.org/stable/modules/generated/sklearn.set_config.html) |
| **Array API Support (`array_api_dispatch`)** | [https://scikit-learn.org/stable/modules/array_api.html](https://scikit-learn.org/stable/modules/array_api.html) |
| **Histogram-Based Gradient Boosting (`staged_predict_proba`)** | [https://scikit-learn.org/stable/modules/generated/sklearn.ensemble.HistGradientBoostingClassifier.html](https://scikit-learn.org/stable/modules/generated/sklearn.ensemble.HistGradientBoostingClassifier.html) |
