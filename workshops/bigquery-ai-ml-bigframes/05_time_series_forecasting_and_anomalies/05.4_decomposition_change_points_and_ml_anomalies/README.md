# Lesson 05.4 — Decomposition, Structural Change Points & ML vs. AI Anomalies

> **Module:** [`05_time_series_forecasting_and_anomalies`](../README.md) · **Industry Vertical:** Energy IoT Grid Telemetry (`energy_iot_grid_telemetry`) & Supply Chain Demand (`v_daily_category_sales`)
> **Runtime Contract:** Google Cloud BigQuery (`US`), GA `ML.EXPLAIN_FORECAST`, `ML.TREND`, `ML.SEASONALITY`, **`ML.DETECT_CHANGE_POINTS`** (`data_col`, `timestamp_col`, `id_cols`), `ML.DETECT_ANOMALIES`, plus Preview `AI.DETECT_ANOMALIES(model => 'TimesFM 3.0')`, `maximum_bytes_billed >= 50 MiB`
> **Companion Hubs:** [Lecture 05](../../lectures/05_time_series_timesfm3_and_anomaly_detection.md) · [ADR 05](../../architectures/05_timesfm3_multivariate_and_arima_adr.md) · [Cheatsheet 04](../../cheatsheets/04_bqml_tabfm_and_timesfm3_decision_guide.md)

## 💡 Why This Matters

When a substation reroutes an industrial feeder permanently from `145 MW` to `185 MW`, naive point anomaly detectors fire urgent alerts every single hour until engineers disable alerting altogether. Conversely, when a single sensor glitch spikes `+44 MW` for one hour (`hr = 54` and `hr = 97` in `energy_iot_grid_telemetry`), you want an immediate pager alert without re-baselining long-term capacity plans.

BigQuery separates **structural decomposition and regime shifts** from **transient point anomalies** cleanly across four GA SQL primitives—`ML.EXPLAIN_FORECAST`, `ML.TREND`, `ML.SEASONALITY`, and **`ML.DETECT_CHANGE_POINTS`**—paired with both model-based `ML.DETECT_ANOMALIES` and zero-shot `AI.DETECT_ANOMALIES(model => 'TimesFM 3.0')`.

## 🎯 Learning Objectives

1. Decompose time series into trend, daily/weekly seasonality, spikes/dips, and step changes via both model-backed `ML.EXPLAIN_FORECAST` and zero-DDL `ML.TREND` / `ML.SEASONALITY`.
2. Isolate sustained baseline regime shifts using empirically verified **`ML.DETECT_CHANGE_POINTS`** (`data_col => '...'`, `timestamp_col => '...'`, optional `id_cols => [...]`—never `time_series_timestamp_col`).
3. Contrast fitted statistical anomaly scoring (`ML.DETECT_ANOMALIES` on `ARIMA_PLUS`) against zero-shot foundation anomaly scoring (`AI.DETECT_ANOMALIES` with `model => 'TimesFM 3.0'`).
4. Route structural breaks to capacity-planning review and transient point spikes to real-time operations alerting inside one governed BigQuery workflow.

## 🧠 Intuition First

### 1. Additive Decomposition: Separating Signal from Shock

- **What it does:** Splits any observed time series $y_t$ into slow secular trajectory (`trend`), repeating calendar cycles (`seasonality` + `holiday_effect`), permanent baseline jumps (`step_changes`), and short-lived residual shocks (`spikes_and_dips` + noise).
- **Why you care:** A `+30 MW` load jump at 2:00 PM on a hot afternoon is expected diurnal seasonality, whereas the exact same `+30 MW` jump at 3:00 AM is a severe grid anomaly. Decomposing seasonality first prevents false alarms during routine daily peaks.
- **Knob to turn:** Enable `decompose_time_series = TRUE` when training `ARIMA_PLUS` so `ML.EXPLAIN_FORECAST` populates every component column, or call zero-DDL `ML.TREND` and `ML.SEASONALITY` directly on raw tables.

