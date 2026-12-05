# Cheatsheet 04: BQML, Zero-Shot `TabFM 1.1`, XAI & `TimesFM 3.0` Decision Guide

> **Navigation:** [Cheatsheets Index](./README.md) | [Workshop README](../README.md) | [Instructor Guide](../INSTRUCTOR_GUIDE.md) | [Architecture 04](../architectures/04_bqml_transform_and_tabfm_adr.md) | [Architecture 05](../architectures/05_timesfm3_multivariate_and_arima_adr.md) | [References](../references/README.md)

## 1. Tabular Modeling Decision Matrix: Classical BQML vs. Zero-Shot `TabFM 1.1`

Start with **Classical BQML** (`04.1`–`04.2`) whenever you exceed `TabFM 1.1`'s hard row/column caps, require persistent registered artifacts with low-latency online serving, or need full feature-level Shapley explanations. Use **Zero-Shot `TabFM 1.1`** (`04.3`, Preview) for rapid single-forward-pass baselines on clean tabular cohorts under `80,000` rows.

```mermaid
flowchart LR
    T["Structured Tabular Prediction Task"] --> C1{"Rows <= 80k · Cols <= 128 · Classes <= 10?"}
    C1 -->|"No"| Classic["Classical BQML: BOOSTED_TREE · DNN · AUTOML"]
    C1 -->|"Yes"| C2{"Need Rapid Zero-Shot Baseline Without Training?"}
    C2 -->|"Yes"| TabFM["AI.PREDICT with TabFM 1.1 · Preview"]
    C2 -->|"No"| Classic
    TabFM --> Eval["Benchmark vs. BOOSTED_TREE with AI.EVALUATE / ML.EVALUATE"]
```

| Model Family | SQL Entrypoint | Launch Stage | Hard Bounds / Capacity | When to Choose |
| :--- | :--- | :---: | :--- | :--- |
| **Linear & Logistic Regression (`GLM`)** | `CREATE MODEL ... OPTIONS(model_type='LINEAR_REG' \| 'LOGISTIC_REG')` | GA | Scales to billions of rows | Fast calibrated linear baselines, interpretable weights (`ML.WEIGHTS`, `ML.ADVANCED_WEIGHTS`), regulated credit scorecards. |
| **Boosted Trees & Random Forest** | `model_type='BOOSTED_TREE_CLASSIFIER'` / `'BOOSTED_TREE_REGRESSOR'` / `'RANDOM_FOREST_*'` | GA | Scales to large warehouse tables; supports `NUM_TRIALS` HPT | Primary production GA workhorse for non-linear tabular classification/regression and GA fallback for `TabFM 1.1`. |
| **DNN & Wide-and-Deep** | `model_type='DNN_*'` / `'WIDE_AND_DEEP_*'` | GA | Large tables + high-cardinality sparse crosses | Deep interaction modeling over sparse categorical + dense numeric features. |
| **AutoML Tables** | `model_type='AUTOML_CLASSIFIER'` / `'AUTOML_REGRESSOR'` | GA | Automated architecture search (`BUDGET_HOURS`) | High-stakes benchmark sweeps when compute budget justifies automated ensembling. |
| **`TabFM 1.1` (Zero-Shot Foundation Model)** | `AI.PREDICT(TABLE train, TABLE test, label_col => 'y', n_ensembles => 4)` & `AI.EVALUATE(...)` | Preview | **`<= 128` feature cols**, **`<= 80,000` training rows**, **`<= 10` classes**, **`1 <= n_ensembles <= 32`** (default `4`) | Single-pass zero-shot tabular classification/regression with zero training job or HPT tuning. |
| **Unsupervised & Recommenders** | `KMEANS`, `PCA`, `AUTOENCODER`, `MATRIX_FACTORIZATION` | GA | Explicit or implicit feedback (`feedback_type='IMPLICIT'`) | Customer segmentation (`ML.CENTROIDS`), dimensionality reduction (`ML.PRINCIPAL_COMPONENTS`), anomaly reconstruction loss (`ML.RECONSTRUCTION_LOSS`), top-N recommendations (`ML.RECOMMEND`). |
| **Imported External Models** | `model_type='ONNX'` / `'TENSORFLOW'` / `'TFLITE'` / `'XGBOOST'` | GA | Loaded from GCS `model_path` | Run Scikit-Learn / PyTorch (`ONNX`), ResNet/MobileNet (`TF`), or custom XGBoost models inside BigQuery slots. |

