# Lesson 05.3 — `ARIMA_PLUS`, `ARIMA_PLUS_XREG`, Speed-Up & Hierarchical Forecasting

> **Module:** [`05_time_series_forecasting_and_anomalies`](../README.md) · **Industry Vertical:** Supply Chain Category Hierarchies (`v_daily_category_sales` over `iowa_liquor_sales`) & Energy IoT Grid Telemetry (`energy_iot_grid_telemetry`)
> **Runtime Contract:** Google Cloud BigQuery (`US`), Production GA `ARIMA_PLUS` & `ARIMA_PLUS_XREG`, `ML.FORECAST`, `ML.ARIMA_EVALUATE`, `ML.ARIMA_COEFFICIENTS`, `ML.HOLIDAY_INFO`, `maximum_bytes_billed >= 50 MiB`
> **Companion Hubs:** [Lecture 05](../../lectures/05_time_series_timesfm3_and_anomaly_detection.md) · [ADR 05](../../architectures/05_timesfm3_multivariate_and_arima_adr.md) · [Cheatsheet 04](../../cheatsheets/04_bqml_tabfm_and_timesfm3_decision_guide.md)

## 💡 Why This Matters

Zero-shot foundation models (`TimesFM 2.5` and `TimesFM 3.0`) shine for rapid prototyping and cold-start SKUs, yet regulated finance, retail planning, and energy dispatch pipelines frequently demand four guarantees that only fitted statistical models deliver with full GA SLA:

1. **Hierarchical Coherence:** Leaf SKU or category forecasts must sum consistently into regional and company-wide totals (`hierarchical_time_series_cols`).
2. **Auditable Calendar & Regressor Weights:** Finance auditors ask *how many dollars* Thanksgiving or a `1 C` temperature shift added to demand (`ML.HOLIDAY_INFO`, `ML.ARIMA_COEFFICIENTS`).
3. **Physical Domain Bounds:** Inventory and megawatt load cannot be negative (`forecast_limit_lower_bound = 0`).
4. **Controlled Training Slot Budget at Massive Scale:** Tuning full `(p, d, q)` grid searches across 100,000 long series without speed-up options stalls nightly batch windows (`auto_arima_max_order`, `time_series_length_fraction`, `min_time_series_length`, `max_time_series_length`).

BigQuery ML's GA **`ARIMA_PLUS`** and **`ARIMA_PLUS_XREG`** pipeline automates missing-data interpolation, spike-and-dip cleaning, holiday regression, seasonal-trend decomposition, and auto-ARIMA fitting directly inside GoogleSQL.

## 🎯 Learning Objectives

1. Train a multi-series hierarchical **`ARIMA_PLUS`** model over `v_daily_category_sales` with `hierarchical_time_series_cols`, `holiday_region = 'US'`, `forecast_limit_lower_bound = 0`, and ARIMA speed-up parameters (`auto_arima_max_order = 2`, `time_series_length_fraction`).
2. Inspect fitted model quality, `(p, d, q)` orders, and modeled US holidays via `ML.ARIMA_EVALUATE` and `ML.HOLIDAY_INFO`.
3. Train a multi-series **`ARIMA_PLUS_XREG`** model on `energy_iot_grid_telemetry` regressing `load_mw` on ambient `temp_c`, `solar_mw`, and `wind_mw`, inspect linear regressor weights via `ML.ARIMA_COEFFICIENTS`, and forecast `12` future hours with `ML.FORECAST`.
4. Verify forecast limit bounds and hierarchical roll-up rows (`category_name IS NULL`) programmatically in Python.

## 🧠 Intuition First

### 1. How `ARIMA_PLUS_XREG` Combines External Regressors with ARIMA Residuals

- **What it does:** Fits a two-stage model where linear regression first captures external drivers $\mathbf{X}_t \boldsymbol{\beta}$ (such as ambient temperature and solar irradiance), and `ARIMA_PLUS` models the remaining autocorrelation, seasonality, and holidays in the residual series $e_t$.
- **Why you care:** Unlike black-box neural networks, `ML.ARIMA_COEFFICIENTS` exposes the exact slope $\beta_j$ for each regressor (e.g., `+2.8 MW` per `+1 C`), giving grid operators an auditable sensitivity table and a GA fallback whenever Preview `TimesFM 3.0` is unavailable.
- **Knob to turn:** Inspect `ML.ARIMA_EVALUATE` (`AIC` and `variance`) before and after adding regressors—keep only regressors that reduce holdout error and exist reliably over the future forecast horizon.

$$y_t = \mathbf{x}_t^\top \boldsymbol{\beta} + \text{Trend}_t + \text{Seasonality}_t + \text{Holiday}_t + \varepsilon_t^{\text{ARIMA}(p,d,q)}$$

