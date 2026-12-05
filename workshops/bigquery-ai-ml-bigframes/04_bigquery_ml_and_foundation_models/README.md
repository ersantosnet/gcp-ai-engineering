# Module 04: BigQuery ML & Tabular Foundation Models (`TabFM 1.1`)

> **Industry Vertical:** FinTech Credit Underwriting, Healthcare Clinical Readmissions & Digital Media Recommendations | **Datasets:** `bq_ai_workshop.fintech_credit_applications`, `bq_ai_workshop.healthcare_readmissions`, `bq_ai_workshop.media_user_ratings` | **Progression:** Classical BQML (`04.1`–`04.2`) strictly before Zero-Shot `TabFM 1.1` (`04.3`), Explainability & Causal Impact (`04.4`), and Unsupervised / RecSys / Model Import (`04.5`)

**Quick Navigation:** [Workshop Home](../README.md) · [Setup Compass](../00_setup_and_bigquery_ai_compass.ipynb) · [Lecture 04](../lectures/04_bigquery_ml_and_tabfm_foundation_models.md) · [ADR 04](../architectures/04_bqml_transform_and_tabfm_adr.md) · [Cheatsheet 04](../cheatsheets/04_bqml_tabfm_and_timesfm3_decision_guide.md) · [Official References](../references/README.md)

## Why This Module Matters

Structured tabular data remains the backbone of credit risk underwriting, hospital readmission prevention, and streaming media personalization. Exporting warehouse tables to external training clusters duplicates governed PII/PHI, fractures preprocessing between training and serving, and leaves risk committees unable to audit why a decision changed.

Module `04` teaches the full warehouse-native machine learning lifecycle inside Google BigQuery in a deliberate engineering order:

1. **Classical Foundations First (`04.1`–`04.2`):** Master pre-training profiling (`ML.DESCRIBE_DATA`), leakage-free inline `TRANSFORM(...)` pipelines, interpretable GLMs (`LOGISTIC_REG`, `LINEAR_REG`, `ML.ADVANCED_WEIGHTS`), tree ensembles (`BOOSTED_TREE_CLASSIFIER`, `RANDOM_FOREST_CLASSIFIER`), neural networks (`DNN_CLASSIFIER`, Wide-and-Deep `DNN_LINEAR_COMBINED_CLASSIFIER`), AutoML, Vizier hyperparameter tuning (`NUM_TRIALS`, `ML.TRIAL_INFO`), and cost-sensitive decision thresholding (`ML.ROC_CURVE`, `ML.CONFUSION_MATRIX`).
2. **Zero-Shot Foundation Benchmarking Second (`04.3`):** Benchmark **`TabFM 1.1`** (`AI.PREDICT` and `AI.EVALUATE`, Preview) head-to-head against tuned `BOOSTED_TREE_CLASSIFIER` models on identical FinTech and Healthcare holdout splits while enforcing its hard capacity caps (`<= 128` feature columns, `<= 80,000` sampled training rows, `<= 10` target classes, `n_ensembles` in `1..32`, default `4`) and GA fallback rules.
3. **Three-Tier Explainability & Causal Attribution (`04.4`):** Separate row-level Shapley explanations (`ML.EXPLAIN_PREDICT`, `ML.GLOBAL_EXPLAIN`, `ML.FEATURE_IMPORTANCE`), multi-dimensional segment driver analysis (`AI.KEY_DRIVERS` with `interest_label_col` vs. persisted `CONTRIBUTION_ANALYSIS` with `ML.GET_INSIGHTS` and `sum_ratio`), and counterfactual policy impact (`AI.CAUSAL_EFFECT` with `intervention_timestamp`).
4. **Unsupervised Learning, Recommenders & External Model Import (`04.5`):** Unify segmentation (`KMEANS`, `ML.CENTROIDS`, `ML.DISTANCE`), dimensionality reduction (`PCA`, `ML.PRINCIPAL_COMPONENT_INFO`), tabular anomaly scoring (`AUTOENCODER`, `ML.RECONSTRUCTION_LOSS`), explicit and implicit collaborative filtering (`MATRIX_FACTORIZATION`, `ML.RECOMMEND`), and zero-egress batch scoring of externally trained `ONNX` (PyTorch / Scikit-Learn), `TensorFlow`, `TFLite`, and `XGBoost` artifacts.

## Module Architecture & Learning Progression

```mermaid
flowchart TB
    Data["Multi-Industry Tables: fintech_credit_applications, healthcare_readmissions, media_user_ratings"]
    L41["04.1 Foundations and Inline TRANSFORM: ML.DESCRIBE_DATA, Scalers, Encoders, GLM, ML.ADVANCED_WEIGHTS"]
    L42["04.2 Trees, DNN, AutoML and HPT: BOOSTED_TREE, RANDOM_FOREST, DNN, DNN_LINEAR_COMBINED, AUTOML, ML.TRIAL_INFO"]
    L43["04.3 Zero-Shot TabFM 1.1 Benchmark: AI.PREDICT and AI.EVALUATE vs BOOSTED_TREE_CLASSIFIER"]
    L44["04.4 XAI, Key Drivers and Causal Effect: ML.EXPLAIN_PREDICT, AI.KEY_DRIVERS, CONTRIBUTION_ANALYSIS, AI.CAUSAL_EFFECT"]
    L45["04.5 Unsupervised, RecSys and Import: KMEANS, PCA, AUTOENCODER, MATRIX_FACTORIZATION, ONNX and TF Import"]

    Data --> L41 --> L42 --> L43 --> L44 --> L45
```

