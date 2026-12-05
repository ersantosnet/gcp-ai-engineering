# ADR 04: Leakage-Free BQML TRANSFORM Pipelines, Zero-Shot TabFM 1.1, XAI, and Causal Analytics

**Status:** Accepted
**Module Scope:** [`04_bigquery_ml_and_foundation_models`](../04_bigquery_ml_and_foundation_models/) (`04.1`–`04.5`) — FinTech, Healthcare, and Digital Media
**Navigation:** [Architectures Hub](./README.md) | [Blueprint 00](./00_gold_standard_workshop_blueprint.md) | [Lecture 04](../lectures/04_bigquery_ml_and_tabfm_foundation_models.md) | [Cheatsheet 04](../cheatsheets/04_bqml_tabfm_and_timesfm3_decision_guide.md)

## Context and Architectural Problem

Credit underwriting in FinTech, hospital readmission modeling in Healthcare, and media recommendation catalogs combine tabular features, rare positive classes, strict regulatory explainability requirements, and business-level causal attribution questions. Three recurring failure modes derail warehouse ML programs:

1. **Training-Serving Skew from External Preprocessing:** Computing scalers, quantile buckets, or TF-IDF vocabularies in ad-hoc staging tables outside `CREATE MODEL` forces serving queries to re-implement identical arithmetic, introducing subtle feature drift and pre-split statistical leakage.
2. **Premature Heavy Training vs. Exceeding Foundation Caps:** Teams either spend hours tuning `BOOSTED_TREE_CLASSIFIER` on cold-start cohorts of 5,000 rows where zero-shot `TabFM 1.1` provides an instant baseline, or conversely pass 200 columns and 15 classes into `TabFM 1.1` without respecting its `128`-column, `80,000`-row, and `10`-class bounds.
3. **Confusing Local Feature Attribution with Segment Drivers and Counterfactual Lift:** Predictive SHAP values (`ML.EXPLAIN_PREDICT`) explain why one applicant scored high risk, but they cannot isolate which multi-dimensional business segments drove a quarterly approval drop (`AI.KEY_DRIVERS` / `CONTRIBUTION_ANALYSIS`) or estimate the causal revenue lift of a fee waiver (`AI.CAUSAL_EFFECT`).

## Decision

Establish a clear progression from leakage-free classical BQML (`TRANSFORM(...)` + GLM/Tree/DNN/AutoML/HPT) to zero-shot `TabFM 1.1` benchmarking, three-tier explainability and causal analytics, and unsupervised/imported model inference:

1. **Mandatory Inline `TRANSFORM(...)` Clause:** Embed every stateful `OVER ()` feature transformation (`ML.STANDARD_SCALER`, `ML.ROBUST_SCALER`, `ML.MIN_MAX_SCALER`, `ML.IMPUTER`, `ML.ONE_HOT_ENCODER`, `ML.MULTI_HOT_ENCODER`, `ML.QUANTILE_BUCKETIZE`, `ML.TF_IDF`) alongside stateless row-level transforms (`ML.FEATURE_CROSS`, `ML.POLYNOMIAL_EXPAND`, and scalar feature-vector normalization helper `ML.LP_NORM`, which takes no `OVER ()` clause) inside `CREATE MODEL ... TRANSFORM(...)` so statistics fit strictly on training rows and replay identically during `ML.PREDICT`, `ML.EVALUATE`, `ML.EXPLAIN_PREDICT`, and `EXPORT MODEL` (`/transform`).
2. **Classical BQML First, Then Zero-Shot `TabFM 1.1` Benchmark:** Teach and baseline classical `LOGISTIC_REG`, `BOOSTED_TREE_CLASSIFIER`, `RANDOM_FOREST_CLASSIFIER`, `DNN_CLASSIFIER`, `WIDE_AND_DEEP_CLASSIFIER`, and `AUTOML_CLASSIFIER` with hyperparameter tuning (`NUM_TRIALS`, `ML.TRIAL_INFO`) before benchmarking **`TabFM 1.1`** (`AI.PREDICT` / `AI.EVALUATE`, Preview) on cold-start FinTech and clinical cohorts. Enforce `TabFM 1.1` hard limits in `bq_ai_lab.sql_guard`: `<= 128` feature columns, `<= 80,000` sampled training rows, `<= 10` target classes, and `n_ensembles` in `1..32` (default `4`), accounting for combined token and compute pricing.
3. **Three-Tier Explainability and Causal Stack:**
   - **Row- and Model-Level XAI:** `ML.EXPLAIN_PREDICT` (TreeSHAP / Integrated Gradients), `ML.GLOBAL_EXPLAIN`, `ML.FEATURE_IMPORTANCE`, and `ML.ADVANCED_WEIGHTS`.
   - **Segment Metric Attribution:** `AI.KEY_DRIVERS` (Preview, model-free, up to `12` dimensions with automatic Apriori pruning; uses `interest_label_col => '...'`, NOT `is_test_col`) for fast exploration, and `CONTRIBUTION_ANALYSIS` (`ML.GET_INSIGHTS`, supporting summable and `sum_ratio` metrics) for persisted auditable models.
   - **Counterfactual Causal Inference:** `AI.CAUSAL_EFFECT` (Preview, powered by an internal `ARIMA_PLUS` synthetic counterfactual; uses `intervention_timestamp => TIMESTAMP '...'`, NOT `intervention_start_time`) to quantify incremental treatment effect with confidence intervals.
