# Lesson 04.1: BQML Foundations, `ML.DESCRIBE_DATA` & Leakage-Free `TRANSFORM` Pipelines

> **Module:** [`04_bigquery_ml_and_foundation_models`](../README.md) | **Vertical:** FinTech Credit Underwriting (`bq_ai_workshop.fintech_credit_applications`) | **Launch Stage:** GA | **Billing Guardrail:** `maximum_bytes_billed >= 50 MiB` (`52,428,800` B)

**Navigation:** [Module 04 Overview](../README.md) · [Next: Lesson 04.2 →](../04.2_tree_ensembles_dnn_automl_and_hpt/README.md) · [Lecture 04](../../lectures/04_bigquery_ml_and_tabfm_foundation_models.md) · [ADR 04](../../architectures/04_bqml_transform_and_tabfm_adr.md) · [Cheatsheet 04](../../cheatsheets/04_bqml_tabfm_and_timesfm3_decision_guide.md)

## 💡 Why This Matters

Credit underwriting models fail in production far more often from **feature pipeline bugs** than from algorithm choice. When an analyst computes z-scores, medians, or quantile bins in a staging view across the entire applicant table before calling `CREATE MODEL`, two silent defects immediately corrupt the model:

1. **Train-Test Statistical Leakage:** Holdout applicants shift training means, standard deviations, and quantile edges, inflating offline ROC-AUC while hiding generalization error.
2. **Training-Serving Skew:** Batch scoring jobs and online microservices have to re-implement identical scaling arithmetic in separate codebases. As applicant income distributions drift over time, recomputing batch means on live serving data silently shifts every feature coordinate.

BigQuery ML eliminates both defects at the SQL layer by profiling input schemas upfront with `ML.DESCRIBE_DATA` and compiling stateful preprocessing directly into the saved model artifact via `CREATE MODEL ... TRANSFORM(...)`—replaying frozen training-fold moments automatically during `ML.EVALUATE`, `ML.PREDICT`, `ML.TRANSFORM`, and Vertex AI `EXPORT MODEL`.

## 🎯 Learning Objectives

By completing Lesson `04.1`, you will be able to:

1. Profile training tables before modeling with `ML.DESCRIBE_DATA`, `ML.CORRELATION`, and `ML.FEATURE_INFO` to catch missingness, skew, zero-inflation, and collinearity.
2. Build leakage-free inline `TRANSFORM(...)` pipelines combining analytic preprocessors (`ML.IMPUTER`, `ML.STANDARD_SCALER`, `ML.MIN_MAX_SCALER`, `ML.MAX_ABS_SCALER`, `ML.ROBUST_SCALER`, `ML.QUANTILE_BUCKETIZE`, `ML.ONE_HOT_ENCODER`, `ML.MULTI_HOT_ENCODER`, `ML.LABEL_ENCODER`, `ML.BAG_OF_WORDS`, `ML.TF_IDF`) and `TRANSFORM`-supported scalar transforms (`ML.BUCKETIZE`, `ML.HASH_BUCKETIZE`, `ML.FEATURE_CROSS`, `ML.POLYNOMIAL_EXPAND`, `ML.NGRAMS`), alongside standalone `SELECT` vector utilities (`ML.LP_NORM`, `ML.NORMALIZER`).
3. Train regulated Generalized Linear Models (`LOGISTIC_REG` for credit default classification and `LINEAR_REG` for approved loan sizing) and audit coefficient standard errors and p-values via `ML.WEIGHTS` and `ML.ADVANCED_WEIGHTS`.
4. Package reusable feature preprocessing independently using `CREATE MODEL ... OPTIONS (model_type = 'TRANSFORM_ONLY')` and `ML.TRANSFORM`.

## 🧠 Intuition First

### Why Inline `TRANSFORM(...) OVER ()` Eliminates Serving Skew

- **What it does:** Fits scaling moments $(\mu_{\text{train}}, \sigma_{\text{train}})$, robust median/IQR statistics, imputation constants, and categorical vocabularies strictly on the `CREATE MODEL` training query and serializes them into the model binary.
- **Why you care:** External views recalculate statistics over each new serving batch. When a seasonal promotion shifts incoming applicant income upward, external batch scaling re-centers higher incomes back to zero, masking credit risk drift.
- **Knob to turn:** Place every stateful preprocessor inside `TRANSFORM(...)` with an empty `OVER ()` window, and isolate training rows (`CAST(SUBSTR(application_id, 5) AS INT64) <= 96`) before `CREATE MODEL` ever sees the data.
- **Operational Formula:**
  $$z_{\text{serve}} = \frac{x_{\text{serve}} - \mu_{\text{train}}}{\sigma_{\text{train}}}, \qquad r_{\text{serve}} = \frac{x_{\text{serve}} - \text{median}_{\text{train}}}{\text{IQR}_{\text{train}}}$$