## Lessons in This Module

| Lesson | Directory | Industry Focus | Core BigQuery ML & AI Primitives |
| :---: | :--- | :--- | :--- |
| **`04.1`** | [`04.1_bqml_foundations_and_transform_pipelines`](./04.1_bqml_foundations_and_transform_pipelines/README.md) | FinTech Credit | `ML.DESCRIBE_DATA`, `CREATE MODEL`, inline `TRANSFORM(...)` (imputers, scalers, encoders, bucketizers, `NGRAMS`, `BAG_OF_WORDS`, `TF_IDF`, `LP_NORM`), `LOGISTIC_REG`, `LINEAR_REG`, `ML.ADVANCED_WEIGHTS` |
| **`04.2`** | [`04.2_tree_ensembles_dnn_automl_and_hpt`](./04.2_tree_ensembles_dnn_automl_and_hpt/README.md) | FinTech & Healthcare | `BOOSTED_TREE_CLASSIFIER`, `RANDOM_FOREST_CLASSIFIER`, `DNN_CLASSIFIER`, `DNN_LINEAR_COMBINED_CLASSIFIER`, `AUTOML_CLASSIFIER`, `NUM_TRIALS` HPT, `ML.TRIAL_INFO`, `ML.ROC_CURVE`, `ML.CONFUSION_MATRIX` |
| **`04.3`** | [`04.3_zero_shot_tabfm_and_supervised_benchmarks`](./04.3_zero_shot_tabfm_and_supervised_benchmarks/README.md) | FinTech & Healthcare | Zero-shot **`TabFM 1.1`** (`AI.PREDICT`, `AI.EVALUATE`, `n_ensembles` `1..32`, `<= 128` cols, `<= 80,000` rows, `<= 10` classes) head-to-head vs. `BOOSTED_TREE_CLASSIFIER` with GA fallback |
| **`04.4`** | [`04.4_xai_key_drivers_contribution_and_causal_effect`](./04.4_xai_key_drivers_contribution_and_causal_effect/README.md) | FinTech Risk & Campaigns | `ML.EXPLAIN_PREDICT`, `ML.GLOBAL_EXPLAIN`, `ML.FEATURE_IMPORTANCE`, `AI.KEY_DRIVERS` (`interest_label_col`), `CONTRIBUTION_ANALYSIS` (`ML.GET_INSIGHTS`, `sum_ratio`), `AI.CAUSAL_EFFECT` (`intervention_timestamp`) |
| **`04.5`** | [`04.5_unsupervised_recsys_and_model_import`](./04.5_unsupervised_recsys_and_model_import/README.md) | Digital Media & FinTech | `KMEANS`, `PCA`, `AUTOENCODER` (`ML.RECONSTRUCTION_LOSS`), `MATRIX_FACTORIZATION` (`ML.RECOMMEND`, explicit & implicit), `ONNX` (PyTorch/Sklearn), `TensorFlow`, `TFLite`, and `XGBoost` import |

## Cloud-Native Execution Modes

Every lesson ships an identical 8-file bundle (`README.md`, `demo.ipynb`, `demo.sql`, `demo.py`, `exercise.sql`, `exercise.py`, `solution.sql`, `solution.py`) using distinct `demo_` and `solution_` BigQuery DDL prefixes so parallel runs never collide:

```bash
# 1. Inspect rendered SQL and guardrail status offline ($0)
workshops/bigquery-ai-ml-bigframes/.venv/bin/python \
  workshops/bigquery-ai-ml-bigframes/04_bigquery_ml_and_foundation_models/04.1_bqml_foundations_and_transform_pipelines/demo.py --print-plan

# 2. Estimate live BigQuery scan bytes and USD cost via free dry-run ($0)
workshops/bigquery-ai-ml-bigframes/.venv/bin/python \
  workshops/bigquery-ai-ml-bigframes/04_bigquery_ml_and_foundation_models/04.1_bqml_foundations_and_transform_pipelines/demo.py --sql-dry-run

# 3. Execute live on BigQuery guarded by maximum_bytes_billed >= 50 MiB
workshops/bigquery-ai-ml-bigframes/.venv/bin/python \
  workshops/bigquery-ai-ml-bigframes/04_bigquery_ml_and_foundation_models/04.1_bqml_foundations_and_transform_pipelines/demo.py
```

## Foundational Math & ML Learning Bridges

Every lesson in Module `04` introduces operational formulas with plain-English intuition and compact Python/NumPy checks, linking deeper derivations into the repository's `learning/` curriculum:

- [Math for AI Concept Index](../../../learning/00-math-for-ai/concept_index.md) · [Calculus for Learning (`00/02`)](../../../learning/00-math-for-ai/02_calculus_for_learning.ipynb) · [Statistics for Evaluation (`00/04`)](../../../learning/00-math-for-ai/04_statistics_for_evaluation.ipynb)
- [Exploratory Data Analysis (`01`)](../../../learning/01-exploratory-data-analysis/README.md) · [Supervised Learning (`02`)](../../../learning/02-supervised-learning/README.md) · [Unsupervised Learning (`03`)](../../../learning/03-unsupervised-learning/README.md)

## License

Licensed under the **Apache License, Version 2.0 (`Apache-2.0`)**.
Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
