# 03.2 — Distributed Tree Ensembles (`DecisionTree`, `RandomForest`, `GBTClassifier`) & `MultilayerPerceptronClassifier`

> **Theme:** Apache Spark ML & PySpark ML — Guides & Python API Reference


> ⏱️ **Estimated Time:** 25–35 mins | 📊 **Level:** Intermediate | 💰 **Cost:** Free Local Mode (`uv` + `local[*]`) / <$0.10 on GCP Dataproc Serverless

## 💡 Why This Matters

When datasets grow beyond single-node RAM into hundreds of millions of rows, single-machine ML pipelines fail with out-of-memory errors. **Distributed Tree Ensembles (`DecisionTree`, `RandomForest`, `GBTClassifier`) & `MultilayerPerceptronClassifier`** lets you process, featurize, and train models across distributed partitions in parallel—without writing low-level MapReduce code or risking training-to-test data leakage.

## 🎯 Learning Objectives

By completing **Distributed Tree Ensembles (`DecisionTree`, `RandomForest`, `GBTClassifier`) & `MultilayerPerceptronClassifier`**, you will be able to:
1. **Understand the Core Architecture:** Explain the intuition, execution model, and real-world use cases behind **Distributed Tree Ensembles (`DecisionTree`, `RandomForest`, `GBTClassifier`) & `MultilayerPerceptronClassifier`**.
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

This lesson covers **Distributed PLANET histogram tree splitting, bagging (`RandomForestClassifier`), gradient boosting (`GBTClassifier`), `featureImportances`, and neural `MultilayerPerceptronClassifier`** within Apache Spark's DataFrame-based Machine Learning engine (`pyspark.ml`).

### Distributed Execution & Pipeline Topology

```mermaid
flowchart LR
    A["Indexed & Assembled Features"] --> B["RandomForestClassifier(numTrees=30, maxDepth=5)"]
    A --> C["GBTClassifier(maxIter=25, stepSize=0.1)"]
    A --> D["MultilayerPerceptronClassifier(layers=)"]
    B --> E["Feature Importances & Test ROC-AUC Comparison"]
    C --> E
    D --> E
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
| 🐍 **Standalone PySpark CLI Demo** | [`demo.py`](./demo.py) | `uv run --directory workshops/apache-spark-ml python 03-supervised-classification-and-regression/02_tree_ensembles_and_multilayer_perceptron_classifiers/demo.py` |
| 🛠️ **Hands-On Exercise & Solution** | [`exercise.py`](./exercise.py) & [`solution.py`](./solution.py) | `uv run --directory workshops/apache-spark-ml python 03-supervised-classification-and-regression/02_tree_ensembles_and_multilayer_perceptron_classifiers/solution.py` |

---

## 3. Official Apache Spark ML Documentation References (`14` URLs)

All official documentation URLs covered in this lesson:

| # | API / Guide Symbol | Documentation Category | Official Documentation URL |
| :---: | :--- | :--- | :--- |
| 1 | `pyspark.ml.classification.BinaryRandomForestClassificationSummary` | PySpark Python API Reference | [pyspark.ml.classification.BinaryRandomForestClassificationSummary.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.classification.BinaryRandomForestClassificationSummary.html) |
| 2 | `pyspark.ml.classification.BinaryRandomForestClassificationTrainingSummary` | PySpark Python API Reference | [pyspark.ml.classification.BinaryRandomForestClassificationTrainingSummary.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.classification.BinaryRandomForestClassificationTrainingSummary.html) |
| 3 | `pyspark.ml.classification.DecisionTreeClassificationModel` | PySpark Python API Reference | [pyspark.ml.classification.DecisionTreeClassificationModel.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.classification.DecisionTreeClassificationModel.html) |
| 4 | `pyspark.ml.classification.DecisionTreeClassifier` | PySpark Python API Reference | [pyspark.ml.classification.DecisionTreeClassifier.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.classification.DecisionTreeClassifier.html) |
| 5 | `pyspark.ml.classification.GBTClassificationModel` | PySpark Python API Reference | [pyspark.ml.classification.GBTClassificationModel.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.classification.GBTClassificationModel.html) |
| 6 | `pyspark.ml.classification.GBTClassifier` | PySpark Python API Reference | [pyspark.ml.classification.GBTClassifier.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.classification.GBTClassifier.html) |
| 7 | `pyspark.ml.classification.MultilayerPerceptronClassificationModel` | PySpark Python API Reference | [pyspark.ml.classification.MultilayerPerceptronClassificationModel.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.classification.MultilayerPerceptronClassificationModel.html) |
| 8 | `pyspark.ml.classification.MultilayerPerceptronClassificationSummary` | PySpark Python API Reference | [pyspark.ml.classification.MultilayerPerceptronClassificationSummary.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.classification.MultilayerPerceptronClassificationSummary.html) |
| 9 | `pyspark.ml.classification.MultilayerPerceptronClassificationTrainingSummary` | PySpark Python API Reference | [pyspark.ml.classification.MultilayerPerceptronClassificationTrainingSummary.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.classification.MultilayerPerceptronClassificationTrainingSummary.html) |
| 10 | `pyspark.ml.classification.MultilayerPerceptronClassifier` | PySpark Python API Reference | [pyspark.ml.classification.MultilayerPerceptronClassifier.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.classification.MultilayerPerceptronClassifier.html) |
| 11 | `pyspark.ml.classification.RandomForestClassificationModel` | PySpark Python API Reference | [pyspark.ml.classification.RandomForestClassificationModel.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.classification.RandomForestClassificationModel.html) |
| 12 | `pyspark.ml.classification.RandomForestClassificationSummary` | PySpark Python API Reference | [pyspark.ml.classification.RandomForestClassificationSummary.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.classification.RandomForestClassificationSummary.html) |
| 13 | `pyspark.ml.classification.RandomForestClassificationTrainingSummary` | PySpark Python API Reference | [pyspark.ml.classification.RandomForestClassificationTrainingSummary.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.classification.RandomForestClassificationTrainingSummary.html) |
| 14 | `pyspark.ml.classification.RandomForestClassifier` | PySpark Python API Reference | [pyspark.ml.classification.RandomForestClassifier.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.classification.RandomForestClassifier.html) |
