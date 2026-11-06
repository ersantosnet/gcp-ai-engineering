# Module 04: Unsupervised Clustering, Topic Modeling (LDA), Recommenders (ALS) & Pattern Mining

> **Theme:** Apache Spark ML & PySpark ML — Guides & Python API Reference


> ⏱️ **Estimated Time:** 25–35 mins | 📊 **Level:** Intermediate | 💰 **Cost:** Free Local Mode (`uv` + `local[*]`) / <$0.10 on GCP Dataproc Serverless

## 💡 Why This Matters

When datasets grow beyond single-node RAM into hundreds of millions of rows, single-machine ML pipelines fail with out-of-memory errors. **Module 04: Unsupervised Clustering, Topic Modeling (LDA), Recommenders (ALS) & Pattern Mining** lets you process, featurize, and train models across distributed partitions in parallel—without writing low-level MapReduce code or risking training-to-test data leakage.

## 🎯 Learning Objectives

By completing **Module 04: Unsupervised Clustering, Topic Modeling (LDA), Recommenders (ALS) & Pattern Mining**, you will be able to:
1. **Understand the Core Architecture:** Explain the intuition, execution model, and real-world use cases behind **Module 04: Unsupervised Clustering, Topic Modeling (LDA), Recommenders (ALS) & Pattern Mining**.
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

Discover latent structure, customer segments, personalized recommendations, and market-basket rules at petabyte scale using `pyspark.ml.clustering` (`KMeans`, `BisectingKMeans`, `GaussianMixture`, `LDA`, `PowerIterationClustering`), `pyspark.ml.recommendation.ALS`, and `pyspark.ml.fpm` (`FPGrowth`, `PrefixSpan`).

```mermaid
flowchart LR
    M1["04.1: 01_centroid_and_hierarchical..."] --> M2["04.2: 02_probabilistic_clustering_..."]
    M2 --> M3["04.3: 03_collaborative_filtering_m..."]
    M3 --> M4["04.4: 04_frequent_pattern_mining_f..."]
```

---

## Sub-Modules Index

| Lesson | Sub-Module Directory | Core Concepts & PySpark ML APIs | Official URLs Mapped |
| :---: | :--- | :--- | :---: |
| **04.1** | [`01_centroid_and_hierarchical_clustering_kmeans_and_bisecting_kmeans`](./01_centroid_and_hierarchical_clustering_kmeans_and_bisecting_kmeans/README.md) | Scalable `k-means\|\|` initialization, cosine vs Euclidean distance, divisive hierarchical `BisectingKMeans`, and Silhouette score optimization | **7** |
| **04.2** | [`02_probabilistic_clustering_gmm_latent_dirichlet_allocation_and_pic`](./02_probabilistic_clustering_gmm_latent_dirichlet_allocation_and_pic/README.md) | Soft multivariate Gaussian assignments (`GaussianMixture.summary.probability`), variational/EM `LDA` topic extraction (`describeTopics`), and spectral `PowerIterationClustering` | **8** |
| **04.3** | [`03_collaborative_filtering_matrix_factorization_with_als`](./03_collaborative_filtering_matrix_factorization_with_als/README.md) | Alternating Least Squares (`ALS`) latent user/item factors, explicit ratings vs implicit interaction confidence (`implicitPrefs=True`), `coldStartStrategy='drop'`, and `recommendForAllUsers` | **3** |
| **04.4** | [`04_frequent_pattern_mining_fpgrowth_association_rules_and_prefixspan`](./04_frequent_pattern_mining_fpgrowth_association_rules_and_prefixspan/README.md) | Suffix-tree FP-tree frequent itemsets (`freqItemsets`), lift/confidence `associationRules`, and sequential pattern mining with `PrefixSpan` | **4** |
