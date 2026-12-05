# Lesson 04.2: Tree Ensembles, Deep Neural Networks, Wide-and-Deep, AutoML & Hyperparameter Tuning

> **Module:** [`04_bigquery_ml_and_foundation_models`](../README.md) | **Vertical:** FinTech Credit Underwriting & Healthcare Readmissions (`fintech_credit_applications`, `healthcare_readmissions`) | **Launch Stage:** GA | **Billing Guardrail:** `maximum_bytes_billed >= 50 MiB` (`52,428,800` B)

**Navigation:** [← Lesson 04.1](../04.1_bqml_foundations_and_transform_pipelines/README.md) · [Module 04 Overview](../README.md) · [Next: Lesson 04.3 →](../04.3_zero_shot_tabfm_and_supervised_benchmarks/README.md) · [Lecture 04](../../lectures/04_bigquery_ml_and_tabfm_foundation_models.md) · [ADR 04](../../architectures/04_bqml_transform_and_tabfm_adr.md)

## 💡 Why This Matters

Linear models (`LOGISTIC_REG`) establish a transparent baseline, but real credit risk and clinical readmission outcomes are intensely **non-linear**. A borrower with `debt_to_income = 0.42` behaves completely differently at `credit_score = 760` versus `credit_score = 605`, and a hospital patient with `prior_ed_visits_6m = 4` faces sharp threshold risk when `discharge_followup_scheduled = 0`.

Before reaching for zero-shot foundation models (`TabFM 1.1` in Lesson `04.3`), production ML engineers build strong **classical GA supervised models** directly inside BigQuery: gradient-boosted decision trees (`BOOSTED_TREE_CLASSIFIER`), bagged random forests (`RANDOM_FOREST_CLASSIFIER`), feed-forward neural networks (`DNN_CLASSIFIER`), Wide-and-Deep hybrids (`DNN_LINEAR_COMBINED_CLASSIFIER`), and Vertex-backed AutoML Tables (`AUTOML_CLASSIFIER`). Pairing these architectures with managed Vizier hyperparameter tuning (`NUM_TRIALS`, `ML.TRIAL_INFO`) and cost-sensitive decision thresholding (`ML.ROC_CURVE`, `ML.CONFUSION_MATRIX`) delivers auditable GA models ready for petabyte-scale batch scoring and Vertex AI online serving.

## 🎯 Learning Objectives

By completing Lesson `04.2`, you will be able to:

1. Train and compare `BOOSTED_TREE_CLASSIFIER` (XGBoost backend), `RANDOM_FOREST_CLASSIFIER`, `DNN_CLASSIFIER`, Wide-and-Deep (`DNN_LINEAR_COMBINED_CLASSIFIER`), and `AUTOML_CLASSIFIER` with inline `TRANSFORM(...)`, `ML.FEATURE_CROSS`, and `ML.POLYNOMIAL_EXPAND`.
2. Configure managed Vizier hyperparameter tuning (`NUM_TRIALS`, `MAX_PARALLEL_TRIALS`, `HPARAM_TUNING_OBJECTIVES`, `HPARAM_RANGE`, `HPARAM_CANDIDATES`) and audit every trial via `ML.TRIAL_INFO`.
3. Extract split-gain and cover feature rankings via `ML.FEATURE_IMPORTANCE` and verify per-iteration convergence with `ML.TRAINING_INFO`.
4. Optimize asymmetric FinTech and clinical operating thresholds with `ML.ROC_CURVE`, `ML.CONFUSION_MATRIX`, `ML.EVALUATE`, and `ML.PREDICT`.

## 🧠 Intuition First

### Gradient Boosting (`BOOSTED_TREE_CLASSIFIER`) vs. Bagging (`RANDOM_FOREST_CLASSIFIER`)

