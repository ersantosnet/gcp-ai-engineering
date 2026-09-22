# 📈 Module 04: Time-Series Forecasting & Anomaly Detection (TimesFM 2.5 & ARIMA_PLUS)


> ⏱️ **Estimated Time:** 25–35 mins | 📊 **Level:** Intermediate | 💰 **Cost:** Free Offline Dry-Run (`--dry-run`) / <$0.05 in Live BigQuery

## 💡 Why This Matters

Traditionally, applying AI and machine learning to enterprise warehouse data required exporting terabytes of tables to external GPU clusters. **Module 04: Time-Series Forecasting & Anomaly Detection (TimesFM 2.5 & ARIMA_PLUS)** brings generative AI, vector search, and machine learning directly inside BigQuery's petabyte-scale engine—eliminating data movement and keeping governance under standard SQL and Python (`BigFrames`).

## 🎯 Learning Objectives

By completing **Module 04: Time-Series Forecasting & Anomaly Detection (TimesFM 2.5 & ARIMA_PLUS)**, you will be able to:
1. **Understand the Core Architecture:** Explain the intuition, execution model, and real-world use cases behind **Module 04: Time-Series Forecasting & Anomaly Detection (TimesFM 2.5 & ARIMA_PLUS)**.
2. **Write Production-Grade Code:** Implement and run the complete working examples (`demo.py` / `demo.ipynb`) following best-practice guardrails.
3. **Diagnose & Optimize Performance:** Avoid common anti-patterns (such as data leakage, memory bottlenecks, or uncalibrated outputs) and validate results on held-out exercises.

## 🛠️ Required Resources & Prerequisites

- **Offline Dry-Run Mode (Free — Zero Cloud Account Needed):**
  - Python `3.10+` (`python3 demo.py --dry-run`) to validate SQL syntax and inspect simulated results locally.
- **Live Google Cloud Mode (BigQuery Studio / Colab Enterprise):**
  - A Google Cloud Project with the **BigQuery API**, **BigQuery Connection API**, and **Vertex AI API** enabled.
  - A Cloud Resource Connection (`bq_llm_conn`) and IAM roles: `roles/bigquery.user`, `roles/bigquery.connectionUser`, and `roles/aiplatform.user`.

---

Welcome to **Module 04** of the **BigQuery AI, BQML, Vector Search & BigFrames Workshop**!

BigQuery provides two industry-leading time-series architectures:
1. **Zero-Shot Foundation Model Forecasting (`AI.FORECAST` & `AI.DETECT_ANOMALIES` powered by Google `TimesFM 2.5`)**: Forecast thousands of series instantaneously in a single SQL `FROM` clause without `CREATE MODEL` training overhead, and backtest accuracy with `AI.EVALUATE`.
2. **Parametric Decomposition & Exogenous Regressors (`ARIMA_PLUS` & `ARIMA_PLUS_XREG`)**: Decompose time series into trend, multiple seasonal periods, regional/custom holiday effects, step changes, and external promotional regressors, with full explainability via `ML.EXPLAIN_FORECAST`.

---

## 🗺️ Module 04 Architecture & Learning Flow

```mermaid
flowchart LR
    subgraph L1["04.1 Zero-Shot TimesFM 2.5"]
        A1["Chronological History / Actuals Split"] --> A2["AI.FORECAST & AI.EVALUATE"]
        A2 --> A3["AI.DETECT_ANOMALIES"]
    end
    subgraph L2["04.2 Parametric ARIMA_PLUS & XREG"]
        B1["ARIMA_PLUS / ARIMA_PLUS_XREG"] --> B2["ML.ARIMA_EVALUATE & ML.FORECAST"]
    end
    subgraph L3["04.3 Hierarchical & Holiday Forecasting"]
        C1["time_series_id_col (Multi-Series)"] --> C2["hierarchical_time_series & holiday_region"]
    end
    subgraph L4["04.4 Explainability & Anomaly Detection"]
        D1["ML.EXPLAIN_FORECAST"] --> D2["ML.DETECT_ANOMALIES"]
    end
    L1 --> L2 --> L3 --> L4
```

---

## 📚 Sub-Module Catalog

| Sub-Module | Lesson Title | Folder | Key BigQuery Time-Series APIs |
| :---: | :--- | :--- | :--- |
| **04.1** | **Zero-Shot Foundation Forecasting (`AI.FORECAST`, `AI.EVALUATE`, `AI.DETECT_ANOMALIES`)** | [`01_zero_shot_timesfm_ai_forecast_and_evaluate`](./01_zero_shot_timesfm_ai_forecast_and_evaluate/README.md) | `AI.FORECAST(model => 'TimesFM 2.5')`, `AI.EVALUATE`, `AI.DETECT_ANOMALIES`, chronological history/actuals splitting. |
| **04.2** | **Parametric `ARIMA_PLUS`, Exogenous Regressors (`ARIMA_PLUS_XREG`) & Limits** | [`02_arima_plus_and_external_regressors_xreg`](./02_arima_plus_and_external_regressors_xreg/README.md) | `MODEL_TYPE='ARIMA_PLUS'`, `'ARIMA_PLUS_XREG'`, `ML.ARIMA_EVALUATE`, `ML.FORECAST`, `forecast_limit_lower_bound`. |
| **04.3** | **Multi-Series, Hierarchical Reconciliation & Holiday Effects** | [`03_multi_series_hierarchical_and_holiday_forecasting`](./03_multi_series_hierarchical_and_holiday_forecasting/README.md) | `time_series_id_col`, `hierarchical_time_series`, `holiday_region`, custom holiday tables, `e2e-journey-forecast`. |
| **04.4** | **Forecast Explainability (`ML.EXPLAIN_FORECAST`) & Time-Series Anomalies** | [`04_explain_forecast_and_time_series_anomalies`](./04_explain_forecast_and_time_series_anomalies/README.md) | `ML.EXPLAIN_FORECAST` (trend, seasonal, holiday, spikes/dips, step changes) and `ML.DETECT_ANOMALIES`. |
