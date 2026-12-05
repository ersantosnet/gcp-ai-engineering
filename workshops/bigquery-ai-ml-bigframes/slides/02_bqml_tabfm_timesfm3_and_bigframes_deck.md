---
marp: true
theme: default
paginate: true
---

# Deck 02 — Classical BQML, `TabFM 1.1`, `TimesFM 3.0` & BigFrames Python

**BigQuery AI, ML, Unstructured Data & BigFrames Mastery (`Modules 04–06`)**

- **Verticals Covered:** FinTech, Healthcare & Digital Media · Supply Chain & Energy IoT · Telecom & Urban Mobility
- **Runtime Stack:** BigQuery ML (GA) · `TabFM 1.1` & `TimesFM 2.5`/`3.0` (Preview) · `bigframes==2.54.0`
- **Author:** Eri Santos (`Apache-2.0`)
- **Companions:** [Instructor Guide](../INSTRUCTOR_GUIDE.md) · [Cheatsheet 04](../cheatsheets/04_bqml_tabfm_and_timesfm3_decision_guide.md) · [Cheatsheet 05](../cheatsheets/05_bigframes_bbq_and_blob_accessor_reference.md)

---

## Slide 2 — Classical BQML Foundations & Leakage-Free `TRANSFORM` (`04.1`)

- **Why Classical BQML First?** Before trying zero-shot foundation models, establish calibrated, auditable baselines that scale to billions of rows and persist cleanly in Model Registry.
- **Leakage-Free `TRANSFORM(...)`:** Fitting `ML.STANDARD_SCALER`, `ML.QUANTILE_BUCKETIZE`, `ML.IMPUTER`, or `ML.ONE_HOT_ENCODER` inside `CREATE MODEL ... TRANSFORM(...)` guarantees `ML.PREDICT` replays exact training-fold statistics:
  ```sql
  CREATE OR REPLACE MODEL `${PROJECT_ID}.${BQ_DATASET}.demo_credit_lr`
  TRANSFORM(
    ML.STANDARD_SCALER(annual_income) OVER() AS inc_z,
    ML.IMPUTER(debt_to_income, 'median') OVER() AS dti_clean,
    default_label
  )
  OPTIONS (model_type = 'LOGISTIC_REG', input_label_cols = ['default_label']) AS
  SELECT * FROM `${PROJECT_ID}.${BQ_DATASET}.fintech_credit_applications` WHERE split_bucket = 'TRAIN';
  ```
- Inspect distributions before training via `ML.DESCRIBE_DATA` and `ML.FEATURE_INFO`.

---

## Slide 3 — Tree Ensembles, DNNs, AutoML & Hyperparameter Tuning (`04.2`)

| BQML Model Family | Best Production Use Case | Key Tuning Knobs |
| :--- | :--- | :--- |
| **`BOOSTED_TREE_*`** | Tabular FinTech credit risk & Healthcare readmissions (primary GA baseline) | `max_tree_depth`, `learn_rate`, `subsample`, `l1_reg`, `l2_reg` |
| **`RANDOM_FOREST_*`** | High-variance bagged ensembles with low tuning sensitivity | `num_parallel_tree`, `subsample`, `colsample_bytree` |
| **`DNN_*` / `WIDE_AND_DEEP_*`** | High-cardinality categorical crosses + dense numeric features | `hidden_units`, `dropout`, `batch_size`, `optimizer` |
| **`AUTOML_*`** | Automated architecture + feature search when compute budget allows | `budget_hours`, `optimization_objective` |

- **Managed HPT:** Add `num_trials = 8`, `hparam_tuning_algorithm = 'VIZIER_DEFAULT'`, and `HPARAM_RANGE(...)` directly inside `OPTIONS(...)`, then audit trials via `ML.TRIAL_INFO`.
- **Go deeper:** [Calculus for learning (`00/02`)](../../../learning/00-math-for-ai/02_calculus_for_learning.ipynb)

---

## Slide 4 — Zero-Shot Tabular Foundation Model: `TabFM 1.1` (`04.3`)

- **What It Does:** Generates tabular classification or regression predictions in a single forward pass (`AI.PREDICT(TABLE train, TABLE test, label_col => 'y', n_ensembles => 4)` / `AI.EVALUATE(...)`) — zero training job, zero hyperparameter grid search.
- **Hard Capacity Caps (Enforced by `bq_ai_lab.sql_guard`):**
  - Maximum **`128` feature columns**
  - Maximum **`80,000` sampled training rows**
  - Maximum **`10` target classes** (classification)
  - **`1 <= n_ensembles <= 32`** (default `4`)
- **Benchmarking Discipline (`04.3`):** Always evaluate `TabFM 1.1` against `BOOSTED_TREE_CLASSIFIER` on the identical held-out split (`AUC-ROC`, log-loss, and latency). If Preview allowlisting is unavailable, `BOOSTED_TREE_CLASSIFIER` is the automatic GA fallback.