- **What it does:** Random Forests reduce variance by averaging $M$ independent deep trees built on bootstrap samples. Gradient Boosted Trees reduce bias sequentially—each new shallow tree $f_t(\mathbf{x})$ fits the negative gradient (pseudo-residual) of the loss left behind by the previous ensemble $F_{t-1}(\mathbf{x})$.
- **Why you care:** On structured tabular data with skewed ratios and interaction thresholds, `BOOSTED_TREE_CLASSIFIER` almost always outperforms single linear models and sets the GA benchmark that zero-shot `TabFM 1.1` must beat in Lesson `04.3`.
- **Knob to turn:** Balance `learn_rate` (`0.05`–`0.25`), `max_tree_depth` (`3`–`6`), `subsample` (`0.7`–`0.9`), and `auto_class_weights = TRUE` via Vizier `NUM_TRIALS` rather than guessing defaults.
- **Operational Formula:**
  $$F_t(\mathbf{x}) = F_{t-1}(\mathbf{x}) + \eta \cdot f_t(\mathbf{x}), \qquad f_t \approx -\frac{\partial \mathcal{L}(y, F_{t-1}(\mathbf{x}))}{\partial F_{t-1}(\mathbf{x})}$$
- **Python Intuition:**
  ```python
  import numpy as np

  y = np.array([1.0, 0.0, 1.0, 0.0])
  p_prev = np.array([0.60, 0.30, 0.55, 0.25])
  pseudo_residual = y - p_prev  # Next boosted tree fits this residual with step eta
  ```

### Bayes-Optimal Cost-Sensitive Thresholding (`ML.ROC_CURVE` & `ML.CONFUSION_MATRIX`)

- **What it does:** Replaces the arbitrary `0.50` classification cutoff with the expected-cost-minimizing probability threshold $\tau^{*}$ derived from false-positive ($C_{\text{FP}}$) and false-negative ($C_{\text{FN}}$) business costs.
- **Why you care:** In FinTech lending, approving a defaulting loan (`C_FN = USD 8,000`) costs far more than declining a good applicant (`C_FP = USD 1,200`). In clinical care, missing a 30-day readmission (`C_FN = USD 14,000`) costs far more than scheduling a follow-up nurse call (`C_FP = USD 350`).
- **Knob to turn:** Sweep candidate operating points in `ML.ROC_CURVE` and plug $\tau^{*}$ directly into `ML.CONFUSION_MATRIX(..., STRUCT(threshold AS threshold))` and `ML.EVALUATE(..., STRUCT(threshold AS threshold))`.
- **Operational Formula:**
  $$\tau^{*} = \frac{C_{\text{FP}}}{C_{\text{FP}} + C_{\text{FN}}}$$
- **Python Intuition:**
  ```python
  c_fp_credit, c_fn_credit = 1_200.0, 8_000.0
  tau_credit = c_fp_credit / (c_fp_credit + c_fn_credit)  # 0.1304
  c_fp_health, c_fn_health = 350.0, 14_000.0
  tau_health = c_fp_health / (c_fp_health + c_fn_health)  # 0.0244
  ```
- **Go deeper:** [Math for AI Concept Index](../../../../learning/00-math-for-ai/concept_index.md) · [Statistics for Evaluation (`00/04`)](../../../../learning/00-math-for-ai/04_statistics_for_evaluation.ipynb) · [Trees, Forests & Boosting (`02/03`)](../../../../learning/02-supervised-learning/03_trees_forests_and_boosting.ipynb) · [Metrics, Thresholds & Calibration (`02/04`)](../../../../learning/02-supervised-learning/04_metrics_thresholds_and_calibration.ipynb) · [Generalization, CV & Model Selection (`02/05`)](../../../../learning/02-supervised-learning/05_generalization_cv_and_model_selection.ipynb)

### Worked Example: Model Family Trade-Offs on Credit & Clinical Cohorts

