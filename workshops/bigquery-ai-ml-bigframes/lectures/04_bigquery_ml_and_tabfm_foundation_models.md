# Lecture 04: BigQuery ML, Leakage-Free TRANSFORM Pipelines, TabFM 1.1, XAI, and Causal Analytics

**Module Alignment:** [`04_bigquery_ml_and_foundation_models`](../04_bigquery_ml_and_foundation_models/) (Lessons `04.1` through `04.5`)
**Industry Vertical:** FinTech Credit Underwriting, Healthcare Readmissions, and Digital Media Recommendations
**Runtime Contract:** Google Cloud BigQuery (`US`), Classical BQML (`GA`), `TabFM 1.1` (`AI.PREDICT`/`AI.EVALUATE`, Preview), `AI.KEY_DRIVERS` & `AI.CAUSAL_EFFECT` (Preview), ONNX/TensorFlow/XGBoost Import (`GA`)
**Companion Navigation:** [Lectures Hub](./README.md) · [ADR 04](../architectures/04_bqml_transform_and_tabfm_adr.md) · [Cheatsheet 04](../cheatsheets/04_bqml_tabfm_and_timesfm3_decision_guide.md) · [Setup Compass](../00_setup_and_bigquery_ai_compass.ipynb)

## Engineering Problem

Financial underwriting, clinical readmission risk prediction, and streaming media recommendations operate on heterogeneous tabular cohorts with missing values, skewed numerical ratios, high-cardinality categoricals, and strict regulatory audit mandates. Teams building warehouse ML pipelines run into four persistent failure modes:

1. **Pre-Split Leakage and Serving Skew:** Scaling `debt_to_income` or computing quantile bins in a SQL view before calling `CREATE MODEL` leaks validation-split statistics into training rows and forces downstream batch/online serving pipelines to duplicate preprocessing logic by hand.
2. **Slow Cold-Start Prototyping vs. Unbounded Foundation Usage:** Tuning `BOOSTED_TREE_CLASSIFIER` across 20 hyperparameter trials slows down initial feasibility studies on compact 10,000-row clinical cohorts where zero-shot **`TabFM 1.1`** produces an instant benchmark. Conversely, sending 200 columns or 500,000 rows blindly into `TabFM 1.1` violates its `128`-column, `80,000`-row, and `10`-class bounds.
3. **Explainability Blind Spots:** Regulators ask three distinct questions that require three different algorithms: "Why was applicant A declined?" (`ML.EXPLAIN_PREDICT`), "Which regional segments drove last month's 8% drop in approvals?" (`AI.KEY_DRIVERS` / `CONTRIBUTION_ANALYSIS`), and "Did the October fee waiver causally increase funded volume?" (`AI.CAUSAL_EFFECT`).
4. **Siloed External Models:** PyTorch and Scikit-Learn models trained in Python notebooks sit stranded on GCS buckets until imported natively into BigQuery via `ONNX`, `TensorFlow`, `TFLite`, or `XGBoost` model import for zero-egress batch scoring.

BigQuery ML resolves all four problems in one SQL surface—starting with classical `TRANSFORM(...)` supervised models (`04.1`–`04.2`), benchmarking zero-shot `TabFM 1.1` (`04.3`), delivering three-tier XAI and causal attribution (`04.4`), and uniting unsupervised clustering, collaborative filtering, and imported models (`04.5`).

## Core Mental Model

Think of Module `04` as a **four-pillar warehouse modeling engine** where every stateful feature transform compiles directly into the saved model artifact (`TRANSFORM(...)`), and where classical parametric/tree models coexist cleanly alongside zero-shot tabular foundation inference (`TabFM 1.1`) and causal counterfactuals (`AI.CAUSAL_EFFECT`).

