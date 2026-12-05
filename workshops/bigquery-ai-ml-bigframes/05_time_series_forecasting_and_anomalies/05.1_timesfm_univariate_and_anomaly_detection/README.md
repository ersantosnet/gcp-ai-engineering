# Lesson 05.1 — Zero-Shot `TimesFM` Univariate Forecasting & Anomaly Detection

> **Module:** [`05_time_series_forecasting_and_anomalies`](../README.md) · **Industry Vertical:** Supply Chain Demand Planning (`v_daily_category_sales` over `bigquery-public-data.iowa_liquor_sales`) & Energy IoT Grid Telemetry (`energy_iot_grid_telemetry`)
> **Runtime Contract:** Google Cloud BigQuery (`US`), Zero-Shot `TimesFM 2.0` / `TimesFM 2.5` / `TimesFM 3.0` (`AI.FORECAST`, `AI.EVALUATE`, `AI.DETECT_ANOMALIES`), GA Fallback (`ARIMA_PLUS`), `maximum_bytes_billed >= 50 MiB`
> **Companion Hubs:** [Lecture 05](../../lectures/05_time_series_timesfm3_and_anomaly_detection.md) · [ADR 05](../../architectures/05_timesfm3_multivariate_and_arima_adr.md) · [Cheatsheet 04](../../cheatsheets/04_bqml_tabfm_and_timesfm3_decision_guide.md)

## 💡 Why This Matters

Supply chain replenishment teams often manage 10,000+ SKU-warehouse combinations where new products launch every week with short histories and intermittent zero-sales days. Training and maintaining individual statistical `CREATE MODEL` pipelines for every cold-start SKU burns BigQuery slot hours before an analyst even knows whether a series is predictable.

BigQuery's zero-shot **`TimesFM`** foundation models (`TimesFM 2.0`, `TimesFM 2.5`, and `TimesFM 3.0`) solve cold-start forecasting and anomaly screening inside a single SQL query (`AI.FORECAST`, `AI.EVALUATE`, `AI.DETECT_ANOMALIES`). You skip `CREATE MODEL` DDL completely, supply a strict chronological historical window (`context_window`), and receive multi-step point forecasts, calibrated prediction intervals, and point-in-time anomaly probabilities directly inside BigQuery slots.

## 🎯 Learning Objectives

1. Generate zero-shot multi-series forecasts across retail demand categories using `AI.FORECAST` (`model => 'TimesFM 2.5'`, `id_cols`, `horizon`, `context_window`, `confidence_level`).
2. Benchmark foundation forecasts without lookahead leakage using strict chronological train/actual cutoffs in `AI.EVALUATE` and volume-weighted `WAPE`.
3. Detect transient grid load spikes in `energy_iot_grid_telemetry` using zero-shot `AI.DETECT_ANOMALIES` and calibrate `anomaly_prob_threshold` to control daily false-positive alert volume.
4. Implement production-safe GA fallback logic to `ARIMA_PLUS` whenever a Preview allowlist or regional quota cap triggers on `TimesFM`.

## 🧠 Intuition First

### 1. Volume-Weighted Error (`WAPE`) vs. Fragile `MAPE`

- **What it does:** Aggregates total absolute forecast error divided by total actual demand across all SKUs and horizon steps instead of averaging per-row percentages.
- **Why you care:** Retail SKUs frequently experience zero-sale days ($y_t = 0$), which makes $\text{MAPE}$ divide by zero (`Inf`). Worse, predicting `2` bottles when `1` bottle sold registers `100%` error in `MAPE` and weighs identically to missing a flagship category by `5,000` bottles. `WAPE` stays finite on sparse series and aligns model selection directly with inventory dollar exposure.
- **Knob to turn:** Always compute `WAPE` alongside `MAE` and `RMSE` from `AI.EVALUATE` strictly over a chronological holdout horizon ($t > T_{\text{cutoff}}$).

$$\text{WAPE} = \frac{\sum_{t=1}^{H} |y_t - \hat{y}_t|}{\sum_{t=1}^{H} |y_t|}$$

