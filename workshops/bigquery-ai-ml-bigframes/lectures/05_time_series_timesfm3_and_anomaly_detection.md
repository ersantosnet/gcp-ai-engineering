# Lecture 05: Time-Series Forecasting, TimesFM 3.0 Multivariate Models, and Anomaly Detection

**Module Alignment:** [`05_time_series_forecasting_and_anomalies`](../05_time_series_forecasting_and_anomalies/) (Lessons `05.1` through `05.4`)
**Industry Vertical:** Supply Chain Demand Planning (`iowa_liquor_sales`) and Energy IoT Grid Telemetry (`energy_iot_grid_telemetry`)
**Runtime Contract:** Google Cloud BigQuery (`US`), `TimesFM 2.0`/`2.5`/`3.0` (`AI.FORECAST`, `AI.EVALUATE`, `AI.DETECT_ANOMALIES`, Preview), `ARIMA_PLUS` & `ARIMA_PLUS_XREG` (`GA`), `ML.DETECT_CHANGE_POINTS` (`GA`)
**Companion Navigation:** [Lectures Hub](./README.md) · [ADR 05](../architectures/05_timesfm3_multivariate_and_arima_adr.md) · [Cheatsheet 04](../cheatsheets/04_bqml_tabfm_and_timesfm3_decision_guide.md) · [Setup Compass](../00_setup_and_bigquery_ai_compass.ipynb)

## Engineering Problem

Supply chain replenishment across thousands of retail SKUs (`iowa_liquor_sales`) and hourly electrical grid load balancing (`energy_iot_grid_telemetry`) face four compounding forecasting problems that break generic regression pipelines:

1. **Cold-Start and Long-Tail Multi-Series Scale:** Fitting individual statistical models across 50,000 intermittent retail SKUs consumes heavy slot hours and struggles on newly launched items with only a few weeks of history.
2. **External Driver Blindness:** Energy load and wholesale electricity prices move jointly with forecasted ambient temperature (`future_covariate_cols`) and historical solar generation (`past_covariate_cols`). Univariate forecasts miss heatwaves and promotional spikes completely.
3. **Incoherent Store-to-Region Roll-Ups:** Independently forecasting store sales and county totals produces contradictory inventory targets unless reconciled through hierarchical forecasting (`HIERARCHICAL_TIME_SERIES_COLS`).
4. **Alert Fatigue from Mixing Structural Breaks with Transient Spikes:** When a substation changes load routing permanently, point anomaly detectors fire alerts every hour forever unless paired with structural change-point detection (`ML.DETECT_CHANGE_POINTS`).

BigQuery unifies zero-shot time-series foundation models (**`TimesFM 2.5`** and multivariate **`TimesFM 3.0`** with `330M` parameters) alongside production GA statistical models (**`ARIMA_PLUS`**, **`ARIMA_PLUS_XREG`**) and structural diagnostics inside standard SQL.

## Core Mental Model

Every forecasting workflow in Module `05` splits along two axes: **training regime** (zero-shot foundation inference vs. fitted statistical parameters) and **information structure** (univariate vs. multivariate with past/future covariates and hierarchical roll-ups).

```mermaid
flowchart TB
    subgraph Data["1. Chronological Time-Series Inputs"]
        S1["iowa_liquor_sales - Store and Category Demand"]
        S2["energy_iot_grid_telemetry - Load, Price, Solar, Weather"]
    end

    subgraph Split["2. Leakage-Free Temporal Horizon Construction"]
        H1["Historical Cut <= T_cutoff - Known Targets and Past Covariates"]
        H2["Future Grid > T_cutoff via GENERATE_DATE_ARRAY - NULL Targets, Known Future Covariates"]
    end

    subgraph Forecast["3. Dual Forecasting Engines"]
        F1["TimesFM 2.5 - Zero-Shot Univariate AI.FORECAST and AI.DETECT_ANOMALIES"]
        F2["TimesFM 3.0 330M - Multivariate target_cols, past and future covariates"]
        F3["ARIMA_PLUS and ARIMA_PLUS_XREG GA - Hierarchical, Holidays, Speed-Up"]
    end

    subgraph Diag["4. Backtest Metrics, Decomposition, and Break Detection"]
        D1["AI.EVALUATE and ML.ARIMA_EVALUATE - WAPE, MAE, RMSE, sMAPE"]
        D2["ML.EXPLAIN_FORECAST, ML.TREND, ML.SEASONALITY, ML.HOLIDAY_INFO"]
        D3["ML.DETECT_CHANGE_POINTS GA - Sustained Structural Breaks"]
        D4["ML.DETECT_ANOMALIES and AI.DETECT_ANOMALIES - Point Deviations"]
    end

    Data --> Split
    Split --> F1
    Split --> F2
    Split --> F3
    F1 --> D1
    F2 --> D1
    F3 --> D1
    F3 --> D2
    Data --> D3
    Data --> D4
```