---

## Slide 5 — Explainable AI, `AI.KEY_DRIVERS` & `AI.CAUSAL_EFFECT` (`04.4`)

| Analytical Question | BigQuery Function | Empirically Verified Argument Lock |
| :--- | :--- | :--- |
| Why did row `i` score high risk? | `ML.EXPLAIN_PREDICT` + `ML.GLOBAL_EXPLAIN` | Set `enable_global_explain = TRUE` on `CREATE MODEL` |
| Which segments drove a KPI shift? | **`AI.KEY_DRIVERS`** | **`interest_label_col => '...'`** (NOT `is_test_col`) |
| Exact summable/ratio metric attribution? | `CONTRIBUTION_ANALYSIS` + `ML.GET_INSIGHTS` | `contribution_metric`, `dimension_id_cols`, `is_test_col` |
| Did a campaign or policy cause the lift? | **`AI.CAUSAL_EFFECT`** *(Preview)* | **`intervention_timestamp => TIMESTAMP '...'`** (NOT `intervention_start_time`) |

```sql
SELECT *
FROM AI.KEY_DRIVERS(
  TABLE `${PROJECT_ID}.${BQ_DATASET}.healthcare_readmissions`,
  metric_col => 'readmission_cost_usd',
  dimension_cols => ['department', 'age_band', 'discharge_type'],
  interest_label_col => 'is_post_policy_cohort'
);
```

---

## Slide 6 — Unsupervised ML, Recommenders & External Model Import (`04.5`)

- **Unsupervised Clustering & Anomaly Scoring:**
  - `KMEANS` (`ML.CENTROIDS`, `ML.PREDICT`) for customer/segment discovery.
  - `PCA` (`ML.PRINCIPAL_COMPONENTS`, `ML.PRINCIPAL_COMPONENT_INFO`) for variance compression.
  - `AUTOENCODER` (`ML.RECONSTRUCTION_LOSS`) for non-linear tabular anomaly detection.
- **Collaborative Filtering (`MATRIX_FACTORIZATION`):**
  - Supports explicit ratings (`media_user_ratings`) and implicit feedback (`feedback_type = 'IMPLICIT'`), scored via `ML.RECOMMEND`.
- **Bring Your Own Model (`ONNX` / `TENSORFLOW` / `TFLITE` / `XGBOOST`):**
  - Import Scikit-Learn or PyTorch models exported to GCS as `ONNX`, or pre-trained `ResNet`/`MobileNet` TensorFlow models, and score petabyte warehouse tables using BigQuery slots (`ML.PREDICT`).

---

## Slide 7 — Zero-Shot Time Series: `TimesFM 2.5` & `AI.DETECT_ANOMALIES` (`05.1`)

- **Instant Forecasting Without `CREATE MODEL`:**
  ```sql
  SELECT forecast_timestamp, forecast_value, confidence_level
  FROM AI.FORECAST(
    TABLE `${PROJECT_ID}.${BQ_DATASET}.energy_iot_grid_telemetry`,
    model => 'TimesFM 2.5',
    data_col => 'grid_load_mw',
    timestamp_col => 'event_ts',
    id_cols => ['substation_id'],
    horizon => 14,
    confidence_level => 0.95
  );
  ```
- **Zero-Shot Anomaly Detection (`AI.DETECT_ANOMALIES`):** Compares incoming telemetry against historical baseline distributions without training per-sensor models.
- **Chronological Evaluation (`AI.EVALUATE`):** Always split time series strictly by timestamp — never random row splits — to avoid future leakage.

---

## Slide 8 — Multivariate Forecasting with `TimesFM 3.0` (`05.2`)

```mermaid
flowchart LR
    Hist["Historical Rows: Targets + Past & Future Covariates"] --> Union["Single Unified Input Table"]
    Fut["Future Horizon Rows: NULL Targets & Past Covariates · Populated Future Covariates"] --> Union
    Union --> TF3["AI.FORECAST model TimesFM 3.0"]
    TF3 --> Out["Structured Per-Target Value + Prediction Intervals"]
```

- **Key Capabilities:** Forecasts multiple correlated targets (`target_cols => ['grid_load_mw', 'spot_price_usd']`) simultaneously across multiple substations (`id_cols`) while incorporating `past_covariate_cols` (e.g., transformer temperature) and known `future_covariate_cols` (e.g., holiday flag, weather forecast).
- **Single-Table Contract:** Construct future rows via `GENERATE_DATE_ARRAY` / `GENERATE_TIMESTAMP_ARRAY` with explicit `NULL` targets and past covariates.

---

## Slide 9 — Parametric `ARIMA_PLUS_XREG`, Hierarchical Series & Change Points (`05.3`, `05.4`)

