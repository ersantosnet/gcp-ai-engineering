# Module 01: Spark ML Architecture, Pipelines, Linear Algebra & Distributed Statistics

> **Theme:** Apache Spark ML & PySpark ML — Guides & Python API Reference


> ⏱️ **Estimated Time:** 25–35 mins | 📊 **Level:** Intermediate | 💰 **Cost:** Free Local Mode (`uv` + `local[*]`) / <$0.10 on GCP Dataproc Serverless

## 💡 Why This Matters

When datasets grow beyond single-node RAM into hundreds of millions of rows, single-machine ML pipelines fail with out-of-memory errors. **Module 01: Spark ML Architecture, Pipelines, Linear Algebra & Distributed Statistics** lets you process, featurize, and train models across distributed partitions in parallel—without writing low-level MapReduce code or risking training-to-test data leakage.

## 🎯 Learning Objectives

By completing **Module 01: Spark ML Architecture, Pipelines, Linear Algebra & Distributed Statistics**, you will be able to:
1. **Understand the Core Architecture:** Explain the intuition, execution model, and real-world use cases behind **Module 01: Spark ML Architecture, Pipelines, Linear Algebra & Distributed Statistics**.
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

Master the foundational architecture of DataFrame-based Apache Spark ML (`pyspark.ml`): Catalyst-optimized `Estimator` and `Transformer` pipelines, `ParamMap` metadata routing, `LIBSVM` & `ImageSchema` data sources, `vector_to_array` / `array_to_vector` SQL functions, local/distributed `DenseVector` & `SparseVector` linear algebra, and distributed hypothesis testing (`ChiSquareTest`, `Correlation`, `Summarizer`).

```mermaid
flowchart LR
    M1["01.1: 01_spark_ml_overview_datafra..."] --> M2["01.2: 02_ml_data_sources_libsvm_im..."]
    M2 --> M3["01.3: 03_distributed_linear_algebr..."]
    M3 --> M4["01.4: 04_distributed_statistics_co..."]
```

---

## Sub-Modules Index

| Lesson | Sub-Module Directory | Core Concepts & PySpark ML APIs | Official URLs Mapped |
| :---: | :--- | :--- | :---: |
| **01.1** | [`01_spark_ml_overview_dataframes_and_pipeline_architecture`](./01_spark_ml_overview_dataframes_and_pipeline_architecture/README.md) | DataFrame-centric `pyspark.ml.Pipeline`, `Estimator.fit()`, `Transformer.transform()`, `ParamMap`, `Predictor`, and `UnaryTransformer` | **14** |
| **01.2** | [`02_ml_data_sources_libsvm_images_and_vector_functions`](./02_ml_data_sources_libsvm_images_and_vector_functions/README.md) | Loading `libsvm` and `image` DataSources, `vector_to_array` vs `array_to_vector`, and `MLWritable` / `MLReadable` persistence | **18** |
| **01.3** | [`03_distributed_linear_algebra_vectors_and_matrices`](./03_distributed_linear_algebra_vectors_and_matrices/README.md) | Memory-efficient `SparseVector` vs `DenseVector` storage, `Matrices.dense` / `Matrices.sparse`, squared distance, and dot products | **9** |
| **01.4** | [`04_distributed_statistics_correlations_hypothesis_testing_and_summarizer`](./04_distributed_statistics_correlations_hypothesis_testing_and_summarizer/README.md) | Single-pass column summary metrics (`Summarizer.metrics`), Pearson/Spearman correlation matrices, and feature-label independence tests | **7** |