## Intuition First

Three quantitative rules prevent forecasting leakage, bad error metrics on intermittent demand, and miscalibrated anomaly thresholds.

### WAPE vs. MAPE on Intermittent Retail SKUs

- **What it does:** Measures volume-weighted forecast error across all SKUs ($\text{WAPE}$) instead of averaging percentage errors per row ($\text{MAPE}$).
- **Why you care:** A slow-moving SKU with actual sales $y_t = 0$ makes $\text{MAPE} = \frac{|y_t - \hat{y}_t|}{y_t}$ divide by zero (`Inf`), and a SKU selling 1 bottle vs. 2 predicted bottles contributes `100%` error equally with a flagship SKU selling 10,000 bottles. WAPE weights errors by actual demand volume and stays finite even when individual days equal zero.
- **Knob to turn:** Evaluate multi-SKU backtests with `WAPE` and `MAE` alongside `AI.EVALUATE` metrics, always computed strictly on chronological holdout horizons ($t > T_{\text{cutoff}}$).
- **Formula:**
  $$\text{WAPE} = \frac{\sum_{t=1}^{H} |y_t - \hat{y}_t|}{\sum_{t=1}^{H} |y_t|}$$
- **Python intuition:**
  ```python
  import numpy as np
  actual = np.array([0.0, 120.0, 85.0, 195.0])
  pred = np.array([2.0, 110.0, 90.0, 180.0])
  wape = float(np.abs(actual - pred).sum() / np.abs(actual).sum())  # 0.080 (8.0%)
  ```
- **Go deeper:** [Statistics for evaluation (`00/04`)](../../../learning/00-math-for-ai/04_statistics_for_evaluation.ipynb) · [Attention and transformers (`06/01`)](../../../learning/06-attention-and-transformers/01_from_rnns_to_attention_intuition.ipynb)

### Prediction Interval Calibration (`anomaly_prob_threshold`)

- **What it does:** Flags an observed data point $y_t$ as anomalous when it falls outside the model's predictive confidence band $[L_t(\alpha), U_t(\alpha)]$ at probability threshold $\alpha$ (for example, `0.95` or `0.99`).
- **Why you care:** On 1,000 hourly IoT sensors monitored 24 hours a day (`24,000` observations/day), setting `anomaly_prob_threshold => 0.95` triggers roughly `5%` (`1,200`) false alerts per day even when the grid is completely healthy. Raising `anomaly_prob_threshold` to `0.999` cuts expected daily false positives from `1,200` to `24`.
- **Knob to turn:** Scale `anomaly_prob_threshold` with your fleet's daily observation volume, and separate sustained step-changes via `ML.DETECT_CHANGE_POINTS`.
- **Python intuition:**
  ```python
  daily_points = 1_000 * 24
  fp_95 = int(daily_points * (1.0 - 0.95))   # 1,200 false alerts/day
  fp_999 = int(daily_points * (1.0 - 0.999)) # 24 false alerts/day
  ```
- **Go deeper:** [Anomaly and novelty detection (`03/04`)](../../../learning/03-unsupervised-learning/04_anomaly_and_novelty_detection.ipynb) · [Distributions, outliers, and transformations (`01/02`)](../../../learning/01-exploratory-data-analysis/02_distributions_outliers_and_transformations.ipynb)

### Worked Example: Structuring a `TimesFM 3.0` Unified Multivariate Input Table

Suppose we forecast hourly `load_mw` and `wholesale_price_usd` (`target_cols`) for `24` future hours (`horizon => 24`) across `2` grid zones (`id_cols => ['grid_zone']`), conditioned on historical `solar_generation_mw` (`past_covariate_cols`) and known weather forecast `forecast_temp_c` (`future_covariate_cols`).

