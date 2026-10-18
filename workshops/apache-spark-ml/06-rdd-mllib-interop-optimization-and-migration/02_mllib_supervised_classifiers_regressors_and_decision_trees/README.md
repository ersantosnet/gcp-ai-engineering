# 06.2 — RDD `pyspark.mllib` Classifiers, Regressors, Decision Trees & Ensembles (`SVMWithSGD`, `RandomForest`, `GradientBoostedTrees`)

> **Theme:** Apache Spark ML & PySpark ML — Guides & Python API Reference


> ⏱️ **Estimated Time:** 25–35 mins | 📊 **Level:** Intermediate | 💰 **Cost:** Free Local Mode (`uv` + `local[*]`) / <$0.10 on GCP Dataproc Serverless

## 💡 Why This Matters

When datasets grow beyond single-node RAM into hundreds of millions of rows, single-machine ML pipelines fail with out-of-memory errors. **RDD `pyspark.mllib` Classifiers, Regressors, Decision Trees & Ensembles (`SVMWithSGD`, `RandomForest`, `GradientBoostedTrees`)** lets you process, featurize, and train models across distributed partitions in parallel—without writing low-level MapReduce code or risking training-to-test data leakage.

## 🎯 Learning Objectives

By completing **RDD `pyspark.mllib` Classifiers, Regressors, Decision Trees & Ensembles (`SVMWithSGD`, `RandomForest`, `GradientBoostedTrees`)**, you will be able to:
1. **Understand the Core Architecture:** Explain the intuition, execution model, and real-world use cases behind **RDD `pyspark.mllib` Classifiers, Regressors, Decision Trees & Ensembles (`SVMWithSGD`, `RandomForest`, `GradientBoostedTrees`)**.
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

This lesson covers **Training `LogisticRegressionWithLBFGS`, `SVMWithSGD`, `NaiveBayes`, `DecisionTree`, `RandomForest`, and `GradientBoostedTrees` over `RDD[LabeledPoint]`** within Apache Spark's DataFrame-based Machine Learning engine (`pyspark.ml`).

### Distributed Execution & Pipeline Topology

