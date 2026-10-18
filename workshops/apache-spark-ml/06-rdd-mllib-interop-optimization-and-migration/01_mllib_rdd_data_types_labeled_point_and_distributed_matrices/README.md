# 06.1 — RDD `pyspark.mllib` Data Types (`LabeledPoint`), Statistics & Distributed Matrices (`RowMatrix`, `BlockMatrix`)

> **Theme:** Apache Spark ML & PySpark ML — Guides & Python API Reference


> ⏱️ **Estimated Time:** 25–35 mins | 📊 **Level:** Intermediate | 💰 **Cost:** Free Local Mode (`uv` + `local[*]`) / <$0.10 on GCP Dataproc Serverless

## 💡 Why This Matters

When datasets grow beyond single-node RAM into hundreds of millions of rows, single-machine ML pipelines fail with out-of-memory errors. **RDD `pyspark.mllib` Data Types (`LabeledPoint`), Statistics & Distributed Matrices (`RowMatrix`, `BlockMatrix`)** lets you process, featurize, and train models across distributed partitions in parallel—without writing low-level MapReduce code or risking training-to-test data leakage.

## 🎯 Learning Objectives

By completing **RDD `pyspark.mllib` Data Types (`LabeledPoint`), Statistics & Distributed Matrices (`RowMatrix`, `BlockMatrix`)**, you will be able to:
1. **Understand the Core Architecture:** Explain the intuition, execution model, and real-world use cases behind **RDD `pyspark.mllib` Data Types (`LabeledPoint`), Statistics & Distributed Matrices (`RowMatrix`, `BlockMatrix`)**.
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

This lesson covers **RDD `LabeledPoint`, `Statistics.colStats`, and distributed linear algebra across `RowMatrix`, `IndexedRowMatrix`, `CoordinateMatrix`, and `BlockMatrix`** within Apache Spark's DataFrame-based Machine Learning engine (`pyspark.ml`).

### Distributed Execution & Pipeline Topology