- **Python Intuition:**
  ```python
  import numpy as np

  train_dti = np.array([0.14, 0.22, 0.31, 0.41, 0.19])
  serve_dti = np.array([0.38, 0.44])
  z_serve = (serve_dti - train_dti.mean()) / train_dti.std(ddof=0)  # Frozen train moments
  ```

### Log-Odds & Statistical Significance in `LOGISTIC_REG` (`ML.ADVANCED_WEIGHTS`)

- **What it does:** Models binary default probability as a calibrated logistic function of transformed features and computes Fisher-information standard errors and Wald p-values when `calculate_p_values = TRUE`, `category_encoding_method = 'DUMMY_ENCODING'`, and `l1_reg = 0`.
- **Why you care:** Credit risk governance committees require proof that each underwriting factor (`debt_to_income`, `credit_score`, `delinquencies_2y`) has an economically intuitive sign and statistical significance before approving a scorecard.
- **Knob to turn:** Toggle `l2_reg` for regularized production baselines vs. `calculate_p_values = TRUE` with `l1_reg = 0` and `l2_reg = 0` for inferential audit tables via `ML.ADVANCED_WEIGHTS`.
- **Operational Formula:**
  $$\hat{p}(y = 1 \mid \mathbf{x}) = \sigma(\beta_0 + \mathbf{w}^\top \mathbf{x}) = \frac{1}{1 + e^{-(\beta_0 + \mathbf{w}^\top \mathbf{x})}}$$
- **Python Intuition:**
  ```python
  import numpy as np

  logit = -1.2 + 3.8 * 0.42 - 0.008 * 610  # Higher DTI increases log-odds; higher score lowers it
  p_default = 1.0 / (1.0 + np.exp(-logit))
  ```
- **Go deeper:** [Math for AI Concept Index](../../../../learning/00-math-for-ai/concept_index.md) · [Calculus for Learning (`00/02`)](../../../../learning/00-math-for-ai/02_calculus_for_learning.ipynb) · [Distributions, Outliers & Transformations (`01/02`)](../../../../learning/01-exploratory-data-analysis/02_distributions_outliers_and_transformations.ipynb) · [Relationships, Correlation & Leakage (`01/04`)](../../../../learning/01-exploratory-data-analysis/04_relationships_correlation_and_leakage.ipynb) · [Linear & Logistic Regression from Scratch (`02/02`)](../../../../learning/02-supervised-learning/02_linear_and_logistic_regression_from_scratch.ipynb) · [Scale on GCP BigQuery ML (`02/07`)](../../../../learning/02-supervised-learning/07_scale_on_gcp_bigquery_ml.ipynb)

### Worked Example: FinTech Credit Cohort Split Integrity

`bq_ai_workshop.fintech_credit_applications` holds `120` synthetic credit applications (`APP-00001` through `APP-00120`). Because `loan_purpose` cycles with `MOD(seq, 5)`, splitting on `MOD(seq, 5) = 0` would quarantine every `debt_consolidation` loan into the test set. Instead, a sequential `80 / 20` split (`seq <= 96` vs. `seq > 96`) preserves all five loan purposes, all four US regions, and an exact `12.5%` default rate across both `TRAIN` (`12 / 96`) and `TEST` (`3 / 24`).

## 🏗️ Architecture & Pipeline Flow

```mermaid
flowchart LR
    Raw["fintech_credit_applications - 120 rows"]
    Prof["1. Pre-Flight Profiling: ML.DESCRIBE_DATA, ML.CORRELATION, ML.LP_NORM, ML.NORMALIZER"]
    Split["2. Leakage-Free Split: seq <= 96 TRAIN vs seq > 96 TEST"]
    Tr["3. Inline TRANSFORM Clause: Imputer, Scalers, Bucketizers, Encoders, NGRAMS, TF_IDF"]
    Glm["4. GLM Training: LOGISTIC_REG and LINEAR_REG plus TRANSFORM_ONLY"]
    Audit["5. Audit and Serve: ML.TRAINING_INFO, ML.ADVANCED_WEIGHTS, ML.EVALUATE, ML.PREDICT"]

    Raw --> Prof --> Split --> Tr --> Glm --> Audit
```