```mermaid
flowchart TB
    subgraph Cohorts["Multi-Industry Warehouse Cohorts"]
        C1["FinTech Credit Applications - Binary Risk"]
        C2["Healthcare Readmissions - Clinical Cohort"]
        C3["Digital Media User Ratings - RecSys"]
    end

    subgraph Pillar1["1. Classical BQML with Inline TRANSFORM"]
        T1["ML.DESCRIBE_DATA plus Inline TRANSFORM Scalers, Encoders, Crosses, TF_IDF"]
        M1["GLM, Boosted Tree XGBoost, Random Forest, DNN, Wide and Deep, AutoML, HPT"]
    end

    subgraph Pillar2["2. Zero-Shot Tabular Foundation Model"]
        TFM["TabFM 1.1 via AI.PREDICT and AI.EVALUATE - <=128 cols, <=80k rows, <=10 classes"]
    end

    subgraph Pillar3["3. Three-Tier XAI and Causal Inference"]
        X1["Local and Global XAI - ML.EXPLAIN_PREDICT, ML.GLOBAL_EXPLAIN"]
        X2["Segment Attribution - AI.KEY_DRIVERS interest_label_col vs CONTRIBUTION_ANALYSIS"]
        X3["Counterfactual Impact - AI.CAUSAL_EFFECT intervention_timestamp"]
    end

    subgraph Pillar4["4. Unsupervised, RecSys, and Model Import"]
        U1["KMeans, PCA, Autoencoder, Matrix Factorization ML.RECOMMEND, ONNX/TF Import"]
    end

    Cohorts --> T1
    T1 --> M1
    Cohorts --> TFM
    M1 --> X1
    TFM --> X1
    Cohorts --> X2
    Cohorts --> X3
    Cohorts --> U1
```

## Intuition First

Three mathematical intuitions govern leakage-free preprocessing, cost-sensitive classification thresholds, and causal counterfactual attribution.

### Inline `TRANSFORM(...)` vs. External View Scaling

- **What it does:** Fits scaling parameters $(\mu_{\text{train}}, \sigma_{\text{train}})$, quantile bin edges, and one-hot dictionaries strictly inside `CREATE MODEL ... TRANSFORM(...)` on the training partition and freezes them into the model binary.
- **Why you care:** External views recalculate $\mu$ and $\sigma$ on every serving batch, which shifts feature coordinates whenever incoming applicant volume changes—silently degrading calibration. Inline `TRANSFORM` guarantees byte-identical feature math during `ML.PREDICT`, `ML.EVALUATE`, `ML.EXPLAIN_PREDICT`, and `EXPORT MODEL` (`/transform`).
- **Knob to turn:** Wrap every `ML.STANDARD_SCALER`, `ML.ROBUST_SCALER`, `ML.IMPUTER`, `ML.QUANTILE_BUCKETIZE`, `ML.ONE_HOT_ENCODER`, `ML.FEATURE_CROSS`, and `ML.TF_IDF` inside `TRANSFORM(...) OVER ()`.
- **Formula:**
  $$z_{\text{serve}} = \frac{x_{\text{serve}} - \mu_{\text{train}}}{\sigma_{\text{train}}}$$
- **Python intuition:**
  ```python
  import numpy as np
  mu_tr, sd_tr = train_dti.mean(), train_dti.std(ddof=0)
  z_test = (test_dti - mu_tr) / sd_tr  # NEVER recompute mean/std on test_dti!
  ```
- **Go deeper:** [Calculus for learning (`00/02`)](../../../learning/00-math-for-ai/02_calculus_for_learning.ipynb) · [Generalization, CV, and model selection (`02/05`)](../../../learning/02-supervised-learning/05_generalization_cv_and_model_selection.ipynb) · [Scale on GCP BigQuery ML (`02/07`)](../../../learning/02-supervised-learning/07_scale_on_gcp_bigquery_ml.ipynb)

### Cost-Sensitive Classification Thresholding (`ML.ROC_CURVE` & `ML.CONFUSION_MATRIX`)

- **What it does:** Translates predicted default probability $\hat{p}$ into a binary approve/decline decision using threshold $\tau$ chosen to minimize expected credit loss rather than defaulting blindly to $\tau = 0.50$.
- **Why you care:** On a FinTech loan portfolio where a false negative (approving a default) costs `USD 8,000` and a false positive (declining a good borrower) loses `USD 1,200` in interest margin, the Bayes-optimal threshold is far lower than `0.50`.
- **Knob to turn:** Inspect `ML.ROC_CURVE` across thresholds and pass the optimal `threshold` into `ML.CONFUSION_MATRIX` and `ML.EVALUATE`.
- **Formula:**
  $$\tau^{*} = \frac{C_{\text{FP}}}{C_{\text{FP}} + C_{\text{FN}}}$$
- **Python intuition:**
  ```python
  c_fp, c_fn = 1_200.0, 8_000.0
  tau_star = c_fp / (c_fp + c_fn)  # 0.1304 -> flag default above 13.0% risk
  ```