## 2. Leakage-Free `TRANSFORM(...)` Preprocessing Rules

Never fit scalers, imputers, or bucketizers on the combined dataset before splitting. Embed every preprocessing function inside `CREATE MODEL ... TRANSFORM(...)` so `ML.PREDICT` and `ML.EVALUATE` replay identical training-fold statistics automatically.

```sql
CREATE OR REPLACE MODEL `${PROJECT_ID}.${BQ_DATASET}.demo_credit_xgb`
TRANSFORM(
  ML.STANDARD_SCALER(annual_income) OVER() AS income_z,
  ML.QUANTILE_BUCKETIZE(credit_utilization, 10) OVER() AS util_decile,
  ML.IMPUTER(debt_to_income, 'median') OVER() AS dti_clean,
  ML.ONE_HOT_ENCODER(employment_status, 'none', 10, 0) OVER() AS emp_oh,
  default_label
)
OPTIONS (
  model_type = 'BOOSTED_TREE_CLASSIFIER',
  input_label_cols = ['default_label'],
  auto_class_weights = TRUE,
  enable_global_explain = TRUE,
  max_iterations = 50
) AS
SELECT annual_income, credit_utilization, debt_to_income, employment_status, default_label
FROM `${PROJECT_ID}.${BQ_DATASET}.fintech_credit_applications`
WHERE split_bucket = 'TRAIN';
```

- Inspect training data distributions first with `ML.DESCRIBE_DATA` and `ML.FEATURE_INFO`.
- Export reusable preprocessing artifacts separately via `model_type = 'TRANSFORM_ONLY'` + `ML.TRANSFORM` (`Module 08.1`).

## 3. Explainability, Key Drivers & Causal Inference Signatures (Empirically Verified)

| Function | Exact Verified Signature & Key Argument Lock | Purpose |
| :--- | :--- | :--- |
| **`ML.EXPLAIN_PREDICT`** | `ML.EXPLAIN_PREDICT(MODEL m, TABLE t, STRUCT(3 AS top_k_features))` | Per-row local feature attributions (TreeSHAP / Integrated Gradients / Sampled Shapley). |
| **`ML.GLOBAL_EXPLAIN`** | `ML.GLOBAL_EXPLAIN(MODEL m)` (requires `enable_global_explain = TRUE`) | Dataset-wide feature attribution ranking for governance audits. |
| **`AI.KEY_DRIVERS`** | `AI.KEY_DRIVERS(TABLE t, metric_col => '...', dimension_cols => ['...'], interest_label_col => '...' [, min_apriori_support => 0.05] [, top_k => 10])` | Zero-DDL segment driver discovery — **verified argument is `interest_label_col`** (NOT `is_test_col`). |
| **`CONTRIBUTION_ANALYSIS`** | `CREATE MODEL ... OPTIONS(model_type='CONTRIBUTION_ANALYSIS', contribution_metric='SUM(rev)', dimension_id_cols=[...], is_test_col='is_test')` + `ML.GET_INSIGHTS(MODEL m)` | Multi-dimensional summable or sum-ratio metric change attribution across test vs. control cohorts. |
| **`AI.CAUSAL_EFFECT`** *(Preview)* | `AI.CAUSAL_EFFECT(TABLE t, data_col => '...', timestamp_col => '...', intervention_timestamp => TIMESTAMP '...' [, id_cols => [...]] [, confidence_level => 0.95] [, output_time_series => TRUE])` | Counterfactual causal impact estimation — **verified argument is `intervention_timestamp`** (NOT `intervention_start_time`). |

## 4. Time-Series Forecasting & Anomaly Detection Matrix (`Module 05`)