```mermaid
flowchart LR
    A["SparkContext RDD[Vector]"] --> B["Statistics.colStats(rdd) &Statistics.corr(rdd)"]
    A --> C["RowMatrix(rdd).computeSVD(k=2) & computePrincipalComponents(k=2)"]
    D["CoordinateMatrix(entries_rdd)"] --> E["toBlockMatrix().multiply(other)"]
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
| 🐍 **Standalone PySpark CLI Demo** | [`demo.py`](./demo.py) | `uv run --directory workshops/apache-spark-ml python 06-rdd-mllib-interop-optimization-and-migration/01_mllib_rdd_data_types_labeled_point_and_distributed_matrices/demo.py` |
| 🛠️ **Hands-On Exercise & Solution** | [`exercise.py`](./exercise.py) & [`solution.py`](./solution.py) | `uv run --directory workshops/apache-spark-ml python 06-rdd-mllib-interop-optimization-and-migration/01_mllib_rdd_data_types_labeled_point_and_distributed_matrices/solution.py` |

---

## 3. Official Apache Spark ML Documentation References (`46` URLs)

All official documentation URLs covered in this lesson:

| # | API / Guide Symbol | Documentation Category | Official Documentation URL |
| :---: | :--- | :--- | :--- |
| 1 | `pyspark.mllib.feature.ChiSqSelector` | PySpark Python API Reference | [pyspark.mllib.feature.ChiSqSelector.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.feature.ChiSqSelector.html) |
| 2 | `pyspark.mllib.feature.ChiSqSelectorModel` | PySpark Python API Reference | [pyspark.mllib.feature.ChiSqSelectorModel.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.feature.ChiSqSelectorModel.html) |
| 3 | `pyspark.mllib.feature.ElementwiseProduct` | PySpark Python API Reference | [pyspark.mllib.feature.ElementwiseProduct.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.feature.ElementwiseProduct.html) |
| 4 | `pyspark.mllib.feature.HashingTF` | PySpark Python API Reference | [pyspark.mllib.feature.HashingTF.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.feature.HashingTF.html) |
| 5 | `pyspark.mllib.feature.IDF` | PySpark Python API Reference | [pyspark.mllib.feature.IDF.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.feature.IDF.html) |
| 6 | `pyspark.mllib.feature.IDFModel` | PySpark Python API Reference | [pyspark.mllib.feature.IDFModel.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.feature.IDFModel.html) |
| 7 | `pyspark.mllib.feature.Normalizer` | PySpark Python API Reference | [pyspark.mllib.feature.Normalizer.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.feature.Normalizer.html) |
| 8 | `pyspark.mllib.feature.StandardScaler` | PySpark Python API Reference | [pyspark.mllib.feature.StandardScaler.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.feature.StandardScaler.html) |
| 9 | `pyspark.mllib.feature.StandardScalerModel` | PySpark Python API Reference | [pyspark.mllib.feature.StandardScalerModel.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.feature.StandardScalerModel.html) |
| 10 | `pyspark.mllib.feature.Word2Vec` | PySpark Python API Reference | [pyspark.mllib.feature.Word2Vec.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.feature.Word2Vec.html) |
| 11 | `pyspark.mllib.feature.Word2VecModel` | PySpark Python API Reference | [pyspark.mllib.feature.Word2VecModel.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.feature.Word2VecModel.html) |
| 12 | `pyspark.mllib.linalg.DenseMatrix` | PySpark Python API Reference | [pyspark.mllib.linalg.DenseMatrix.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.linalg.DenseMatrix.html) |
| 13 | `pyspark.mllib.linalg.DenseVector` | PySpark Python API Reference | [pyspark.mllib.linalg.DenseVector.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.linalg.DenseVector.html) |
| 14 | `pyspark.mllib.linalg.Matrices` | PySpark Python API Reference | [pyspark.mllib.linalg.Matrices.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.linalg.Matrices.html) |
| 15 | `pyspark.mllib.linalg.Matrix` | PySpark Python API Reference | [pyspark.mllib.linalg.Matrix.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.linalg.Matrix.html) |
| 16 | `pyspark.mllib.linalg.QRDecomposition` | PySpark Python API Reference | [pyspark.mllib.linalg.QRDecomposition.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.linalg.QRDecomposition.html) |
| 17 | `pyspark.mllib.linalg.SparseMatrix` | PySpark Python API Reference | [pyspark.mllib.linalg.SparseMatrix.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.linalg.SparseMatrix.html) |
| 18 | `pyspark.mllib.linalg.SparseVector` | PySpark Python API Reference | [pyspark.mllib.linalg.SparseVector.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.linalg.SparseVector.html) |
| 19 | `pyspark.mllib.linalg.Vector` | PySpark Python API Reference | [pyspark.mllib.linalg.Vector.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.linalg.Vector.html) |
| 20 | `pyspark.mllib.linalg.Vectors` | PySpark Python API Reference | [pyspark.mllib.linalg.Vectors.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.linalg.Vectors.html) |
| 21 | `pyspark.mllib.linalg.distributed.BlockMatrix` | PySpark Python API Reference | [pyspark.mllib.linalg.distributed.BlockMatrix.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.linalg.distributed.BlockMatrix.html) |
| 22 | `pyspark.mllib.linalg.distributed.CoordinateMatrix` | PySpark Python API Reference | [pyspark.mllib.linalg.distributed.CoordinateMatrix.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.linalg.distributed.CoordinateMatrix.html) |
| 23 | `pyspark.mllib.linalg.distributed.DistributedMatrix` | PySpark Python API Reference | [pyspark.mllib.linalg.distributed.DistributedMatrix.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.linalg.distributed.DistributedMatrix.html) |
| 24 | `pyspark.mllib.linalg.distributed.IndexedRow` | PySpark Python API Reference | [pyspark.mllib.linalg.distributed.IndexedRow.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.linalg.distributed.IndexedRow.html) |
| 25 | `pyspark.mllib.linalg.distributed.IndexedRowMatrix` | PySpark Python API Reference | [pyspark.mllib.linalg.distributed.IndexedRowMatrix.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.linalg.distributed.IndexedRowMatrix.html) |
| 26 | `pyspark.mllib.linalg.distributed.MatrixEntry` | PySpark Python API Reference | [pyspark.mllib.linalg.distributed.MatrixEntry.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.linalg.distributed.MatrixEntry.html) |
| 27 | `pyspark.mllib.linalg.distributed.RowMatrix` | PySpark Python API Reference | [pyspark.mllib.linalg.distributed.RowMatrix.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.linalg.distributed.RowMatrix.html) |
| 28 | `pyspark.mllib.linalg.distributed.SingularValueDecomposition` | PySpark Python API Reference | [pyspark.mllib.linalg.distributed.SingularValueDecomposition.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.linalg.distributed.SingularValueDecomposition.html) |
| 29 | `pyspark.mllib.random.RandomRDDs` | PySpark Python API Reference | [pyspark.mllib.random.RandomRDDs.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.random.RandomRDDs.html) |
| 30 | `pyspark.mllib.stat.ChiSqTestResult` | PySpark Python API Reference | [pyspark.mllib.stat.ChiSqTestResult.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.stat.ChiSqTestResult.html) |
| 31 | `pyspark.mllib.stat.KernelDensity` | PySpark Python API Reference | [pyspark.mllib.stat.KernelDensity.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.stat.KernelDensity.html) |
| 32 | `pyspark.mllib.stat.KolmogorovSmirnovTestResult` | PySpark Python API Reference | [pyspark.mllib.stat.KolmogorovSmirnovTestResult.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.stat.KolmogorovSmirnovTestResult.html) |
| 33 | `pyspark.mllib.stat.MultivariateGaussian` | PySpark Python API Reference | [pyspark.mllib.stat.MultivariateGaussian.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.stat.MultivariateGaussian.html) |
| 34 | `pyspark.mllib.stat.Statistics` | PySpark Python API Reference | [pyspark.mllib.stat.Statistics.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.stat.Statistics.html) |
| 35 | `pyspark.mllib.util.JavaLoader` | PySpark Python API Reference | [pyspark.mllib.util.JavaLoader.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.util.JavaLoader.html) |
| 36 | `pyspark.mllib.util.JavaSaveable` | PySpark Python API Reference | [pyspark.mllib.util.JavaSaveable.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.util.JavaSaveable.html) |
| 37 | `pyspark.mllib.util.Loader` | PySpark Python API Reference | [pyspark.mllib.util.Loader.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.util.Loader.html) |
| 38 | `pyspark.mllib.util.MLUtils` | PySpark Python API Reference | [pyspark.mllib.util.MLUtils.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.util.MLUtils.html) |
| 39 | `pyspark.mllib.util.Saveable` | PySpark Python API Reference | [pyspark.mllib.util.Saveable.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.util.Saveable.html) |
| 40 | `pyspark.mllib` | PySpark Python API Reference | [pyspark.mllib.html](https://spark.apache.org/docs/latest/api/python/reference/pyspark.mllib.html) |
| 41 | `mllib-collaborative-filtering` | RDD MLlib Guide | [mllib-collaborative-filtering.html](https://spark.apache.org/docs/latest/mllib-collaborative-filtering.html) |
| 42 | `mllib-data-types` | RDD MLlib Guide | [mllib-data-types.html](https://spark.apache.org/docs/latest/mllib-data-types.html) |
| 43 | `mllib-feature-extraction` | RDD MLlib Guide | [mllib-feature-extraction.html](https://spark.apache.org/docs/latest/mllib-feature-extraction.html) |
| 44 | `mllib-frequent-pattern-mining` | RDD MLlib Guide | [mllib-frequent-pattern-mining.html](https://spark.apache.org/docs/latest/mllib-frequent-pattern-mining.html) |
| 45 | `mllib-guide` | RDD MLlib Guide | [mllib-guide.html](https://spark.apache.org/docs/latest/mllib-guide.html) |
| 46 | `mllib-statistics` | RDD MLlib Guide | [mllib-statistics.html](https://spark.apache.org/docs/latest/mllib-statistics.html) |