```mermaid
flowchart LR
    A["RDD[LabeledPoint(label, features)]"] --> B["LogisticRegressionWithLBFGS.train(rdd)"]
    A --> C["SVMWithSGD.train(rdd, iterations=50)"]
    A --> D["RandomForest.trainClassifier(rdd, numClasses=2, numTrees=5)"]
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
| 🐍 **Standalone PySpark CLI Demo** | [`demo.py`](./demo.py) | `uv run --directory workshops/apache-spark-ml python 06-rdd-mllib-interop-optimization-and-migration/02_mllib_supervised_classifiers_regressors_and_decision_trees/demo.py` |
| 🛠️ **Hands-On Exercise & Solution** | [`exercise.py`](./exercise.py) & [`solution.py`](./solution.py) | `uv run --directory workshops/apache-spark-ml python 06-rdd-mllib-interop-optimization-and-migration/02_mllib_supervised_classifiers_regressors_and_decision_trees/solution.py` |

---

## 3. Official Apache Spark ML Documentation References (`33` URLs)

All official documentation URLs covered in this lesson:

| # | API / Guide Symbol | Documentation Category | Official Documentation URL |
| :---: | :--- | :--- | :--- |
| 1 | `pyspark.mllib.classification.LogisticRegressionModel` | PySpark Python API Reference | [pyspark.mllib.classification.LogisticRegressionModel.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.classification.LogisticRegressionModel.html) |
| 2 | `pyspark.mllib.classification.LogisticRegressionWithLBFGS` | PySpark Python API Reference | [pyspark.mllib.classification.LogisticRegressionWithLBFGS.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.classification.LogisticRegressionWithLBFGS.html) |
| 3 | `pyspark.mllib.classification.LogisticRegressionWithSGD` | PySpark Python API Reference | [pyspark.mllib.classification.LogisticRegressionWithSGD.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.classification.LogisticRegressionWithSGD.html) |
| 4 | `pyspark.mllib.classification.NaiveBayes` | PySpark Python API Reference | [pyspark.mllib.classification.NaiveBayes.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.classification.NaiveBayes.html) |
| 5 | `pyspark.mllib.classification.NaiveBayesModel` | PySpark Python API Reference | [pyspark.mllib.classification.NaiveBayesModel.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.classification.NaiveBayesModel.html) |
| 6 | `pyspark.mllib.classification.SVMModel` | PySpark Python API Reference | [pyspark.mllib.classification.SVMModel.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.classification.SVMModel.html) |
| 7 | `pyspark.mllib.classification.SVMWithSGD` | PySpark Python API Reference | [pyspark.mllib.classification.SVMWithSGD.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.classification.SVMWithSGD.html) |
| 8 | `pyspark.mllib.classification.StreamingLogisticRegressionWithSGD` | PySpark Python API Reference | [pyspark.mllib.classification.StreamingLogisticRegressionWithSGD.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.classification.StreamingLogisticRegressionWithSGD.html) |
| 9 | `pyspark.mllib.regression.IsotonicRegression` | PySpark Python API Reference | [pyspark.mllib.regression.IsotonicRegression.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.regression.IsotonicRegression.html) |
| 10 | `pyspark.mllib.regression.IsotonicRegressionModel` | PySpark Python API Reference | [pyspark.mllib.regression.IsotonicRegressionModel.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.regression.IsotonicRegressionModel.html) |
| 11 | `pyspark.mllib.regression.LabeledPoint` | PySpark Python API Reference | [pyspark.mllib.regression.LabeledPoint.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.regression.LabeledPoint.html) |
| 12 | `pyspark.mllib.regression.LassoModel` | PySpark Python API Reference | [pyspark.mllib.regression.LassoModel.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.regression.LassoModel.html) |
| 13 | `pyspark.mllib.regression.LassoWithSGD` | PySpark Python API Reference | [pyspark.mllib.regression.LassoWithSGD.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.regression.LassoWithSGD.html) |
| 14 | `pyspark.mllib.regression.LinearModel` | PySpark Python API Reference | [pyspark.mllib.regression.LinearModel.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.regression.LinearModel.html) |
| 15 | `pyspark.mllib.regression.LinearRegressionModel` | PySpark Python API Reference | [pyspark.mllib.regression.LinearRegressionModel.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.regression.LinearRegressionModel.html) |
| 16 | `pyspark.mllib.regression.LinearRegressionWithSGD` | PySpark Python API Reference | [pyspark.mllib.regression.LinearRegressionWithSGD.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.regression.LinearRegressionWithSGD.html) |
| 17 | `pyspark.mllib.regression.RidgeRegressionModel` | PySpark Python API Reference | [pyspark.mllib.regression.RidgeRegressionModel.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.regression.RidgeRegressionModel.html) |
| 18 | `pyspark.mllib.regression.RidgeRegressionWithSGD` | PySpark Python API Reference | [pyspark.mllib.regression.RidgeRegressionWithSGD.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.regression.RidgeRegressionWithSGD.html) |
| 19 | `pyspark.mllib.regression.StreamingLinearAlgorithm` | PySpark Python API Reference | [pyspark.mllib.regression.StreamingLinearAlgorithm.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.regression.StreamingLinearAlgorithm.html) |
| 20 | `pyspark.mllib.regression.StreamingLinearRegressionWithSGD` | PySpark Python API Reference | [pyspark.mllib.regression.StreamingLinearRegressionWithSGD.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.regression.StreamingLinearRegressionWithSGD.html) |
| 21 | `pyspark.mllib.tree.DecisionTree` | PySpark Python API Reference | [pyspark.mllib.tree.DecisionTree.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.tree.DecisionTree.html) |
| 22 | `pyspark.mllib.tree.DecisionTreeModel` | PySpark Python API Reference | [pyspark.mllib.tree.DecisionTreeModel.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.tree.DecisionTreeModel.html) |
| 23 | `pyspark.mllib.tree.GradientBoostedTrees` | PySpark Python API Reference | [pyspark.mllib.tree.GradientBoostedTrees.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.tree.GradientBoostedTrees.html) |
| 24 | `pyspark.mllib.tree.GradientBoostedTreesModel` | PySpark Python API Reference | [pyspark.mllib.tree.GradientBoostedTreesModel.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.tree.GradientBoostedTreesModel.html) |
| 25 | `pyspark.mllib.tree.RandomForest` | PySpark Python API Reference | [pyspark.mllib.tree.RandomForest.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.tree.RandomForest.html) |
| 26 | `pyspark.mllib.tree.RandomForestModel` | PySpark Python API Reference | [pyspark.mllib.tree.RandomForestModel.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.tree.RandomForestModel.html) |
| 27 | `pyspark.mllib.util.LinearDataGenerator` | PySpark Python API Reference | [pyspark.mllib.util.LinearDataGenerator.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.util.LinearDataGenerator.html) |
| 28 | `mllib-classification-regression` | RDD MLlib Guide | [mllib-classification-regression.html](https://spark.apache.org/docs/latest/mllib-classification-regression.html) |
| 29 | `mllib-decision-tree` | RDD MLlib Guide | [mllib-decision-tree.html](https://spark.apache.org/docs/latest/mllib-decision-tree.html) |
| 30 | `mllib-ensembles` | RDD MLlib Guide | [mllib-ensembles.html](https://spark.apache.org/docs/latest/mllib-ensembles.html) |
| 31 | `mllib-isotonic-regression` | RDD MLlib Guide | [mllib-isotonic-regression.html](https://spark.apache.org/docs/latest/mllib-isotonic-regression.html) |
| 32 | `mllib-linear-methods` | RDD MLlib Guide | [mllib-linear-methods.html](https://spark.apache.org/docs/latest/mllib-linear-methods.html) |
| 33 | `mllib-naive-bayes` | RDD MLlib Guide | [mllib-naive-bayes.html](https://spark.apache.org/docs/latest/mllib-naive-bayes.html) |
