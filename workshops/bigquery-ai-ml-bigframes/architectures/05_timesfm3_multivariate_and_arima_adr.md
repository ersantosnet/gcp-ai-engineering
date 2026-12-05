# ADR 05: TimesFM 3.0 Multivariate Forecasting, ARIMA_PLUS_XREG, and Structural Change-Point Detection

**Status:** Accepted
**Module Scope:** [`05_time_series_forecasting_and_anomalies`](../05_time_series_forecasting_and_anomalies/) (`05.1`–`05.4`) — Supply Chain, Demand, and Energy IoT
**Navigation:** [Architectures Hub](./README.md) | [Blueprint 00](./00_gold_standard_workshop_blueprint.md) | [Lecture 05](../lectures/05_time_series_timesfm3_and_anomaly_detection.md) | [Cheatsheet 04](../cheatsheets/04_bqml_tabfm_and_timesfm3_decision_guide.md)

## Context and Architectural Problem

Supply chain replenishment (`iowa_liquor_sales`) and Energy IoT grid load forecasting track thousands of concurrent series driven by calendar holidays, promotional calendars, ambient temperature, and sudden structural regime shifts (such as a substation re-routing or store remodeling). Production forecasting architectures frequently break in four ways:

1. **Univariate Blindness to External Drivers:** Classical univariate forecasts ignore known future drivers such as scheduled promotions, holiday calendars, or forecasted temperatures, causing systematic under-forecasting on peak demand days.
2. **Lookahead Leakage in Backtests:** Evaluating a forecast model with random row splits or leaking future covariate values into historical windows inflates offline WAPE and MAPE while failing live deployment.
3. **Confusing Point Spikes with Permanent Structural Breaks:** Running only point anomaly detection (`ML.DETECT_ANOMALIES`) flags transient sensor glitches alongside permanent baseline shifts, drowning SRE and operations teams in false alerts when a step-change occurs.
4. **Incorrect Component Function Signatures:** Passing `time_series_timestamp_col` to `ML.DETECT_CHANGE_POINTS` fails BigQuery dry-run because the verified table-valued function expects `data_col` and `timestamp_col`.

## Decision

Standardize Module `05` on a dual-engine forecasting and diagnostics architecture pairing zero-shot **`TimesFM 2.5` / `TimesFM 3.0`** foundation models with statistical **`ARIMA_PLUS` / `ARIMA_PLUS_XREG`**, hierarchical reconciliation, and explicit separation of structural change points from point anomalies:

1. **Zero-Shot Univariate and Anomaly Baseline (`TimesFM 2.5` / `TimesFM 3.0`):** Use `AI.FORECAST` (`model => 'TimesFM 2.5'` or `'TimesFM 3.0'`), `AI.EVALUATE`, and `AI.DETECT_ANOMALIES` for immediate zero-shot baselines across thousands of SKUs with strict chronological train/actual cutoffs (`horizon`, `context_window`, `confidence_level`).
2. **Multivariate Foundation Forecasting (`TimesFM 3.0`):** Use **`TimesFM 3.0`** (`330M` parameters, Preview) whenever forecasting single or multiple linked targets (`target_cols => ['load_mw', 'peak_price_usd']`) conditioned on observed historical signals (`past_covariate_cols`) and known future schedules (`future_covariate_cols`, such as weather forecasts or promotions). Construct one unified input table containing historical rows plus future timestamps (via `GENERATE_DATE_ARRAY` or `GENERATE_TIMESTAMP_ARRAY`) where future target columns are `NULL` and future covariate columns are populated.
3. **Statistical Interpretability and Hierarchical Coherence (`ARIMA_PLUS` & `ARIMA_PLUS_XREG`):** Use `ARIMA_PLUS` and `ARIMA_PLUS_XREG` (`GA`) when business stakeholders require auditable holiday coefficients (`ML.HOLIDAY_INFO`), explicit trend/seasonality decomposition (`ML.EXPLAIN_FORECAST`, `ML.TREND`, `ML.SEASONALITY`), `hierarchical_time_series` roll-up coherence across store -> county -> state hierarchies, forecast upper/lower limits (`FORECAST_LIMIT_LOWER_BOUND` on univariate `ARIMA_PLUS`), or fast training at massive scale (`arima-speed-up` options such as `TIME_SERIES_LENGTH_FRACTION`, `MIN_TIME_SERIES_LENGTH`, `MAX_TIME_SERIES_LENGTH`, and `AUTO_ARIMA_MAX_ORDER`).
4. **Structural Breaks vs. Point Anomalies:** Separate sustained baseline regime changes via `ML.DETECT_CHANGE_POINTS` (`GA`, empirically verified arguments `data_col => '...'`, `timestamp_col => '...'`, optional `id_cols => [...]`) from point-in-time deviations via `ML.DETECT_ANOMALIES` (on `ARIMA_PLUS`) and `AI.DETECT_ANOMALIES(model => 'TimesFM 3.0')`.