| Timestamp Row Type | `load_mw` (Target) | `wholesale_price_usd` (Target) | `solar_generation_mw` (Past Cov.) | `forecast_temp_c` (Future Cov.) |
| :--- | :---: | :---: | :---: | :---: |
| Historical (`<= 2026-11-15 23:00`) | `412.5` | `68.40` | `84.2` | `19.8` |
| Future Horizon (`2026-11-16 00:00`..`23:00`) | `NULL` | `NULL` | `NULL` | `22.5` (from weather forecast) |

Notice the key schema contract verified live on BigQuery: `TimesFM 3.0` returns one nested `RECORD` column per target (`load_mw`, `wholesale_price_usd`) alongside `ts`, `time_series_type`, `confidence_level`, and `ai_forecast_status`. Leaving future target values `NULL` tells `TimesFM 3.0` exactly which timestamps to forecast while reading the populated future covariate columns.

## BigQuery Engine Internals

### `TimesFM 2.0`, `TimesFM 2.5`, and `TimesFM 3.0` (`330M` Params, Preview)

1. **Univariate Foundation Forecasting (`TimesFM 2.5`):** Patched decoder-only time-series transformer pre-trained on billions of real and synthetic series. Invoked via `AI.FORECAST(TABLE t, data_col => '...', timestamp_col => '...', model => 'TimesFM 2.5', id_cols => [...], horizon => 14, context_window => 512, confidence_level => 0.95)`.
2. **Multivariate Foundation Forecasting (`TimesFM 3.0`, `330M` Parameters):** Extends `AI.FORECAST` with `target_cols => ['col_a', 'col_b']`, `past_covariate_cols => [...]`, and `future_covariate_cols => [...]` across single or multiple series (`id_cols`). Because it operates zero-shot, teams skip `CREATE MODEL` and immediately compare multivariate covariate lift against univariate baselines using `AI.EVALUATE`.
3. **Zero-Shot Anomaly Detection (`AI.DETECT_ANOMALIES`):** Compares a target window (`target_last_n_points` or `target_start_timestamp` or an explicit second `TABLE target_table`) against a historical context window (`context_window`), supporting `TimesFM 2.5` and `TimesFM 3.0` and outputting `is_anomaly`, `lower_bound`, `upper_bound`, `anomaly_probability`, and `ai_detect_anomalies_status`.

### Statistical `ARIMA_PLUS`, `ARIMA_PLUS_XREG`, and Decomposition (`GA`)

1. **`ARIMA_PLUS` & `ARIMA_PLUS_XREG`:** Automated pipeline performing missing-data interpolation, spike-and-dip cleaning, holiday modeling (`holiday_region => 'US'`, inspectable via `ML.HOLIDAY_INFO`), step-change adjustment, seasonal-trend decomposition (`STL` / `MSTL`), and auto-ARIMA order selection (`ML.ARIMA_EVALUATE`, `ML.ARIMA_COEFFICIENTS`).
2. **Hierarchical Forecasting & Forecast Limits:** Setting `HIERARCHICAL_TIME_SERIES_COLS` reconciles leaf SKU/store forecasts with parent category/region roll-ups; setting `FORECAST_LIMIT_LOWER_BOUND = 0` on univariate `ARIMA_PLUS` enforces physical non-negativity on retail demand or grid load (for `ARIMA_PLUS_XREG`, clamp post-prediction outputs with `GREATEST(forecast_value, 0)`).
3. **ARIMA Speed-Up at Scale:** On tens of thousands of long series, enable `TIME_SERIES_LENGTH_FRACTION`, `MIN_TIME_SERIES_LENGTH`, `MAX_TIME_SERIES_LENGTH`, and `AUTO_ARIMA_MAX_ORDER = 2` to cut training slot time by 5x–10x with minimal accuracy trade-off.
4. **Structural Decomposition & Verified `ML.DETECT_CHANGE_POINTS` (`GA`):**
   - `ML.EXPLAIN_FORECAST`, `ML.TREND`, and `ML.SEASONALITY` decompose historical and predicted series into trend, holiday, seasonal, and step-change components.
   - Empirically verified `ML.DETECT_CHANGE_POINTS` signature uses **`data_col => '...'`** and **`timestamp_col => '...'`** (NOT `time_series_timestamp_col`), with optional `id_cols => [...]`, isolating permanent structural regime shifts cleanly from transient anomalies (`ML.DETECT_ANOMALIES`).