### Analytic (`OVER ()`) vs. Scalar Preprocessing Reference

| Category | Analytic Functions (Require `OVER ()` Inside `TRANSFORM`) | Scalar Row-Wise Functions (No `OVER ()`) |
| :--- | :--- | :--- |
| **Imputation & Scaling** | `ML.IMPUTER`, `ML.STANDARD_SCALER`, `ML.MIN_MAX_SCALER`, `ML.MAX_ABS_SCALER`, `ML.ROBUST_SCALER` | `ML.NORMALIZER`, `ML.LP_NORM` *(standalone `SELECT` only — not supported inside `TRANSFORM`)* |
| **Binning & Encoding** | `ML.QUANTILE_BUCKETIZE`, `ML.ONE_HOT_ENCODER`, `ML.MULTI_HOT_ENCODER`, `ML.LABEL_ENCODER` | `ML.BUCKETIZE`, `ML.HASH_BUCKETIZE` *(supported in `TRANSFORM` & `SELECT`)* |
| **Interactions & Text** | `ML.BAG_OF_WORDS`, `ML.TF_IDF` | `ML.FEATURE_CROSS`, `ML.POLYNOMIAL_EXPAND`, `ML.NGRAMS` *(supported in `TRANSFORM` & `SELECT`)* |

### Annotated Reference SQL: Leakage-Free GLM with `ML.ADVANCED_WEIGHTS`

```sql
CREATE OR REPLACE MODEL `${PROJECT_ID}.${BQ_DATASET}.demo_credit_logistic_glm`
TRANSFORM(
  ML.STANDARD_SCALER(debt_to_income) OVER () AS dti_zscore,
  ML.STANDARD_SCALER(CAST(credit_score AS FLOAT64)) OVER () AS score_zscore,
  ML.ROBUST_SCALER(annual_income_usd) OVER () AS income_robust,
  ML.MIN_MAX_SCALER(CAST(delinquencies_2y AS FLOAT64)) OVER () AS delinq_minmax,
  loan_purpose,
  region,
  default_flag
)
OPTIONS (
  model_type = 'LOGISTIC_REG',
  input_label_cols = ['default_flag'],
  data_split_method = 'NO_SPLIT',
  category_encoding_method = 'DUMMY_ENCODING',
  calculate_p_values = TRUE,
  l1_reg = 0,
  l2_reg = 0,
  max_iterations = 20
) AS
SELECT debt_to_income, credit_score, annual_income_usd, delinquencies_2y,
       loan_purpose, region, default_flag
FROM `${PROJECT_ID}.${BQ_DATASET}.fintech_credit_applications`
WHERE CAST(SUBSTR(application_id, 5) AS INT64) <= 96;
```

- **Why `TRANSFORM_ONLY` complements inline `TRANSFORM`:** When five downstream models share an identical 20-column feature contract, materialize preprocessing once via `model_type = 'TRANSFORM_ONLY'` and apply `ML.TRANSFORM` across training and serving pipelines while retaining audit parity.
- **Why `l1_reg = 0` and `l2_reg = 0` appear here:** Unpenalized maximum likelihood estimation is required for unbiased Fisher-information standard errors and Wald p-values in `ML.ADVANCED_WEIGHTS`. For production scoring with collinear features, train a sibling regularized model with `l2_reg > 0`.

## 💥 Break-It & Production Guardrails

