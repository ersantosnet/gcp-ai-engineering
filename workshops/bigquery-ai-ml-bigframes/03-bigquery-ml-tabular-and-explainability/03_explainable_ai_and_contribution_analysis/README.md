# 03.3 — Explainable AI (ML.EXPLAIN_PREDICT), AI.KEY_DRIVERS & Contribution Analysis

> **Theme:** BigQuery Docs — P1: AI, BQML, Vector Search & BigFrames


> ⏱️ **Estimated Time:** 25–35 mins | 📊 **Level:** Intermediate | 💰 **Cost:** Free Offline Dry-Run (`--dry-run`) / <$0.05 in Live BigQuery

## 💡 Why This Matters

Traditionally, applying AI and machine learning to enterprise warehouse data required exporting terabytes of tables to external GPU clusters. **Explainable AI (ML.EXPLAIN_PREDICT), AI.KEY_DRIVERS & Contribution Analysis** brings generative AI, vector search, and machine learning directly inside BigQuery's petabyte-scale engine—eliminating data movement and keeping governance under standard SQL and Python (`BigFrames`).

## 🎯 Learning Objectives

By completing **Explainable AI (ML.EXPLAIN_PREDICT), AI.KEY_DRIVERS & Contribution Analysis**, you will be able to:
1. **Understand the Core Architecture:** Explain the intuition, execution model, and real-world use cases behind **Explainable AI (ML.EXPLAIN_PREDICT), AI.KEY_DRIVERS & Contribution Analysis**.
2. **Write Production-Grade Code:** Implement and run the complete working examples (`demo.py` / `demo.ipynb`) following best-practice guardrails.
3. **Diagnose & Optimize Performance:** Avoid common anti-patterns (such as data leakage, memory bottlenecks, or uncalibrated outputs) and validate results on held-out exercises.

## 🛠️ Required Resources & Prerequisites

- **Offline Dry-Run Mode (Free — Zero Cloud Account Needed):**
  - Python `3.10+` (`python3 demo.py --dry-run`) to validate SQL syntax and inspect simulated results locally.
- **Live Google Cloud Mode (BigQuery Studio / Colab Enterprise):**
  - A Google Cloud Project with the **BigQuery API**, **BigQuery Connection API**, and **Vertex AI API** enabled.
  - A Cloud Resource Connection (`bq_llm_conn`) and IAM roles: `roles/bigquery.user`, `roles/bigquery.connectionUser`, and `roles/aiplatform.user`.

---

> **Module**: [`03-bigquery-ml-tabular-and-explainability`](../README.md)
> **Grounded Theme Partition**: `BigQuery Docs — P1: AI, BQML, Vector Search & BigFrames`

## 1. Executive Summary
Computing local Shapley / TreeSHAP feature attributions per prediction using ML.EXPLAIN_PREDICT, discovering top statistical drivers of an outcome with the zero-DDL AI.KEY_DRIVERS TVF, and quantifying multi-dimensional metric shifts between test and control segments using CONTRIBUTION_ANALYSIS (ML.GET_INSIGHTS).

---

## 2. Architecture & Execution Flow

```mermaid
flowchart TD
    M["Trained BQML Model"] --> EXP["ML.EXPLAIN_PREDICT(MODEL, TABLE)<br/>(Top-K Local Shapley Feature Attributions)"]
    RAW["Tabular Metric Table<br/>(Test vs Control Slices)"] --> KD["AI.KEY_DRIVERS TVF<br/>(Zero-Model Key Driver Discovery)"]
    RAW --> CA["CREATE MODEL ... MODEL_TYPE='CONTRIBUTION_ANALYSIS'<br/>+ ML.GET_INSIGHTS (Apriori Segment Attribution)"]
```

---

## 3. Technical Deep Dive & Best Practices

### 1. Three Complementary Explainability & Root-Cause Engines in BigQuery
1. **Model-Based Explainable AI (`ML.EXPLAIN_PREDICT` & `ENABLE_GLOBAL_EXPLAIN = TRUE`)**:
   - Explains *why* a predictive model (`BOOSTED_TREE`, `DNN`, `LOGISTIC_REGRESSION`) produced a specific score for each row by decomposing the prediction into baseline value + additive feature attributions (TreeSHAP / sampled Shapley / Integrated Gradients).
2. **Zero-DDL Key Driver Discovery (`AI.KEY_DRIVERS`)**:
   - A Table-Valued Function (must be placed in the `FROM` clause using `=>` named arguments) that automatically identifies which dimensions and values drive a target metric without requiring a `CREATE MODEL` step!
3. **Multi-Dimensional Segment Attribution (`MODEL_TYPE = 'CONTRIBUTION_ANALYSIS'` + `ML.GET_INSIGHTS`)**:
   - Uses Apriori candidate pruning to compare a **Test** group (e.g., this month's revenue or churn) against a **Control** group (last month's revenue) across all combinations of dimensions (`department`, `category`, `brand`) and surfaces the exact segments responsible for unexpected metric shifts (both summable metrics and ratio metrics).

---

## 4. Hands-On Deliverables in This Sub-Module

1. **[`demo.sql`](./demo.sql)** — Complete, runnable BigQuery GoogleSQL script demonstrating `Explainable AI (ML.EXPLAIN_PREDICT), AI.KEY_DRIVERS & Contribution Analysis`.
2. **[`demo.py`](./demo.py)** — Python / BigFrames runner supporting `--dry-run` (offline validation on Cloudtop) and `--live --project <PROJECT_ID>`.
3. **[`exercise.sql`](./exercise.sql) & [`solution.sql`](./solution.sql)** — Hands-on practice exercise with starter `TODO` blocks and the full reference solution.

---

## Official BigQuery Documentation References

| Official Documentation Guide / Syntax Reference | Path Slug in `BigQuery Docs — P1` |
| :--- | :--- |
| [Explainable AI overview in BigQuery ML](https://docs.cloud.google.com/bigquery/docs/xai-overview) | `xai-overview` |
| [Explainable AI SQL reference overview](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-xai-overview) | `reference/standard-sql/bigqueryml-syntax-xai-overview` |
| [ML.EXPLAIN_PREDICT syntax reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-explain-predict) | `reference/standard-sql/bigqueryml-syntax-explain-predict` |
| [AI.KEY_DRIVERS syntax reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-ai-key-drivers) | `reference/standard-sql/bigqueryml-syntax-ai-key-drivers` |
| [Contribution analysis overview](https://docs.cloud.google.com/bigquery/docs/contribution-analysis) | `contribution-analysis` |
| [CREATE MODEL for CONTRIBUTION_ANALYSIS](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-create-contribution-analysis) | `reference/standard-sql/bigqueryml-syntax-create-contribution-analysis` |
| [Get contribution analysis insights (summable metric)](https://docs.cloud.google.com/bigquery/docs/get-contribution-analysis-insights) | `get-contribution-analysis-insights` |
| [Get contribution analysis insights (sum ratio metric)](https://docs.cloud.google.com/bigquery/docs/get-contribution-analysis-insights-sum-ratio) | `get-contribution-analysis-insights-sum-ratio` |


### Interactive Notebook
- [`demo.ipynb`](./demo.ipynb) — BigQuery Studio / Colab Enterprise Interactive Lab Notebook.