## Production Reference Architecture

```mermaid
sequenceDiagram
    autonumber
    participant Ops as "Supply Chain or Grid Ops Pipeline"
    participant BQ as "BigQuery Time-Series Engine - US"
    participant TFM3 as "TimesFM 3.0 330M Multivariate"
    participant ARIMA as "ARIMA_PLUS_XREG GA Model"

    Ops->>BQ: "Build chronological history + GENERATE_TIMESTAMP_ARRAY future covariates"
    BQ->>TFM3: "AI.FORECAST(target_cols, past_covariate_cols, future_covariate_cols)"
    TFM3-->>Ops: "Zero-shot multi-target forecast bands in seconds"
    Ops->>ARIMA: "CREATE MODEL ARIMA_PLUS (lower bound 0) or ARIMA_PLUS_XREG (+ GREATEST clamp)"
    ARIMA-->>Ops: "Auditable holiday effects, trend, and regressor weights"
    Ops->>BQ: "Run ML.DETECT_CHANGE_POINTS(data_col, timestamp_col) + AI.DETECT_ANOMALIES"
    BQ-->>Ops: "Route structural breaks to capacity review and point spikes to ops pager"
```

## Annotated Code Walkthrough

```sql
-- 1. Zero-shot TimesFM 2.5 chronological backtest evaluation on Iowa liquor categories
SELECT *
FROM AI.EVALUATE(
  (
    SELECT sale_date, category_name, total_sales_usd
    FROM `my-project-id.bq_ai_workshop.v_daily_category_sales`
    WHERE sale_date <= DATE '2024-05-31'
  ),
  (
    SELECT sale_date, category_name, total_sales_usd
    FROM `my-project-id.bq_ai_workshop.v_daily_category_sales`
    WHERE sale_date > DATE '2024-05-31' AND sale_date <= DATE '2024-06-14'
  ),
  data_col => 'total_sales_usd',
  timestamp_col => 'sale_date',
  id_cols => ['category_name'],
  model => 'TimesFM 2.5',
  horizon => 14
);

-- 2. TimesFM 3.0 multivariate forecast with past + future covariates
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
    24.0 AS forecast_temp_c,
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

-- 3. GA ARIMA_PLUS with non-negative lower bound, US holidays, and speed-up options
CREATE OR REPLACE MODEL `my-project-id.bq_ai_workshop.liquor_arima_ga`
OPTIONS (
  model_type = 'ARIMA_PLUS',
  time_series_timestamp_col = 'sale_date',
  time_series_data_col = 'total_sales_usd',
  time_series_id_col = 'category_name',
  holiday_region = 'US',
  forecast_limit_lower_bound = 0,
  auto_arima_max_order = 2,
  data_frequency = 'DAILY'
) AS
SELECT sale_date, category_name, total_sales_usd
FROM `my-project-id.bq_ai_workshop.v_daily_category_sales`
WHERE sale_date <= DATE '2024-05-31';

-- 4. Structural break detection via empirically verified ML.DETECT_CHANGE_POINTS
SELECT *
FROM ML.DETECT_CHANGE_POINTS(
  TABLE `my-project-id.bq_ai_workshop.energy_iot_grid_telemetry`,
  data_col => 'load_mw',
  timestamp_col => 'ts',
  id_cols => ['grid_zone']
);
```

### Why Every Line Matters

- **Strict Chronological Split (`<= DATE '2024-05-31'` vs. `> DATE '2024-05-31'`):** Prevents temporal leakage when benchmarking `TimesFM 2.5` against `ARIMA_PLUS`.
- **`CAST(NULL AS FLOAT64)` on Future Target Rows:** Signals `TimesFM 3.0` to predict `load_mw` and `wholesale_price_usd` across the `24`-hour future grid while conditioning on populated `forecast_temp_c` and `is_weekend`.
- **`forecast_limit_lower_bound = 0` + `auto_arima_max_order = 2`:** Prevents physically impossible negative sales forecasts while accelerating ARIMA parameter search.
- **`data_col` and `timestamp_col` in `ML.DETECT_CHANGE_POINTS`:** Matches the empirically verified live BigQuery signature.

## Break-It Forensics