$$y_t = T_t + S_t + H_t + \Delta_t^{(\text{step})} + \delta_t^{(\text{spike})} + \varepsilon_t$$

```python
import numpy as np

# Additive decomposition of one hourly substation reading
trend_mw, daily_cycle_mw, spike_mw, noise_mw = 145.0, 26.0, 44.0, 0.8
observed_mw = trend_mw + daily_cycle_mw + spike_mw + noise_mw  # 215.8 MW
expected_mw = trend_mw + daily_cycle_mw                        # 171.0 MW
residual_mw = observed_mw - expected_mw                        # +44.8 MW anomaly shock
```

### 2. Structural Change Point vs. Point Anomaly

- **What it does:** A **point anomaly** (`ML.DETECT_ANOMALIES` / `AI.DETECT_ANOMALIES`) flags isolated timestamps whose observed value exits $[L_t(\alpha), U_t(\alpha)]$ and immediately returns to baseline. A **change point** (`ML.DETECT_CHANGE_POINTS`) detects a sustained shift in the underlying mean or trend across a contiguous post-break segment.
- **Why you care:** Confusing the two creates operational chaos—retraining on a transient sensor spike pollutes the forecast, while paging on-call SREs for every hour after a permanent feeder transfer causes alert fatigue.
- **Knob to turn:** Run `ML.DETECT_CHANGE_POINTS` to flag regime boundaries for capacity review and model refresh, while reserving `ML.DETECT_ANOMALIES` / `AI.DETECT_ANOMALIES` (`anomaly_prob_threshold >= 0.95`) for transient operational incidents.

```python
import numpy as np

pre_mean, post_mean = 145.0, 185.0
step_shift_mw = post_mean - pre_mean  # +40.0 MW permanent regime shift -> Change Point
single_hour_spike_mw = np.array([145.0, 189.0, 146.0])  # Returns to baseline -> Point Anomaly
```

### Worked Example: Routing Energy IoT Events by Diagnostic Function

| Grid Event Pattern | `ML.DETECT_CHANGE_POINTS` | `ML.DETECT_ANOMALIES` / `AI.DETECT_ANOMALIES` | Operational Action |
| :--- | :--- | :--- | :--- |
| Single-hour `+44 MW` spike (`hr = 54`, `hr = 97` on `SUB-NORTH-01`) | Not a sustained regime break | **`is_anomaly = TRUE`** (`anomaly_probability >= 0.95`) | Page grid ops for transformer / sensor check |
| Permanent `+35 MW` baseline jump after data-center interconnect | **Flags exact change-point timestamp** | Alerts continuously until model refreshes | Trigger capacity review & scheduled model refresh |
| Routine midday solar ramp (`06:00`–`18:00`) | None | `is_anomaly = FALSE` (captured by `ML.SEASONALITY`) | Normal automated dispatch |

- **Go deeper:** [Math for AI Concept Index](../../../../learning/00-math-for-ai/concept_index.md) · [Anomaly & Novelty Detection (`03/04`)](../../../../learning/03-unsupervised-learning/04_anomaly_and_novelty_detection.ipynb) · [Distributions, Outliers & Transformations (`01/02`)](../../../../learning/01-exploratory-data-analysis/02_distributions_outliers_and_transformations.ipynb)

## 🏗️ Architecture & Execution Flow

```mermaid
flowchart TB
    subgraph Telemetry["1. Time-Series Telemetry"]
        T1["energy_iot_grid_telemetry - Hourly Load with Spikes"]
        T2["v_daily_category_sales - Daily Retail Demand"]
    end

    subgraph ZeroDDL["2. Zero-DDL GA Component Analysis"]
        C1["ML.TREND - data_col, timestamp_col, id_cols"]
        C2["ML.SEASONALITY - data_col, timestamp_col, id_cols"]
        C3["ML.DETECT_CHANGE_POINTS - data_col, timestamp_col, id_cols"]
    end

    subgraph ModelBased["3. Model-Backed Decomposition and Anomaly Comparison"]
        M1["ARIMA_PLUS with decompose_time_series = TRUE"]
        M2["ML.EXPLAIN_FORECAST - Trend, Seasonality, Spikes, Steps"]
        M3["ML.DETECT_ANOMALIES - Fitted Statistical Band"]
        M4["AI.DETECT_ANOMALIES - Zero-Shot TimesFM 3.0"]
    end

    Telemetry --> ZeroDDL
    Telemetry --> M1
    M1 --> M2
    M1 --> M3
    Telemetry --> M4
```