```python
import numpy as np

# Linear regressor contribution + ARIMA residual baseline
temp_c = np.array([15.0, 20.0, 25.0])
beta_temp, arima_base_mw = 2.6, 105.0
predicted_load_mw = arima_base_mw + beta_temp * temp_c  # [144.0, 157.0, 170.0]
```

### 2. Why `ARIMA_PLUS` Speed-Up Slashes Training Slot Time

- **What it does:** Caps the auto-ARIMA search order (`auto_arima_max_order = 2` instead of default `5`) and limits the tail fraction of long histories used to fit non-seasonal AR/MA parameters (`time_series_length_fraction`, `min_time_series_length`, `max_time_series_length`).
- **Why you care:** Searching all `(p, q)` combinations with $p + q \le 5$ evaluates `21` candidate models per series (`42` with drift), whereas $p + q \le 2$ evaluates only `6` candidates—a `3.5x` reduction in search evaluations per series that compounds into `5x–10x` faster training across tens of thousands of SKUs.
- **Knob to turn:** Start large-fleet jobs with `auto_arima_max_order = 2`, `time_series_length_fraction = 0.75`, `min_time_series_length = 30`, and `max_time_series_length = 365`, then verify `AIC` and holdout `WAPE` against default order `5`.

```python
def arima_grid_candidates(max_order: int) -> int:
    return sum(1 for p in range(max_order + 1) for q in range(max_order + 1) if p + q <= max_order)

print(arima_grid_candidates(5), arima_grid_candidates(2))  # 21 vs. 6 candidates per series
```

### Worked Example: Hierarchical Reconciliation & Forecast Limits

When training `ARIMA_PLUS` with `time_series_id_col = ['category_name']` and `hierarchical_time_series_cols = ['category_name']`:

| Output Row (`category_name`) | Meaning | Bound Guard (`forecast_limit_lower_bound = 0`) |
| :--- | :--- | :--- |
| `'AMERICAN VODKAS'` | Leaf category daily demand forecast | Lower interval clamped `>= 0.0` |
| `'CANADIAN WHISKIES'` | Leaf category daily demand forecast | Lower interval clamped `>= 0.0` |
| `NULL` | Reconciled all-categories parent roll-up | Coherent total across all modeled leaf series |

- **Go deeper:** [Math for AI Concept Index](../../../../learning/00-math-for-ai/concept_index.md) · [Statistics for Evaluation (`00/04`)](../../../../learning/00-math-for-ai/04_statistics_for_evaluation.ipynb) · [Distributions, Outliers & Transformations (`01/02`)](../../../../learning/01-exploratory-data-analysis/02_distributions_outliers_and_transformations.ipynb)

## 🏗️ Architecture & Execution Flow

```mermaid
flowchart TB
    subgraph Prep["1. Multi-Series Chronological Training Tables"]
        D1["v_daily_category_sales - Category Hierarchy"]
        D2["energy_iot_grid_telemetry - Load + Weather Regressors"]
    end

    subgraph Models["2. GA BigQuery ML Forecasting Models"]
        M1["ARIMA_PLUS - Hierarchical, Holiday Region US, Lower Bound 0, Speed-Up"]
        M2["ARIMA_PLUS_XREG - External Regressors temp_c, solar_mw, wind_mw"]
    end

    subgraph Eval["3. Forecasting, Diagnostics and Governance"]
        E1["ML.FORECAST - Leaf + Reconciled Parent Roll-Ups"]
        E2["ML.ARIMA_EVALUATE - AIC, Log-Likelihood, p d q Orders"]
        E3["ML.ARIMA_COEFFICIENTS and ML.HOLIDAY_INFO - Auditable Weights"]
    end

    D1 --> M1
    D2 --> M2
    M1 --> E1
    M2 --> E1
    M1 --> E2
    M2 --> E2
    M1 --> E3
    M2 --> E3
```

### Key `ARIMA_PLUS` & `ARIMA_PLUS_XREG` Training Options & Annotated SQL