1. **Invalid `model_type = 'LOGISTIC_REGRESSION'` Typo:** BigQuery ML expects `'LOGISTIC_REG'` and `'LINEAR_REG'`; passing `'LOGISTIC_REGRESSION'` fails live dry-run with `400 BadRequest`.
2. **Omitting `OVER ()` on Analytic Preprocessors:** Calling `ML.STANDARD_SCALER(debt_to_income)` or `ML.BAG_OF_WORDS(tokens)` without `OVER ()` fails GoogleSQL compilation because corpus-level moments require window aggregation.
3. **`ML.ADVANCED_WEIGHTS` Option Lock:** Querying `ML.ADVANCED_WEIGHTS` on a model trained without `calculate_p_values = TRUE`, `category_encoding_method = 'DUMMY_ENCODING'`, and `l1_reg = 0` raises an unsupported-model error.
4. **Small-Cohort Internal Split Starvation:** On compact `96`-row training cohorts with `12` positive defaults, set `data_split_method = 'NO_SPLIT'` when you have already carved out a dedicated `TEST` holdout so BigQuery does not reserve an internal split with too few positive labels.
5. **Pre-Split Leakage Trap:** Never fit `ML.STANDARD_SCALER` in a standalone view before filtering to `TRAIN`. Always verify SQL against `bq_ai_lab.sql_guard.validate_sql_guardrails()` and pass `max_bytes_billed=8_589_934_592` (`8 GiB`) on BQML training statements to give headroom above BigQuery ML's internal bytes-billed floor.
6. **`ML.LP_NORM` & `ML.NORMALIZER` Outside `TRANSFORM` (and `ML.MULTI_HOT_ENCODER` Arity):** BigQuery ML rejects `ML.LP_NORM` and `ML.NORMALIZER` inside `CREATE MODEL ... TRANSFORM(...)` (run them in standalone `SELECT` queries), and `ML.MULTI_HOT_ENCODER(array_expr, top_k, frequency_threshold) OVER ()` accepts at most 3 arguments—unlike `ML.ONE_HOT_ENCODER`, it has no `drop` string parameter.

## 📂 Lesson Files & Execution Runbook

| File | Role | Execution Mode |
| :--- | :--- | :--- |
| [`demo.ipynb`](./demo.ipynb) | Interactive 5-badge notebook with live BigQuery ML training, `ML.ADVANCED_WEIGHTS`, and compact `dpi=100` weight chart | Colab / Colab Enterprise / Workbench / BigQuery Studio / Local `uv` |
| [`demo.sql`](./demo.sql) | Full GoogleSQL script (`ML.DESCRIBE_DATA`, `TRANSFORM`, `LOGISTIC_REG`, `LINEAR_REG`, `TRANSFORM_ONLY`, `ML.ADVANCED_WEIGHTS`) | Validated by `tools/bq_dry_run.py` (`demo_` prefix) |
| [`demo.py`](./demo.py) | Live-first Python runner (`--print-plan`, `--sql-dry-run`, guarded live execution) | `workshops/bigquery-ai-ml-bigframes/.venv/bin/python demo.py` |
| [`exercise.sql`](./exercise.sql) & [`exercise.py`](./exercise.py) | Guided challenge: build a leakage-free `LINEAR_REG` loan-sizing model with `ML.ROBUST_SCALER` and `ML.ADVANCED_WEIGHTS` | `--print-plan` offline; live raises `NotImplementedError` until solved |
| [`solution.sql`](./solution.sql) & [`solution.py`](./solution.py) | Reference solution using isolated `solution_` model prefixes and post-execution metric assertions | `workshops/bigquery-ai-ml-bigframes/.venv/bin/python solution.py` |

```bash
# Offline rendered SQL & guardrail verification ($0)
workshops/bigquery-ai-ml-bigframes/.venv/bin/python \
  workshops/bigquery-ai-ml-bigframes/04_bigquery_ml_and_foundation_models/04.1_bqml_foundations_and_transform_pipelines/demo.py --print-plan

# Free live BigQuery dry-run byte & cost estimate ($0)
workshops/bigquery-ai-ml-bigframes/.venv/bin/python \
  workshops/bigquery-ai-ml-bigframes/04_bigquery_ml_and_foundation_models/04.1_bqml_foundations_and_transform_pipelines/demo.py --sql-dry-run

# Live BigQuery execution (guarded >= 50 MiB cap + ledger tracking)
workshops/bigquery-ai-ml-bigframes/.venv/bin/python \
  workshops/bigquery-ai-ml-bigframes/04_bigquery_ml_and_foundation_models/04.1_bqml_foundations_and_transform_pipelines/demo.py
```

## 📚 Official BigQuery Documentation References