4. **Unsupervised, Collaborative Filtering, and Imported Models:** Use `KMEANS`, `PCA`, `AUTOENCODER` (`ML.RECONSTRUCTION_LOSS`), and `MATRIX_FACTORIZATION` (`ML.RECOMMEND`, explicit and implicit feedback) in SQL, and import externally trained `ONNX` (PyTorch/Scikit-Learn), `TensorFlow`, `TFLite`, and `XGBoost` models directly into BigQuery for batch inference (`ML.PREDICT`).

## Tabular ML and Foundation Model Architecture

```mermaid
flowchart TB
    subgraph Data["1. Multi-Industry Training Cohorts"]
        D1["FinTech Credit Applications - Binary Default"]
        D2["Healthcare Readmissions - Clinical Risk"]
        D3["Digital Media Ratings - RecSys Matrix"]
    end

    subgraph Classical["2. Classical BQML with Inline TRANSFORM"]
        TR["CREATE MODEL TRANSFORM - Imputer, Scaler, Encoders, Feature Cross"]
        MOD["GLM, Boosted Tree XGBoost, Random Forest, DNN, Wide and Deep, AutoML"]
        HPT["Hyperparameter Tuning - NUM_TRIALS and ML.TRIAL_INFO"]
        UNS["Unsupervised and Imported - KMeans, PCA, Autoencoder, Matrix Factorization, ONNX"]
    end

    subgraph Foundation["3. Zero-Shot Tabular Foundation Model"]
        TFM["TabFM 1.1 via AI.PREDICT and AI.EVALUATE - <=128 cols, <=80k rows, <=10 classes"]
    end

    subgraph Explain["4. XAI, Key Drivers, and Causal Inference"]
        X1["ML.EXPLAIN_PREDICT and ML.GLOBAL_EXPLAIN"]
        X2["AI.KEY_DRIVERS interest_label_col vs CONTRIBUTION_ANALYSIS"]
        X3["AI.CAUSAL_EFFECT intervention_timestamp - ARIMA_PLUS Counterfactual"]
    end

    Data --> TR
    TR --> MOD
    MOD --> HPT
    Data --> UNS
    Data --> TFM
    MOD --> X1
    TFM --> X1
    Data --> X2
    Data --> X3
```

## Decision Matrix: Classical BQML vs. TabFM 1.1 vs. Imported Models

The table defines when to choose each tabular modeling tier on BigQuery.

