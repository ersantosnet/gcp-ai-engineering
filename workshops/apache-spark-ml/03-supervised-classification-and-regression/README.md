# Module 03: Supervised Learning at Scale — Classification, Regression & Survival Analysis

> **Theme:** Apache Spark ML & PySpark ML — Guides & Python API Reference


> ⏱️ **Estimated Time:** 25–35 mins | 📊 **Level:** Intermediate | 💰 **Cost:** Free Local Mode (`uv` + `local[*]`) / <$0.10 on GCP Dataproc Serverless

## 💡 Why This Matters

When datasets grow beyond single-node RAM into hundreds of millions of rows, single-machine ML pipelines fail with out-of-memory errors. **Module 03: Supervised Learning at Scale — Classification, Regression & Survival Analysis** lets you process, featurize, and train models across distributed partitions in parallel—without writing low-level MapReduce code or risking training-to-test data leakage.

## 🎯 Learning Objectives

By completing **Module 03: Supervised Learning at Scale — Classification, Regression & Survival Analysis**, you will be able to:
1. **Understand the Core Architecture:** Explain the intuition, execution model, and real-world use cases behind **Module 03: Supervised Learning at Scale — Classification, Regression & Survival Analysis**.
2. **Write Production-Grade Code:** Implement and run the complete working examples (`demo.py` / `demo.ipynb`) following best-practice guardrails.
3. **Diagnose & Optimize Performance:** Avoid common anti-patterns (such as data leakage, memory bottlenecks, or uncalibrated outputs) and validate results on held-out exercises.

## 🛠️ Required Resources & Prerequisites

- **Local Execution (Free & Recommended for Quickstart):**
  - Python `3.11+` and [`uv`](https://docs.astral.sh/uv/) (`uv sync --directory workshops/apache-spark-ml`).
  - OpenJDK `17`, `21`, or `25` (`java-25-openjdk-amd64` / `java-21-openjdk-amd64` / `java-17-openjdk-amd64`, automatically detected by the lesson scripts; fails fast on Java 26+).
- **Google Cloud Execution (Optional — Managed Spark):**
  - A Google Cloud Project with **Dataproc Serverless** or **BigQuery Studio Apache Spark** enabled.
  - IAM Roles: `roles/dataproc.worker`, `roles/bigquery.jobUser`, and `roles/storage.objectUser`.

---

## Module Overview

Train, diagnose, and compare distributed classifiers and regressors across `pyspark.ml.classification` (32 classes) and `pyspark.ml.regression` (20 classes): ElasticNet `LogisticRegression`, `LinearSVC`, `FMClassifier`, `OneVsRest`, `RandomForestClassifier`, `GBTClassifier`, `MultilayerPerceptronClassifier`, `GeneralizedLinearRegression` (Tweedie/Poisson/Gamma), `AFTSurvivalRegression`, and `IsotonicRegression` probability calibration.

```mermaid
flowchart LR
    M1["03.1: 01_linear_and_probabilistic_..."] --> M2["03.2: 02_tree_ensembles_and_multil..."]
    M2 --> M3["03.3: 03_generalized_linear_and_tr..."]
    M3 --> M4["03.4: 04_survival_analysis_aft_and..."]
```

---

## Sub-Modules Index

| Lesson | Sub-Module Directory | Core Concepts & PySpark ML APIs | Official URLs Mapped |
| :---: | :--- | :--- | :---: |
| **03.1** | [`01_linear_and_probabilistic_classifiers_logistic_svc_naive_bayes_and_fm`](./01_linear_and_probabilistic_classifiers_logistic_svc_naive_bayes_and_fm/README.md) | L1/L2 ElasticNet `LogisticRegression` with `BinaryLogisticRegressionSummary` ROC/PR curves, max-margin `LinearSVC`, `FMClassifier` pairwise interactions, and `OneVsRest` | **19** |
| **03.2** | [`02_tree_ensembles_and_multilayer_perceptron_classifiers`](./02_tree_ensembles_and_multilayer_perceptron_classifiers/README.md) | Distributed PLANET histogram tree splitting, bagging (`RandomForestClassifier`), gradient boosting (`GBTClassifier`), `featureImportances`, and neural `MultilayerPerceptronClassifier` | **14** |
| **03.3** | [`03_generalized_linear_and_tree_ensemble_regressors`](./03_generalized_linear_and_tree_ensemble_regressors/README.md) | Huber/ElasticNet `LinearRegression`, exponential-family `GeneralizedLinearRegression` (`Gamma`, `Poisson`, `Tweedie` with AIC/deviance diagnostics), and `GBTRegressor` | **16** |
| **03.4** | [`04_survival_analysis_aft_and_isotonic_calibration_regression`](./04_survival_analysis_aft_and_isotonic_calibration_regression/README.md) | Weibull Accelerated Failure Time (`AFTSurvivalRegression`) over right-censored telemetry (`censor` column + quantile survival times) and `IsotonicRegression` PAVA probability calibration | **4** |