| Lesson | Failure Mode | Symptom / Error Signature | Root Cause | Production Remediation |
| :--- | :--- | :--- | :--- | :--- |
| **`05.1`** | Random 80/20 row sampling instead of chronological horizon split | Artificially low backtest MAE that collapses in production | Interpolation across adjacent future timestamps leaks tomorrow's demand into today's context | Always split on a hard timestamp cutoff (`<= T_cut` vs. `> T_cut`) |
| **`05.2`** | Putting non-NULL values in future `target_cols` for `TimesFM 3.0` | Horizon rows treated as history; forecast shifts past intended end date | `TimesFM 3.0` identifies forecast target timestamps by `NULL` target cells | Use `UNION ALL` with `GENERATE_DATE_ARRAY` and `CAST(NULL AS FLOAT64)` for future targets |
| **`05.3`** | Omitting `forecast_limit_lower_bound = 0` on intermittent SKU demand | Lower prediction intervals drop below zero (`-140` bottles) | Unconstrained Gaussian error bands cross zero near low baselines | Set `forecast_limit_lower_bound = 0` on univariate `ARIMA_PLUS` (note: `ARIMA_PLUS_XREG` does not support `FORECAST_LIMIT_LOWER_BOUND`; clamp post-prediction outputs with `GREATEST(forecast_value, 0)` instead) |
| **`05.4`** | Passing `time_series_timestamp_col` to `ML.DETECT_CHANGE_POINTS` | `Named argument time_series_timestamp_col not found` | `ML.DETECT_CHANGE_POINTS` uses `data_col` and `timestamp_col` | Use `data_col => '...'`, `timestamp_col => '...'`, and optional `id_cols => [...]` |
| **`05.4`** | Alerting on `anomaly_prob_threshold => 0.90` across 5,000 sensors | Thousands of daily false positives swamp incident queues | `10%` tail probability fires continuously on healthy noise | Tune `anomaly_prob_threshold >= 0.99` and isolate baseline shifts with `ML.DETECT_CHANGE_POINTS` |

## Decision Matrix

| Forecasting / Monitoring Requirement | Recommended Approach | Why |
| :--- | :--- | :--- |
| Fast zero-shot univariate baseline across long-tail SKUs | `AI.FORECAST(..., model => 'TimesFM 2.5')` | Zero `CREATE MODEL` training cost; immediate intervals |
| Joint multi-target forecast with past and future covariates | `AI.FORECAST(..., model => 'TimesFM 3.0')` (`330M` params) | Zero-shot multivariate covariate conditioning across multiple targets |
| Auditable financial/inventory hierarchy with GA SLA | `ARIMA_PLUS` (`HIERARCHICAL_TIME_SERIES_COLS`, `holiday_region`) | Explicit holiday/trend/seasonal components and reconciled roll-ups |
| Linear price/promotion elasticity coefficients with GA SLA | `ARIMA_PLUS_XREG` + `ML.ARIMA_COEFFICIENTS` | Direct inspectable regressor weights plus ARIMA residual modeling |
| Detecting permanent baseline regime shifts | `ML.DETECT_CHANGE_POINTS` (`data_col`, `timestamp_col`) | Separates sustained structural shifts from transient one-step outliers |
| Detecting isolated hourly sensor spikes/dips | `AI.DETECT_ANOMALIES` (`TimesFM 2.5`/`3.0`) or `ML.DETECT_ANOMALIES` | Evaluates each point against predictive confidence intervals |

## Lesson Implementation Map

| Lesson Directory | Core Primitives | Datasets Used | Verification Invariants |
| :--- | :--- | :--- | :--- |
| `05.1_timesfm_univariate_and_anomaly_detection` | `AI.FORECAST` (`TimesFM 2.0`/`2.5`/`3.0`), `AI.EVALUATE`, `AI.DETECT_ANOMALIES`, `context_window` | `v_daily_category_sales` (`iowa_liquor_sales`) | Strict chronological cutoff; zero lookahead leakage |
| `05.2_timesfm_3_multivariate_forecasting` | `TimesFM 3.0` (`target_cols`, `past_covariate_cols`, `future_covariate_cols`, `GENERATE_TIMESTAMP_ARRAY`) | `v_daily_category_sales` + `energy_iot_grid_telemetry` | Unified `NULL`-future-target grid validated; multi-target `RECORD` schema verified |
| `05.3_arima_plus_xreg_and_hierarchical_forecasting` | `ARIMA_PLUS`, `ARIMA_PLUS_XREG`, `arima-speed-up`, `hierarchical_time_series`, `ML.HOLIDAY_INFO`, `ML.ARIMA_EVALUATE` | `v_daily_category_sales` store hierarchy | GA fallback verified; lower bound `0` and holiday attribution inspected |
| `05.4_decomposition_change_points_and_ml_anomalies` | `ML.EXPLAIN_FORECAST`, `ML.TREND`, `ML.SEASONALITY`, `ML.DETECT_CHANGE_POINTS`, `ML.DETECT_ANOMALIES` + `AI.DETECT_ANOMALIES` | `energy_iot_grid_telemetry` | Verified `data_col`/`timestamp_col` signature; structural vs. point split demonstrated |

