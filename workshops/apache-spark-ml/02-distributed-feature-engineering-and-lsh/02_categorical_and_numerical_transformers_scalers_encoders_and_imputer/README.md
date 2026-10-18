# 02.2 — Categorical & Numerical Transformers (`StringIndexer`, `OneHotEncoder`, `TargetEncoder`, `Scalers`, `Imputer`)

> **Theme:** Apache Spark ML & PySpark ML — Guides & Python API Reference


> ⏱️ **Estimated Time:** 25–35 mins | 📊 **Level:** Intermediate | 💰 **Cost:** Free Local Mode (`uv` + `local[*]`) / <$0.10 on GCP Dataproc Serverless

## 💡 Why This Matters

When datasets grow beyond single-node RAM into hundreds of millions of rows, single-machine ML pipelines fail with out-of-memory errors. **Categorical & Numerical Transformers (`StringIndexer`, `OneHotEncoder`, `TargetEncoder`, `Scalers`, `Imputer`)** lets you process, featurize, and train models across distributed partitions in parallel—without writing low-level MapReduce code or risking training-to-test data leakage.

## 🎯 Learning Objectives

By completing **Categorical & Numerical Transformers (`StringIndexer`, `OneHotEncoder`, `TargetEncoder`, `Scalers`, `Imputer`)**, you will be able to:
1. **Understand the Core Architecture:** Explain the intuition, execution model, and real-world use cases behind **Categorical & Numerical Transformers (`StringIndexer`, `OneHotEncoder`, `TargetEncoder`, `Scalers`, `Imputer`)**.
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

This lesson covers **Null imputation (`Imputer`), high-cardinality encoding (`TargetEncoder` vs `OneHotEncoder`), outlier-resistant scaling (`RobustScaler`), and discretization** within Apache Spark's DataFrame-based Machine Learning engine (`pyspark.ml`).

### Distributed Execution & Pipeline Topology

```mermaid
flowchart LR
    A["Raw Tabular Columns (Nulls + Categoricals)"] --> B["Imputer(strategy='median')"]
    B --> C["StringIndexer(handleInvalid='keep')"]
    C --> D["OneHotEncoder + TargetEncoder(smoothing=10)"]
    D --> E["RobustScaler(withScaling=True, withCentering=True)"]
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
| 🐍 **Standalone PySpark CLI Demo** | [`demo.py`](./demo.py) | `uv run --directory workshops/apache-spark-ml python 02-distributed-feature-engineering-and-lsh/02_categorical_and_numerical_transformers_scalers_encoders_and_imputer/demo.py` |
| 🛠️ **Hands-On Exercise & Solution** | [`exercise.py`](./exercise.py) & [`solution.py`](./solution.py) | `uv run --directory workshops/apache-spark-ml python 02-distributed-feature-engineering-and-lsh/02_categorical_and_numerical_transformers_scalers_encoders_and_imputer/solution.py` |

---

## 3. Official Apache Spark ML Documentation References (`24` URLs)

All official documentation URLs covered in this lesson:

| # | API / Guide Symbol | Documentation Category | Official Documentation URL |
| :---: | :--- | :--- | :--- |
| 1 | `pyspark.ml.feature.Binarizer` | PySpark Python API Reference | [pyspark.ml.feature.Binarizer.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.feature.Binarizer.html) |
| 2 | `pyspark.ml.feature.Bucketizer` | PySpark Python API Reference | [pyspark.ml.feature.Bucketizer.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.feature.Bucketizer.html) |
| 3 | `pyspark.ml.feature.ElementwiseProduct` | PySpark Python API Reference | [pyspark.ml.feature.ElementwiseProduct.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.feature.ElementwiseProduct.html) |
| 4 | `pyspark.ml.feature.Imputer` | PySpark Python API Reference | [pyspark.ml.feature.Imputer.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.feature.Imputer.html) |
| 5 | `pyspark.ml.feature.ImputerModel` | PySpark Python API Reference | [pyspark.ml.feature.ImputerModel.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.feature.ImputerModel.html) |
| 6 | `pyspark.ml.feature.IndexToString` | PySpark Python API Reference | [pyspark.ml.feature.IndexToString.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.feature.IndexToString.html) |
| 7 | `pyspark.ml.feature.Interaction` | PySpark Python API Reference | [pyspark.ml.feature.Interaction.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.feature.Interaction.html) |
| 8 | `pyspark.ml.feature.MaxAbsScaler` | PySpark Python API Reference | [pyspark.ml.feature.MaxAbsScaler.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.feature.MaxAbsScaler.html) |
| 9 | `pyspark.ml.feature.MaxAbsScalerModel` | PySpark Python API Reference | [pyspark.ml.feature.MaxAbsScalerModel.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.feature.MaxAbsScalerModel.html) |
| 10 | `pyspark.ml.feature.MinMaxScaler` | PySpark Python API Reference | [pyspark.ml.feature.MinMaxScaler.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.feature.MinMaxScaler.html) |
| 11 | `pyspark.ml.feature.MinMaxScalerModel` | PySpark Python API Reference | [pyspark.ml.feature.MinMaxScalerModel.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.feature.MinMaxScalerModel.html) |
| 12 | `pyspark.ml.feature.Normalizer` | PySpark Python API Reference | [pyspark.ml.feature.Normalizer.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.feature.Normalizer.html) |
| 13 | `pyspark.ml.feature.OneHotEncoder` | PySpark Python API Reference | [pyspark.ml.feature.OneHotEncoder.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.feature.OneHotEncoder.html) |
| 14 | `pyspark.ml.feature.OneHotEncoderModel` | PySpark Python API Reference | [pyspark.ml.feature.OneHotEncoderModel.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.feature.OneHotEncoderModel.html) |
| 15 | `pyspark.ml.feature.PolynomialExpansion` | PySpark Python API Reference | [pyspark.ml.feature.PolynomialExpansion.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.feature.PolynomialExpansion.html) |
| 16 | `pyspark.ml.feature.QuantileDiscretizer` | PySpark Python API Reference | [pyspark.ml.feature.QuantileDiscretizer.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.feature.QuantileDiscretizer.html) |
| 17 | `pyspark.ml.feature.RobustScaler` | PySpark Python API Reference | [pyspark.ml.feature.RobustScaler.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.feature.RobustScaler.html) |
| 18 | `pyspark.ml.feature.RobustScalerModel` | PySpark Python API Reference | [pyspark.ml.feature.RobustScalerModel.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.feature.RobustScalerModel.html) |
| 19 | `pyspark.ml.feature.StandardScaler` | PySpark Python API Reference | [pyspark.ml.feature.StandardScaler.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.feature.StandardScaler.html) |
| 20 | `pyspark.ml.feature.StandardScalerModel` | PySpark Python API Reference | [pyspark.ml.feature.StandardScalerModel.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.feature.StandardScalerModel.html) |
| 21 | `pyspark.ml.feature.StringIndexer` | PySpark Python API Reference | [pyspark.ml.feature.StringIndexer.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.feature.StringIndexer.html) |
| 22 | `pyspark.ml.feature.StringIndexerModel` | PySpark Python API Reference | [pyspark.ml.feature.StringIndexerModel.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.feature.StringIndexerModel.html) |
| 23 | `pyspark.ml.feature.TargetEncoder` | PySpark Python API Reference | [pyspark.ml.feature.TargetEncoder.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.feature.TargetEncoder.html) |
| 24 | `pyspark.ml.feature.TargetEncoderModel` | PySpark Python API Reference | [pyspark.ml.feature.TargetEncoderModel.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.feature.TargetEncoderModel.html) |