```python
import numpy as np

actual = np.array([0.0, 120.0, 85.0, 195.0])
forecast = np.array([2.0, 110.0, 90.0, 180.0])
wape = float(np.abs(actual - forecast).sum() / np.abs(actual).sum())  # 0.080 (8.0%)
```

### 2. Alert Volume Calibration (`anomaly_prob_threshold`)

- **What it does:** Flags an observation $y_t$ as an anomaly whenever its predicted tail probability exceeds `anomaly_prob_threshold` ($\alpha \in (0, 1)$), corresponding to falling outside $[L_t(\alpha), U_t(\alpha)]$.
- **Why you care:** A threshold of `0.95` looks conservative on one sensor, yet across `1,000` hourly IoT meters (`24,000` observations/day) a healthy Gaussian noise process still produces roughly `1,200` false alerts every day. Tuning `anomaly_prob_threshold` from `0.95` to `0.999` drops expected daily noise alerts by `50x` (from `1,200` down to `24`).
- **Knob to turn:** Scale `anomaly_prob_threshold` with your fleet's daily observation count and adjust `context_window` so `TimesFM` sees multiple full seasonal cycles before scoring anomalies.

```python
daily_sensor_points = 1_000 * 24
false_alerts_95 = int(daily_sensor_points * (1.0 - 0.95))    # 1,200 alerts/day
false_alerts_999 = int(daily_sensor_points * (1.0 - 0.999))  # 24 alerts/day
```

### Worked Example: Leakage-Free Chronological Backtest Split

Suppose `v_daily_category_sales` spans `2023-01-01` through `2024-06-30` across four liquor categories. To evaluate a `14`-day zero-shot forecast cleanly:

| Partition | Date Filter | Role in `AI.EVALUATE` | Leakage Risk |
| :--- | :--- | :--- | :--- |
| Historical Context | `sale_date <= DATE('2024-05-31')` | Input history table (`context_window => 256`) | None; strictly past |
| Actual Evaluation Window | `sale_date BETWEEN DATE('2024-06-01') AND DATE('2024-06-14')` | Ground-truth holdout table (`horizon => 14`) | None; strictly future |
| Random `80/20` Row Sample *(Anti-Pattern)* | `MOD(ABS(FARM_FINGERPRINT(...)), 5) < 4` | Interleaves future dates into context | **Severe lookahead leakage** |

- **Go deeper:** [Math for AI Concept Index](../../../../learning/00-math-for-ai/concept_index.md) · [Statistics for Evaluation (`00/04`)](../../../../learning/00-math-for-ai/04_statistics_for_evaluation.ipynb) · [Attention & Transformers Intuition (`06/01`)](../../../../learning/06-attention-and-transformers/01_from_rnns_to_attention_intuition.ipynb) · [Anomaly & Novelty Detection (`03/04`)](../../../../learning/03-unsupervised-learning/04_anomaly_and_novelty_detection.ipynb)

## 🏗️ Architecture & Execution Flow

```mermaid
flowchart LR
    subgraph Input["1. Chronological Sources"]
        S1["v_daily_category_sales - Daily Demand"]
        S2["energy_iot_grid_telemetry - Hourly Grid Load"]
    end

    subgraph Cut["2. Strict Temporal Cutoff"]
        H["History Table <= T_cutoff"]
        A["Holdout or Target Window > T_cutoff"]
    end

    subgraph TimesFM["3. Zero-Shot TimesFM Engine"]
        F["AI.FORECAST - TimesFM 2.5 or 3.0"]
        E["AI.EVALUATE - WAPE, MAE, RMSE"]
        D["AI.DETECT_ANOMALIES - anomaly_prob_threshold"]
    end

    subgraph Fallback["4. GA Production Guard"]
        G["ARIMA_PLUS Fallback if Preview Quota Triggers"]
    end

    Input --> Cut
    H --> F
    H --> E
    A --> E
    H --> D
    A --> D
    F --> Fallback
```

### Empirically Verified Output Schemas & Annotated SQL Pattern