- **Go deeper:** [Metrics, thresholds, and calibration (`02/04`)](../../../learning/02-supervised-learning/04_metrics_thresholds_and_calibration.ipynb) · [Trees, forests, and boosting (`02/03`)](../../../learning/02-supervised-learning/03_trees_forests_and_boosting.ipynb)

### Worked Example: Benchmarking `TabFM 1.1` vs. `BOOSTED_TREE_CLASSIFIER` on a FinTech Cohort

Consider a FinTech credit cohort with `18` feature columns, `2` classes (`default_flag`), and `12,000` training rows evaluated on a `3,000`-row chronological holdout split.

| Metric / Constraint | `TabFM 1.1` (`AI.PREDICT` / `AI.EVALUATE`) | `BOOSTED_TREE_CLASSIFIER` (`HPT`, `10` trials) |
| :--- | :---: | :---: |
| **Within `TabFM 1.1` Caps?** (`<=128` cols, `<=80,000` rows, `<=10` classes) | Yes (`18` cols, `12,000` rows, `2` classes) | Unlimited scale |
| **Time to First Holdout ROC-AUC** | `~20 seconds` (zero-shot, `n_ensembles => 4`) | `~4–6 minutes` (`CREATE MODEL` + `10` HPT trials) |
| **Holdout ROC-AUC (illustrative benchmark pattern)** | Competitive cold-start baseline without feature engineering | Matches or surpasses once domain crosses and `HPT` finish; supports Vertex online serving |
| **Decision Rule** | Use for rapid zero-shot baselines and compact tables (`<= 80k` rows) | Promote for production credit pipelines needing `EXPORT MODEL`, online endpoints, and GA SLA |

```python
# Verify TabFM 1.1 capacity contract before invoking AI.PREDICT
cols, train_rows, classes, ensemble = 18, 12_000, 2, 4
tabfm_valid = (cols <= 128) and (train_rows <= 80_000) and (classes <= 10) and (1 <= ensemble <= 32)
assert tabfm_valid
```

## BigQuery Engine Internals

### Classical BQML Preprocessing, Algorithms, and HPT (`GA`)

1. **Exploratory Profiling (`ML.DESCRIBE_DATA`):** Computes null counts, min/max, mean, standard deviation, and top categorical frequencies directly in SQL before modeling.
2. **Supervised Model Zoo:**
   - **Linear / Generalized Linear:** `LINEAR_REG`, `LOGISTIC_REG`, `GLM` (inspect coefficient standard errors and p-values with `ML.ADVANCED_WEIGHTS`).
   - **Tree Ensembles:** `BOOSTED_TREE_CLASSIFIER`/`REGRESSOR` (XGBoost backend), `RANDOM_FOREST_CLASSIFIER`/`REGRESSOR`.
   - **Neural and Automated ML:** `DNN_CLASSIFIER`/`REGRESSOR`, `WIDE_AND_DEEP_CLASSIFIER`/`REGRESSOR`, `AUTOML_CLASSIFIER`/`REGRESSOR`.
   - **Hyperparameter Tuning (`HPT`):** Configure `NUM_TRIALS`, `HPARAM_TUNING_OBJECTIVES`, and search spaces (`HPARAM_RANGE`, `HPARAM_CANDIDATES`); audit every trial via `ML.TRIAL_INFO`.
3. **Unsupervised, RecSys, and External Model Import:**
   - **`KMEANS`** (`EUCLIDEAN` or `COSINE`, inspect `ML.CENTROIDS`), **`PCA`** (`ML.PRINCIPAL_COMPONENTS`, `ML.PRINCIPAL_COMPONENT_INFO`), **`AUTOENCODER`** (`ML.RECONSTRUCTION_LOSS` for tabular novelty detection), and **`MATRIX_FACTORIZATION`** (`ML.RECOMMEND` for explicit ratings or implicit watch counts).
   - **Imported Models:** `CREATE MODEL ... OPTIONS (model_type = 'ONNX' | 'TENSORFLOW' | 'TENSORFLOW_LITE' | 'XGBOOST', model_path = 'gs://...')` executes imported PyTorch/Scikit-Learn/TensorFlow graphs directly inside BigQuery slots via `ML.PREDICT`.

### Zero-Shot `TabFM 1.1` Foundation Model (Preview)