### Empirically Verified `ML.DETECT_CHANGE_POINTS`, `ML.TREND` & `ML.SEASONALITY` Signatures

Phase `0.3` live verification on BigQuery (`US`) locked an important distinction between `CREATE MODEL` option names and table-valued component function arguments:

1. **`CREATE MODEL` (`ARIMA_PLUS`)** uses `time_series_timestamp_col` and `time_series_data_col`.
2. **Zero-DDL Component Functions (`ML.DETECT_CHANGE_POINTS`, `ML.TREND`, `ML.SEASONALITY`)** use **`data_col => '...'`**, **`timestamp_col => '...'`**, and optional **`id_cols => [...]`**—passing `time_series_timestamp_col` fails live BigQuery dry-run with `Named argument time_series_timestamp_col not found`.
3. **Comparing `ML.DETECT_ANOMALIES` vs. `AI.DETECT_ANOMALIES`:** `ML.DETECT_ANOMALIES(MODEL ..., STRUCT(0.95 AS anomaly_prob_threshold))` evaluates historical or new rows against a persisted `ARIMA_PLUS` model (`GA`), whereas `AI.DETECT_ANOMALIES(..., model => 'TimesFM 3.0', anomaly_prob_threshold => 0.95)` scores anomalies zero-shot without creating any model artifact.

```sql
-- Empirically verified ML.DETECT_CHANGE_POINTS signature (data_col + timestamp_col)
SELECT *
FROM ML.DETECT_CHANGE_POINTS(
  TABLE `${PROJECT_ID}.${BQ_DATASET}.energy_iot_grid_telemetry`,
  data_col => 'load_mw',
  timestamp_col => 'ts',
  id_cols => ['substation_id']
)
ORDER BY substation_id, begin_timestamp;

-- Decompose trend, daily seasonality, spikes/dips, and step changes
SELECT
  substation_id,
  time_series_timestamp,
  time_series_type,
  ROUND(trend, 2) AS trend_component,
  ROUND(seasonal_period_daily, 2) AS daily_seasonality,
  ROUND(spikes_and_dips, 2) AS spikes_and_dips,
  ROUND(step_changes, 2) AS step_changes
FROM ML.EXPLAIN_FORECAST(
  MODEL `${PROJECT_ID}.${BQ_DATASET}.demo_05_4_grid_arima`,
  STRUCT(12 AS horizon, 0.95 AS confidence_level)
);
```

## ✅ Self-Check Review & Worked Answers

1. **Why did `ML.DETECT_CHANGE_POINTS(..., time_series_timestamp_col => 'ts')` fail live dry-run?** Zero-DDL component functions (`ML.DETECT_CHANGE_POINTS`, `ML.TREND`, `ML.SEASONALITY`) accept `data_col`, `timestamp_col`, and `id_cols`, unlike `CREATE MODEL` options.
2. **When should an alert route to capacity planning instead of on-call paging?** Route sustained baseline shifts flagged by `ML.DETECT_CHANGE_POINTS` to capacity review and model refresh; reserve on-call paging for isolated spikes flagged by `ML.DETECT_ANOMALIES` / `AI.DETECT_ANOMALIES`.
3. **What model option must be set before calling `ML.EXPLAIN_FORECAST`?** Set `decompose_time_series = TRUE` in `CREATE MODEL ... OPTIONS(...)`.

## 💥 Break-It & Production Guardrails

