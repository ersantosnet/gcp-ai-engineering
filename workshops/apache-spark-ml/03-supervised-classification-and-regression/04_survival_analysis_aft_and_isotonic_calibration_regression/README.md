# 03.4 — Survival Analysis (`AFTSurvivalRegression`) & Monotonic Calibration (`IsotonicRegression`)

> **Theme:** Apache Spark ML & PySpark ML — Guides & Python API Reference


> ⏱️ **Estimated Time:** 25–35 mins | 📊 **Level:** Intermediate | 💰 **Cost:** Free Local Mode (`uv` + `local[*]`) / <$0.10 on GCP Dataproc Serverless

## 💡 Why This Matters

When datasets grow beyond single-node RAM into hundreds of millions of rows, single-machine ML pipelines fail with out-of-memory errors. **Survival Analysis (`AFTSurvivalRegression`) & Monotonic Calibration (`IsotonicRegression`)** lets you process, featurize, and train models across distributed partitions in parallel—without writing low-level MapReduce code or risking training-to-test data leakage.

## 🎯 Learning Objectives

By completing **Survival Analysis (`AFTSurvivalRegression`) & Monotonic Calibration (`IsotonicRegression`)**, you will be able to:
1. **Understand the Core Architecture:** Explain the intuition, execution model, and real-world use cases behind **Survival Analysis (`AFTSurvivalRegression`) & Monotonic Calibration (`IsotonicRegression`)**.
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

This lesson covers **Weibull Accelerated Failure Time (`AFTSurvivalRegression`) over right-censored telemetry (`censor` column + quantile survival times) and `IsotonicRegression` PAVA probability calibration** within Apache Spark's DataFrame-based Machine Learning engine (`pyspark.ml`).

### Distributed Execution & Pipeline Topology

```mermaid
flowchart LR
    A["Time-to-Failure + Censor Indicator (1=Event, 0=Censored)"] --> B["AFTSurvivalRegression(quantileProbabilities=[0.1, 0.5, 0.9])"]
    B --> C["Predicted Median Lifetime & Quantiles Vector"]
    D["Uncalibrated Model Scores"] --> E["IsotonicRegression(isotonic=True) Monotonic Calibration"]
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
| 🐍 **Standalone PySpark CLI Demo** | [`demo.py`](./demo.py) | `uv run --directory workshops/apache-spark-ml python 03-supervised-classification-and-regression/04_survival_analysis_aft_and_isotonic_calibration_regression/demo.py` |
| 🛠️ **Hands-On Exercise & Solution** | [`exercise.py`](./exercise.py) & [`solution.py`](./solution.py) | `uv run --directory workshops/apache-spark-ml python 03-supervised-classification-and-regression/04_survival_analysis_aft_and_isotonic_calibration_regression/solution.py` |

---

## 3. Official Apache Spark ML Documentation References (`4` URLs)

All official documentation URLs covered in this lesson:

| # | API / Guide Symbol | Documentation Category | Official Documentation URL |
| :---: | :--- | :--- | :--- |
| 1 | `pyspark.ml.regression.AFTSurvivalRegression` | PySpark Python API Reference | [pyspark.ml.regression.AFTSurvivalRegression.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.regression.AFTSurvivalRegression.html) |
| 2 | `pyspark.ml.regression.AFTSurvivalRegressionModel` | PySpark Python API Reference | [pyspark.ml.regression.AFTSurvivalRegressionModel.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.regression.AFTSurvivalRegressionModel.html) |
| 3 | `pyspark.ml.regression.IsotonicRegression` | PySpark Python API Reference | [pyspark.ml.regression.IsotonicRegression.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.regression.IsotonicRegression.html) |
| 4 | `pyspark.ml.regression.IsotonicRegressionModel` | PySpark Python API Reference | [pyspark.ml.regression.IsotonicRegressionModel.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.regression.IsotonicRegressionModel.html) |