1. **Speed-Up Tuning:** Combine `auto_arima_max_order = 2`, `time_series_length_fraction = 0.75`, `min_time_series_length = 30`, and `max_time_series_length = 365` to accelerate multi-series jobs without discarding seasonal decomposition quality.
2. **Physical Forecast Limits (`ARIMA_PLUS` Only):** Setting `forecast_limit_lower_bound = 0` (and optional `forecast_limit_upper_bound`) on univariate `ARIMA_PLUS` models transforms the target via a log/logit-like link internally so neither point forecasts nor prediction intervals cross physical constraints. BigQuery ML does **not** support `forecast_limit_lower_bound` on `ARIMA_PLUS_XREG` training; clamp multivariate `ARIMA_PLUS_XREG` outputs post-forecast with `GREATEST(forecast_value, 0)` when non-negativity is required.
3. **Holiday Calendars & Inspection:** Passing `holiday_region = 'US'` (or custom holiday tables) models pre-holiday and post-holiday lift automatically; run `ML.HOLIDAY_INFO(MODEL ...)` to audit every holiday window embedded in the trained model.
4. **Model Diagnostics:** `ML.ARIMA_EVALUATE` returns per-series `(p, d, q)` orders, `AIC`, `variance`, `seasonal_periods`, and `error_message` (essential for catching failed series silently skipped in large fleets), while `ML.ARIMA_COEFFICIENTS` exposes AR, MA, drift, and XREG feature weights.

```sql
-- Speed-tuned, hierarchical, non-negative ARIMA_PLUS with US holiday modeling
CREATE OR REPLACE MODEL `${PROJECT_ID}.${BQ_DATASET}.demo_05_3_hierarchical_arima`
OPTIONS (
  model_type = 'ARIMA_PLUS',
  time_series_timestamp_col = 'sale_date',
  time_series_data_col = 'total_sales_usd',
  time_series_id_col = ['category_name'],
  hierarchical_time_series_cols = ['category_name'],
  holiday_region = 'US',
  forecast_limit_lower_bound = 0,
  auto_arima_max_order = 2,
  time_series_length_fraction = 0.75,
  min_time_series_length = 30
) AS
SELECT sale_date, category_name, total_sales_usd
FROM `${PROJECT_ID}.${BQ_DATASET}.v_daily_category_sales`
WHERE sale_date <= DATE('2024-05-31');
```

## ✅ Self-Check Review & Worked Answers

1. **How do you recognize the reconciled parent roll-up row in `ML.FORECAST` output?** The column listed in `hierarchical_time_series_cols` (`category_name`) is `NULL` on the reconciled aggregate row; label it cleanly with `IFNULL(category_name, 'ALL_CATEGORIES_RECONCILED')`.
2. **Why pair `auto_arima_max_order = 2` with `time_series_length_fraction`?** Lowering `max_order` cuts `(p, q)` candidates per series from `21` down to `6`, while `time_series_length_fraction` avoids fitting AR/MA dynamics on stale history far beyond the recent seasonal regime.
3. **Which two TVFs audit holiday calendars and regressor slopes?** Use `ML.HOLIDAY_INFO(MODEL ...)` for modeled holiday windows and `ML.ARIMA_COEFFICIENTS(MODEL ...)` for AR, MA, drift, and `ARIMA_PLUS_XREG` regressor weights.

## 💥 Break-It & Production Guardrails

| Failure Mode | Symptom / Failure Mechanism | Production Remediation |
| :--- | :--- | :--- |
| **Missing Future Regressors in `ML.FORECAST` (`ARIMA_PLUS_XREG`)** | Query fails because `ARIMA_PLUS_XREG` requires a future table/subquery supplying every training regressor column across the forecast horizon. | Generate the exact horizon timestamps via `GENERATE_TIMESTAMP_ARRAY` / `GENERATE_DATE_ARRAY` and pass future covariates as the third argument to `ML.FORECAST`. |
| **Unbounded Negative Demand Intervals** | Intermittent SKUs forecast `-85.4` USD at the lower 95% bound, distorting safety-stock math (and passing `forecast_limit_lower_bound` to `ARIMA_PLUS_XREG` fails with `400 BadRequest`). | Set `forecast_limit_lower_bound = 0` on `ARIMA_PLUS` models, and clamp `ARIMA_PLUS_XREG` forecasts post-prediction via `GREATEST(forecast_value, 0)`. |
| **Silently Ignored `error_message` Rows in Multi-Series Training** | A few sparse SKUs fail to converge while `CREATE MODEL` still succeeds overall. | Always audit `SELECT * FROM ML.ARIMA_EVALUATE(MODEL ...) WHERE error_message != ''` after training. |
| **Training Without Speed-Up on High-Cardinality Fleets** | Default `auto_arima_max_order = 5` exhausts slot budgets on 50k+ long series. | Set `auto_arima_max_order = 2` and `time_series_length_fraction` or route long-tail SKUs to `TimesFM` (`05.1`). |
| **Unpartitioned `iowa_liquor_sales` Scan or `100 MiB` Cap on BQML Training** | Raw `bigquery-public-data.iowa_liquor_sales.sales` is unpartitioned (`~13.5 GiB` full scan per query), and `CREATE MODEL ... ARIMA_PLUS` incurs BQML's internal `~508 MiB` billing floor. | Train against the workshop's zero-scan deterministic `v_daily_category_sales` view (or a pre-aggregated partitioned table) and pass `max_bytes_billed >= 1 GiB` (`1_073_741_824`). |
| **Mixing `demo_` and `solution_` Model Names** | Parallel CI or learner runs overwrite the same model artifact mid-evaluation. | Namespace demo artifacts with `demo_05_3_*` and solution artifacts with `solution_05_3_*`, recording each in `bq_ai_lab.ledger`. |