| Model Family (`model_type`) | Core Mechanism | Live Training Latency | Best Fit in Module 04 |
| :--- | :--- | :--- | :--- |
| `BOOSTED_TREE_CLASSIFIER` | Sequential XGBoost trees (`GBTREE` / `DART`) | Seconds to minutes | Default GA champion for credit & readmissions; GA fallback for `TabFM 1.1` |
| `RANDOM_FOREST_CLASSIFIER` | Parallel bagged trees (`num_parallel_tree`) | Seconds to minutes | Variance-resistant tabular ensemble with low tuning sensitivity |
| `DNN_CLASSIFIER` | Multi-layer perceptron (`hidden_units`, `dropout`) | Minutes (TF workers) | Dense numeric interactions at large row counts (`> 100k` rows) |
| `DNN_LINEAR_COMBINED_CLASSIFIER` | Wide-and-Deep memorization + generalization | Minutes (TF workers) | Sparse `ML.FEATURE_CROSS` memorization paired with deep dense signals |
| `AUTOML_CLASSIFIER` | Vertex AutoML Tables neural/tree ensemble search | `>= 1.0` budget hour | High-stakes benchmark sweeps when compute budget permits full search |

## 🏗️ Architecture & HPT Evaluation Flow

```mermaid
flowchart TB
    Cohorts["TRAIN Cohorts: fintech_credit_applications and healthcare_readmissions"]
    Feat["Inline TRANSFORM: Standard Scaler, ML.FEATURE_CROSS, ML.POLYNOMIAL_EXPAND"]
    Trees["Tree Ensembles: BOOSTED_TREE_CLASSIFIER and RANDOM_FOREST_CLASSIFIER"]
    Deep["Neural and AutoML: DNN_CLASSIFIER, DNN_LINEAR_COMBINED_CLASSIFIER, AUTOML_CLASSIFIER"]
    Hpt["Vizier HPT: NUM_TRIALS = 2, HPARAM_RANGE, HPARAM_CANDIDATES, ML.TRIAL_INFO"]
    Eval["Threshold Optimization: ML.EVALUATE, ML.ROC_CURVE, ML.CONFUSION_MATRIX, ML.FEATURE_IMPORTANCE"]

    Cohorts --> Feat
    Feat --> Trees --> Eval
    Feat --> Deep --> Eval
    Feat --> Hpt --> Eval
```

### Annotated Reference SQL: Vizier HPT & Cost-Sensitive Thresholding

```sql
CREATE OR REPLACE MODEL `${PROJECT_ID}.${BQ_DATASET}.demo_readmission_xgb_hpt`
OPTIONS (
  model_type = 'BOOSTED_TREE_CLASSIFIER',
  input_label_cols = ['readmitted_30d'],
  num_trials = 2,
  max_parallel_trials = 2,
  hparam_tuning_objectives = ['ROC_AUC'],
  learn_rate = HPARAM_RANGE(0.05, 0.25),
  max_tree_depth = HPARAM_CANDIDATES([3, 5]),
  max_iterations = 5,
  data_split_method = 'RANDOM',
  data_split_eval_fraction = 0.2,
  data_split_test_fraction = 0.15
) AS
SELECT age_band, department, length_of_stay_days, prior_ed_visits_6m,
       comorbidity_index, active_medications, discharge_followup_scheduled, readmitted_30d
FROM `${PROJECT_ID}.${BQ_DATASET}.healthcare_readmissions`
WHERE CAST(SUBSTR(encounter_id, 5) AS INT64) <= 80;
```

### Hyperparameter Search Space & Engineering Rationale

| Hyperparameter | Search Syntax in BigQuery ML | Engineering Impact on Credit & Clinical Cohorts |
| :--- | :--- | :--- |
| `learn_rate` | `HPARAM_RANGE(0.05, 0.25)` | Lower step sizes prevent overfitting small cohorts but need more boosting rounds |
| `max_tree_depth` | `HPARAM_CANDIDATES([3, 5])` | Depth `3`–`5` captures pairwise/triple risk interactions (`DTI x credit_score`) without memorizing noise |
| `subsample` | `HPARAM_RANGE(0.7, 0.95)` | Row subsampling adds variance reduction analogous to Random Forest bagging |
| `l2_reg` / `min_split_loss` | `HPARAM_RANGE(0.0, 5.0)` | Penalizes high-variance leaves when minority default counts are sparse |
| `max_parallel_trials` | Integer (`2`–`5`) | Controls concurrent slot concurrency vs. Vizier sequential Bayesian feedback quality |

### Self-Check Review

