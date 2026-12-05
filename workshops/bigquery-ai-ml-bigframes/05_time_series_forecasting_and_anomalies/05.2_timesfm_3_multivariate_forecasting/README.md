# Lesson 05.2 — `TimesFM 3.0` Multivariate Forecasting with Past & Future Covariates

> **Module:** [`05_time_series_forecasting_and_anomalies`](../README.md) · **Industry Vertical:** Energy IoT Grid Telemetry (`energy_iot_grid_telemetry`) & Supply Chain Multi-Category Demand (`v_daily_category_sales`)
> **Runtime Contract:** Google Cloud BigQuery (`US`), Zero-Shot Multivariate **`TimesFM 3.0`** (`330M` parameters, `AI.FORECAST`, Preview), GA Fallback (`ARIMA_PLUS_XREG`), `maximum_bytes_billed >= 50 MiB`
> **Companion Hubs:** [Lecture 05](../../lectures/05_time_series_timesfm3_and_anomaly_detection.md) · [ADR 05](../../architectures/05_timesfm3_multivariate_and_arima_adr.md) · [Cheatsheet 04](../../cheatsheets/04_bqml_tabfm_and_timesfm3_decision_guide.md)

## 💡 Why This Matters

Univariate demand and energy forecasts treat every series as an isolated line in a vacuum. When an August heatwave drives air-conditioning demand up 25% across an electrical grid, or a holiday weekend doubles retail beverage volume, a univariate model only reacts *after* the spike has already happened—too late for day-ahead power dispatch or warehouse replenishment.

**`TimesFM 3.0`** (`330M` parameters) extends BigQuery's zero-shot `AI.FORECAST` function to **multivariate forecasting** across both single and multiple time series (`id_cols`). In a single SQL query—with zero `CREATE MODEL` DDL—you jointly forecast multiple linked targets (`target_cols`) conditioned on historical observed signals (`past_covariate_cols`) and known future schedules or weather forecasts (`future_covariate_cols`).

## 🎯 Learning Objectives

1. Construct a unified historical-plus-future input table for `TimesFM 3.0` using `GENERATE_TIMESTAMP_ARRAY` (hourly IoT grid telemetry) and `GENERATE_DATE_ARRAY` (daily retail demand) where future `target_cols` and `past_covariate_cols` are explicitly `CAST(NULL AS FLOAT64)` while `future_covariate_cols` remain populated.
2. Execute **single-series multivariate forecasting** on `SUB-NORTH-01` predicting `load_mw` and `solar_mw` jointly from past `wind_mw` and known future `temp_c` and `is_peak_hour`.
3. Scale to **multi-series multivariate forecasting** across multiple substations (`id_cols => ['substation_id']`) and retail categories (`id_cols => ['category_name']`) while unpacking nested target `RECORD` structs (`load_mw.value`, `load_mw.prediction_interval_lower_bound`, `load_mw.prediction_interval_upper_bound`).
4. Wire a clean GA fallback to `ARIMA_PLUS_XREG` whenever a project encounters a Preview quota or allowlist restriction on `TimesFM 3.0`.

## 🧠 Intuition First

### 1. Past Covariates vs. Future Covariates (The Causality Boundary)

- **What it does:** Separates external drivers into signals known only up to the forecast origin $T$ (`past_covariate_cols`, such as realized `wind_mw` or historical transaction value) versus signals known across the future horizon $T+1 \dots T+H$ (`future_covariate_cols`, such as forecasted `temp_c`, calendar `is_weekend`, or planned promotions).
- **Why you care:** Putting an observed-only sensor like actual `wind_mw` into `future_covariate_cols` forces you to leak ground-truth future readings during backtesting—producing mirage accuracy that fails in live operations where future `wind_mw` is `NULL`.
- **Knob to turn:** Assign every exogenous feature strictly by whether its values exist at forecast issue time $T$, and leave future rows for `target_cols` and `past_covariate_cols` strictly `NULL`.

