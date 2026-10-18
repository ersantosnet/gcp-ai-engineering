# 06.5 — Spark 4.0+ ML Pipelines over Spark Connect (`SparkSession.builder.remote`, `spark.api.mode` & `DataprocSparkSession`)

> **Theme:** Apache Spark ML & PySpark ML — Guides & Python API Reference

> ⏱️ **Estimated Time:** 30–40 mins | 📊 **Level:** Advanced | 💰 **Cost:** Free Local Mode (`uv` + `local[2]`) / <$0.10 on GCP Dataproc Serverless Spark Connect

## 💡 Why This Matters

Prior to Apache Spark 4.0, `pyspark.ml` required a fat JVM driver running in the same process as the Python client, preventing lightweight IDE/microservice clients (`pyspark-client`) from fitting distributed ML pipelines remotely. **Spark 4.0+ ML on Spark Connect** decouples the client from the cluster via gRPC + Apache Arrow (`SparkSession.builder.remote("sc://...")` and Google Cloud `DataprocSparkSession`), executing `Pipeline`, `CrossValidator`, and `Estimator.fit()` server-side while keeping client memory tiny.

## 🎯 Learning Objectives

By completing **Lesson 06.5 — Spark 4.0+ ML Pipelines over Spark Connect**, you will be able to:
1. **Configure Dual-Mode Spark Connect & Classic Sessions:** Build a universal session factory supporting `SPARK_REMOTE` (`sc://localhost:15002`), Google Cloud `DataprocSparkSession`, and local JVM (`local[2]`) execution without accessing deprecated `spark.sparkContext` RDD APIs.
2. **Execute Spark Connect-Safe `pyspark.ml.Pipeline` Workflows:** Fit and evaluate a multi-stage `Pipeline` (`Imputer`, `TargetEncoder`, `VectorAssembler`, `StandardScaler`, `LogisticRegression`, `BinaryClassificationEvaluator`) using pure DataFrame/Connect APIs.
3. **Avoid Spark Connect Anti-Patterns:** Eliminate `spark.sparkContext` calls so the exact same pipeline code runs unmodified on both `spark.api.mode=connect` and `spark.api.mode=classic`.

---

## 1. Architecture & Execution Flow

```mermaid
flowchart LR
    CLIENT["Lightweight Python Client<br/>(pyspark-client / IDE / Cloud Run)"] -->|"gRPC LogicalPlan + Arrow"| SC["Spark Connect Server<br/>(sc://... or DataprocSparkSession)"]
    SC --> FIT["Server-Side Estimator.fit()<br/>(Imputer -> TargetEncoder -> LogisticRegression)"]
    FIT --> EVAL["BinaryClassificationEvaluator<br/>+ vector_to_array(probability)"]
```

---

## 2. Sub-Module Deliverables Bundle

| Deliverable | File | How to Run |
| :--- | :--- | :--- |
| 📓 **Interactive Dual-Mode Notebook** | [`demo.ipynb`](./demo.ipynb) | Open in VS Code Jupyter (`workshops/apache-spark-ml/.venv`) or **GCP Colab Enterprise (`DataprocSparkSession`)** |
| 🐍 **Standalone PySpark CLI Demo** | [`demo.py`](./demo.py) | `uv run --directory workshops/apache-spark-ml python 06-rdd-mllib-interop-optimization-and-migration/05_spark_connect_ml_pipelines/demo.py` |
| 🛠️ **Hands-On Exercise & Solution** | [`exercise.py`](./exercise.py) & [`solution.py`](./solution.py) | `uv run --directory workshops/apache-spark-ml python 06-rdd-mllib-interop-optimization-and-migration/05_spark_connect_ml_pipelines/solution.py` |

---

## 3. Official Apache Spark ML Documentation References

| # | API / Guide Symbol | Documentation Category | Official Documentation URL |
| :---: | :--- | :--- | :--- |
| 1 | `pyspark.ml.Pipeline` | PySpark Python API Reference | [pyspark.ml.Pipeline.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.Pipeline.html) |
| 2 | `pyspark.ml.feature.TargetEncoder` | PySpark Python API Reference | [pyspark.ml.feature.TargetEncoder.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.feature.TargetEncoder.html) |
| 3 | `pyspark.ml.functions.vector_to_array` | PySpark Python API Reference | [pyspark.ml.functions.vector_to_array.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.functions.vector_to_array.html) |
| 4 | `ml-pipeline` | Spark ML User Guide | [ml-pipeline.html](https://spark.apache.org/docs/latest/ml-pipeline.html) |