1. Why does `ML.FEATURE_CROSS(STRUCT(region, loan_purpose))` benefit `DNN_LINEAR_COMBINED_CLASSIFIER` (Wide-and-Deep) more than an unconstrained deep tree?
2. When `ML.TRIAL_INFO` returns `2` trials, how does `ML.EVALUATE(MODEL ...)` behave if you omit `STRUCT(trial_id AS trial_id)`? *(Answer: BigQuery automatically selects the trial flagged `is_optimal = TRUE` unless you inspect a specific trial explicitly.)*
3. In FinTech underwriting with `C_FP = USD 1,200` and `C_FN = USD 8,000`, why should you sweep `ML.ROC_CURVE` around `0.13`–`0.25` instead of accepting the default `0.50` cutoff?

## 💥 Break-It & Production Guardrails

1. **Wrong Wide-and-Deep `model_type` String:** BigQuery ML names Wide-and-Deep classifiers `'DNN_LINEAR_COMBINED_CLASSIFIER'` (not `'WIDE_AND_DEEP_CLASSIFIER'`). Using the informal name fails live dry-run with `400 BadRequest`.
2. **HPT 3-Way Split Requirement (`NUM_TRIALS > 1`):** Hyperparameter tuning uses a 3-way split (train / evaluation / test). Pairing `num_trials = 2` with `data_split_method = 'NO_SPLIT'` fails immediately, and specifying `data_split_eval_fraction` with `data_split_method = 'RANDOM'` also requires `data_split_test_fraction` (for example, `0.2` and `0.15`).
3. **AutoML Budget Guardrail (`budget_hours >= 1.0`):** `AUTOML_CLASSIFIER` requires at least `1.0` node hour of Vertex training compute. Always validate AutoML DDL via free `dry_run_query()` during CI and workshop smoke tests rather than launching hour-long jobs inside automated loops.
4. **Imbalanced Default Recall Collapse:** Without `auto_class_weights = TRUE` or a cost-adjusted `threshold`, accuracy can look deceptively high (`87.5%`) on a `12.5%`-default FinTech cohort while missing every single default (`recall = 0.0`). Always audit `ML.CONFUSION_MATRIX` at your cost-optimal threshold.

## 📂 Lesson Files & Execution Runbook

| File | Role | Execution Mode |
| :--- | :--- | :--- |
| [`demo.ipynb`](./demo.ipynb) | Interactive 5-badge notebook training Boosted Tree, Random Forest, and Vizier HPT live, dry-running DNN/Wide-and-Deep/AutoML DDL, and plotting ROC/feature importance (`dpi=100`) | Colab / Colab Enterprise / Workbench / BigQuery Studio / Local `uv` |
| [`demo.sql`](./demo.sql) | Complete SQL covering all 5 model families, `ML.FEATURE_CROSS`, `ML.POLYNOMIAL_EXPAND`, HPT, `ML.TRIAL_INFO`, `ML.FEATURE_IMPORTANCE`, `ML.ROC_CURVE`, and `ML.CONFUSION_MATRIX` | Validated by `tools/bq_dry_run.py` (`demo_` prefix) |
| [`demo.py`](./demo.py) | Live-first Python runner (`--print-plan`, `--sql-dry-run`, guarded live execution with automatic dry-run gating for multi-minute DNN/AutoML DDL) | `workshops/bigquery-ai-ml-bigframes/.venv/bin/python demo.py` |
| [`exercise.sql`](./exercise.sql) & [`exercise.py`](./exercise.py) | Guided challenge: tune a `BOOSTED_TREE_CLASSIFIER` on `healthcare_readmissions` with Vizier HPT (`NUM_TRIALS = 2`), inspect `ML.TRIAL_INFO`, and evaluate at a recall-oriented clinical threshold (`0.30`) | `--print-plan` offline; live raises `NotImplementedError` |
| [`solution.sql`](./solution.sql) & [`solution.py`](./solution.py) | Reference solution (`solution_` prefix) with deterministic assertions on `ML.TRIAL_INFO` and clinical `ML.CONFUSION_MATRIX` | `workshops/bigquery-ai-ml-bigframes/.venv/bin/python solution.py` |