$$\hat{\mathbf{y}}_{T+1:T+H} = f_{\text{TimesFM 3.0}}\left(\mathbf{y}_{1:T}, \mathbf{x}^{(\text{past})}_{1:T}, \mathbf{x}^{(\text{future})}_{1:T+H}\right)$$

```python
import numpy as np

baseline_load_mw = np.array([150.0, 165.0, 172.0])
temp_delta_c = np.array([0.0, 4.5, 6.0])  # known future weather forecast
# Conditioning on forecasted temperature shifts expected peak load ahead of the heatwave
adjusted_load_mw = baseline_load_mw + 3.2 * temp_delta_c  # [150.0, 179.4, 191.2]
```

### 2. Why `TimesFM 3.0` Uses One Unified Table with `NULL` Future Targets

- **What it does:** Combines historical rows ($t \le T$) and future horizon rows ($T < t \le T+H$) into one SQL table or subquery (`UNION ALL`) instead of forcing separate historical and covariate tables to join implicitly.
- **Why you care:** A single unified grid guarantees identical column types, aligned timestamps, and explicit visibility into which horizon rows have populated `future_covariate_cols` versus `NULL` targets. Any accidentally non-`NULL` target in a future row is treated by `TimesFM 3.0` as an observed history point, silently shifting the forecast start timestamp.
- **Knob to turn:** Always cast future target and past covariate columns explicitly via `CAST(NULL AS FLOAT64)` and verify `COUNTIF(load_mw IS NULL)` equals `horizon * num_series` before calling `AI.FORECAST`.

```python
num_substations, horizon_hours = 2, 12
expected_null_target_rows = num_substations * horizon_hours  # 24 future rows
assert expected_null_target_rows == 24
```

### Worked Example: Unified `energy_iot_grid_telemetry` Input Grid

History ends at `2026-01-05 23:00:00+00`. We append `12` future hours (`2026-01-06 00:00` through `11:00`) per substation:

| Row Segment | `ts` | `substation_id` | `load_mw` (Target) | `solar_mw` (Target) | `wind_mw` (Past Cov.) | `temp_c` (Future Cov.) | `is_peak_hour` (Future Cov.) |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :---: |
| Historical (`<= 2026-01-05 23:00`) | `2026-01-05 22:00` | `SUB-NORTH-01` | `122.4` | `0.0` | `16.1` | `14.5` | `0.0` |
| Future Horizon (`+1h .. +12h`) | `2026-01-06 09:00` | `SUB-NORTH-01` | `NULL` | `NULL` | `NULL` | `19.8` | `1.0` |

When `AI.FORECAST(..., model => 'TimesFM 3.0')` executes on this table, BigQuery returns one nested `RECORD` column per entry in `target_cols` (`load_mw` and `solar_mw`), each exposing `.value`, `.prediction_interval_lower_bound`, and `.prediction_interval_upper_bound`, alongside `ts`, `substation_id`, `time_series_type`, `confidence_level`, and `ai_forecast_status`.

- **Go deeper:** [Math for AI Concept Index](../../../../learning/00-math-for-ai/concept_index.md) · [Attention & Transformers Intuition (`06/01`)](../../../../learning/06-attention-and-transformers/01_from_rnns_to_attention_intuition.ipynb) · [Statistics for Evaluation (`00/04`)](../../../../learning/00-math-for-ai/04_statistics_for_evaluation.ipynb)

## 🏗️ Architecture & Execution Flow

```mermaid
flowchart TB
    subgraph History["1. Historical Observations <= T"]
        H1["energy_iot_grid_telemetry - load_mw, solar_mw, wind_mw, temp_c"]
        H2["v_daily_category_sales - total_sales_usd, total_bottles"]
    end

    subgraph Future["2. Future Horizon Grid > T"]
        G1["GENERATE_TIMESTAMP_ARRAY - NULL targets and past covariates, known temp_c"]
        G2["GENERATE_DATE_ARRAY - NULL sales and bottles, known is_weekend"]
    end

    subgraph TFM3["3. TimesFM 3.0 330M Multivariate AI.FORECAST"]
        U["UNION ALL Unified Input Table"]
        M["AI.FORECAST - target_cols, past_covariate_cols, future_covariate_cols, id_cols"]
        R["Unpack Nested RECORD Structs - value, lower_bound, upper_bound"]
    end

    subgraph GA["4. GA Multivariate Fallback"]
        X["ARIMA_PLUS_XREG if Preview Quota Restricts TimesFM 3.0"]
    end

    History --> U
    Future --> U
    U --> M
    M --> R
    M --> GA
```