1. **Zero-DDL Patched Transformer:** `TimesFM` tokenizes contiguous numerical time windows into fixed-length patches and predicts future patch distributions in a single forward pass—no iterative `CREATE MODEL` training job is stored per SKU.
2. **Model Evolution (`TimesFM 2.0` -> `TimesFM 2.5` -> `TimesFM 3.0`):** `TimesFM 2.5` is the default univariate foundation checkpoint for `AI.FORECAST` with longer context windows (`context_window` up to thousands of steps). `TimesFM 3.0` adds multivariate covariates and multi-target forecasting (covered in Lesson `05.2`) while also supporting univariate `AI.FORECAST` and `AI.DETECT_ANOMALIES`.
3. **Empirically Verified Output Schemas:**
   - `AI.FORECAST` (`TimesFM 2.5`): returns `id_cols` + `forecast_timestamp`, `forecast_value`, `confidence_level`, `prediction_interval_lower_bound`, `prediction_interval_upper_bound`, and `ai_forecast_status`.
   - `AI.DETECT_ANOMALIES`: accepts either two tables/subqueries `(history, target)` or a single history table with `target_last_n_points`, returning `time_series_timestamp`, `time_series_data`, `is_anomaly`, `lower_bound`, `upper_bound`, `anomaly_probability`, and `ai_detect_anomalies_status`.

```sql
-- Leakage-free 14-day TimesFM 2.5 forecast with 256-day historical context
SELECT
  category_name,
  forecast_timestamp,
  ROUND(forecast_value, 2) AS forecast_sales_usd,
  ROUND(prediction_interval_lower_bound, 2) AS lower_95_usd,
  ROUND(prediction_interval_upper_bound, 2) AS upper_95_usd,
  ai_forecast_status
FROM AI.FORECAST(
  (
    SELECT sale_date, category_name, total_sales_usd
    FROM `${PROJECT_ID}.${BQ_DATASET}.v_daily_category_sales`
    WHERE sale_date <= DATE('2024-05-31')
  ),
  data_col => 'total_sales_usd',
  timestamp_col => 'sale_date',
  model => 'TimesFM 2.5',
  id_cols => ['category_name'],
  horizon => 14,
  confidence_level => 0.95,
  context_window => 256
)
ORDER BY category_name, forecast_timestamp;
```

## ✅ Self-Check Review & Worked Answers

1. **Why prefer `WAPE` over `MAPE` for retail replenishment?** `MAPE` divides by zero on zero-sale days and weights low-volume SKUs identically to flagship categories; `WAPE` stays finite and reflects total unit/dollar error.
2. **How should `context_window` be sized for daily retail data?** `TimesFM 2.5` requires `context_window` to be a literal in `{64, 128, 256, 512, 1024, 2048, 4096, 8192, 15360}`; pick `128` or `256` days so `TimesFM` observes multiple weekly and monthly cycles without scanning stale decade-old regimes.
3. **What happens if a project hits Preview `TimesFM` quota?** `demo.py`, `solution.py`, and `demo.ipynb` catch the Preview restriction cleanly and execute a live GA `ARIMA_PLUS` fallback without fabricating synthetic outputs.

## 💥 Break-It & Production Guardrails

