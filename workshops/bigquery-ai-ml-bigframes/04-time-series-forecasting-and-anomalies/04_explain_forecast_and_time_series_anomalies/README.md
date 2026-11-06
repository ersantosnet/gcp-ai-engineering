# 04.4 — Forecast Explainability (ML.EXPLAIN_FORECAST) & Time-Series Anomaly Detection

> **Theme:** BigQuery Docs — P1: AI, BQML, Vector Search & BigFrames


> ⏱️ **Estimated Time:** 25–35 mins | 📊 **Level:** Intermediate | 💰 **Cost:** Free Offline Dry-Run (`--dry-run`) / <$0.05 in Live BigQuery

## 💡 Why This Matters

Traditionally, applying AI and machine learning to enterprise warehouse data required exporting terabytes of tables to external GPU clusters. **Forecast Explainability (ML.EXPLAIN_FORECAST) & Time-Series Anomaly Detection** brings generative AI, vector search, and machine learning directly inside BigQuery's petabyte-scale engine—eliminating data movement and keeping governance under standard SQL and Python (`BigFrames`).

## 🎯 Learning Objectives

By completing **Forecast Explainability (ML.EXPLAIN_FORECAST) & Time-Series Anomaly Detection**, you will be able to:
1. **Understand the Core Architecture:** Explain the intuition, execution model, and real-world use cases behind **Forecast Explainability (ML.EXPLAIN_FORECAST) & Time-Series Anomaly Detection**.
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
Decomposing historical and forecasted time-series values into trend, seasonal_period_yearly/weekly, holiday_effect, spikes_and_dips, and step_changes using ML.EXPLAIN_FORECAST, and isolating historical/new anomalies with ML.DETECT_ANOMALIES.

---

## 2. Architecture & Execution Flow

```mermaid
flowchart LR
    M["Trained ARIMA_PLUS Model<br/>(decompose_time_series = TRUE)"] --> EF["ML.EXPLAIN_FORECAST(MODEL, STRUCT(14 AS horizon))"]
    EF --> COMP["Additive Component Breakdown:<br/>trend + seasonal_period_weekly + holiday_effect + step_changes + spikes_and_dips"]
    M --> ANOM["ML.DETECT_ANOMALIES(MODEL, STRUCT(0.99 AS anomaly_prob_threshold))"]
```

---

## 3. Technical Deep Dive & Best Practices

### 1. White-Box Time-Series Decomposition with `ML.EXPLAIN_FORECAST`
When `decompose_time_series = TRUE` is enabled on an `ARIMA_PLUS` model, `ML.EXPLAIN_FORECAST` returns both the historical in-sample rows and the future forecasted horizon broken down into exact additive components:
- `trend`: Long-term structural trajectory (including `step_changes` level shifts detected via changepoint detection).
- `seasonal_period_weekly` / `seasonal_period_yearly`: Cyclical calendar components.
- `holiday_effect`: Exact dollar/unit lift attributed to each holiday (e.g., Thanksgiving, New Year's Eve, Super Bowl).
- `spikes_and_dips` & `residual`: Isolated historical outliers cleaned prior to ARIMA fitting.

### 2. Parametric Anomaly Detection (`ML.DETECT_ANOMALIES`)
`ML.DETECT_ANOMALIES(MODEL ..., STRUCT(0.99 AS anomaly_prob_threshold))` evaluates either the historical training series or a new target table and flags timestamps whose observed values fall outside the $(1 - \alpha)$ prediction interval.

---

## 4. Hands-On Deliverables in This Sub-Module

1. **[`demo.sql`](./demo.sql)** — Complete, runnable BigQuery GoogleSQL script demonstrating `Forecast Explainability (ML.EXPLAIN_FORECAST) & Time-Series Anomaly Detection`.
2. **[`demo.py`](./demo.py)** — Python / BigFrames runner supporting `--dry-run` (offline validation on Cloudtop) and `--live --project <PROJECT_ID>`.
3. **[`exercise.sql`](./exercise.sql) & [`solution.sql`](./solution.sql)** — Hands-on practice exercise with starter `TODO` blocks and the full reference solution.

---

## Official BigQuery Documentation References

| Official Documentation Guide / Syntax Reference | Path Slug in `BigQuery Docs — P1` |
| :--- | :--- |
| [ML.EXPLAIN_FORECAST syntax reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-explain-forecast) | `reference/standard-sql/bigqueryml-syntax-explain-forecast` |
| [Anomaly detection overview in BigQuery ML](https://docs.cloud.google.com/bigquery/docs/anomaly-detection-overview) | `anomaly-detection-overview` |
| [Time-series anomaly detection tutorial](https://docs.cloud.google.com/bigquery/docs/time-series-anomaly-detection-tutorial) | `time-series-anomaly-detection-tutorial` |


### Interactive Notebook
- [`demo.ipynb`](./demo.ipynb) — BigQuery Studio / Colab Enterprise Interactive Lab Notebook.