## Multivariate Forecasting and Diagnostics Topology

```mermaid
flowchart TB
    subgraph Sources["1. Chronological Multi-Series Sources"]
        S1["iowa_liquor_sales Daily Store and Category Demand"]
        S2["energy_iot_grid_telemetry Load, Solar, Weather Covariates"]
    end

    subgraph Unified["2. Leakage-Free Chronological Split and Future Grid"]
        U1["Historical Window - Known Targets and Past Covariates"]
        U2["Future Horizon via GENERATE_DATE_ARRAY - NULL Targets, Known Future Covariates"]
    end

    subgraph Engines["3. Dual Forecasting Engines"]
        E1["TimesFM 2.5 and TimesFM 3.0 330M - AI.FORECAST target_cols, past and future covariates"]
        E2["ARIMA_PLUS and ARIMA_PLUS_XREG GA - Hierarchical, Holidays, Speed-Up Options"]
    end

    subgraph Diagnostics["4. Evaluation, Decomposition, and Anomaly Split"]
        D1["AI.EVALUATE and ML.ARIMA_EVALUATE - WAPE, MAE, RMSE"]
        D2["ML.EXPLAIN_FORECAST, ML.TREND, ML.SEASONALITY, ML.HOLIDAY_INFO"]
        D3["ML.DETECT_CHANGE_POINTS - Structural Regime Shifts"]
        D4["AI.DETECT_ANOMALIES and ML.DETECT_ANOMALIES - Point Spikes and Dips"]
    end

    Sources --> Unified
    Unified --> E1
    Unified --> E2
    E1 --> D1
    E2 --> D1
    E2 --> D2
    Sources --> D3
    Sources --> D4
```

## Forecasting Engine Trade-Off Matrix

The table guides selection between `TimesFM 2.5`, `TimesFM 3.0`, `ARIMA_PLUS`, and `ARIMA_PLUS_XREG`.

| Dimension | `TimesFM 2.5` (`AI.FORECAST`) | `TimesFM 3.0` (`330M`, `AI.FORECAST`) | `ARIMA_PLUS` (`CREATE MODEL`) | `ARIMA_PLUS_XREG` (`CREATE MODEL`) |
| :--- | :--- | :--- | :--- | :--- |
| **Launch Stage** | Preview | Preview | GA | GA |
| **Training Step** | Zero-shot (no `CREATE MODEL`) | Zero-shot (no `CREATE MODEL`) | Fits per-series ARIMA + holiday + step-change parameters | Fits external regressor weights + ARIMA residuals |
| **Multivariate / Covariates** | Univariate (`data_col`) | Multivariate (`target_cols`, `past_covariate_cols`, `future_covariate_cols`) | Univariate + built-in holiday regions | Single target + external regressors (known over horizon) |
| **Hierarchical Roll-Up** | Independent series (`id_cols`) | Independent multi-target series (`id_cols`) | Native `HIERARCHICAL_TIME_SERIES_COLS` | Independent series (`time_series_id_col`) |
| **Explainability Components** | Prediction intervals (`confidence_level`) | Per-target `RECORD` forecasts + intervals | Full `ML.EXPLAIN_FORECAST`, `ML.TREND`, `ML.SEASONALITY`, `ML.HOLIDAY_INFO` | Regressor weights (`ML.ARIMA_COEFFICIENTS`) + `ML.EXPLAIN_FORECAST` |
| **Best Production Fit** | Fast zero-shot univariate baseline across long-tail SKUs | Joint multi-target demand/grid load with weather or promo covariates | Auditable financial/inventory hierarchies needing GA SLA | Regulated pricing/promo elasticity with explicit linear regressor coefficients |

## Reference SQL Patterns (TimesFM 3.0 Multivariate and Change Points)

