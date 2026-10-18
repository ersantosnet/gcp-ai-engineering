# 04.1 — Centroid & Hierarchical Divisive Clustering (`KMeans||` & `BisectingKMeans`)

> **Theme:** Apache Spark ML & PySpark ML — Guides & Python API Reference


> ⏱️ **Estimated Time:** 25–35 mins | 📊 **Level:** Intermediate | 💰 **Cost:** Free Local Mode (`uv` + `local[*]`) / <$0.10 on GCP Dataproc Serverless

## 💡 Why This Matters

When datasets grow beyond single-node RAM into hundreds of millions of rows, single-machine ML pipelines fail with out-of-memory errors. **Centroid & Hierarchical Divisive Clustering (`KMeans||` & `BisectingKMeans`)** lets you process, featurize, and train models across distributed partitions in parallel—without writing low-level MapReduce code or risking training-to-test data leakage.

## 🎯 Learning Objectives

By completing **Centroid & Hierarchical Divisive Clustering (`KMeans||` & `BisectingKMeans`)**, you will be able to:
1. **Understand the Core Architecture:** Explain the intuition, execution model, and real-world use cases behind **Centroid & Hierarchical Divisive Clustering (`KMeans||` & `BisectingKMeans`)**.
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

---

## 1. Technical Lecture & Architectural Deep Dive

This lesson covers **Scalable `k-means||` initialization, cosine vs Euclidean distance, divisive hierarchical `BisectingKMeans`, and Silhouette score optimization** within Apache Spark's DataFrame-based Machine Learning engine (`pyspark.ml`).

### Distributed Execution & Pipeline Topology

```mermaid
flowchart LR
    A["Standardized Customer Behavior Vectors"] --> B["KMeans(k=2..6, initMode='k-means||')"]
    A --> C["BisectingKMeans(k=4, minDivisibleClusterSize=5)"]
    B --> D["ClusteringEvaluator(metricName='silhouette')"]
    C --> D
```

### Key Engineering & Production Rules (`gcp-spark` & `ml-best-practices`)
1. **Zero Data Leakage (`randomSplit` Before `.fit()`):** Always split your Spark `DataFrame` into `train_df` and `test_df` **before** fitting any `Estimator` (`Imputer`, `StringIndexer`, `StandardScaler`, `TargetEncoder`, or `CrossValidator`).
2. **Correct Vector Unpacking (`pyspark.ml.functions.vector_to_array`):** Always import `vector_to_array` and `array_to_vector` from `pyspark.ml.functions` (never `pyspark.sql.functions`) when converting `VectorUDT` columns (`features`, `rawPrediction`, `probability`) into native SQL `ARRAY<DOUBLE>` columns for BigQuery or BigLake Iceberg storage.
3. **Driver Memory Protection:** Never call `.toPandas()` or `.collect()` on un-aggregated distributed DataFrames. Always aggregate in Spark (`groupBy().agg()`, `Summarizer.metrics()`) or apply `.limit(N).toPandas()` before plotting with Matplotlib.

---

## 2. Sub-Module Deliverables Bundle

| Deliverable | File | How to Run |
| :--- | :--- | :--- |
| 📓 **Interactive Dual-Mode Notebook** | [`demo.ipynb`](./demo.ipynb) | Open in VS Code Jupyter (`workshops/apache-spark-ml/.venv`) or upload to **GCP Dataproc Serverless / BigQuery Studio Colab Enterprise** |
| 🐍 **Standalone PySpark CLI Demo** | [`demo.py`](./demo.py) | `uv run --directory workshops/apache-spark-ml python 04-clustering-recommenders-and-pattern-mining/01_centroid_and_hierarchical_clustering_kmeans_and_bisecting_kmeans/demo.py` |
| 🛠️ **Hands-On Exercise & Solution** | [`exercise.py`](./exercise.py) & [`solution.py`](./solution.py) | `uv run --directory workshops/apache-spark-ml python 04-clustering-recommenders-and-pattern-mining/01_centroid_and_hierarchical_clustering_kmeans_and_bisecting_kmeans/solution.py` |

---

## 3. Official Apache Spark ML Documentation References (`7` URLs)

All official documentation URLs covered in this lesson:

| # | API / Guide Symbol | Documentation Category | Official Documentation URL |
| :---: | :--- | :--- | :--- |
| 1 | `pyspark.ml.clustering.BisectingKMeans` | PySpark Python API Reference | [pyspark.ml.clustering.BisectingKMeans.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.clustering.BisectingKMeans.html) |
| 2 | `pyspark.ml.clustering.BisectingKMeansModel` | PySpark Python API Reference | [pyspark.ml.clustering.BisectingKMeansModel.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.clustering.BisectingKMeansModel.html) |
| 3 | `pyspark.ml.clustering.BisectingKMeansSummary` | PySpark Python API Reference | [pyspark.ml.clustering.BisectingKMeansSummary.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.clustering.BisectingKMeansSummary.html) |
| 4 | `pyspark.ml.clustering.KMeans` | PySpark Python API Reference | [pyspark.ml.clustering.KMeans.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.clustering.KMeans.html) |
| 5 | `pyspark.ml.clustering.KMeansModel` | PySpark Python API Reference | [pyspark.ml.clustering.KMeansModel.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.clustering.KMeansModel.html) |
| 6 | `pyspark.ml.clustering.KMeansSummary` | PySpark Python API Reference | [pyspark.ml.clustering.KMeansSummary.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.clustering.KMeansSummary.html) |
| 7 | `ml-clustering` | Spark ML User Guide | [ml-clustering.html](https://spark.apache.org/docs/latest/ml-clustering.html) |