## 📂 Lesson Files & Execution Runbook

| File | Purpose | Command |
| :--- | :--- | :--- |
| `demo.sql` | Hierarchical `ARIMA_PLUS` (speed-up + US holidays + lower bound 0), `ML.HOLIDAY_INFO`, `ML.ARIMA_EVALUATE`, `ARIMA_PLUS_XREG`, and `ML.ARIMA_COEFFICIENTS` | Dry-run via `tools/bq_dry_run.py` |
| `demo.py` | Live-first CLI with `--print-plan`, `--sql-dry-run`, live execution, and `bq_ai_lab.ledger` model tracking | `workshops/bigquery-ai-ml-bigframes/.venv/bin/python .../demo.py --print-plan` |
| `demo.ipynb` | 5-badge interactive notebook with reconciled forecast plot (`dpi=100`), coefficient inspection, and Break-It guardrail check | Open in Jupyter / Colab / BigQuery Studio |
| `exercise.sql` & `exercise.py` | Guided challenge: train speed-tuned bounded `ARIMA_PLUS` + multi-substation `ARIMA_PLUS_XREG` and audit coefficients | Implement TODOs, test `--print-plan` |
| `solution.sql` & `solution.py` | Complete reference solution with `solution_05_3_*` models, non-negativity assertions, and ledger registration | `workshops/bigquery-ai-ml-bigframes/.venv/bin/python .../solution.py --print-plan` |

## 📚 Official BigQuery Documentation References

| Topic | Official Documentation |
| :--- | :--- |
| `ARIMA_PLUS` Single-Series Tutorial | [Single Time-Series Forecasting with `ARIMA_PLUS`](https://docs.cloud.google.com/bigquery/docs/arima-single-time-series-forecasting-tutorial) |
| `ARIMA_PLUS` Multi-Series Tutorial | [Multiple Time-Series Forecasting with `ARIMA_PLUS`](https://docs.cloud.google.com/bigquery/docs/arima-multiple-time-series-forecasting-tutorial) |
| `ARIMA_PLUS_XREG` Single-Series Tutorial | [Single Time-Series Forecasting with `ARIMA_PLUS_XREG`](https://docs.cloud.google.com/bigquery/docs/arima-plus-xreg-single-time-series-forecasting-tutorial) |
| `ARIMA_PLUS_XREG` Multi-Series Tutorial | [Multiple Time-Series Forecasting with `ARIMA_PLUS_XREG`](https://docs.cloud.google.com/bigquery/docs/arima-plus-xreg-multiple-time-series-forecasting-tutorial) |
| Speeding Up `ARIMA_PLUS` Training | [Scale and Speed Up `ARIMA_PLUS` Training](https://docs.cloud.google.com/bigquery/docs/arima-speed-up-tutorial) |
| Hierarchical Time-Series Forecasting | [Hierarchical Time-Series Forecasting with `ARIMA_PLUS`](https://docs.cloud.google.com/bigquery/docs/arima-time-series-forecasting-with-hierarchical-time-series) |
| Forecasting with Upper & Lower Limits | [Time-Series Forecasting with Forecast Limits](https://docs.cloud.google.com/bigquery/docs/arima-time-series-forecasting-with-limits-tutorial) |
| Holiday Modeling Tutorial | [Time-Series Forecasting with Holidays](https://docs.cloud.google.com/bigquery/docs/time-series-forecasting-holidays-tutorial) |
| `CREATE MODEL` for `ARIMA_PLUS` | [`CREATE MODEL` Statement for `ARIMA_PLUS` Models](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-create-time-series) |
| `CREATE MODEL` for `ARIMA_PLUS_XREG` | [`CREATE MODEL` Statement for `ARIMA_PLUS_XREG` Models](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-create-multivariate-time-series) |
| `ML.FORECAST` Syntax | [The `ML.FORECAST` Function](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-forecast) |
| `ML.ARIMA_EVALUATE` Syntax | [The `ML.ARIMA_EVALUATE` Function](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-arima-evaluate) |
| `ML.ARIMA_COEFFICIENTS` Syntax | [The `ML.ARIMA_COEFFICIENTS` Function](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-arima-coefficients) |
| `ML.HOLIDAY_INFO` Syntax | [The `ML.HOLIDAY_INFO` Function](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-holiday-info) |
