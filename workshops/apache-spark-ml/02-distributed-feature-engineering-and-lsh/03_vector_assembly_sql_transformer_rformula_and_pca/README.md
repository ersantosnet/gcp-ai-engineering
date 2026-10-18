# 02.3 — Vector Assembly, `SQLTransformer`, `RFormula`, `VectorSizeHint` & Dimensionality Reduction (`PCA`)

> **Theme:** Apache Spark ML & PySpark ML — Guides & Python API Reference


> ⏱️ **Estimated Time:** 25–35 mins | 📊 **Level:** Intermediate | 💰 **Cost:** Free Local Mode (`uv` + `local[*]`) / <$0.10 on GCP Dataproc Serverless

## 💡 Why This Matters

When datasets grow beyond single-node RAM into hundreds of millions of rows, single-machine ML pipelines fail with out-of-memory errors. **Vector Assembly, `SQLTransformer`, `RFormula`, `VectorSizeHint` & Dimensionality Reduction (`PCA`)** lets you process, featurize, and train models across distributed partitions in parallel—without writing low-level MapReduce code or risking training-to-test data leakage.

## 🎯 Learning Objectives

By completing **Vector Assembly, `SQLTransformer`, `RFormula`, `VectorSizeHint` & Dimensionality Reduction (`PCA`)**, you will be able to:
1. **Understand the Core Architecture:** Explain the intuition, execution model, and real-world use cases behind **Vector Assembly, `SQLTransformer`, `RFormula`, `VectorSizeHint` & Dimensionality Reduction (`PCA`)**.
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

This lesson covers **Combining heterogeneous columns via `VectorAssembler` (`handleInvalid='keep'`), declarative `SQLTransformer`, Wilkinson `RFormula`, and `PCA` projection** within Apache Spark's DataFrame-based Machine Learning engine (`pyspark.ml`).

### Distributed Execution & Pipeline Topology

```mermaid
flowchart LR
    A["Engineered Columns"] --> B["SQLTransformer(statement='SELECT *, log1p(amount) AS log_amt FROM __THIS__')"]
    B --> C["VectorAssembler / RFormula(formula='label ~ .')"]
    C --> D["PCA(k=3) Orthogonal Projection"]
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
| 🐍 **Standalone PySpark CLI Demo** | [`demo.py`](./demo.py) | `uv run --directory workshops/apache-spark-ml python 02-distributed-feature-engineering-and-lsh/03_vector_assembly_sql_transformer_rformula_and_pca/demo.py` |
| 🛠️ **Hands-On Exercise & Solution** | [`exercise.py`](./exercise.py) & [`solution.py`](./solution.py) | `uv run --directory workshops/apache-spark-ml python 02-distributed-feature-engineering-and-lsh/03_vector_assembly_sql_transformer_rformula_and_pca/solution.py` |

---

## 3. Official Apache Spark ML Documentation References (`10` URLs)

All official documentation URLs covered in this lesson:

| # | API / Guide Symbol | Documentation Category | Official Documentation URL |
| :---: | :--- | :--- | :--- |
| 1 | `pyspark.ml.feature.PCA` | PySpark Python API Reference | [pyspark.ml.feature.PCA.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.feature.PCA.html) |
| 2 | `pyspark.ml.feature.PCAModel` | PySpark Python API Reference | [pyspark.ml.feature.PCAModel.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.feature.PCAModel.html) |
| 3 | `pyspark.ml.feature.RFormula` | PySpark Python API Reference | [pyspark.ml.feature.RFormula.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.feature.RFormula.html) |
| 4 | `pyspark.ml.feature.RFormulaModel` | PySpark Python API Reference | [pyspark.ml.feature.RFormulaModel.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.feature.RFormulaModel.html) |
| 5 | `pyspark.ml.feature.SQLTransformer` | PySpark Python API Reference | [pyspark.ml.feature.SQLTransformer.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.feature.SQLTransformer.html) |
| 6 | `pyspark.ml.feature.VectorAssembler` | PySpark Python API Reference | [pyspark.ml.feature.VectorAssembler.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.feature.VectorAssembler.html) |
| 7 | `pyspark.ml.feature.VectorIndexer` | PySpark Python API Reference | [pyspark.ml.feature.VectorIndexer.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.feature.VectorIndexer.html) |
| 8 | `pyspark.ml.feature.VectorIndexerModel` | PySpark Python API Reference | [pyspark.ml.feature.VectorIndexerModel.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.feature.VectorIndexerModel.html) |
| 9 | `pyspark.ml.feature.VectorSizeHint` | PySpark Python API Reference | [pyspark.ml.feature.VectorSizeHint.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.feature.VectorSizeHint.html) |
| 10 | `pyspark.ml.feature.VectorSlicer` | PySpark Python API Reference | [pyspark.ml.feature.VectorSlicer.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.feature.VectorSlicer.html) |
