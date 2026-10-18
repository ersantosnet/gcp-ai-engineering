# 03.1 — Linear, Margin & Factorization Classifiers (`LogisticRegression`, `LinearSVC`, `NaiveBayes`, `FMClassifier`, `OneVsRest`)

> **Theme:** Apache Spark ML & PySpark ML — Guides & Python API Reference


> ⏱️ **Estimated Time:** 25–35 mins | 📊 **Level:** Intermediate | 💰 **Cost:** Free Local Mode (`uv` + `local[*]`) / <$0.10 on GCP Dataproc Serverless

## 💡 Why This Matters

When datasets grow beyond single-node RAM into hundreds of millions of rows, single-machine ML pipelines fail with out-of-memory errors. **Linear, Margin & Factorization Classifiers (`LogisticRegression`, `LinearSVC`, `NaiveBayes`, `FMClassifier`, `OneVsRest`)** lets you process, featurize, and train models across distributed partitions in parallel—without writing low-level MapReduce code or risking training-to-test data leakage.

## 🎯 Learning Objectives

By completing **Linear, Margin & Factorization Classifiers (`LogisticRegression`, `LinearSVC`, `NaiveBayes`, `FMClassifier`, `OneVsRest`)**, you will be able to:
1. **Understand the Core Architecture:** Explain the intuition, execution model, and real-world use cases behind **Linear, Margin & Factorization Classifiers (`LogisticRegression`, `LinearSVC`, `NaiveBayes`, `FMClassifier`, `OneVsRest`)**.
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

This lesson covers **L1/L2 ElasticNet `LogisticRegression` with `BinaryLogisticRegressionSummary` ROC/PR curves, max-margin `LinearSVC`, `FMClassifier` pairwise interactions, and `OneVsRest`** within Apache Spark's DataFrame-based Machine Learning engine (`pyspark.ml`).

### Distributed Execution & Pipeline Topology

```mermaid
flowchart LR
    A["Scaled Training Vector"] --> B["LogisticRegression(elasticNetParam=0.5, regParam=0.02)"]
    A --> C["LinearSVC(maxIter=30) + OneVsRest"]
    A --> D["FMClassifier(factorSize=4)"]
    B --> E["BinaryLogisticRegressionSummary (areaUnderROC, fMeasureByThreshold)"]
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
| 🐍 **Standalone PySpark CLI Demo** | [`demo.py`](./demo.py) | `uv run --directory workshops/apache-spark-ml python 03-supervised-classification-and-regression/01_linear_and_probabilistic_classifiers_logistic_svc_naive_bayes_and_fm/demo.py` |
| 🛠️ **Hands-On Exercise & Solution** | [`exercise.py`](./exercise.py) & [`solution.py`](./solution.py) | `uv run --directory workshops/apache-spark-ml python 03-supervised-classification-and-regression/01_linear_and_probabilistic_classifiers_logistic_svc_naive_bayes_and_fm/solution.py` |

---

## 3. Official Apache Spark ML Documentation References (`19` URLs)

All official documentation URLs covered in this lesson:

| # | API / Guide Symbol | Documentation Category | Official Documentation URL |
| :---: | :--- | :--- | :--- |
| 1 | `pyspark.ml.classification.BinaryLogisticRegressionSummary` | PySpark Python API Reference | [pyspark.ml.classification.BinaryLogisticRegressionSummary.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.classification.BinaryLogisticRegressionSummary.html) |
| 2 | `pyspark.ml.classification.BinaryLogisticRegressionTrainingSummary` | PySpark Python API Reference | [pyspark.ml.classification.BinaryLogisticRegressionTrainingSummary.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.classification.BinaryLogisticRegressionTrainingSummary.html) |
| 3 | `pyspark.ml.classification.FMClassificationModel` | PySpark Python API Reference | [pyspark.ml.classification.FMClassificationModel.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.classification.FMClassificationModel.html) |
| 4 | `pyspark.ml.classification.FMClassificationSummary` | PySpark Python API Reference | [pyspark.ml.classification.FMClassificationSummary.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.classification.FMClassificationSummary.html) |
| 5 | `pyspark.ml.classification.FMClassificationTrainingSummary` | PySpark Python API Reference | [pyspark.ml.classification.FMClassificationTrainingSummary.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.classification.FMClassificationTrainingSummary.html) |
| 6 | `pyspark.ml.classification.FMClassifier` | PySpark Python API Reference | [pyspark.ml.classification.FMClassifier.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.classification.FMClassifier.html) |
| 7 | `pyspark.ml.classification.LinearSVC` | PySpark Python API Reference | [pyspark.ml.classification.LinearSVC.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.classification.LinearSVC.html) |
| 8 | `pyspark.ml.classification.LinearSVCModel` | PySpark Python API Reference | [pyspark.ml.classification.LinearSVCModel.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.classification.LinearSVCModel.html) |
| 9 | `pyspark.ml.classification.LinearSVCSummary` | PySpark Python API Reference | [pyspark.ml.classification.LinearSVCSummary.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.classification.LinearSVCSummary.html) |
| 10 | `pyspark.ml.classification.LinearSVCTrainingSummary` | PySpark Python API Reference | [pyspark.ml.classification.LinearSVCTrainingSummary.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.classification.LinearSVCTrainingSummary.html) |
| 11 | `pyspark.ml.classification.LogisticRegression` | PySpark Python API Reference | [pyspark.ml.classification.LogisticRegression.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.classification.LogisticRegression.html) |
| 12 | `pyspark.ml.classification.LogisticRegressionModel` | PySpark Python API Reference | [pyspark.ml.classification.LogisticRegressionModel.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.classification.LogisticRegressionModel.html) |
| 13 | `pyspark.ml.classification.LogisticRegressionSummary` | PySpark Python API Reference | [pyspark.ml.classification.LogisticRegressionSummary.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.classification.LogisticRegressionSummary.html) |
| 14 | `pyspark.ml.classification.LogisticRegressionTrainingSummary` | PySpark Python API Reference | [pyspark.ml.classification.LogisticRegressionTrainingSummary.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.classification.LogisticRegressionTrainingSummary.html) |
| 15 | `pyspark.ml.classification.NaiveBayes` | PySpark Python API Reference | [pyspark.ml.classification.NaiveBayes.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.classification.NaiveBayes.html) |
| 16 | `pyspark.ml.classification.NaiveBayesModel` | PySpark Python API Reference | [pyspark.ml.classification.NaiveBayesModel.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.classification.NaiveBayesModel.html) |
| 17 | `pyspark.ml.classification.OneVsRest` | PySpark Python API Reference | [pyspark.ml.classification.OneVsRest.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.classification.OneVsRest.html) |
| 18 | `pyspark.ml.classification.OneVsRestModel` | PySpark Python API Reference | [pyspark.ml.classification.OneVsRestModel.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.classification.OneVsRestModel.html) |
| 19 | `ml-classification-regression` | Spark ML User Guide | [ml-classification-regression.html](https://spark.apache.org/docs/latest/ml-classification-regression.html) |
