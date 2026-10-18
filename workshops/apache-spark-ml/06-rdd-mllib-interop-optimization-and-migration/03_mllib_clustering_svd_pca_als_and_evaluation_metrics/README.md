# 06.3 — RDD `pyspark.mllib` Clustering (`KMeans`, `GMM`, `LDA`), Collaborative Filtering (`ALS`) & Evaluation Metrics

> **Theme:** Apache Spark ML & PySpark ML — Guides & Python API Reference


> ⏱️ **Estimated Time:** 25–35 mins | 📊 **Level:** Intermediate | 💰 **Cost:** Free Local Mode (`uv` + `local[*]`) / <$0.10 on GCP Dataproc Serverless

## 💡 Why This Matters

When datasets grow beyond single-node RAM into hundreds of millions of rows, single-machine ML pipelines fail with out-of-memory errors. **RDD `pyspark.mllib` Clustering (`KMeans`, `GMM`, `LDA`), Collaborative Filtering (`ALS`) & Evaluation Metrics** lets you process, featurize, and train models across distributed partitions in parallel—without writing low-level MapReduce code or risking training-to-test data leakage.

## 🎯 Learning Objectives

By completing **RDD `pyspark.mllib` Clustering (`KMeans`, `GMM`, `LDA`), Collaborative Filtering (`ALS`) & Evaluation Metrics**, you will be able to:
1. **Understand the Core Architecture:** Explain the intuition, execution model, and real-world use cases behind **RDD `pyspark.mllib` Clustering (`KMeans`, `GMM`, `LDA`), Collaborative Filtering (`ALS`) & Evaluation Metrics**.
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

This lesson covers **Evaluating RDD models with `BinaryClassificationMetrics`, `MulticlassMetrics`, `RegressionMetrics`, and `RankingMetrics`, plus RDD `KMeans` and `MatrixFactorizationModel`** within Apache Spark's DataFrame-based Machine Learning engine (`pyspark.ml`).

### Distributed Execution & Pipeline Topology

