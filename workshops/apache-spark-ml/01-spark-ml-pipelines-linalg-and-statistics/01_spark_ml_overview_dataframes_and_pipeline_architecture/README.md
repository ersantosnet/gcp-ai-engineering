# 01.1 — Spark ML Overview, DataFrames & Pipeline Architecture (`Estimator`, `Transformer`, `ParamMap`)

> **Theme:** Apache Spark ML & PySpark ML — Guides & Python API Reference


> ⏱️ **Estimated Time:** 25–35 mins | 📊 **Level:** Intermediate | 💰 **Cost:** Free Local Mode (`uv` + `local[*]`) / <$0.10 on GCP Dataproc Serverless

## 💡 Why This Matters

When datasets grow beyond single-node RAM into hundreds of millions of rows, single-machine ML pipelines fail with out-of-memory errors. **Spark ML Overview, DataFrames & Pipeline Architecture (`Estimator`, `Transformer`, `ParamMap`)** lets you process, featurize, and train models across distributed partitions in parallel—without writing low-level MapReduce code or risking training-to-test data leakage.

## 🎯 Learning Objectives

By completing **Spark ML Overview, DataFrames & Pipeline Architecture (`Estimator`, `Transformer`, `ParamMap`)**, you will be able to:
1. **Understand the Core Architecture:** Explain the intuition, execution model, and real-world use cases behind **Spark ML Overview, DataFrames & Pipeline Architecture (`Estimator`, `Transformer`, `ParamMap`)**.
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

This lesson covers **DataFrame-centric `pyspark.ml.Pipeline`, `Estimator.fit()`, `Transformer.transform()`, `ParamMap`, `Predictor`, and `UnaryTransformer`** within Apache Spark's DataFrame-based Machine Learning engine (`pyspark.ml`).

### Distributed Execution & Pipeline Topology

```mermaid
flowchart LR
    A["Raw Spark DataFrame<br/>(Transactions)"] --> B["train_df, test_df = randomSplit([0.8, 0.2])"]
    B --> C["Pipeline(stages=[Imputer, VectorAssembler, StandardScaler, LogisticRegression])"]
    C -->|"pipeline.fit(train_df)"| D["PipelineModel (Fitted Transformers)"]
    D -->|"model.transform(test_df)"| E["Predictions + vector_to_array(probability)"]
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
| 🐍 **Standalone PySpark CLI Demo** | [`demo.py`](./demo.py) | `uv run --directory workshops/apache-spark-ml python 01-spark-ml-pipelines-linalg-and-statistics/01_spark_ml_overview_dataframes_and_pipeline_architecture/demo.py` |
| 🛠️ **Hands-On Exercise & Solution** | [`exercise.py`](./exercise.py) & [`solution.py`](./solution.py) | `uv run --directory workshops/apache-spark-ml python 01-spark-ml-pipelines-linalg-and-statistics/01_spark_ml_overview_dataframes_and_pipeline_architecture/solution.py` |

---

## 3. Official Apache Spark ML Documentation References (`14` URLs)

All official documentation URLs covered in this lesson:

| # | API / Guide Symbol | Documentation Category | Official Documentation URL |
| :---: | :--- | :--- | :--- |
| 1 | `pyspark.ml.Estimator` | PySpark Python API Reference | [pyspark.ml.Estimator.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.Estimator.html) |
| 2 | `pyspark.ml.Model` | PySpark Python API Reference | [pyspark.ml.Model.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.Model.html) |
| 3 | `pyspark.ml.Pipeline` | PySpark Python API Reference | [pyspark.ml.Pipeline.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.Pipeline.html) |
| 4 | `pyspark.ml.PipelineModel` | PySpark Python API Reference | [pyspark.ml.PipelineModel.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.PipelineModel.html) |
| 5 | `pyspark.ml.PredictionModel` | PySpark Python API Reference | [pyspark.ml.PredictionModel.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.PredictionModel.html) |
| 6 | `pyspark.ml.Predictor` | PySpark Python API Reference | [pyspark.ml.Predictor.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.Predictor.html) |
| 7 | `pyspark.ml.Transformer` | PySpark Python API Reference | [pyspark.ml.Transformer.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.Transformer.html) |
| 8 | `pyspark.ml.UnaryTransformer` | PySpark Python API Reference | [pyspark.ml.UnaryTransformer.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.UnaryTransformer.html) |
| 9 | `pyspark.ml.param.Param` | PySpark Python API Reference | [pyspark.ml.param.Param.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.param.Param.html) |
| 10 | `pyspark.ml.param.Params` | PySpark Python API Reference | [pyspark.ml.param.Params.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.param.Params.html) |
| 11 | `pyspark.ml.param.TypeConverters` | PySpark Python API Reference | [pyspark.ml.param.TypeConverters.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.param.TypeConverters.html) |
| 12 | `pyspark.ml` | PySpark Python API Reference | [pyspark.ml.html](https://spark.apache.org/docs/latest/api/python/reference/pyspark.ml.html) |
| 13 | `ml-guide` | Spark ML User Guide | [ml-guide.html](https://spark.apache.org/docs/latest/ml-guide.html) |
| 14 | `ml-pipeline` | Spark ML User Guide | [ml-pipeline.html](https://spark.apache.org/docs/latest/ml-pipeline.html) |
