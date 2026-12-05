# Module 05 — Time-Series Forecasting, `TimesFM 3.0` & Anomaly Detection

**Industry Vertical:** Supply Chain Demand Planning & Energy IoT Grid Telemetry (`bigquery-public-data.iowa_liquor_sales` + `bq_ai_workshop.v_daily_category_sales` + `bq_ai_workshop.energy_iot_grid_telemetry`)
**Runtime Contract:** Google Cloud BigQuery (`US`), Zero-Shot `TimesFM 2.0`/`2.5`/`3.0` (`AI.FORECAST`, `AI.EVALUATE`, `AI.DETECT_ANOMALIES`, Preview), Production GA `ARIMA_PLUS` & `ARIMA_PLUS_XREG` (`ML.FORECAST`, `ML.EXPLAIN_FORECAST`, `ML.TREND`, `ML.SEASONALITY`, `ML.DETECT_CHANGE_POINTS`, `ML.DETECT_ANOMALIES`), `bq_ai_lab` guarded runner (`maximum_bytes_billed >= 50 MiB`)
**Companion Hubs:** [Workshop README](../README.md) · [Lecture 05](../lectures/05_time_series_timesfm3_and_anomaly_detection.md) · [ADR 05](../architectures/05_timesfm3_multivariate_and_arima_adr.md) · [Cheatsheet 04](../cheatsheets/04_bqml_tabfm_and_timesfm3_decision_guide.md) · [Slides Deck 02](../slides/02_bqml_tabfm_timesfm3_and_bigframes_deck.md) · [References](../references/README.md)

## Overview

Module `05` takes you from instant zero-shot time-series foundation forecasting (`TimesFM 2.5` and multivariate `TimesFM 3.0`) to production GA statistical forecasting (`ARIMA_PLUS`, `ARIMA_PLUS_XREG`, hierarchical store-to-category reconciliation, holiday modeling, and training speed-up) and operational diagnostics that separate permanent structural regime breaks (`ML.DETECT_CHANGE_POINTS`) from transient point spikes (`ML.DETECT_ANOMALIES` and `AI.DETECT_ANOMALIES`).

```mermaid
flowchart LR
    L1["05.1 TimesFM Univariate Forecast and Anomaly Detection"] --> L2["05.2 TimesFM 3.0 Multivariate Covariate Forecasting"]
    L2 --> L3["05.3 ARIMA_PLUS_XREG, Speed-Up and Hierarchical Roll-Ups"]
    L3 --> L4["05.4 Decomposition, Change Points and ML vs AI Anomalies"]
```

## Lesson Progression

| Lesson | Focus & Key BigQuery SQL Primitives | Primary Data Sources |
| :--- | :--- | :--- |
| **[05.1 — Zero-Shot `TimesFM` Univariate Forecasting & Anomaly Detection](./05.1_timesfm_univariate_and_anomaly_detection/README.md)** | `AI.FORECAST` (`TimesFM 2.0` / `2.5` / `3.0`), `AI.EVALUATE` chronological backtesting, `AI.DETECT_ANOMALIES`, `context_window`, `anomaly_prob_threshold`, leakage-free splits | `v_daily_category_sales`, `energy_iot_grid_telemetry` |
| **[05.2 — `TimesFM 3.0` Multivariate Forecasting with Past & Future Covariates](./05.2_timesfm_3_multivariate_forecasting/README.md)** | `TimesFM 3.0` (`330M` params) single- & multi-series multivariate `AI.FORECAST`, `target_cols`, `past_covariate_cols`, `future_covariate_cols`, `id_cols`, unified `NULL`-future-target horizon grids via `GENERATE_DATE_ARRAY` & `GENERATE_TIMESTAMP_ARRAY` | `energy_iot_grid_telemetry`, `v_daily_category_sales` |
| **[05.3 — `ARIMA_PLUS`, `ARIMA_PLUS_XREG` & Hierarchical Forecasting](./05.3_arima_plus_xreg_and_hierarchical_forecasting/README.md)** | `ARIMA_PLUS`, `ARIMA_PLUS_XREG`, `arima-speed-up` (`AUTO_ARIMA_MAX_ORDER`, `TIME_SERIES_LENGTH_FRACTION`), `hierarchical_time_series_cols`, `holiday_region` (`ML.HOLIDAY_INFO`), `forecast_limit_lower_bound`, `ML.ARIMA_EVALUATE`, `ML.ARIMA_COEFFICIENTS` | `v_daily_category_sales`, `iowa_liquor_sales`, `energy_iot_grid_telemetry` |
| **[05.4 — Decomposition, Structural Change Points & ML vs. AI Anomalies](./05.4_decomposition_change_points_and_ml_anomalies/README.md)** | `ML.EXPLAIN_FORECAST`, `ML.TREND`, `ML.SEASONALITY`, empirically verified `ML.DETECT_CHANGE_POINTS(data_col, timestamp_col, id_cols)`, `ML.DETECT_ANOMALIES` vs. `AI.DETECT_ANOMALIES(model => 'TimesFM 3.0')` | `energy_iot_grid_telemetry`, `v_daily_category_sales` |

## Execution Quickstart

Every lesson ships an identical cloud-native, live-first bundle (`README.md`, `demo.ipynb`, `demo.sql`, `demo.py`, `exercise.sql`, `exercise.py`, `solution.sql`, `solution.py`):

```bash
# Offline rendered SQL + guardrail inspection (zero GCP credentials required)
workshops/bigquery-ai-ml-bigframes/.venv/bin/python \
  workshops/bigquery-ai-ml-bigframes/05_time_series_forecasting_and_anomalies/05.1_timesfm_univariate_and_anomaly_detection/demo.py \
  --print-plan

# Free live BigQuery dry-run byte estimation ($0 billed)
workshops/bigquery-ai-ml-bigframes/.venv/bin/python \
  workshops/bigquery-ai-ml-bigframes/05_time_series_forecasting_and_anomalies/05.1_timesfm_univariate_and_anomaly_detection/demo.py \
  --sql-dry-run

# Guarded live BigQuery execution (maximum_bytes_billed >= 50 MiB, with GA ARIMA fallback on Preview quota)
workshops/bigquery-ai-ml-bigframes/.venv/bin/python \
  workshops/bigquery-ai-ml-bigframes/05_time_series_forecasting_and_anomalies/05.1_timesfm_univariate_and_anomaly_detection/demo.py
```

## Foundational Math & Engineering Bridges

- [Math for AI Concept Index](../../../learning/00-math-for-ai/concept_index.md)
- [Statistics for Evaluation](../../../learning/00-math-for-ai/04_statistics_for_evaluation.ipynb)
- [Distributions, Outliers & Transformations](../../../learning/01-exploratory-data-analysis/02_distributions_outliers_and_transformations.ipynb)
- [Anomaly & Novelty Detection](../../../learning/03-unsupervised-learning/04_anomaly_and_novelty_detection.ipynb)
- [Attention & Transformers Intuition](../../../learning/06-attention-and-transformers/01_from_rnns_to_attention_intuition.ipynb)

## License

Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/). Licensed under the Apache License, Version 2.0.