- **Why Parametric `ARIMA_PLUS` / `ARIMA_PLUS_XREG` Remains Essential (GA):**
  - Built-in holiday calendars (`holiday_region = 'US'`), bottom-up hierarchical reconciliation (`hierarchical_time_series_cols`), and lower/upper forecast bounds (`forecast_limit_lower_bound`).
  - Automatic **GA fallback** whenever `TimesFM` Preview quotas or allowlists apply.
- **Component Decomposition & Structural Breaks (`05.4`):**
  - `ML.EXPLAIN_FORECAST`, `ML.TREND`, `ML.SEASONALITY`, `ML.HOLIDAY_INFO`, `ML.DETECT_ANOMALIES`.
  - **Empirically Verified `ML.DETECT_CHANGE_POINTS` Signature (GA):**
    ```sql
    SELECT *
    FROM ML.DETECT_CHANGE_POINTS(
      TABLE `${PROJECT_ID}.${BQ_DATASET}.energy_iot_grid_telemetry`,
      data_col => 'grid_load_mw',
      timestamp_col => 'event_ts',
      id_cols => ['substation_id']
    );
    ```
- **Go deeper:** [Statistics for evaluation (`00/04`)](../../../learning/00-math-for-ai/04_statistics_for_evaluation.ipynb)

---

## Slide 10 — BigQuery DataFrames (`bigframes==2.54.0`) Architecture (`06.1`)

- **Pushdown Compiler:** Translates Pandas & Scikit-Learn expressions into deferred BigQuery SQL graphs — zero local RAM blowups on terabyte tables.
- **Empirically Verified Session Setup (`bigframes==2.54.0`):**
  ```python
  from bigframes import BigQueryOptions  # Top-level bigframes (NOT bigframes.pandas!)
  import bigframes.pandas as bpd

  bpd.options.bigquery.project = "my-project-id"
  bpd.options.bigquery.location = "US"
  bpd.options.bigquery.ordering_mode = "partial"
  bpd.options.display.repr_mode = "deferred"
  ```
- **Golden Rule:** Inspect samples with `df.peek(5)` and inspect compiled SQL with `df.sql`; avoid `.to_pandas()` until rows are aggregated or bounded.
- **Go deeper:** [Vectorized vs. row-based processing (`00/07`)](../../../learning/00-math-for-ai/07_vectorized_vs_row_based_processing.ipynb)

---

## Slide 11 — `bbq` Pushdowns, UDFs, Visualizations, dbt & `bigframes.ml` (`06.2`, `06.3`)

- **Warehouse-Native Extensions (`06.2`):**
  - `bigframes.bigquery as bbq` exposes BigQuery-native array/struct/AI/ObjectRef pushdowns without dropping out of Python.
  - `@bpd.udf` creates managed persistent BigQuery Python UDFs; `@bpd.remote_function` bridges to Cloud Run when external network egress is needed.
  - Server-side `df.plot.hist()` / `df.plot.line()` computes aggregates inside BigQuery slots before rendering compact `dpi=100` Matplotlib charts; dbt Python models compile via `submission_method='bigframes'`.
- **Scikit-Learn Parity (`06.3`):**
  - Build leakage-free `bigframes.ml.pipeline.Pipeline` (`ColumnTransformer` + `StandardScaler` + `XGBClassifier`) compiled into BQML `TRANSFORM(...)`.
  - Persist directly to BigQuery Model Registry with `pipe.to_gbq(..., replace=True)` and reload via `bpd.read_gbq_model(...)`.

---

## Slide 12 — Multimodal Python Pipelines with `bbq.obj`, `bbq.ai` & `bigframes.ml.llm` (`06.4`)

| Verified `bigframes==2.54.0` API | Exposed Functions / Classes | Role in Telecom Tower Inspection (`06.4`) |
| :--- | :--- | :--- |
| **`bbq.obj`** | `make_ref`, `fetch_metadata`, `get_access_url` | Reference GCS PDFs (`telecom_tower_inspection_042.pdf`) & PNGs (`tower_antenna_inspection.png`) |
| **`bbq.ai`** | `generate`, `generate_bool/int/double/text/table`, `if_`, `classify`, `score`, `embed`, `generate_embedding`, `similarity`, `predict`, `forecast`, `evaluate` | Run managed BigQuery AI operators directly on BigFrames `Series` |
| **`bigframes.ml.llm`** | `GeminiTextGenerator`, `TextEmbeddingGenerator`, `MultimodalEmbeddingGenerator` | Batch multimodal LLM synthesis & image/text vector generation |

- **Migration Note:** In `bigframes==2.54.0`, `Series.blob` (`BlobAccessor`) is not publicly exposed on `bpd.Series` (`_BlobAccessor` is internal). Combine `bbq.obj` + `bbq.ai` + `MultimodalEmbeddingGenerator` with SQL `AI.PARSE_DOCUMENT` / `AI.CHUNK_DOCUMENT` / `ML.RESIZE_IMAGE`.