```bash
# Offline rendered SQL & guardrail verification ($0)
workshops/bigquery-ai-ml-bigframes/.venv/bin/python \
  workshops/bigquery-ai-ml-bigframes/04_bigquery_ml_and_foundation_models/04.2_tree_ensembles_dnn_automl_and_hpt/demo.py --print-plan

# Free live BigQuery dry-run byte estimate ($0)
workshops/bigquery-ai-ml-bigframes/.venv/bin/python \
  workshops/bigquery-ai-ml-bigframes/04_bigquery_ml_and_foundation_models/04.2_tree_ensembles_dnn_automl_and_hpt/demo.py --sql-dry-run

# Live BigQuery execution (trees + HPT live; DNN/Wide-and-Deep/AutoML dry-run verified)
workshops/bigquery-ai-ml-bigframes/.venv/bin/python \
  workshops/bigquery-ai-ml-bigframes/04_bigquery_ml_and_foundation_models/04.2_tree_ensembles_dnn_automl_and_hpt/demo.py
```

## 📚 Official BigQuery Documentation References

| Documentation Guide / Reference | Focus Area |
| :--- | :--- |
| [Boosted Tree Classifier Tutorial](https://docs.cloud.google.com/bigquery/docs/boosted-tree-classifier-tutorial) | Production XGBoost-backed tabular classification in BigQuery ML |
| [Hyperparameter Tuning Tutorial](https://docs.cloud.google.com/bigquery/docs/hyperparameter-tuning-tutorial) | Managed Vizier multi-trial tuning (`NUM_TRIALS`, `HPARAM_RANGE`) |
| [Tune and Evaluate Models Guide](https://docs.cloud.google.com/bigquery/docs/tune-evaluate) | Validation splits, early stopping, and objective selection |
| [`CREATE MODEL` for Boosted Trees](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-create-boosted-tree) | `BOOSTED_TREE_CLASSIFIER` / `REGRESSOR`, `booster_type`, subsampling |
| [`CREATE MODEL` for Random Forest](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-create-random-forest) | `RANDOM_FOREST_CLASSIFIER` / `REGRESSOR`, `num_parallel_tree` |
| [`CREATE MODEL` for Deep Neural Networks](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-create-dnn-models) | `DNN_CLASSIFIER` / `REGRESSOR`, `hidden_units`, `dropout`, optimizers |
| [`CREATE MODEL` for Wide-and-Deep Models](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-create-wnd-models) | `DNN_LINEAR_COMBINED_CLASSIFIER` / `REGRESSOR` joint architecture |
| [`CREATE MODEL` for AutoML Tables](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-create-automl) | `AUTOML_CLASSIFIER` / `REGRESSOR`, `budget_hours`, optimization goals |
| [`ML.FEATURE_CROSS`](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-feature-cross) | Categorical interaction crosses for linear and Wide-and-Deep models |
| [`ML.POLYNOMIAL_EXPAND`](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-polynomial-expand) | Non-linear polynomial combinations of numeric features |
| [`ML.TRIAL_INFO`](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-trial-info) | Inspecting Vizier HPT trials, hyperparameters, and optimal runs |
| [`ML.FEATURE_IMPORTANCE`](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-importance) | Split gain and coverage importance for tree ensembles |
| [`ML.EVALUATE`](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-evaluate) | Computing held-out ROC-AUC, F1, precision, recall, and log loss |
| [`ML.CONFUSION_MATRIX`](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-confusion) | Threshold-aware confusion matrix auditing |
| [`ML.ROC_CURVE`](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-roc) | Decision-threshold sweep for cost-sensitive operating points |
| [`ML.PREDICT`](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-predict) | Batch SQL scoring across trained classifiers and HPT winners |
| [ML Evaluation Metrics (`ML.*_METRICS`)](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-metrics) | Standalone model-free evaluation over predicted/actual tables |

## License

Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
Licensed under the Apache License, Version 2.0. See the repository [`LICENSE`](../../../../LICENSE) for details.