| Failure Mode | Symptom / Failure Mechanism | Production Remediation |
| :--- | :--- | :--- |
| **Passing `time_series_timestamp_col` to `ML.DETECT_CHANGE_POINTS`** | BigQuery fails immediately with `Named argument time_series_timestamp_col not found`. | Always pass `data_col => '...'`, `timestamp_col => '...'`, and optional `id_cols => [...]` to `ML.DETECT_CHANGE_POINTS`, `ML.TREND`, and `ML.SEASONALITY`. |
| **Omitting `decompose_time_series = TRUE` Before `ML.EXPLAIN_FORECAST`** | `ML.EXPLAIN_FORECAST` cannot emit decomposed components on models trained without decomposition enabled. | Explicitly include `decompose_time_series = TRUE` in `CREATE MODEL ... OPTIONS(...)`. |
| **Alerting Only on `ML.DETECT_ANOMALIES` During a Regime Shift** | Sustained step-change floods incident channels with repetitive hourly alerts. | Join `ML.DETECT_CHANGE_POINTS` timestamps to suppress downstream point-anomaly paging after a confirmed baseline shift and trigger re-baselining. |
| **Comparing Anomaly Counts Across Different Thresholds** | Comparing `ML.DETECT_ANOMALIES` at `0.95` vs. `AI.DETECT_ANOMALIES` at `0.99` biases precision/recall conclusions. | Hold `anomaly_prob_threshold` identical (`0.95` or `0.99`) across statistical and foundation detectors on the same evaluation slice. |

## 📂 Lesson Files & Execution Runbook

| File | Purpose | Command |
| :--- | :--- | :--- |
| `demo.sql` | `ML.TREND`, `ML.SEASONALITY`, verified `ML.DETECT_CHANGE_POINTS`, `ARIMA_PLUS` + `ML.EXPLAIN_FORECAST`, `ML.DETECT_ANOMALIES`, and `AI.DETECT_ANOMALIES(model => 'TimesFM 3.0')` | Dry-run via `tools/bq_dry_run.py` |
| `demo.py` | Live-first CLI with `--print-plan`, `--sql-dry-run`, live execution, and graceful Preview fallback for `AI.DETECT_ANOMALIES` | `workshops/bigquery-ai-ml-bigframes/.venv/bin/python .../demo.py --print-plan` |
| `demo.ipynb` | 5-badge interactive notebook with decomposition & anomaly overlay chart (`dpi=100`) and Break-It signature verification | Open in Jupyter / Colab / BigQuery Studio |
| `exercise.sql` & `exercise.py` | Guided challenge: detect structural change points and anomalies across `v_daily_category_sales` | Implement TODOs, test `--print-plan` |
| `solution.sql` & `solution.py` | Complete reference solution with `solution_05_4_*` model, `ML.DETECT_CHANGE_POINTS`, `ML.EXPLAIN_FORECAST`, and assertions | `workshops/bigquery-ai-ml-bigframes/.venv/bin/python .../solution.py --print-plan` |

## 📚 Official BigQuery Documentation References

| Topic | Official Documentation |
| :--- | :--- |
| `ML.EXPLAIN_FORECAST` Syntax | [The `ML.EXPLAIN_FORECAST` Function](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-explain-forecast) |
| `ML.TREND` Syntax | [The `ML.TREND` Function](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-trend) |
| `ML.SEASONALITY` Syntax | [The `ML.SEASONALITY` Function](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-seasonality) |
| `ML.DETECT_CHANGE_POINTS` Syntax | [The `ML.DETECT_CHANGE_POINTS` Function](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-detect-change-points) |
| `ML.DETECT_ANOMALIES` Syntax | [The `ML.DETECT_ANOMALIES` Function](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-detect-anomalies) |
| `AI.DETECT_ANOMALIES` Syntax | [The `AI.DETECT_ANOMALIES` Function](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-ai-detect-anomalies) |
| Time-Series Anomaly Tutorial | [Detect Anomalies in Time-Series Data](https://docs.cloud.google.com/bigquery/docs/time-series-anomaly-detection-tutorial) |
| Anomaly Detection Overview | [Introduction to Anomaly Detection in BigQuery ML](https://docs.cloud.google.com/bigquery/docs/anomaly-detection-overview) |