`TabFM 1.1` performs in-context tabular learning in a single forward pass via `AI.PREDICT` and `AI.EVALUATE` without creating or storing a trained model object. Enforce its hard platform caps (`bq_ai_lab.sql_guard` validates these automatically):

- Up to **`128` feature columns**
- Up to **`80,000` sampled training rows**
- Up to **`10` target classes** (classification) or continuous regression
- Configurable **`n_ensembles` from `1` to `32`** (default `4`), trading latency and compute+token pricing for lower prediction variance
- Positional table/subquery signature with training data first and prediction/evaluation data second: `AI.PREDICT(TABLE train, TABLE test, label_col => 'default_flag', n_ensembles => 4)`

### Three-Tier Explainability, Key Drivers, and Causal Effect

1. **Row and Model XAI (`GA`):** `ML.EXPLAIN_PREDICT` computes Shapley / Integrated Gradients feature attributions per applicant; `ML.GLOBAL_EXPLAIN` aggregates mean absolute attribution across the portfolio; `ML.FEATURE_IMPORTANCE` reports tree split gain and coverage.
2. **Segment Attribution (`AI.KEY_DRIVERS` vs. `CONTRIBUTION_ANALYSIS`):**
   - **`AI.KEY_DRIVERS` (Preview):** Model-free SQL function identifying top multi-dimensional segment drivers over summable metrics (up to `12` dimensions with automatic Apriori pruning). Empirically verified signature uses **`interest_label_col => '...'`** (NOT `is_test_col`).
   - **`CONTRIBUTION_ANALYSIS` (`GA`):** Persisted BQML model supporting summable, ratio (`sum_ratio`), and categorical metrics inspected via `ML.GET_INSIGHTS`.
3. **Counterfactual Impact (`AI.CAUSAL_EFFECT`, Preview):** Estimates the incremental causal lift of a time-stamped intervention (marketing launch, fee waiver, policy shift) by fitting an internal `ARIMA_PLUS` counterfactual model to the pre-intervention baseline. Empirically verified signature uses **`intervention_timestamp => TIMESTAMP '...'`** (NOT `intervention_start_time`).

## Production Reference Architecture

```mermaid
sequenceDiagram
    autonumber
    participant DS as "FinTech ML Engineer"
    participant BQ as "BigQuery ML Engine - US"
    participant TabFM as "TabFM 1.1 In-Context Inference"
    participant Audit as "Risk Committee Audit Tables"

    DS->>BQ: "Run ML.DESCRIBE_DATA on fintech_credit_applications"
    DS->>TabFM: "Benchmark AI.EVALUATE(train_query, test_query, label_col => 'default_flag')"
    TabFM-->>DS: "Zero-shot baseline ROC-AUC and F1 in seconds"
    DS->>BQ: "CREATE MODEL BOOSTED_TREE_CLASSIFIER with inline TRANSFORM and HPT"
    BQ-->>DS: "Fitted model + ML.TRIAL_INFO + ML.ROC_CURVE optimal threshold"
    DS->>BQ: "Run ML.EXPLAIN_PREDICT, AI.KEY_DRIVERS, and AI.CAUSAL_EFFECT"
    BQ-->>Audit: "Row-level SHAP, segment drivers, and counterfactual lift"
```

## Annotated Code Walkthrough