```sql
-- 1. TimesFM 3.0 multivariate forecast with unified history + future covariate grid
WITH unified_grid AS (
  SELECT
    grid_zone,
    ts,
    load_mw,
    wholesale_price_usd,
    solar_generation_mw,
    forecast_temp_c,
    is_weekend
  FROM `my-project-id.bq_ai_workshop.energy_iot_grid_telemetry`
  WHERE ts <= TIMESTAMP '2026-11-15 23:00:00 UTC'
  UNION ALL
  SELECT
    z.grid_zone,
    f_ts AS ts,
    CAST(NULL AS FLOAT64) AS load_mw,
    CAST(NULL AS FLOAT64) AS wholesale_price_usd,
    CAST(NULL AS FLOAT64) AS solar_generation_mw,
    22.5 AS forecast_temp_c,
    EXTRACT(DAYOFWEEK FROM f_ts) IN (1, 7) AS is_weekend
  FROM (SELECT DISTINCT grid_zone FROM `my-project-id.bq_ai_workshop.energy_iot_grid_telemetry`) AS z,
  UNNEST(GENERATE_TIMESTAMP_ARRAY(
    TIMESTAMP '2026-11-16 00:00:00 UTC',
    TIMESTAMP '2026-11-16 23:00:00 UTC',
    INTERVAL 1 HOUR
  )) AS f_ts
)
SELECT
  grid_zone,
  ts,
  load_mw,
  wholesale_price_usd,
  time_series_type,
  confidence_level,
  ai_forecast_status
FROM AI.FORECAST(
  TABLE unified_grid,
  timestamp_col => 'ts',
  target_cols => ['load_mw', 'wholesale_price_usd'],
  past_covariate_cols => ['solar_generation_mw'],
  future_covariate_cols => ['forecast_temp_c', 'is_weekend'],
  id_cols => ['grid_zone'],
  model => 'TimesFM 3.0',
  horizon => 24,
  confidence_level => 0.95
);

-- 2. Empirically verified ML.DETECT_CHANGE_POINTS (uses data_col and timestamp_col)
SELECT *
FROM ML.DETECT_CHANGE_POINTS(
  TABLE `my-project-id.bq_ai_workshop.energy_iot_grid_telemetry`,
  data_col => 'load_mw',
  timestamp_col => 'ts',
  id_cols => ['grid_zone']
);
```

## Anti-Patterns and Remediation

1. **Anti-Pattern — Using `time_series_timestamp_col` in `ML.DETECT_CHANGE_POINTS`:** Fails live dry-run with `Named argument time_series_timestamp_col not found`. Always pass `data_col => '...'` and `timestamp_col => '...'`.
2. **Anti-Pattern — Populating Non-NULL Target Values for Future Rows in `TimesFM 3.0`:** Causes `TimesFM 3.0` to treat horizon timestamps as historical observations rather than forecast targets. Keep future target columns `CAST(NULL AS FLOAT64)` while populating `future_covariate_cols`.
3. **Anti-Pattern — Training Full-Order `ARIMA_PLUS` on 50,000 Long Series Without Speed-Up Options:** Consumes excessive slot-hours during grid search. Enable `AUTO_ARIMA_MAX_ORDER = 2` and `TIME_SERIES_LENGTH_FRACTION` (or route long-tail SKUs to zero-shot `TimesFM 2.5`/`3.0`).

## Module 05 Lesson Alignment

| Lesson Directory | Architectural Responsibility |
| :--- | :--- |
| `05.1_timesfm_univariate_and_anomaly_detection` | Zero-shot `TimesFM 2.0`/`2.5`/`3.0` via `AI.FORECAST`, `AI.EVALUATE`, `AI.DETECT_ANOMALIES`, chronological backtesting |
| `05.2_timesfm_3_multivariate_forecasting` | `TimesFM 3.0` (`330M` params) single- and multi-series multivariate forecasting (`target_cols`, `past_covariate_cols`, `future_covariate_cols`) |
| `05.3_arima_plus_xreg_and_hierarchical_forecasting` | `ARIMA_PLUS`, `ARIMA_PLUS_XREG`, `arima-speed-up`, `hierarchical_time_series`, `ML.HOLIDAY_INFO`, forecast limits, `ML.ARIMA_EVALUATE` |
| `05.4_decomposition_change_points_and_ml_anomalies` | `ML.EXPLAIN_FORECAST`, `ML.TREND`, `ML.SEASONALITY`, `ML.DETECT_CHANGE_POINTS`, `ML.DETECT_ANOMALIES` vs. `AI.DETECT_ANOMALIES` |

## Official Documentation References

- [Forecasting Overview in BigQuery](https://docs.cloud.google.com/bigquery/docs/forecasting-overview)
- [TimesFM Model Guide](https://docs.cloud.google.com/bigquery/docs/timesfm-model)
- [AI.FORECAST Syntax](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-ai-forecast)
- [TimesFM Multivariate Multi-Time-Series Tutorial](https://docs.cloud.google.com/bigquery/docs/timesfm-multivariate-multi-time-series-forecasting-tutorial)
- [AI.DETECT_ANOMALIES Syntax](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-ai-detect-anomalies)
- [Anomaly Detection Overview](https://docs.cloud.google.com/bigquery/docs/anomaly-detection-overview)
- [ARIMA_PLUS_XREG Multi-Series Tutorial](https://docs.cloud.google.com/bigquery/docs/arima-plus-xreg-multiple-time-series-forecasting-tutorial)
- [Hierarchical Time-Series Forecasting](https://docs.cloud.google.com/bigquery/docs/arima-time-series-forecasting-with-hierarchical-time-series)
- [Speed Up ARIMA_PLUS Training](https://docs.cloud.google.com/bigquery/docs/arima-speed-up-tutorial)
- [ML.DETECT_CHANGE_POINTS Syntax](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-detect-change-points)
- [ML.EXPLAIN_FORECAST Syntax](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-explain-forecast)
