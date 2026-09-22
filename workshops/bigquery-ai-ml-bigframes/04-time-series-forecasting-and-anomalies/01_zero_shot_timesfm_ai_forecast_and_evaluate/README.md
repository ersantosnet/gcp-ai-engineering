# 04.1 — Zero-Shot Foundation Model Forecasting & Anomaly Detection (TimesFM 2.5)

> **Module**: [`04-time-series-forecasting-and-anomalies`](../README.md)
> **Grounded NotebookLM Partition**: `BigQuery Docs — P1: AI, BQML, Vector Search & BigFrames` (`12841aa1-4b61-4955-9146-ed32fafadf02`)

## 1. Executive Summary
Running zero-shot multi-series forecasting and anomaly detection directly in SQL using Google's TimesFM 2.5 foundation model (AI.FORECAST and AI.DETECT_ANOMALIES) and evaluating backtest error metrics with AI.EVALUATE.

---

## 2. Architecture & Execution Flow

```mermaid
flowchart LR
    TS["Full Time Series<br/>(v_daily_category_sales)"] --> SPLIT["Chronological Split<br/>History (<= Cutoff) vs Actuals (> Cutoff)"]
    SPLIT --> FC["FROM AI.FORECAST(TABLE history_data,<br/>data_col => 'total_sales_usd',<br/>timestamp_col => 'sale_date',<br/>id_cols => ['category_name'],<br/>model => 'TimesFM 2.5', horizon => 14)"]
    SPLIT --> EV["FROM AI.EVALUATE(history_data => ...,<br/>actual_data => ...,<br/>data_col => 'total_sales_usd')"]
    SPLIT --> AN["FROM AI.DETECT_ANOMALIES(history_data => ...,<br/>target_data => ...)"]
```

---

## 3. Technical Deep Dive & Best Practices

### 1. Mandatory Rules for `AI.FORECAST` & `AI.EVALUATE` (`bigquery-ai-ml` Skill)
1. **Table-Valued Functions in `FROM` Clause with `=>` Named Arguments**:
   - `AI.FORECAST`, `AI.EVALUATE`, and `AI.DETECT_ANOMALIES` are Table-Valued Functions (TVFs)—they **MUST** be placed in the `FROM` clause and use `=>` for named arguments (`data_col => 'total_sales_usd'`, `timestamp_col => 'sale_date'`, `horizon => 14`).
2. **Mandatory Chronological Split for `TimesFM` Backtesting**:
   - When evaluating **TimesFM** (`AI.EVALUATE`), you **MUST** split your time series chronologically around a cutoff timestamp into two disjoint tables/CTEs:
     - **Historical Data (`history_data`)**: Passed as `history_data` in `AI.EVALUATE` and as the input table in `AI.FORECAST`.
     - **Evaluation Data (`actual_data`)**: Future ground-truth rows (`sale_date > cutoff_date`) passed as `actual_data` in `AI.EVALUATE`.
3. **Zero-Shot Anomaly Detection (`AI.DETECT_ANOMALIES`)**:
   - Uses TimesFM prediction intervals (`anomaly_prob_threshold => 0.95`) to flag anomalous spikes or drops in target time windows without fitting an ARIMA model.

---

## 4. Hands-On Deliverables in This Sub-Module

1. **[`demo.sql`](./demo.sql)** — Complete, runnable BigQuery GoogleSQL script demonstrating `Zero-Shot Foundation Model Forecasting & Anomaly Detection (TimesFM 2.5)`.
2. **[`demo.py`](./demo.py)** — Python / BigFrames runner supporting `--dry-run` (offline validation on Cloudtop) and `--live --project <PROJECT_ID>`.
3. **[`exercise_and_solution.sql`](./exercise_and_solution.sql)** — Hands-on practice exercise with starter `TODO` blocks and the full reference solution.

---

## Official BigQuery Documentation & NotebookLM References

| Official Documentation Guide / Syntax Reference | Path Slug in `BigQuery Docs — P1` |
| :--- | :--- |
| [Time-series forecasting overview in BigQuery](https://docs.cloud.google.com/bigquery/docs/forecasting-overview) | `forecasting-overview` |
| [TimesFM time-series forecasting tutorial](https://docs.cloud.google.com/bigquery/docs/timesfm-time-series-forecasting-tutorial) | `timesfm-time-series-forecasting-tutorial` |
| [TimesFM anomaly detection tutorial](https://docs.cloud.google.com/bigquery/docs/timesfm-anomaly-detection-tutorial) | `timesfm-anomaly-detection-tutorial` |
| [AI.FORECAST syntax reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-ai-forecast) | `reference/standard-sql/bigqueryml-syntax-ai-forecast` |
| [AI.EVALUATE syntax reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-ai-evaluate) | `reference/standard-sql/bigqueryml-syntax-ai-evaluate` |
| [AI.DETECT_ANOMALIES syntax reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-ai-detect-anomalies) | `reference/standard-sql/bigqueryml-syntax-ai-detect-anomalies` |


### Interactive Notebook
- [`demo.ipynb`](./demo.ipynb) — BigQuery Studio / Colab Enterprise Interactive Lab Notebook.