## Self-Check Review Questions

1. **Multivariate Grid Design:** When running `TimesFM 3.0` over a 7-day future horizon with `past_covariate_cols => ['observed_solar']` and `future_covariate_cols => ['forecast_temp']`, what values must appear in `target_cols`, `past_covariate_cols`, and `future_covariate_cols` on the future rows?
2. **Error Metric Selection:** A warehouse tracks `3` SKUs with actual daily sales `[0, 10, 190]` and forecasts `[1, 12, 180]`. Why does `MAPE` fail, and what is the exact `WAPE`?
3. **Change Point vs. Point Anomaly:** A utility feeder drops permanently from `420 MW` to `340 MW` after a planned load transfer. How do `ML.DETECT_ANOMALIES` and `ML.DETECT_CHANGE_POINTS` behave differently over the following 72 hours?
4. **Preview Fallback Design:** If an enterprise project has not yet allowlisted Preview `TimesFM 3.0` for multivariate forecasting, which GA BigQuery ML model provides the closest multivariate external-regressor fallback?

## Worked Review Solutions

1. **Multivariate Grid Design:** On the 7 future rows, `target_cols` and `past_covariate_cols` must be `NULL` (since neither future targets nor future observed-only signals exist yet), while `future_covariate_cols` (`forecast_temp`) must be populated with the known future schedule or forecast.
2. **Error Metric Selection:** `MAPE` divides by zero on SKU 1 (`actual = 0`). Exact `WAPE` is $\frac{|0-1| + |10-12| + |190-180|}{0 + 10 + 190} = \frac{1 + 2 + 10}{200} = \frac{13}{200} = \mathbf{0.065}$ (`6.5%`).
3. **Change Point vs. Point Anomaly:** `ML.DETECT_ANOMALIES` compares each hour against the old `420 MW` band and alerts repeatedly until the model retrains, whereas `ML.DETECT_CHANGE_POINTS` flags a single structural break point at the exact transfer timestamp so operators recognize a permanent regime shift rather than 72 separate sensor faults.
4. **Preview Fallback Design:** Train a GA `ARIMA_PLUS_XREG` model (`model_type = 'ARIMA_PLUS_XREG'`) passing the external weather/promotional regressors alongside `ML.FORECAST`.

## Official Documentation References

- [Forecasting Overview](https://docs.cloud.google.com/bigquery/docs/forecasting-overview)
- [TimesFM Foundation Model Guide](https://docs.cloud.google.com/bigquery/docs/timesfm-model)
- [AI.FORECAST Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-ai-forecast)
- [TimesFM Multivariate Single-Series Tutorial](https://docs.cloud.google.com/bigquery/docs/timesfm-multivariate-single-time-series-forecasting-tutorial)
- [TimesFM Multivariate Multi-Series Tutorial](https://docs.cloud.google.com/bigquery/docs/timesfm-multivariate-multi-time-series-forecasting-tutorial)
- [AI.DETECT_ANOMALIES Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-ai-detect-anomalies)
- [ARIMA_PLUS_XREG Multi-Series Tutorial](https://docs.cloud.google.com/bigquery/docs/arima-plus-xreg-multiple-time-series-forecasting-tutorial)
- [ARIMA_PLUS Speed-Up Tutorial](https://docs.cloud.google.com/bigquery/docs/arima-speed-up-tutorial)
- [Hierarchical Time-Series Forecasting](https://docs.cloud.google.com/bigquery/docs/arima-time-series-forecasting-with-hierarchical-time-series)
- [ML.DETECT_CHANGE_POINTS Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-detect-change-points)
- [ML.EXPLAIN_FORECAST Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-explain-forecast)
- [ML.HOLIDAY_INFO Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-holiday-info)