| Failure Mode | Symptom / Failure Mechanism | Production Remediation |
| :--- | :--- | :--- |
| **Random Train/Test Split on Time Series** | Inflated backtest accuracy that collapses in live replenishment because adjacent future observations leak into the context window. | Always partition strictly on `timestamp_col <= T_cutoff` vs. `timestamp_col > T_cutoff`. |
| **Invalid or Under-Sized `context_window`** | Passing a non-allowed integer (such as `180` or `120`) fails with `400 BadRequest` on `TimesFM 2.5`, while too small a window (`64` on annual data) hides multi-month seasonality. | Choose a valid `TimesFM 2.5` literal in `{64, 128, 256, 512, 1024, 2048, 4096, 8192, 15360}` covering 3–6 full seasonal cycles (e.g., `context_window => 256` or `128`). |
| **Low `anomaly_prob_threshold` on High-Frequency IoT** | `anomaly_prob_threshold => 0.85` floods incident queues with normal noise excursions. | Calibrate `anomaly_prob_threshold` (`0.95`–`0.999`) to match daily sensor volume and pair with `ML.DETECT_CHANGE_POINTS` (`05.4`). |
| **Unbounded Scan on Unpartitioned `iowa_liquor_sales` or Tight `100 MiB` Cap** | Raw `bigquery-public-data.iowa_liquor_sales.sales` is unpartitioned (`~13.5 GiB` full table scan per query), and BQML / `TimesFM` queries incur an internal `~508 MiB` billing floor that exceeds a `100 MiB` cap. | Query the workshop's zero-scan deterministic `v_daily_category_sales` view (or materialize a partitioned daily aggregate table in production) and pass `max_bytes_billed >= 1 GiB` (`1_073_741_824`) for `AI.FORECAST` / `AI.DETECT_ANOMALIES` / `CREATE MODEL`. |
| **Preview Quota or Allowlist Denial** | Argolis or enterprise projects occasionally throttle Preview `TimesFM` endpoints. | Catch `BadRequest`/`Forbidden` cleanly in Python and execute the GA `ARIMA_PLUS` fallback (`05.3`) without fabricating synthetic predictions. |

## 📂 Lesson Files & Execution Runbook

| File | Purpose | Command |
| :--- | :--- | :--- |
| `demo.sql` | Standalone GoogleSQL for `TimesFM 2.5` `AI.FORECAST`, chronological `AI.EVALUATE`, and `AI.DETECT_ANOMALIES` | Dry-run via `tools/bq_dry_run.py` |
| `demo.py` | Live-first CLI with `--print-plan`, `--sql-dry-run`, live execution, and GA fallback | `workshops/bigquery-ai-ml-bigframes/.venv/bin/python .../demo.py --print-plan` |
| `demo.ipynb` | 5-badge interactive notebook with forecast band chart (`dpi=100`) and Break-It guardrail cell | Open in Jupyter / Colab / BigQuery Studio |
| `exercise.sql` & `exercise.py` | Guided challenge: forecast `total_bottles` with `TimesFM 2.5` and tighten anomaly screening | Implement TODOs, test `--print-plan` |
| `solution.sql` & `solution.py` | Complete reference solution with `solution_`-namespaced artifacts and live assertions | `workshops/bigquery-ai-ml-bigframes/.venv/bin/python .../solution.py --print-plan` |

## 📚 Official BigQuery Documentation References

| Topic | Official Documentation |
| :--- | :--- |
| Forecasting Overview | [Introduction to Forecasting in BigQuery](https://docs.cloud.google.com/bigquery/docs/forecasting-overview) |
| End-to-End Forecasting Journey | [End-to-End Forecasting User Journey](https://docs.cloud.google.com/bigquery/docs/e2e-journey-forecast) |
| `TimesFM` Foundation Models | [TimesFM Model Overview](https://docs.cloud.google.com/bigquery/docs/timesfm-model) |
| Univariate `TimesFM` Tutorial | [Forecast Time Series with TimesFM](https://docs.cloud.google.com/bigquery/docs/timesfm-time-series-forecasting-tutorial) |
| `TimesFM` Anomaly Tutorial | [Detect Time-Series Anomalies with TimesFM](https://docs.cloud.google.com/bigquery/docs/timesfm-anomaly-detection-tutorial) |
| `AI.FORECAST` Syntax | [The `AI.FORECAST` Function](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-ai-forecast) |
| `AI.EVALUATE` Syntax | [The `AI.EVALUATE` Function](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-ai-evaluate) |
| `AI.DETECT_ANOMALIES` Syntax | [The `AI.DETECT_ANOMALIES` Function](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-ai-detect-anomalies) |
| Anomaly Detection Overview | [Introduction to Anomaly Detection in BigQuery ML](https://docs.cloud.google.com/bigquery/docs/anomaly-detection-overview) |