| Documentation Guide / Reference | Focus Area |
| :--- | :--- |
| [BigQuery ML Introduction](https://docs.cloud.google.com/bigquery/docs/bqml-introduction) | Warehouse-native ML architecture and supported workflows |
| [BigQuery ML Model Overview](https://docs.cloud.google.com/bigquery/docs/model-overview) | Complete taxonomy of native, foundation, and imported models |
| [Create a Machine Learning Model Guide](https://docs.cloud.google.com/bigquery/docs/create-machine-learning-model) | SQL training lifecycle, splits, and option selection |
| [Create an ML Model in the Console](https://docs.cloud.google.com/bigquery/docs/create-machine-learning-model-console) | BigQuery Studio UI evaluation tabs and model inspection |
| [End-to-End BQML User Journey](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-e2e-journey) | Full SQL lifecycle from exploration through serving |
| [Feature Preprocessing Introduction](https://docs.cloud.google.com/bigquery/docs/transform-intro) | Automatic vs. manual feature engineering trade-offs |
| [Leakage-Free `TRANSFORM` Clause Guide](https://docs.cloud.google.com/bigquery/docs/bigqueryml-transform) | Embedding frozen preprocessing inside model binaries |
| [Linear Regression Tutorial](https://docs.cloud.google.com/bigquery/docs/linear-regression-tutorial) | End-to-end `LINEAR_REG` baseline walkthrough |
| [Logistic Regression Prediction Tutorial](https://docs.cloud.google.com/bigquery/docs/logistic-regression-prediction) | Binary classification training and scoring walkthrough |
| [Evaluation Overview](https://docs.cloud.google.com/bigquery/docs/evaluate-overview) | Choosing classification vs. regression evaluation metrics |
| [Inference Overview](https://docs.cloud.google.com/bigquery/docs/inference-overview) | Batch SQL scoring across native and transformed models |
| [`CREATE MODEL` General Syntax](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-create) | Core DDL grammar and `TRANSFORM(...)` clause placement |
| [`CREATE MODEL` for Generalized Linear Models](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-create-glm) | `LINEAR_REG`, `LOGISTIC_REG`, regularization, and `calculate_p_values` |
| [`CREATE MODEL` for `TRANSFORM_ONLY`](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-create-transform) | Standalone reusable preprocessing model DDL |
| [`ML.DESCRIBE_DATA`](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-describe-data) | Pre-training null, quantile, and top-k categorical profiling |
| [`ML.FEATURE_INFO`](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-feature) | Inspecting feature statistics recorded during training |
| [`ML.TRAINING_INFO`](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-train) | Auditing per-iteration loss curves and step sizes |
| [`ML.WEIGHTS`](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-weights) | Retrieving linear and logistic model coefficients |
| [`ML.ADVANCED_WEIGHTS`](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-advanced-weights) | Retrieving standard errors and p-values for GLM inference |
| [`ML.TRANSFORM`](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-transform) | Replaying saved `TRANSFORM` / `TRANSFORM_ONLY` graphs |
| [`ML.CORRELATION` / Distance Stats](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-correlation) | Feature correlation diagnostics for collinearity checks |
| [`ML.IMPUTER`](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-imputer) | Median, mean, and most-frequent imputation inside `TRANSFORM` |
| [`ML.STANDARD_SCALER`](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-standard-scaler) | Zero-mean, unit-variance scaling (`OVER ()`) |
| [`ML.MIN_MAX_SCALER`](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-min-max-scaler) | Bounded `[0, 1]` rescaling (`OVER ()`) |
| [`ML.MAX_ABS_SCALER`](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-max-abs-scaler) | Sparse-safe max-absolute scaling (`OVER ()`) |
| [`ML.ROBUST_SCALER`](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-robust-scaler) | Outlier-resistant median/IQR scaling (`OVER ()`) |
| [`ML.NORMALIZER`](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-normalizer) | Row-wise p-norm array normalization |
| [`ML.LP_NORM`](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-lp-norm) | Scalar Lp vector norm calculation |
| [`ML.ONE_HOT_ENCODER`](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-one-hot-encoder) | Frequency-bounded categorical one-hot encoding (`OVER ()`) |
| [`ML.MULTI_HOT_ENCODER`](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-multi-hot-encoder) | Multi-label `ARRAY<STRING>` encoding (`OVER ()`) |
| [`ML.LABEL_ENCODER`](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-label-encoder) | Dense integer categorical indexing (`OVER ()`) |
| [`ML.BUCKETIZE`](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-bucketize) | Explicit threshold boundary binning |
| [`ML.QUANTILE_BUCKETIZE`](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-quantile-bucketize) | Equal-frequency quantile binning (`OVER ()`) |
| [`ML.HASH_BUCKETIZE`](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-hash-bucketize) | Stateless hashing trick for high-cardinality keys |
| [`ML.NGRAMS`](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-ngrams) | Token n-gram array generation for text features |
| [`ML.BAG_OF_WORDS`](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-bag-of-words) | Corpus vocabulary term-frequency map (`OVER ()`) |
| [`ML.TF_IDF`](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-tf-idf) | Inverse document frequency weighting (`OVER ()`) |

## License

Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
Licensed under the Apache License, Version 2.0. See the repository [`LICENSE`](../../../../LICENSE) for details.