```mermaid
flowchart LR
    A["RDD[(score, label)]"] --> B["BinaryClassificationMetrics(scoreAndLabels) -> areaUnderROC"]
    C["RDD[(prediction, label)]"] --> D["MulticlassMetrics(predAndLabels) -> confusionMatrix()"]
    E["RDD[Vector]"] --> F["mllib.clustering.KMeans.train(rdd, k=3)"]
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
| 🐍 **Standalone PySpark CLI Demo** | [`demo.py`](./demo.py) | `uv run --directory workshops/apache-spark-ml python 06-rdd-mllib-interop-optimization-and-migration/03_mllib_clustering_svd_pca_als_and_evaluation_metrics/demo.py` |
| 🛠️ **Hands-On Exercise & Solution** | [`exercise.py`](./exercise.py) & [`solution.py`](./solution.py) | `uv run --directory workshops/apache-spark-ml python 06-rdd-mllib-interop-optimization-and-migration/03_mllib_clustering_svd_pca_als_and_evaluation_metrics/solution.py` |

---

## 3. Official Apache Spark ML Documentation References (`28` URLs)

All official documentation URLs covered in this lesson:

| # | API / Guide Symbol | Documentation Category | Official Documentation URL |
| :---: | :--- | :--- | :--- |
| 1 | `pyspark.mllib.clustering.BisectingKMeans` | PySpark Python API Reference | [pyspark.mllib.clustering.BisectingKMeans.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.clustering.BisectingKMeans.html) |
| 2 | `pyspark.mllib.clustering.BisectingKMeansModel` | PySpark Python API Reference | [pyspark.mllib.clustering.BisectingKMeansModel.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.clustering.BisectingKMeansModel.html) |
| 3 | `pyspark.mllib.clustering.GaussianMixture` | PySpark Python API Reference | [pyspark.mllib.clustering.GaussianMixture.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.clustering.GaussianMixture.html) |
| 4 | `pyspark.mllib.clustering.GaussianMixtureModel` | PySpark Python API Reference | [pyspark.mllib.clustering.GaussianMixtureModel.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.clustering.GaussianMixtureModel.html) |
| 5 | `pyspark.mllib.clustering.KMeans` | PySpark Python API Reference | [pyspark.mllib.clustering.KMeans.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.clustering.KMeans.html) |
| 6 | `pyspark.mllib.clustering.KMeansModel` | PySpark Python API Reference | [pyspark.mllib.clustering.KMeansModel.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.clustering.KMeansModel.html) |
| 7 | `pyspark.mllib.clustering.LDA` | PySpark Python API Reference | [pyspark.mllib.clustering.LDA.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.clustering.LDA.html) |
| 8 | `pyspark.mllib.clustering.LDAModel` | PySpark Python API Reference | [pyspark.mllib.clustering.LDAModel.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.clustering.LDAModel.html) |
| 9 | `pyspark.mllib.clustering.PowerIterationClustering` | PySpark Python API Reference | [pyspark.mllib.clustering.PowerIterationClustering.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.clustering.PowerIterationClustering.html) |
| 10 | `pyspark.mllib.clustering.PowerIterationClusteringModel` | PySpark Python API Reference | [pyspark.mllib.clustering.PowerIterationClusteringModel.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.clustering.PowerIterationClusteringModel.html) |
| 11 | `pyspark.mllib.clustering.StreamingKMeans` | PySpark Python API Reference | [pyspark.mllib.clustering.StreamingKMeans.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.clustering.StreamingKMeans.html) |
| 12 | `pyspark.mllib.clustering.StreamingKMeansModel` | PySpark Python API Reference | [pyspark.mllib.clustering.StreamingKMeansModel.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.clustering.StreamingKMeansModel.html) |
| 13 | `pyspark.mllib.evaluation.BinaryClassificationMetrics` | PySpark Python API Reference | [pyspark.mllib.evaluation.BinaryClassificationMetrics.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.evaluation.BinaryClassificationMetrics.html) |
| 14 | `pyspark.mllib.evaluation.MulticlassMetrics` | PySpark Python API Reference | [pyspark.mllib.evaluation.MulticlassMetrics.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.evaluation.MulticlassMetrics.html) |
| 15 | `pyspark.mllib.evaluation.MultilabelMetrics` | PySpark Python API Reference | [pyspark.mllib.evaluation.MultilabelMetrics.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.evaluation.MultilabelMetrics.html) |
| 16 | `pyspark.mllib.evaluation.RankingMetrics` | PySpark Python API Reference | [pyspark.mllib.evaluation.RankingMetrics.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.evaluation.RankingMetrics.html) |
| 17 | `pyspark.mllib.evaluation.RegressionMetrics` | PySpark Python API Reference | [pyspark.mllib.evaluation.RegressionMetrics.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.evaluation.RegressionMetrics.html) |
| 18 | `pyspark.mllib.fpm.FPGrowth` | PySpark Python API Reference | [pyspark.mllib.fpm.FPGrowth.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.fpm.FPGrowth.html) |
| 19 | `pyspark.mllib.fpm.FPGrowthModel` | PySpark Python API Reference | [pyspark.mllib.fpm.FPGrowthModel.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.fpm.FPGrowthModel.html) |
| 20 | `pyspark.mllib.fpm.PrefixSpan` | PySpark Python API Reference | [pyspark.mllib.fpm.PrefixSpan.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.fpm.PrefixSpan.html) |
| 21 | `pyspark.mllib.fpm.PrefixSpanModel` | PySpark Python API Reference | [pyspark.mllib.fpm.PrefixSpanModel.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.fpm.PrefixSpanModel.html) |
| 22 | `pyspark.mllib.recommendation.ALS` | PySpark Python API Reference | [pyspark.mllib.recommendation.ALS.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.recommendation.ALS.html) |
| 23 | `pyspark.mllib.recommendation.MatrixFactorizationModel` | PySpark Python API Reference | [pyspark.mllib.recommendation.MatrixFactorizationModel.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.recommendation.MatrixFactorizationModel.html) |
| 24 | `pyspark.mllib.recommendation.Rating` | PySpark Python API Reference | [pyspark.mllib.recommendation.Rating.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.recommendation.Rating.html) |
| 25 | `pyspark.mllib.stat.MultivariateStatisticalSummary` | PySpark Python API Reference | [pyspark.mllib.stat.MultivariateStatisticalSummary.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.stat.MultivariateStatisticalSummary.html) |
| 26 | `mllib-clustering` | RDD MLlib Guide | [mllib-clustering.html](https://spark.apache.org/docs/latest/mllib-clustering.html) |
| 27 | `mllib-dimensionality-reduction` | RDD MLlib Guide | [mllib-dimensionality-reduction.html](https://spark.apache.org/docs/latest/mllib-dimensionality-reduction.html) |
| 28 | `mllib-evaluation-metrics` | RDD MLlib Guide | [mllib-evaluation-metrics.html](https://spark.apache.org/docs/latest/mllib-evaluation-metrics.html) |
