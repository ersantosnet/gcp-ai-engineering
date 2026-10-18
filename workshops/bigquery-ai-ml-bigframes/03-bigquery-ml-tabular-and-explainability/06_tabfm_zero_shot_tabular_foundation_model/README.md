# 03.6 — Zero-Shot Tabular Foundation Model (`TabFM`) & In-Context Tabular Inference

> **Theme:** BigQuery Docs — P1: AI, BQML, Vector Search & BigFrames

> ⏱️ **Estimated Time:** 25–35 mins | 📊 **Level:** Advanced | 💰 **Cost:** Free Offline Dry-Run (`--dry-run`) / <$0.05 in Live BigQuery

## 💡 Why This Matters

Training custom gradient-boosted trees (`BOOSTED_TREE_CLASSIFIER`) requires labeled historical datasets, hyperparameter tuning, and model maintenance. **BigQuery ML's Zero-Shot Tabular Foundation Model (`TabFM` via `AI.PREDICT`)** performs in-context tabular classification and regression directly over few-shot/context tables without iterative gradient descent or `CREATE MODEL` training overhead—ideal for cold-start products, rapid prototyping, and benchmarking against supervised GBDTs.

## 🎯 Learning Objectives

By completing **Lesson 03.6 — Zero-Shot Tabular Foundation Model (`TabFM`) & In-Context Tabular Inference**, you will be able to:
1. **Run Zero-Shot Tabular Inference:** Execute in-context tabular predictions over structured BigQuery tables without training a persistent model artifact.
2. **Design Leakage-Free Context vs Target Splits:** Separate labeled context examples (`context_data`) from unlabelled target rows (`target_data`) in SQL.
3. **Benchmark `TabFM` vs `BOOSTED_TREE_CLASSIFIER`:** Compare zero-shot latency, cost, and ROC-AUC against a supervised `CREATE MODEL ... OPTIONS(model_type='BOOSTED_TREE_CLASSIFIER')` baseline.

---

## 1. Architecture & Execution Flow

```mermaid
flowchart LR
    CTX["Labeled Context Rows<br/>(Few-Shot Reference Table)"] --> TABFM["BigQuery Tabular Foundation Model<br/>(TabFM In-Context Inference)"]
    TGT["Target Unlabeled Rows<br/>(Cold-Start Cohort)"] --> TABFM
    TABFM --> OUT["Predicted Label + Probability Distribution"]
```

---

## 2. Hands-On Deliverables in This Sub-Module

1. **[`demo.sql`](./demo.sql)** — Complete GoogleSQL script demonstrating `TabFM` zero-shot tabular inference alongside a supervised `BOOSTED_TREE_CLASSIFIER` baseline.
2. **[`demo.py`](./demo.py)** — Python / BigFrames validator supporting `--dry-run` (offline validation) and `--live --project <PROJECT_ID>`.
3. **[`exercise.sql`](./exercise.sql) & [`solution.sql`](./solution.sql)** — Hands-on practice exercise with starter `TODO` blocks and the full reference solution.
4. **[`demo.ipynb`](./demo.ipynb)** — Interactive BigQuery Studio / Colab Enterprise notebook.

---

## Official BigQuery Documentation References

| Official Documentation Guide / Syntax Reference | Path Slug in `BigQuery Docs — P1` |
| :--- | :--- |
| [End-to-end user journey for each model](https://docs.cloud.google.com/bigquery/docs/e2e-journey) | `e2e-journey` |
| [BigQuery ML introduction](https://docs.cloud.google.com/bigquery/docs/bqml-introduction) | `bqml-introduction` |
| [CREATE MODEL statement for boosted tree models](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-create-boosted-tree) | `reference/standard-sql/bigqueryml-syntax-create-boosted-tree` |
