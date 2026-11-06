# 01.2 — ML Data Sources (`LIBSVM`, `ImageSchema`), Model Persistence & Vector Functions (`vector_to_array`)

> **Theme:** Apache Spark ML & PySpark ML — Guides & Python API Reference


> ⏱️ **Estimated Time:** 25–35 mins | 📊 **Level:** Intermediate | 💰 **Cost:** Free Local Mode (`uv` + `local[*]`) / <$0.10 on GCP Dataproc Serverless

## 💡 Why This Matters

When datasets grow beyond single-node RAM into hundreds of millions of rows, single-machine ML pipelines fail with out-of-memory errors. **ML Data Sources (`LIBSVM`, `ImageSchema`), Model Persistence & Vector Functions (`vector_to_array`)** lets you process, featurize, and train models across distributed partitions in parallel—without writing low-level MapReduce code or risking training-to-test data leakage.

## 🎯 Learning Objectives

By completing **ML Data Sources (`LIBSVM`, `ImageSchema`), Model Persistence & Vector Functions (`vector_to_array`)**, you will be able to:
1. **Understand the Core Architecture:** Explain the intuition, execution model, and real-world use cases behind **ML Data Sources (`LIBSVM`, `ImageSchema`), Model Persistence & Vector Functions (`vector_to_array`)**.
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

This lesson covers **Loading `libsvm` and `image` DataSources, `vector_to_array` vs `array_to_vector`, and `MLWritable` / `MLReadable` persistence** within Apache Spark's DataFrame-based Machine Learning engine (`pyspark.ml`).

### Distributed Execution & Pipeline Topology

```mermaid
flowchart LR
    A["Spark DataFrame (Array&lt;Double&gt;)"] -->|"array_to_vector('arr_col')"| B["VectorUDT Column ('features')"]
    B --> C["Fitted Spark ML Model"]
    C -->|"model.write().overwrite().save(path)"| D["MLReadable / PipelineModel.load(path)"]
    D -->|"vector_to_array('probability')"| E["Native SQL Array&lt;Double&gt; for BI & BigQuery"]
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
| 🐍 **Standalone PySpark CLI Demo** | [`demo.py`](./demo.py) | `uv run --directory workshops/apache-spark-ml python 01-spark-ml-pipelines-linalg-and-statistics/02_ml_data_sources_libsvm_images_and_vector_functions/demo.py` |
| 🛠️ **Hands-On Exercise & Solution** | [`exercise.py`](./exercise.py) & [`solution.py`](./solution.py) | `uv run --directory workshops/apache-spark-ml python 01-spark-ml-pipelines-linalg-and-statistics/02_ml_data_sources_libsvm_images_and_vector_functions/solution.py` |

---

## 3. Official Apache Spark ML Documentation References (`18` URLs)

All official documentation URLs covered in this lesson:

| # | API / Guide Symbol | Documentation Category | Official Documentation URL |
| :---: | :--- | :--- | :--- |
| 1 | `pyspark.ml.functions.array_to_vector` | PySpark Python API Reference | [pyspark.ml.functions.array_to_vector.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.functions.array_to_vector.html) |
| 2 | `pyspark.ml.functions.predict_batch_udf` | PySpark Python API Reference | [pyspark.ml.functions.predict_batch_udf.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.functions.predict_batch_udf.html) |
| 3 | `pyspark.ml.functions.vector_to_array` | PySpark Python API Reference | [pyspark.ml.functions.vector_to_array.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.functions.vector_to_array.html) |
| 4 | `pyspark.ml.image.ImageSchema` | PySpark Python API Reference | [pyspark.ml.image.ImageSchema.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.image.ImageSchema.html) |
| 5 | `pyspark.ml.image._ImageSchema` | PySpark Python API Reference | [pyspark.ml.image._ImageSchema.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.image._ImageSchema.html) |
| 6 | `pyspark.ml.util.BaseReadWrite` | PySpark Python API Reference | [pyspark.ml.util.BaseReadWrite.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.util.BaseReadWrite.html) |
| 7 | `pyspark.ml.util.DefaultParamsReadable` | PySpark Python API Reference | [pyspark.ml.util.DefaultParamsReadable.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.util.DefaultParamsReadable.html) |
| 8 | `pyspark.ml.util.DefaultParamsReader` | PySpark Python API Reference | [pyspark.ml.util.DefaultParamsReader.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.util.DefaultParamsReader.html) |
| 9 | `pyspark.ml.util.DefaultParamsWritable` | PySpark Python API Reference | [pyspark.ml.util.DefaultParamsWritable.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.util.DefaultParamsWritable.html) |
| 10 | `pyspark.ml.util.DefaultParamsWriter` | PySpark Python API Reference | [pyspark.ml.util.DefaultParamsWriter.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.util.DefaultParamsWriter.html) |
| 11 | `pyspark.ml.util.GeneralMLWriter` | PySpark Python API Reference | [pyspark.ml.util.GeneralMLWriter.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.util.GeneralMLWriter.html) |
| 12 | `pyspark.ml.util.HasTrainingSummary` | PySpark Python API Reference | [pyspark.ml.util.HasTrainingSummary.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.util.HasTrainingSummary.html) |
| 13 | `pyspark.ml.util.Identifiable` | PySpark Python API Reference | [pyspark.ml.util.Identifiable.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.util.Identifiable.html) |
| 14 | `pyspark.ml.util.MLReadable` | PySpark Python API Reference | [pyspark.ml.util.MLReadable.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.util.MLReadable.html) |
| 15 | `pyspark.ml.util.MLReader` | PySpark Python API Reference | [pyspark.ml.util.MLReader.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.util.MLReader.html) |
| 16 | `pyspark.ml.util.MLWritable` | PySpark Python API Reference | [pyspark.ml.util.MLWritable.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.util.MLWritable.html) |
| 17 | `pyspark.ml.util.MLWriter` | PySpark Python API Reference | [pyspark.ml.util.MLWriter.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.util.MLWriter.html) |
| 18 | `ml-datasource` | Spark ML User Guide | [ml-datasource.html](https://spark.apache.org/docs/latest/ml-datasource.html) |
