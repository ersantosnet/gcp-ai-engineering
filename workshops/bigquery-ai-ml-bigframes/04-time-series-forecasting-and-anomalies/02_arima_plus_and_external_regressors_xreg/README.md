# 04.2 — Parametric ARIMA_PLUS, External Regressors (ARIMA_PLUS_XREG) & Bounded Limits

> **Theme:** BigQuery Docs — P1: AI, BQML, Vector Search & BigFrames


> ⏱️ **Estimated Time:** 25–35 mins | 📊 **Level:** Intermediate | 💰 **Cost:** Free Offline Dry-Run (`--dry-run`) / <$0.05 in Live BigQuery

## 💡 Why This Matters

Traditionally, applying AI and machine learning to enterprise warehouse data required exporting terabytes of tables to external GPU clusters. **Parametric ARIMA_PLUS, External Regressors (ARIMA_PLUS_XREG) & Bounded Limits** brings generative AI, vector search, and machine learning directly inside BigQuery's petabyte-scale engine—eliminating data movement and keeping governance under standard SQL and Python (`BigFrames`).

## 🎯 Learning Objectives

By completing **Parametric ARIMA_PLUS, External Regressors (ARIMA_PLUS_XREG) & Bounded Limits**, you will be able to:
1. **Understand the Core Architecture:** Explain the intuition, execution model, and real-world use cases behind **Parametric ARIMA_PLUS, External Regressors (ARIMA_PLUS_XREG) & Bounded Limits**.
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
Training decomposed state-space ARIMA_PLUS and ARIMA_PLUS_XREG models with external promotional/pricing regressors, enforcing non-negative or capacity-bounded forecasts via forecast_limit_lower_bound / upper_bound, and inspecting auto.ARIMA candidate orders with ML.ARIMA_EVALUATE.

---

## 2. Architecture & Execution Flow

```mermaid
flowchart LR
    TS["Time Series + Promo Regressors"] --> M["CREATE MODEL ... OPTIONS(<br/>model_type='ARIMA_PLUS_XREG',<br/>time_series_timestamp_col='sale_date',<br/>time_series_data_col='total_sales_usd',<br/>forecast_limit_lower_bound=0.0)"]
    M --> AE["ML.ARIMA_EVALUATE(MODEL)<br/>Inspect (p,d,q) AIC & Drift"]
    M --> FC["ML.FORECAST(MODEL, STRUCT(14 AS horizon),<br/>FUTURE_XREG_TABLE)"]
```

---

## 3. Technical Deep Dive & Best Practices

### 1. When to Use `ARIMA_PLUS` / `ARIMA_PLUS_XREG` vs. `TimesFM`
- **`AI.FORECAST` (`TimesFM 2.5`)** excels at zero-shot forecasting when you want immediate forecasts without model training.
- **`ARIMA_PLUS` & `ARIMA_PLUS_XREG`** excel when:
  1. You have **known future external regressors (`XREG`)**—such as planned promotional discounts (`promo_discount_pct`), marketing spend, or price changes—that must be passed into `ML.FORECAST` to simulate "what-if" scenarios.
  2. You need hard physical constraints on forecasted values via `forecast_limit_lower_bound = 0` (preventing negative sales forecasts) and `forecast_limit_upper_bound = <warehouse_capacity>`.
  3. You want full decomposition inspection via `ML.ARIMA_EVALUATE` (`non_seasonal_p`, `d`, `q`, AIC, variance) and `ML.EXPLAIN_FORECAST`.

---

## 4. Hands-On Deliverables in This Sub-Module

1. **[`demo.sql`](./demo.sql)** — Complete, runnable BigQuery GoogleSQL script demonstrating `Parametric ARIMA_PLUS, External Regressors (ARIMA_PLUS_XREG) & Bounded Limits`.
2. **[`demo.py`](./demo.py)** — Python / BigFrames runner supporting `--dry-run` (offline validation on Cloudtop) and `--live --project <PROJECT_ID>`.
3. **[`exercise.sql`](./exercise.sql) & [`solution.sql`](./solution.sql)** — Hands-on practice exercise with starter `TODO` blocks and the full reference solution.

---

## Official BigQuery Documentation References

| Official Documentation Guide / Syntax Reference | Path Slug in `BigQuery Docs — P1` |
| :--- | :--- |
| [Single time-series forecasting with ARIMA_PLUS](https://docs.cloud.google.com/bigquery/docs/arima-single-time-series-forecasting-tutorial) | `arima-single-time-series-forecasting-tutorial` |
| [Single time-series forecasting with external regressors (ARIMA_PLUS_XREG)](https://docs.cloud.google.com/bigquery/docs/arima-plus-xreg-single-time-series-forecasting-tutorial) | `arima-plus-xreg-single-time-series-forecasting-tutorial` |
| [Multiple time-series forecasting with ARIMA_PLUS_XREG](https://docs.cloud.google.com/bigquery/docs/arima-plus-xreg-multiple-time-series-forecasting-tutorial) | `arima-plus-xreg-multiple-time-series-forecasting-tutorial` |
| [Time-series forecasting with upper/lower limits](https://docs.cloud.google.com/bigquery/docs/arima-time-series-forecasting-with-limits-tutorial) | `arima-time-series-forecasting-with-limits-tutorial` |
| [ML.FORECAST syntax reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-forecast) | `reference/standard-sql/bigqueryml-syntax-forecast` |
| [ML.ARIMA_EVALUATE syntax reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-arima-evaluate) | `reference/standard-sql/bigqueryml-syntax-arima-evaluate` |


### Interactive Notebook
- [`demo.ipynb`](./demo.ipynb) — BigQuery Studio / Colab Enterprise Interactive Lab Notebook.
