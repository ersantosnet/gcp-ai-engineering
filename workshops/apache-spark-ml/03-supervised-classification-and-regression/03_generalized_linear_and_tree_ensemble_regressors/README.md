# 03.3 — Linear, Generalized Linear (`GLR`) & Tree Ensemble Regressors (`LinearRegression`, `GBTRegressor`, `FMRegressor`)

> **Theme:** Apache Spark ML & PySpark ML — Guides & Python API Reference


> ⏱️ **Estimated Time:** 25–35 mins | 📊 **Level:** Intermediate | 💰 **Cost:** Free Local Mode (`uv` + `local[*]`) / <$0.10 on GCP Dataproc Serverless

## 💡 Why This Matters

When datasets grow beyond single-node RAM into hundreds of millions of rows, single-machine ML pipelines fail with out-of-memory errors. **Linear, Generalized Linear (`GLR`) & Tree Ensemble Regressors (`LinearRegression`, `GBTRegressor`, `FMRegressor`)** lets you process, featurize, and train models across distributed partitions in parallel—without writing low-level MapReduce code or risking training-to-test data leakage.

## 🎯 Learning Objectives

By completing **Linear, Generalized Linear (`GLR`) & Tree Ensemble Regressors (`LinearRegression`, `GBTRegressor`, `FMRegressor`)**, you will be able to:
1. **Understand the Core Architecture:** Explain the intuition, execution model, and real-world use cases behind **Linear, Generalized Linear (`GLR`) & Tree Ensemble Regressors (`LinearRegression`, `GBTRegressor`, `FMRegressor`)**.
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

This lesson covers **Huber/ElasticNet `LinearRegression`, exponential-family `GeneralizedLinearRegression` (`Gamma`, `Poisson`, `Tweedie` with AIC/deviance diagnostics), and `GBTRegressor`** within Apache Spark's DataFrame-based Machine Learning engine (`pyspark.ml`).

### Distributed Execution & Pipeline Topology

```mermaid
flowchart LR
    A["Continuous Target (Cloud Spend / Claims)"] --> B["LinearRegression(loss='huber', regParam=0.1)"]
    A --> C["GeneralizedLinearRegression(family='gamma', link='log')"]
    A --> D["RandomForestRegressor & GBTRegressor"]
    C --> E["GLRSummary: AIC, Deviance & Residual Diagnostics"]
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
| 🐍 **Standalone PySpark CLI Demo** | [`demo.py`](./demo.py) | `uv run --directory workshops/apache-spark-ml python 03-supervised-classification-and-regression/03_generalized_linear_and_tree_ensemble_regressors/demo.py` |
| 🛠️ **Hands-On Exercise & Solution** | [`exercise.py`](./exercise.py) & [`solution.py`](./solution.py) | `uv run --directory workshops/apache-spark-ml python 03-supervised-classification-and-regression/03_generalized_linear_and_tree_ensemble_regressors/solution.py` |

---

## 3. Official Apache Spark ML Documentation References (`16` URLs)

All official documentation URLs covered in this lesson:

| # | API / Guide Symbol | Documentation Category | Official Documentation URL |
| :---: | :--- | :--- | :--- |
| 1 | `pyspark.ml.regression.DecisionTreeRegressionModel` | PySpark Python API Reference | [pyspark.ml.regression.DecisionTreeRegressionModel.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.regression.DecisionTreeRegressionModel.html) |
| 2 | `pyspark.ml.regression.DecisionTreeRegressor` | PySpark Python API Reference | [pyspark.ml.regression.DecisionTreeRegressor.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.regression.DecisionTreeRegressor.html) |
| 3 | `pyspark.ml.regression.FMRegressionModel` | PySpark Python API Reference | [pyspark.ml.regression.FMRegressionModel.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.regression.FMRegressionModel.html) |
| 4 | `pyspark.ml.regression.FMRegressor` | PySpark Python API Reference | [pyspark.ml.regression.FMRegressor.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.regression.FMRegressor.html) |
| 5 | `pyspark.ml.regression.GBTRegressionModel` | PySpark Python API Reference | [pyspark.ml.regression.GBTRegressionModel.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.regression.GBTRegressionModel.html) |
| 6 | `pyspark.ml.regression.GBTRegressor` | PySpark Python API Reference | [pyspark.ml.regression.GBTRegressor.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.regression.GBTRegressor.html) |
| 7 | `pyspark.ml.regression.GeneralizedLinearRegression` | PySpark Python API Reference | [pyspark.ml.regression.GeneralizedLinearRegression.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.regression.GeneralizedLinearRegression.html) |
| 8 | `pyspark.ml.regression.GeneralizedLinearRegressionModel` | PySpark Python API Reference | [pyspark.ml.regression.GeneralizedLinearRegressionModel.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.regression.GeneralizedLinearRegressionModel.html) |
| 9 | `pyspark.ml.regression.GeneralizedLinearRegressionSummary` | PySpark Python API Reference | [pyspark.ml.regression.GeneralizedLinearRegressionSummary.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.regression.GeneralizedLinearRegressionSummary.html) |
| 10 | `pyspark.ml.regression.GeneralizedLinearRegressionTrainingSummary` | PySpark Python API Reference | [pyspark.ml.regression.GeneralizedLinearRegressionTrainingSummary.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.regression.GeneralizedLinearRegressionTrainingSummary.html) |
| 11 | `pyspark.ml.regression.LinearRegression` | PySpark Python API Reference | [pyspark.ml.regression.LinearRegression.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.regression.LinearRegression.html) |
| 12 | `pyspark.ml.regression.LinearRegressionModel` | PySpark Python API Reference | [pyspark.ml.regression.LinearRegressionModel.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.regression.LinearRegressionModel.html) |
| 13 | `pyspark.ml.regression.LinearRegressionSummary` | PySpark Python API Reference | [pyspark.ml.regression.LinearRegressionSummary.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.regression.LinearRegressionSummary.html) |
| 14 | `pyspark.ml.regression.LinearRegressionTrainingSummary` | PySpark Python API Reference | [pyspark.ml.regression.LinearRegressionTrainingSummary.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.regression.LinearRegressionTrainingSummary.html) |
| 15 | `pyspark.ml.regression.RandomForestRegressionModel` | PySpark Python API Reference | [pyspark.ml.regression.RandomForestRegressionModel.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.regression.RandomForestRegressionModel.html) |
| 16 | `pyspark.ml.regression.RandomForestRegressor` | PySpark Python API Reference | [pyspark.ml.regression.RandomForestRegressor.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.regression.RandomForestRegressor.html) |