### Single-Series vs. Multi-Series `TimesFM 3.0` Invocation Rules & Annotated SQL

1. **Single-Series Multivariate:** Omit `id_cols` after filtering to one entity (e.g., `WHERE substation_id = 'SUB-NORTH-01'`). Ideal when validating covariate lift and inspecting nested `RECORD` output columns quickly.
2. **Multi-Series Multivariate:** Pass `id_cols => ['substation_id']` (or `id_cols => ['category_name']`) so `TimesFM 3.0` generates joint multi-target forecasts for every series in parallel within a single BigQuery job.
3. **Numeric Future Indicator Covariates:** Cast calendar flags such as weekend or peak-hour indicators to `FLOAT64` (`CAST(IF(..., 1, 0) AS FLOAT64)`) so `TimesFM 3.0` ingests them cleanly alongside continuous weather forecasts without schema mismatches.

```sql
-- Unified historical + future horizon table for TimesFM 3.0 multi-substation forecasting
WITH multi_substation_grid AS (
  SELECT substation_id, ts, load_mw, solar_mw, wind_mw, temp_c
  FROM `${PROJECT_ID}.${BQ_DATASET}.energy_iot_grid_telemetry`
  UNION ALL
  SELECT
    s.substation_id,
    f_ts AS ts,
    CAST(NULL AS FLOAT64) AS load_mw,
    CAST(NULL AS FLOAT64) AS solar_mw,
    CAST(NULL AS FLOAT64) AS wind_mw,
    ROUND(18.0 + 7.0 * SIN(2.0 * ACOS(-1) * (EXTRACT(HOUR FROM f_ts) - 8) / 24.0), 2) AS temp_c
  FROM (SELECT DISTINCT substation_id FROM `${PROJECT_ID}.${BQ_DATASET}.energy_iot_grid_telemetry`) AS s
  CROSS JOIN UNNEST(
    GENERATE_TIMESTAMP_ARRAY(
      TIMESTAMP('2026-01-06 00:00:00+00'),
      TIMESTAMP('2026-01-06 11:00:00+00'),
      INTERVAL 1 HOUR
    )
  ) AS f_ts
)
SELECT
  substation_id,
  ts,
  ROUND(load_mw.value, 2) AS forecast_load_mw,
  ROUND(solar_mw.value, 2) AS forecast_solar_mw,
  time_series_type,
  ai_forecast_status
FROM AI.FORECAST(
  (SELECT * FROM multi_substation_grid),
  model => 'TimesFM 3.0',
  timestamp_col => 'ts',
  target_cols => ['load_mw', 'solar_mw'],
  past_covariate_cols => ['wind_mw'],
  future_covariate_cols => ['temp_c'],
  id_cols => ['substation_id'],
  horizon => 12,
  confidence_level => 0.90
);
```

## ✅ Self-Check Review & Worked Answers

1. **What must future horizon rows contain for `target_cols`, `past_covariate_cols`, and `future_covariate_cols`?** Set every future cell in `target_cols` and `past_covariate_cols` to `CAST(NULL AS FLOAT64)` while populating every column listed in `future_covariate_cols`.
2. **Why does `SELECT forecast_value` fail on `TimesFM 3.0` multivariate output?** Because `TimesFM 3.0` emits one nested `RECORD` column per target in `target_cols` (`load_mw.value`, `load_mw.prediction_interval_lower_bound`, `load_mw.prediction_interval_upper_bound`).
3. **Which GA model serves as the production fallback for multivariate exogenous forecasting?** `ARIMA_PLUS_XREG` (`model_type = 'ARIMA_PLUS_XREG'`) conditioned on future covariates passed to `ML.FORECAST`.

