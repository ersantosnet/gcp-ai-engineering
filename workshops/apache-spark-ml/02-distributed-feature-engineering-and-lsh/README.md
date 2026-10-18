# Module 02: Distributed Feature Engineering, Text/Signal Extraction, Selection & LSH

> **Theme:** Apache Spark ML & PySpark ML — Guides & Python API Reference


> ⏱️ **Estimated Time:** 25–35 mins | 📊 **Level:** Intermediate | 💰 **Cost:** Free Local Mode (`uv` + `local[*]`) / <$0.10 on GCP Dataproc Serverless

## 💡 Why This Matters

When datasets grow beyond single-node RAM into hundreds of millions of rows, single-machine ML pipelines fail with out-of-memory errors. **Module 02: Distributed Feature Engineering, Text/Signal Extraction, Selection & LSH** lets you process, featurize, and train models across distributed partitions in parallel—without writing low-level MapReduce code or risking training-to-test data leakage.

## 🎯 Learning Objectives

By completing **Module 02: Distributed Feature Engineering, Text/Signal Extraction, Selection & LSH**, you will be able to:
1. **Understand the Core Architecture:** Explain the intuition, execution model, and real-world use cases behind **Module 02: Distributed Feature Engineering, Text/Signal Extraction, Selection & LSH**.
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

Build scalable, leakage-free feature engineering pipelines across `pyspark.ml.feature` (all 57 classes): NLP/signal extractors (`Tokenizer`, `HashingTF`, `IDF`, `Word2Vec`, `DCT`), categorical & numerical transformers (`StringIndexer`, `OneHotEncoder`, `TargetEncoder`, `RobustScaler`, `Imputer`, `QuantileDiscretizer`), `VectorAssembler` / `RFormula` / `SQLTransformer` / `PCA`, and `MinHashLSH` / `BucketedRandomProjectionLSH` approximate similarity joins.

```mermaid
flowchart LR
    M1["02.1: 01_text_and_signal_feature_e..."] --> M2["02.2: 02_categorical_and_numerical..."]
    M2 --> M3["02.3: 03_vector_assembly_sql_trans..."]
    M3 --> M4["02.4: 04_feature_selection_and_loc..."]
```

---

## Sub-Modules Index

| Lesson | Sub-Module Directory | Core Concepts & PySpark ML APIs | Official URLs Mapped |
| :---: | :--- | :--- | :---: |
| **02.1** | [`01_text_and_signal_feature_extractors_tfidf_word2vec_and_dct`](./01_text_and_signal_feature_extractors_tfidf_word2vec_and_dct/README.md) | Distributed tokenization, n-grams, TF-IDF weighting, neural `Word2Vec` embeddings, and Discrete Cosine Transform (`DCT`) | **14** |
| **02.2** | [`02_categorical_and_numerical_transformers_scalers_encoders_and_imputer`](./02_categorical_and_numerical_transformers_scalers_encoders_and_imputer/README.md) | Null imputation (`Imputer`), high-cardinality encoding (`TargetEncoder` vs `OneHotEncoder`), outlier-resistant scaling (`RobustScaler`), and discretization | **24** |
| **02.3** | [`03_vector_assembly_sql_transformer_rformula_and_pca`](./03_vector_assembly_sql_transformer_rformula_and_pca/README.md) | Combining heterogeneous columns via `VectorAssembler` (`handleInvalid='keep'`), declarative `SQLTransformer`, Wilkinson `RFormula`, and `PCA` projection | **10** |
| **02.4** | [`04_feature_selection_and_locality_sensitive_hashing_lsh`](./04_feature_selection_and_locality_sensitive_hashing_lsh/README.md) | Statistical feature pruning and sub-linear O(N log N) approximate nearest-neighbor & similarity joins with `BucketedRandomProjectionLSH` and `MinHashLSH` | **10** |
