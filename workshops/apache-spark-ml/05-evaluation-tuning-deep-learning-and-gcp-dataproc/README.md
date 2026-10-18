# Module 05: Model Evaluation, Hyperparameter Tuning, `TorchDistributor` & GCP Dataproc Production

> **Theme:** Apache Spark ML & PySpark ML — Guides & Python API Reference


> ⏱️ **Estimated Time:** 25–35 mins | 📊 **Level:** Intermediate | 💰 **Cost:** Free Local Mode (`uv` + `local[*]`) / <$0.10 on GCP Dataproc Serverless

## 💡 Why This Matters

When datasets grow beyond single-node RAM into hundreds of millions of rows, single-machine ML pipelines fail with out-of-memory errors. **Module 05: Model Evaluation, Hyperparameter Tuning, `TorchDistributor` & GCP Dataproc Production** lets you process, featurize, and train models across distributed partitions in parallel—without writing low-level MapReduce code or risking training-to-test data leakage.

## 🎯 Learning Objectives

By completing **Module 05: Model Evaluation, Hyperparameter Tuning, `TorchDistributor` & GCP Dataproc Production**, you will be able to:
1. **Understand the Core Architecture:** Explain the intuition, execution model, and real-world use cases behind **Module 05: Model Evaluation, Hyperparameter Tuning, `TorchDistributor` & GCP Dataproc Production**.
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

Operationalize Spark ML in production: rigorous multi-metric evaluation across all 7 `pyspark.ml.evaluation` classes, parallel k-fold `CrossValidator` and `TrainValidationSplit` hyperparameter search, distributed PyTorch training with `TorchDistributor` / `DeepSpeedTorchDistributor`, and Google Cloud `Dataproc Serverless` + `BigLake Iceberg` + `SparkXGBClassifier` architecture.

```mermaid
flowchart LR
    M1["05.1: 01_model_evaluation_metrics_..."] --> M2["05.2: 02_hyperparameter_tuning_cro..."]
    M2 --> M3["05.3: 03_distributed_deep_learning..."]
    M3 --> M4["05.4: 04_production_spark_ml_on_gc..."]
```

---

## Sub-Modules Index

| Lesson | Sub-Module Directory | Core Concepts & PySpark ML APIs | Official URLs Mapped |
| :---: | :--- | :--- | :---: |
| **05.1** | [`01_model_evaluation_metrics_binary_multiclass_regression_and_ranking`](./01_model_evaluation_metrics_binary_multiclass_regression_and_ranking/README.md) | Aligning statistical evaluators (`ROC-AUC`, `PR-AUC`, `weightedFMeasure`, `RMSE`, `R2`, `Silhouette`, `meanAveragePrecision`, `ndcgAtK`) with business KPIs | **7** |
| **05.2** | [`02_hyperparameter_tuning_cross_validator_and_train_validation_split`](./02_hyperparameter_tuning_cross_validator_and_train_validation_split/README.md) | Nested leakage-free `CrossValidator(estimator=Pipeline(...))`, `ParamGridBuilder`, fold-level `avgMetrics` & `stdMetrics`, `parallelism`, and `TrainValidationSplit` | **6** |
| **05.3** | [`03_distributed_deep_learning_torch_distributor_and_deepspeed`](./03_distributed_deep_learning_torch_distributor_and_deepspeed/README.md) | Authoring custom `UnaryTransformer` / `Transformer` stages with `DefaultParamsReadable` / `DefaultParamsWritable` and scaling PyTorch DDP via `TorchDistributor` | **3** |
| **05.4** | [`04_production_spark_ml_on_gcp_dataproc_serverless_biglake_and_security`](./04_production_spark_ml_on_gcp_dataproc_serverless_biglake_and_security/README.md) | Managed Spark on GCP (`Dataproc Serverless`, `BigQuery Studio Spark`), `F.broadcast()` lookup joins, `SparkXGBClassifier` parameter rules, and `ml-security.html` model serialization safety | **4** |
