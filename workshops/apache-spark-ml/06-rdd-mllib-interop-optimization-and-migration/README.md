# Module 06: RDD-Based `spark.mllib` Architecture, Optimization, PMML & DataFrame Migration

> **Theme:** Apache Spark ML & PySpark ML — Guides & Python API Reference


> ⏱️ **Estimated Time:** 25–35 mins | 📊 **Level:** Intermediate | 💰 **Cost:** Free Local Mode (`uv` + `local[*]`) / <$0.10 on GCP Dataproc Serverless

## 💡 Why This Matters

When datasets grow beyond single-node RAM into hundreds of millions of rows, single-machine ML pipelines fail with out-of-memory errors. **Module 06: RDD-Based `spark.mllib` Architecture, Optimization, PMML & DataFrame Migration** lets you process, featurize, and train models across distributed partitions in parallel—without writing low-level MapReduce code or risking training-to-test data leakage.

## 🎯 Learning Objectives

By completing **Module 06: RDD-Based `spark.mllib` Architecture, Optimization, PMML & DataFrame Migration**, you will be able to:
1. **Understand the Core Architecture:** Explain the intuition, execution model, and real-world use cases behind **Module 06: RDD-Based `spark.mllib` Architecture, Optimization, PMML & DataFrame Migration**.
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

Understand, maintain, and migrate legacy RDD-based `pyspark.mllib` workloads (all 17 `mllib-*.html` guides and 91 `pyspark.mllib.*` API classes): `LabeledPoint`, distributed `RowMatrix` / `IndexedRowMatrix` / `CoordinateMatrix` / `BlockMatrix` SVD & PCA, RDD classifiers/trees/ensembles, L-BFGS & SGD optimization primitives, PMML model export, and step-by-step migration to DataFrame-based `pyspark.ml` (`ml-migration-guide.html`).

```mermaid
flowchart LR
    M1["06.1: 01_mllib_rdd_data_types_labe..."] --> M2["06.2: 02_mllib_supervised_classifi..."]
    M2 --> M3["06.3: 03_mllib_clustering_svd_pca_..."]
    M3 --> M4["06.4: 04_mllib_optimization_pmml_e..."]
```

---

## Sub-Modules Index

| Lesson | Sub-Module Directory | Core Concepts & PySpark ML APIs | Official URLs Mapped |
| :---: | :--- | :--- | :---: |
| **06.1** | [`01_mllib_rdd_data_types_labeled_point_and_distributed_matrices`](./01_mllib_rdd_data_types_labeled_point_and_distributed_matrices/README.md) | RDD `LabeledPoint`, `Statistics.colStats`, and distributed linear algebra across `RowMatrix`, `IndexedRowMatrix`, `CoordinateMatrix`, and `BlockMatrix` | **46** |
| **06.2** | [`02_mllib_supervised_classifiers_regressors_and_decision_trees`](./02_mllib_supervised_classifiers_regressors_and_decision_trees/README.md) | Training `LogisticRegressionWithLBFGS`, `SVMWithSGD`, `NaiveBayes`, `DecisionTree`, `RandomForest`, and `GradientBoostedTrees` over `RDD[LabeledPoint]` | **33** |
| **06.3** | [`03_mllib_clustering_svd_pca_als_and_evaluation_metrics`](./03_mllib_clustering_svd_pca_als_and_evaluation_metrics/README.md) | Evaluating RDD models with `BinaryClassificationMetrics`, `MulticlassMetrics`, `RegressionMetrics`, and `RankingMetrics`, plus RDD `KMeans` and `MatrixFactorizationModel` | **28** |
| **06.4** | [`04_mllib_optimization_pmml_export_and_dataframe_ml_migration`](./04_mllib_optimization_pmml_export_and_dataframe_ml_migration/README.md) | Converting `mllib.linalg.Vector` RDD columns to `ml.linalg.Vector` DataFrame columns (`MLUtils.convertVectorColumnsToML`) and upgrading RDD workflows to `pyspark.ml.Pipeline` | **3** |