```sql
-- 1. Classical BQML Boosted Tree with leakage-free inline TRANSFORM and global XAI
CREATE OR REPLACE MODEL `my-project-id.bq_ai_workshop.credit_default_xgb`
TRANSFORM(
  ML.IMPUTER(annual_income, 'median') OVER () AS income_clean,
  ML.STANDARD_SCALER(debt_to_income) OVER () AS dti_z,
  ML.QUANTILE_BUCKETIZE(credit_history_months, 5) OVER () AS tenure_bucket,
  ML.ONE_HOT_ENCODER(home_ownership, 'none', 10, 0) OVER () AS home_ohe,
  ML.FEATURE_CROSS(STRUCT(loan_purpose, employment_band)) AS purpose_x_emp,
  default_flag
)
OPTIONS (
  model_type = 'BOOSTED_TREE_CLASSIFIER',
  input_label_cols = ['default_flag'],
  auto_class_weights = TRUE,
  enable_global_explain = TRUE,
  num_trials = 6,
  hparam_tuning_objectives = ['ROC_AUC'],
  learn_rate = HPARAM_RANGE(0.05, 0.25),
  max_tree_depth = HPARAM_CANDIDATES([4, 6])
) AS
SELECT
  annual_income,
  debt_to_income,
  credit_history_months,
  home_ownership,
  loan_purpose,
  employment_band,
  default_flag
FROM `my-project-id.bq_ai_workshop.fintech_credit_applications`
WHERE split = 'TRAIN';

-- 2a. Zero-shot TabFM 1.1 prediction (positional train first, test second, n_ensembles => 4)
SELECT *
FROM AI.PREDICT(
  (
    SELECT annual_income, debt_to_income, credit_history_months, home_ownership,
           loan_purpose, employment_band, default_flag
    FROM `my-project-id.bq_ai_workshop.fintech_credit_applications`
    WHERE split = 'TRAIN'
  ),
  (
    SELECT annual_income, debt_to_income, credit_history_months, home_ownership,
           loan_purpose, employment_band
    FROM `my-project-id.bq_ai_workshop.fintech_credit_applications`
    WHERE split = 'TEST'
  ),
  label_col => 'default_flag',
  n_ensembles => 4
)
LIMIT 10;

-- 2b. Zero-shot TabFM 1.1 evaluation on the exact same train/test cohort
SELECT *
FROM AI.EVALUATE(
  (
    SELECT annual_income, debt_to_income, credit_history_months, home_ownership,
           loan_purpose, employment_band, default_flag
    FROM `my-project-id.bq_ai_workshop.fintech_credit_applications`
    WHERE split = 'TRAIN'
  ),
  (
    SELECT annual_income, debt_to_income, credit_history_months, home_ownership,
           loan_purpose, employment_band, default_flag
    FROM `my-project-id.bq_ai_workshop.fintech_credit_applications`
    WHERE split = 'TEST'
  ),
  label_col => 'default_flag',
  n_ensembles => 4
);

-- 3. Row-level explanations on holdout applicants
SELECT *
FROM ML.EXPLAIN_PREDICT(
  MODEL `my-project-id.bq_ai_workshop.credit_default_xgb`,
  (SELECT * FROM `my-project-id.bq_ai_workshop.fintech_credit_applications` WHERE split = 'TEST' LIMIT 25),
  STRUCT(3 AS top_k_features)
);

-- 4. Segment driver attribution with verified interest_label_col argument
SELECT *
FROM AI.KEY_DRIVERS(
  TABLE `my-project-id.bq_ai_workshop.fintech_approval_segments`,
  metric_col => 'funded_amount_usd',
  dimension_cols => ['region', 'acquisition_channel', 'credit_tier'],
  interest_label_col => 'is_test_period',
  top_k => 10
);

-- 5. Counterfactual intervention lift with verified intervention_timestamp argument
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

### Why Every Line Matters

- **`TRANSFORM(...) OVER ()`:** Locks imputation medians, scaling moments, and bucket boundaries strictly to `WHERE split = 'TRAIN'` so `TEST` rows never influence preprocessing parameters.
- **`enable_global_explain = TRUE`:** Unlocks both row-level `ML.EXPLAIN_PREDICT` and portfolio-level `ML.GLOBAL_EXPLAIN` without retraining.
- **Identical Split for `TabFM 1.1` vs. `BOOSTED_TREE_CLASSIFIER`:** Ensures an apples-to-apples ROC-AUC and F1 comparison across zero-shot foundation inference and tuned gradient boosting.
- **Verified `interest_label_col` and `intervention_timestamp` Names:** Prevent live BigQuery dry-run signature rejections on `AI.KEY_DRIVERS` and `AI.CAUSAL_EFFECT`.

## Break-It Forensics

| Lesson | Failure Mode | Symptom / Error Signature | Root Cause | Production Remediation |
| :--- | :--- | :--- | :--- | :--- |
| **`04.1`** | Scaling columns in a pre-split view outside `TRANSFORM` | Inflated validation AUC followed by calibration drift in serving | Validation rows contaminated training mean/std; serving view recomputes moments | Move all scalers, imputers, and encoders inside `CREATE MODEL ... TRANSFORM(...)` |
| **`04.3`** | Passing `150` feature columns or `12` target classes into `TabFM 1.1` | `sql_guard` violation or Preview API rejection | Exceeds `TabFM 1.1` hard limits (`128` cols, `80,000` rows, `10` classes, `1..32` ensemble) | Prune features below `128` or switch to `BOOSTED_TREE_CLASSIFIER` / `AUTOML_CLASSIFIER` |
| **`04.4`** | Passing `is_test_col => '...'` to `AI.KEY_DRIVERS` | `Named argument is_test_col not found in signature for call to function AI.KEY_DRIVERS` | Verified parameter name is `interest_label_col` | Replace `is_test_col` with `interest_label_col` |
| **`04.4`** | Passing `intervention_start_time => ...` to `AI.CAUSAL_EFFECT` | `Named argument intervention_start_time not found in signature for call to function AI.CAUSAL_EFFECT` | Verified parameter name is `intervention_timestamp` | Replace `intervention_start_time` with `intervention_timestamp` |
| **`04.5`** | Running `MATRIX_FACTORIZATION` without `feedback_type = 'IMPLICIT'` on view-count logs | Degenerate recommendations | Default `EXPLICIT` expects bounded rating scores, not binary/count implicit events | Set `feedback_type = 'IMPLICIT'` and tune `wals_alpha` for click/stream telemetry |

## Decision Matrix

| Scenario | Recommended Model / Operator | Rationale |
| :--- | :--- | :--- |
| Cold-start tabular baseline (`<= 128` cols, `<= 80k` rows, `<= 10` classes) | `TabFM 1.1` (`AI.PREDICT` / `AI.EVALUATE`) | Zero training job; instant benchmark without feature engineering |
| High-scale regulated credit/clinical scoring (`> 80k` rows, online serving) | `BOOSTED_TREE_CLASSIFIER` + `TRANSFORM` + `HPT` | GA SLA, inline preprocessing export (`/transform`), Vertex AI Registry integration |
| Explainable regulatory linear scorecard with p-values | `LOGISTIC_REG` / `GLM` + `ML.ADVANCED_WEIGHTS` | Direct odds ratios, standard errors, and confidence intervals |
| Executive KPI drop root-cause across `<= 12` dimensions | `AI.KEY_DRIVERS` (ad-hoc) or `CONTRIBUTION_ANALYSIS` (ratio/persisted) | Automated Apriori pruning isolates top unexpected segment contributors |
| Incremental lift of a fee waiver or product launch | `AI.CAUSAL_EFFECT` | Fits internal `ARIMA_PLUS` synthetic counterfactual with 95% intervals |
| Existing PyTorch / Scikit-Learn model needing warehouse batch inference | `CREATE MODEL ... OPTIONS (model_type = 'ONNX')` | Zero egress; runs imported model directly in BigQuery slots |

## Lesson Implementation Map

| Lesson Directory | Core Primitives | Datasets Used | Verification Invariants |
| :--- | :--- | :--- | :--- |
| `04.1_bqml_foundations_and_transform_pipelines` | `ML.DESCRIBE_DATA`, `CREATE MODEL`, `TRANSFORM(...)`, GLM, `ML.ADVANCED_WEIGHTS` | `fintech_credit_applications` | Zero pre-split scaling leakage; `TRANSFORM` embedded in model |
| `04.2_tree_ensembles_dnn_automl_and_hpt` | `BOOSTED_TREE_*`, `RANDOM_FOREST_*`, `DNN_*`, `WIDE_AND_DEEP_*`, `AUTOML_*`, `ML.TRIAL_INFO`, `ML.ROC_CURVE`, `ML.CONFUSION_MATRIX` | `fintech_credit_applications`, `healthcare_readmissions` | HPT trial audit verified; cost-sensitive threshold applied |
| `04.3_zero_shot_tabfm_and_supervised_benchmarks` | `TabFM 1.1` (`AI.PREDICT`, `AI.EVALUATE`) vs. `BOOSTED_TREE_CLASSIFIER` | `fintech_credit_applications`, `healthcare_readmissions` | `128`/`80k`/`10`/`1..32` caps verified; GA fallback documented |
| `04.4_xai_key_drivers_contribution_and_causal_effect` | `ML.EXPLAIN_PREDICT`, `ML.GLOBAL_EXPLAIN`, `AI.KEY_DRIVERS`, `CONTRIBUTION_ANALYSIS`, `AI.CAUSAL_EFFECT` | FinTech approvals + daily campaign series | Verified `interest_label_col` and `intervention_timestamp` signatures |
| `04.5_unsupervised_recsys_and_model_import` | `KMEANS`, `PCA`, `AUTOENCODER` (`ML.RECONSTRUCTION_LOSS`), `MATRIX_FACTORIZATION` (`ML.RECOMMEND`), `ONNX`/`TF`/`TFLite`/`XGBoost` import | `media_user_ratings`, image fixtures | Implicit vs. explicit RecSys + ONNX batch scoring verified |

## Self-Check Review Questions

1. **TabFM Capacity Boundary:** A healthcare hospital network wants to score a readmission table containing `95` columns, `45,000` training patients, and `14` discharge diagnosis classes using `TabFM 1.1`. Which hard constraint fails, and what are two valid remediations?
2. **Preprocessing Consistency:** Why does `EXPORT MODEL` include a `/transform` subdirectory when a BigQuery ML model is created with an inline `TRANSFORM(...)` clause, and how does that affect Vertex AI online serving?
3. **Choosing the Right Attribution Tool:** A VP asks whether launching instant ACH deposits on November 1 causally raised daily deposits across all customers. Should you run `ML.EXPLAIN_PREDICT`, `AI.KEY_DRIVERS`, or `AI.CAUSAL_EFFECT`?
4. **Threshold Optimization:** In fraud detection where a missed fraud case costs `USD 1,900` and a false alert review costs `USD 100`, compute the Bayes-optimal decision threshold $\tau^{*}$.

## Worked Review Solutions

1. **TabFM Capacity Boundary:** `95 <= 128` columns and `45,000 <= 80,000` rows pass, but `14` target classes exceeds `TabFM 1.1`'s **`10`-class hard limit**. Remediations: (a) collapse rare discharge codes into `<= 10` clinically meaningful groups, or (b) train a GA `BOOSTED_TREE_CLASSIFIER` or `DNN_CLASSIFIER` that supports arbitrary multiclass cardinality.
2. **Preprocessing Consistency:** BigQuery serializes the `TRANSFORM(...)` SQL expressions into a TensorFlow Serving preprocessing graph inside the exported `/transform` directory. Vertex AI Endpoints execute that identical preprocessing graph on raw JSON requests before scoring, eliminating training-serving skew.
3. **Choosing the Right Attribution Tool:** Use `AI.CAUSAL_EFFECT` with `intervention_timestamp => TIMESTAMP '2026-11-01 00:00:00 UTC'`. `ML.EXPLAIN_PREDICT` explains individual row predictions and `AI.KEY_DRIVERS` compares segment shares between two periods without constructing a time-series counterfactual; `AI.CAUSAL_EFFECT` fits an `ARIMA_PLUS` counterfactual to measure incremental causal lift with confidence intervals.
4. **Threshold Optimization:** $\tau^{*} = \frac{100}{100 + 1900} = \frac{100}{2000} = \mathbf{0.05}$ (`5%` fraud probability threshold).

## Official Documentation References

- [BigQuery ML Introduction](https://docs.cloud.google.com/bigquery/docs/bqml-introduction)
- [Feature Preprocessing with TRANSFORM](https://docs.cloud.google.com/bigquery/docs/bigqueryml-transform)
- [Boosted Tree Classifier Tutorial](https://docs.cloud.google.com/bigquery/docs/boosted-tree-classifier-tutorial)
- [Hyperparameter Tuning Tutorial](https://docs.cloud.google.com/bigquery/docs/hyperparameter-tuning-tutorial)
- [TabFM 1.1 Tabular Foundation Model](https://docs.cloud.google.com/bigquery/docs/tabfm-model)
- [AI.PREDICT Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-ai-predict)
- [AI.EVALUATE Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-ai-evaluate)
- [Explainable AI Overview](https://docs.cloud.google.com/bigquery/docs/xai-overview)
- [AI.KEY_DRIVERS Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-ai-key-drivers)
- [Contribution Analysis Overview](https://docs.cloud.google.com/bigquery/docs/contribution-analysis)
- [AI.CAUSAL_EFFECT Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-causal-effect)
- [Matrix Factorization Explicit Tutorial](https://docs.cloud.google.com/bigquery/docs/bigqueryml-mf-explicit-tutorial)
- [K-Means Clustering Tutorial](https://docs.cloud.google.com/bigquery/docs/kmeans-tutorial)
- [PyTorch ONNX Model Inference in BigQuery](https://docs.cloud.google.com/bigquery/docs/making-predictions-with-pytorch-models-in-onnx-format)