| Criterion | `TabFM 1.1` (`AI.PREDICT`) | Classical BQML (`BOOSTED_TREE_*` / `DNN_*` / `GLM`) | `CONTRIBUTION_ANALYSIS` / `AI.KEY_DRIVERS` / `AI.CAUSAL_EFFECT` | Imported `ONNX` / `TensorFlow` / `XGBoost` |
| :--- | :--- | :--- | :--- | :--- |
| **Launch Stage** | Preview | GA | GA (`CONTRIBUTION_ANALYSIS`) / Preview (`AI.*`) | GA |
| **Training Overhead** | Zero training job (single in-context forward pass) | Minutes to hours depending on rows and `NUM_TRIALS` | Seconds (`AI.KEY_DRIVERS`) to minutes (`AI.CAUSAL_EFFECT`) | Trained externally on Vertex AI / Spark / local GPU |
| **Hard Capacity Limits** | `<= 128` cols, `<= 80,000` sampled training rows, `<= 10` classes, `1..32` ensemble | Millions to billions of rows, thousands of columns, arbitrary multiclass | `AI.KEY_DRIVERS`: `<= 12` dimensions; `AI.CAUSAL_EFFECT`: time-series intervention window | Model artifact size limits (`250 MB`–`1 GB` per format) |
| **Preprocessing Guarantee** | Automatic internal handling of missing values and types | Inline `TRANSFORM(...)` serialized inside model artifact | Operates on curated metric and dimension tables | Preprocessing must match upstream export or wrap via `TRANSFORM` |
| **Serving Path** | Batch SQL via `AI.PREDICT` | Batch `ML.PREDICT` + Vertex AI Registry + `EXPORT MODEL` | Analytical SQL insights tables | Batch `ML.PREDICT` inside BigQuery slots |
| **Optimal Use Case** | Cold-start baselines, rapid prototyping on compact tables (`< 80k` rows) | Production credit/fraud scoring at scale with strict SLA and Vertex serving | Executive KPI root-cause and marketing/pricing causal impact | Custom PyTorch/Scikit-Learn architectures needing warehouse batch scoring |

## Reference SQL Patterns (TRANSFORM, TabFM 1.1, Key Drivers, Causal Effect)

```sql
-- 1. Leakage-free Boosted Tree with inline TRANSFORM
CREATE OR REPLACE MODEL `my-project-id.bq_ai_workshop.credit_xgb_model`
TRANSFORM(
  ML.STANDARD_SCALER(debt_to_income) OVER () AS dti_scaled,
  ML.QUANTILE_BUCKETIZE(annual_income, 5) OVER () AS income_bucket,
  ML.ONE_HOT_ENCODER(home_ownership, 'none', 10, 0) OVER () AS home_ohe,
  default_flag
)
OPTIONS (
  model_type = 'BOOSTED_TREE_CLASSIFIER',
  input_label_cols = ['default_flag'],
  auto_class_weights = TRUE,
  enable_global_explain = TRUE,
  max_iterations = 30
) AS
SELECT debt_to_income, annual_income, home_ownership, default_flag
FROM `my-project-id.bq_ai_workshop.fintech_credit_applications`
WHERE split = 'TRAIN';

-- 2. Zero-shot TabFM 1.1 benchmark (positional train first, test second; <= 128 cols, <= 80,000 rows, <= 10 classes)
SELECT *
FROM AI.EVALUATE(
  (SELECT debt_to_income, annual_income, home_ownership, default_flag
   FROM `my-project-id.bq_ai_workshop.fintech_credit_applications`
   WHERE split = 'TRAIN'),
  (SELECT debt_to_income, annual_income, home_ownership, default_flag
   FROM `my-project-id.bq_ai_workshop.fintech_credit_applications`
   WHERE split = 'TEST'),
  label_col => 'default_flag',
  n_ensembles => 4
);

-- 3. Empirically verified AI.KEY_DRIVERS (uses interest_label_col)
SELECT *
FROM AI.KEY_DRIVERS(
  TABLE `my-project-id.bq_ai_workshop.fintech_approval_segments`,
  metric_col => 'approved_volume_usd',
  dimension_cols => ['region', 'channel', 'credit_tier'],
  interest_label_col => 'is_test_period',
  top_k => 10
);

-- 4. Empirically verified AI.CAUSAL_EFFECT (uses intervention_timestamp)
SELECT *
FROM AI.CAUSAL_EFFECT(
  TABLE `my-project-id.bq_ai_workshop.fintech_campaign_daily`,
  data_col => 'daily_funded_usd',
  timestamp_col => 'event_ts',
  intervention_timestamp => TIMESTAMP '2026-10-15 00:00:00 UTC',
  confidence_level => 0.95,
  output_time_series => TRUE
);
```