## 💥 Break-It & Production Guardrails

| Failure Mode | Symptom / Failure Mechanism | Production Remediation |
| :--- | :--- | :--- |
| **Non-`NULL` Targets on Future Horizon Rows** | `TimesFM 3.0` treats populated future cells (e.g., `0.0` instead of `NULL`) as historical observations and forecasts past the intended horizon. | Always use `CAST(NULL AS FLOAT64)` for every column in `target_cols` and `past_covariate_cols` on future rows. |
| **Missing `future_covariate_cols` on Horizon Rows** | `NULL` weather or promo flags on future timestamps remove covariate lift during peak events. | Join or compute deterministic future features (`temp_c`, `is_weekend`, `is_peak_hour`) for every generated future timestamp. |
| **Reading Flat `forecast_value` Instead of Nested `RECORD`** | Query fails with `Unrecognized name: forecast_value` on `TimesFM 3.0` multivariate output. | Unpack per-target structs explicitly (`load_mw.value`, `load_mw.prediction_interval_lower_bound`, `load_mw.prediction_interval_upper_bound`). |
| **Forgetting `model => 'TimesFM 3.0'`** | Default `AI.FORECAST` uses univariate `TimesFM 2.5`, rejecting `target_cols`, `past_covariate_cols`, and `future_covariate_cols`. | Explicitly pass `model => 'TimesFM 3.0'` whenever calling multivariate `AI.FORECAST`. |
| **Preview Quota Denial Without GA Path** | Automated production pipelines stall if Preview `TimesFM 3.0` is not allowlisted in a region or project. | Pair `TimesFM 3.0` calls with a deterministic GA `ARIMA_PLUS_XREG` fallback (`demo.py` / `solution.py`). |

## 📂 Lesson Files & Execution Runbook

| File | Purpose | Command |
| :--- | :--- | :--- |
| `demo.sql` | Single-series & multi-series `TimesFM 3.0` multivariate queries over `energy_iot_grid_telemetry` and `v_daily_category_sales` | Dry-run via `tools/bq_dry_run.py` |
| `demo.py` | Live-first CLI with `--print-plan`, `--sql-dry-run`, live execution, and GA `ARIMA_PLUS_XREG` fallback | `workshops/bigquery-ai-ml-bigframes/.venv/bin/python .../demo.py --print-plan` |
| `demo.ipynb` | 5-badge interactive notebook with dual-target forecast band plot (`dpi=100`) and Break-It `NULL`-horizon check | Open in Jupyter / Colab / BigQuery Studio |
| `exercise.sql` & `exercise.py` | Guided challenge: multi-series `TimesFM 3.0` demand forecast over `v_daily_category_sales` using `GENERATE_DATE_ARRAY` | Implement TODOs, test `--print-plan` |
| `solution.sql` & `solution.py` | Complete reference solution with `solution_`-namespaced artifacts and structured output assertions | `workshops/bigquery-ai-ml-bigframes/.venv/bin/python .../solution.py --print-plan` |

## 📚 Official BigQuery Documentation References

| Topic | Official Documentation |
| :--- | :--- |
| `TimesFM 3.0` Single-Series Multivariate Tutorial | [Forecast a Single Time Series with a TimesFM Multivariate Model](https://docs.cloud.google.com/bigquery/docs/timesfm-multivariate-single-time-series-forecasting-tutorial) |
| `TimesFM 3.0` Multi-Series Multivariate Tutorial | [Forecast Multiple Time Series with a TimesFM Multivariate Model](https://docs.cloud.google.com/bigquery/docs/timesfm-multivariate-multi-time-series-forecasting-tutorial) |
| `TimesFM` Model Overview | [TimesFM Foundation Model in BigQuery](https://docs.cloud.google.com/bigquery/docs/timesfm-model) |
| `AI.FORECAST` Syntax | [The `AI.FORECAST` Function](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-ai-forecast) |
| Forecasting Overview | [Introduction to Forecasting in BigQuery](https://docs.cloud.google.com/bigquery/docs/forecasting-overview) |
