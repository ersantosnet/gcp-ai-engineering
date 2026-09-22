# 📈 Module 04: Time-Series Forecasting & Anomaly Detection (TimesFM 2.5 & ARIMA_PLUS)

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
