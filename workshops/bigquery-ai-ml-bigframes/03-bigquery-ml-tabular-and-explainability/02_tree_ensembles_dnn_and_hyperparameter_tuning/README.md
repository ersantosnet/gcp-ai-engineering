# 03.2 — Boosted Trees, Random Forests, DNNs & Hyperparameter Tuning

> **Module**: [`03-bigquery-ml-tabular-and-explainability`](../README.md)
> **Grounded NotebookLM Partition**: `BigQuery Docs — P1: AI, BQML, Vector Search & BigFrames` (`12841aa1-4b61-4955-9146-ed32fafadf02`)

## 1. Executive Summary
Training nonlinear gradient boosted trees (BOOSTED_TREE_CLASSIFIER), Random Forests, Deep Neural Networks (DNN_CLASSIFIER), and Wide-and-Deep (WIDE_AND_DEEP_CLASSIFIER) architectures with Vertex Vizier-powered hyperparameter tuning (NUM_TRIALS) and evaluating ROC-AUC/Precision-Recall via ML.EVALUATE.

---

## 2. Architecture & Execution Flow

```mermaid
flowchart LR
    DATA["Training Dataset<br/>(AUTO_SPLIT Train / Eval / Test)"] --> HPT["CREATE MODEL ... OPTIONS(<br/>model_type='BOOSTED_TREE_CLASSIFIER',<br/>num_trials=8,<br/>max_tree_depth=HPARAM_RANGE(3, 8),<br/>learn_rate=HPARAM_RANGE(0.01, 0.3))"]
    HPT --> EVAL["ML.EVALUATE(MODEL)<br/>Compare Trial ROC-AUC & Log-Loss"]
```

---

## 3. Technical Deep Dive & Best Practices

### 1. Choosing the Right Supervised Tabular Estimator in BQML
| Model Type | Underlying Engine | Strengths & Ideal Use Cases |
| :--- | :--- | :--- |
| **`LOGISTIC_REGRESSION` / `LINEAR_REG`** | Distributed L-BFGS / FTRL in BigQuery Slots | Fast baseline, sparse high-cardinality features, interpretable linear weights |
| **`BOOSTED_TREE_CLASSIFIER` / `REGRESSOR`** | XGBoost on BigQuery / Vertex AI | State-of-the-art accuracy on tabular features with non-linear interactions |
| **`RANDOM_FOREST_CLASSIFIER` / `REGRESSOR`** | Bagged Decision Trees | High variance reduction, robust against noisy outliers without heavy tuning |
| **`DNN_CLASSIFIER` / `WIDE_AND_DEEP_*`** | TensorFlow Deep & Cross Networks | Combining wide memorized feature crosses (`WIDE`) with dense embedding layers (`DEEP`) |

### 2. Automated Hyperparameter Tuning (`NUM_TRIALS` & `HPARAM_RANGE`)
By adding `num_trials = N` and wrapping hyperparameters in `HPARAM_RANGE(min, max)` or `HPARAM_CANDIDATES([...])`, BigQuery ML runs Bayesian optimization (`VIZIER_DEFAULT`) across parallel trials and automatically serves predictions from the optimal trial.

---

## 4. Hands-On Deliverables in This Sub-Module

1. **[`demo.sql`](./demo.sql)** — Complete, runnable BigQuery GoogleSQL script demonstrating `Boosted Trees, Random Forests, DNNs & Hyperparameter Tuning`.
2. **[`demo.py`](./demo.py)** — Python / BigFrames runner supporting `--dry-run` (offline validation on Cloudtop) and `--live --project <PROJECT_ID>`.
3. **[`exercise_and_solution.sql`](./exercise_and_solution.sql)** — Hands-on practice exercise with starter `TODO` blocks and the full reference solution.

---

## Official BigQuery Documentation & NotebookLM References

| Official Documentation Guide / Syntax Reference | Path Slug in `BigQuery Docs — P1` |
| :--- | :--- |
| [Hyperparameter tuning tutorial in BigQuery ML](https://docs.cloud.google.com/bigquery/docs/hyperparameter-tuning-tutorial) | `hyperparameter-tuning-tutorial` |
| [Evaluate hyperparameter tuning trials](https://docs.cloud.google.com/bigquery/docs/tune-evaluate) | `tune-evaluate` |
| [Model evaluation overview in BigQuery ML](https://docs.cloud.google.com/bigquery/docs/evaluate-overview) | `evaluate-overview` |
| [ML.EVALUATE syntax reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-evaluate) | `reference/standard-sql/bigqueryml-syntax-evaluate` |
| [CREATE MODEL for Deep Neural Networks (DNN)](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-create-dnn-models) | `reference/standard-sql/bigqueryml-syntax-create-dnn-models` |
| [CREATE MODEL for Wide & Deep Networks](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-create-wnd-models) | `reference/standard-sql/bigqueryml-syntax-create-wnd-models` |


### Interactive Notebook
- [`demo.ipynb`](./demo.ipynb) — BigQuery Studio / Colab Enterprise Interactive Lab Notebook.
