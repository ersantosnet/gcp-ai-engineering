# 04.3 — Multi-Series, Hierarchical Reconciliation & Holiday Effects

> **Theme:** BigQuery Docs — P1: AI, BQML, Vector Search & BigFrames


> ⏱️ **Estimated Time:** 25–35 mins | 📊 **Level:** Intermediate | 💰 **Cost:** Free Offline Dry-Run (`--dry-run`) / <$0.05 in Live BigQuery

## 💡 Why This Matters

Traditionally, applying AI and machine learning to enterprise warehouse data required exporting terabytes of tables to external GPU clusters. **Multi-Series, Hierarchical Reconciliation & Holiday Effects** brings generative AI, vector search, and machine learning directly inside BigQuery's petabyte-scale engine—eliminating data movement and keeping governance under standard SQL and Python (`BigFrames`).

## 🎯 Learning Objectives

By completing **Multi-Series, Hierarchical Reconciliation & Holiday Effects**, you will be able to:
1. **Understand the Core Architecture:** Explain the intuition, execution model, and real-world use cases behind **Multi-Series, Hierarchical Reconciliation & Holiday Effects**.
2. **Write Production-Grade Code:** Implement and run the complete working examples (`demo.py` / `demo.ipynb`) following best-practice guardrails.
3. **Diagnose & Optimize Performance:** Avoid common anti-patterns (such as data leakage, memory bottlenecks, or uncalibrated outputs) and validate results on held-out exercises.

## 🛠️ Required Resources & Prerequisites

- **Offline Dry-Run Mode (Free — Zero Cloud Account Needed):**
  - Python `3.10+` (`python3 demo.py --dry-run`) to validate SQL syntax and inspect simulated results locally.
- **Live Google Cloud Mode (BigQuery Studio / Colab Enterprise):**
  - A Google Cloud Project with the **BigQuery API**, **BigQuery Connection API**, and **Vertex AI API** enabled.
  - A Cloud Resource Connection (`bq_llm_conn`) and IAM roles: `roles/bigquery.user`, `roles/bigquery.connectionUser`, and `roles/aiplatform.user`.

---

> **Module**: [`04-time-series-forecasting-and-anomalies`](../README.md)
> **Grounded Theme Partition**: `BigQuery Docs — P1: AI, BQML, Vector Search & BigFrames`

## 1. Executive Summary
Forecasting thousands of time series in parallel using time_series_id_col, enforcing additive coherence across product/geography hierarchies via hierarchical_time_series_cols, and modeling regional holiday lifts.

---

## 2. Architecture & Execution Flow

```mermaid
flowchart TD
    MULTI["Multi-Series Input<br/>(category_name, store_region, sale_date, total_sales)"] --> HIER["CREATE MODEL ... OPTIONS(<br/>model_type='ARIMA_PLUS',<br/>time_series_id_col=['category_name'],<br/>hierarchical_time_series_cols=['category_name'],<br/>holiday_region=['US'])"]
    HIER --> COH["Coherent Bottom-Up & Top-Line Forecasts<br/>(Sub-Series Sums Match Total Forecast Exactly!)"]
```

---

## 3. Technical Deep Dive & Best Practices

### 1. Scaling to 100,000+ Time Series (`time_series_id_col`)
Instead of looping in Python over every SKU or store, passing `time_series_id_col = ['category_name', 'store_id']` instructs BigQuery ML to fit thousands of independent `ARIMA_PLUS` pipelines in parallel across distributed BigQuery slots.

### 2. Hierarchical Time-Series Reconciliation (`hierarchical_time_series_cols`)
In enterprise planning, individual SKU forecasts often fail to sum up to the department or total company forecast. By specifying `hierarchical_time_series_cols = ['department', 'category_name']`, BigQuery ML automatically computes **coherent reconciled forecasts** at every level of the hierarchy!

---

## 4. Hands-On Deliverables in This Sub-Module

1. **[`demo.sql`](./demo.sql)** — Complete, runnable BigQuery GoogleSQL script demonstrating `Multi-Series, Hierarchical Reconciliation & Holiday Effects`.
2. **[`demo.py`](./demo.py)** — Python / BigFrames runner supporting `--dry-run` (offline validation on Cloudtop) and `--live --project <PROJECT_ID>`.
3. **[`exercise.sql`](./exercise.sql) & [`solution.sql`](./solution.sql)** — Hands-on practice exercise with starter `TODO` blocks and the full reference solution.

---

## Official BigQuery Documentation References

| Official Documentation Guide / Syntax Reference | Path Slug in `BigQuery Docs — P1` |
| :--- | :--- |
| [Multiple time-series forecasting tutorial](https://docs.cloud.google.com/bigquery/docs/arima-multiple-time-series-forecasting-tutorial) | `arima-multiple-time-series-forecasting-tutorial` |
| [Hierarchical time-series forecasting with ARIMA_PLUS](https://docs.cloud.google.com/bigquery/docs/arima-time-series-forecasting-with-hierarchical-time-series) | `arima-time-series-forecasting-with-hierarchical-time-series` |
| [Time-series forecasting with custom & regional holidays](https://docs.cloud.google.com/bigquery/docs/time-series-forecasting-holidays-tutorial) | `time-series-forecasting-holidays-tutorial` |
| [End-to-end journey for time-series forecasting](https://docs.cloud.google.com/bigquery/docs/e2e-journey-forecast) | `e2e-journey-forecast` |


### Interactive Notebook
- [`demo.ipynb`](./demo.ipynb) — BigQuery Studio / Colab Enterprise Interactive Lab Notebook.