## Anti-Patterns and Remediation

1. **Anti-Pattern — Passing `is_test_col` to `AI.KEY_DRIVERS` or `intervention_start_time` to `AI.CAUSAL_EFFECT`:** Both fail live BigQuery dry-run signature checks. Always use `interest_label_col` for `AI.KEY_DRIVERS` and `intervention_timestamp` for `AI.CAUSAL_EFFECT`.
2. **Anti-Pattern — Using `TabFM 1.1` on Wide High-Row Production Scoring Tables:** Passing `> 128` columns or expecting `> 80,000` training rows to be read without sampling triggers cap violations or degraded precision. Switch to `BOOSTED_TREE_*` or `AUTOML_*` once cohorts exceed `TabFM 1.1` caps or require online Vertex endpoints.
3. **Anti-Pattern — Scaling Features in a Pre-Split View Before `CREATE MODEL`:** Leaks validation means and quantiles into training splits. Always place `ML.STANDARD_SCALER(...) OVER ()` inside the model's `TRANSFORM(...)` clause so BigQuery scopes statistics strictly to the training split.

## Module 04 Lesson Alignment

| Lesson Directory | Architectural Responsibility |
| :--- | :--- |
| `04.1_bqml_foundations_and_transform_pipelines` | `ML.DESCRIBE_DATA`, `CREATE MODEL`, inline `TRANSFORM(...)` scalers/encoders/text/crosses, GLM, `ML.ADVANCED_WEIGHTS` |
| `04.2_tree_ensembles_dnn_automl_and_hpt` | `BOOSTED_TREE_*`, `RANDOM_FOREST_*`, `DNN_*`, `WIDE_AND_DEEP_*`, `AUTOML_*`, HPT (`ML.TRIAL_INFO`), `ML.ROC_CURVE`, `ML.CONFUSION_MATRIX` |
| `04.3_zero_shot_tabfm_and_supervised_benchmarks` | Zero-shot `TabFM 1.1` (`AI.PREDICT`, `AI.EVALUATE`, `128`/`80k`/`10`/`1..32` caps) benchmarked head-to-head against `BOOSTED_TREE_CLASSIFIER` |
| `04.4_xai_key_drivers_contribution_and_causal_effect` | `ML.EXPLAIN_PREDICT`, `ML.GLOBAL_EXPLAIN`, `AI.KEY_DRIVERS` (`interest_label_col`) vs. `CONTRIBUTION_ANALYSIS`, `AI.CAUSAL_EFFECT` (`intervention_timestamp`) |
| `04.5_unsupervised_recsys_and_model_import` | `KMEANS`, `PCA`, `AUTOENCODER`, `MATRIX_FACTORIZATION` (`ML.RECOMMEND`), and `ONNX`/`TensorFlow`/`TFLite`/`XGBoost` model import |

## Official Documentation References

- [BigQuery ML Introduction](https://docs.cloud.google.com/bigquery/docs/bqml-introduction)
- [Feature Preprocessing with TRANSFORM](https://docs.cloud.google.com/bigquery/docs/bigqueryml-transform)
- [TabFM 1.1 Tabular Foundation Model](https://docs.cloud.google.com/bigquery/docs/tabfm-model)
- [AI.PREDICT Syntax](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-ai-predict)
- [AI.EVALUATE Syntax](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-ai-evaluate)
- [Hyperparameter Tuning Overview](https://docs.cloud.google.com/bigquery/docs/hyperparameter-tuning-tutorial)
- [Explainable AI Overview](https://docs.cloud.google.com/bigquery/docs/xai-overview)
- [AI.KEY_DRIVERS Syntax](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-ai-key-drivers)
- [Contribution Analysis Overview](https://docs.cloud.google.com/bigquery/docs/contribution-analysis)
- [AI.CAUSAL_EFFECT Syntax](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-causal-effect)
- [Matrix Factorization Tutorial](https://docs.cloud.google.com/bigquery/docs/bigqueryml-mf-explicit-tutorial)
- [ONNX Model Import in BigQuery ML](https://docs.cloud.google.com/bigquery/docs/making-predictions-with-pytorch-models-in-onnx-format)