| Method | Launch Stage | Univariate / Multivariate | Key Arguments & Structural Rules | Best Fit |
| :--- | :---: | :--- | :--- | :--- |
| **`AI.FORECAST` (`TimesFM 2.5`)** | Preview | Univariate (single or multi-series via `id_cols`) | `model => 'TimesFM 2.5'`, `data_col => '...'`, `timestamp_col => '...'`, `horizon => 14`, `confidence_level => 0.95`. | Instant zero-shot demand/load baselines with zero model training. |
| **`AI.FORECAST` (`TimesFM 3.0`)** | Preview | **Multivariate** (`target_cols` + past/future covariates) | `model => 'TimesFM 3.0'`, `timestamp_col => '...'`, `target_cols => ['a', 'b']`, `past_covariate_cols => [...]`, `future_covariate_cols => [...]`, `id_cols => [...]`, `horizon => 14`. **Single unified input table:** future horizon rows must populate timestamps and `future_covariate_cols` while setting `target_cols` and `past_covariate_cols` to `NULL`. | Energy grid load, retail demand with known promotions/weather, and multi-target correlated series. |
| **`AI.DETECT_ANOMALIES`** | Preview | Zero-shot univariate time-series anomalies | `AI.DETECT_ANOMALIES(TABLE history, TABLE target, data_col => '...', timestamp_col => '...', anomaly_prob_threshold => 0.95)`. | Zero-DDL spike and drop alerting on telemetry streams. |
| **`ARIMA_PLUS` & `ARIMA_PLUS_XREG`** | GA | Parametric univariate & exogenous regressors | `CREATE MODEL ... OPTIONS(model_type='ARIMA_PLUS_XREG', time_series_timestamp_col='...', time_series_data_col='...', holiday_region='US', hierarchical_time_series_cols=[...])` + `ML.FORECAST` / `ML.ARIMA_EVALUATE` / `ML.EXPLAIN_FORECAST`. | Production GA forecasting requiring holiday calendars, hierarchical reconciliation, explainable trend/seasonal components, and GA fallback for `TimesFM`. |
| **`ML.DETECT_CHANGE_POINTS`** | GA | Structural break detection | **Verified signature:** `ML.DETECT_CHANGE_POINTS(TABLE t, data_col => '...', timestamp_col => '...' [, id_cols => [...]])` (uses `data_col` & `timestamp_col`, NOT `time_series_timestamp_col`). | Detecting persistent regime shifts alongside `ML.TREND` and `ML.SEASONALITY`. |

### Copy-Pasteable `TimesFM 3.0` Multivariate Forecast Pattern

```sql
SELECT
  event_ts,
  grid_load_mw.value AS load_forecast,
  grid_load_mw.prediction_interval_lower_bound AS load_lower,
  grid_load_mw.prediction_interval_upper_bound AS load_upper,
  spot_price_usd.value AS price_forecast
FROM AI.FORECAST(
  TABLE `${PROJECT_ID}.${BQ_DATASET}.energy_iot_unified_horizon`,
  model => 'TimesFM 3.0',
  timestamp_col => 'event_ts',
  target_cols => ['grid_load_mw', 'spot_price_usd'],
  past_covariate_cols => ['transformer_temp_c'],
  future_covariate_cols => ['is_holiday', 'forecast_ambient_c'],
  id_cols => ['substation_id'],
  horizon => 14,
  confidence_level => 0.90
);
```

## 5. Official Documentation References

- [BigQuery ML Introduction](https://docs.cloud.google.com/bigquery/docs/bqml-introduction)
- [`TRANSFORM` Clause Preprocessing](https://docs.cloud.google.com/bigquery/docs/bigqueryml-transform)
- [`TabFM` Foundation Model Overview](https://docs.cloud.google.com/bigquery/docs/tabfm-model)
- [`AI.PREDICT` Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-ai-predict)
- [`AI.KEY_DRIVERS` Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-ai-key-drivers)
- [`AI.CAUSAL_EFFECT` Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-causal-effect)
- [`TimesFM` Model Overview](https://docs.cloud.google.com/bigquery/docs/timesfm-model)
- [`AI.FORECAST` Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-ai-forecast)
- [`ML.DETECT_CHANGE_POINTS` Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-detect-change-points)
- [Explainable AI Overview](https://docs.cloud.google.com/bigquery/docs/xai-overview)
