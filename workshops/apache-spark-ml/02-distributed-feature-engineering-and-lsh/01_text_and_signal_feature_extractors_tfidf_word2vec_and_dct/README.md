# 02.1 — Text & Signal Feature Extractors (`Tokenizer`, `StopWordsRemover`, `HashingTF`, `IDF`, `Word2Vec`, `DCT`)

> **Theme:** Apache Spark ML & PySpark ML — Guides & Python API Reference


> ⏱️ **Estimated Time:** 25–35 mins | 📊 **Level:** Intermediate | 💰 **Cost:** Free Local Mode (`uv` + `local[*]`) / <$0.10 on GCP Dataproc Serverless

## 💡 Why This Matters

When datasets grow beyond single-node RAM into hundreds of millions of rows, single-machine ML pipelines fail with out-of-memory errors. **Text & Signal Feature Extractors (`Tokenizer`, `StopWordsRemover`, `HashingTF`, `IDF`, `Word2Vec`, `DCT`)** lets you process, featurize, and train models across distributed partitions in parallel—without writing low-level MapReduce code or risking training-to-test data leakage.

## 🎯 Learning Objectives

By completing **Text & Signal Feature Extractors (`Tokenizer`, `StopWordsRemover`, `HashingTF`, `IDF`, `Word2Vec`, `DCT`)**, you will be able to:
1. **Understand the Core Architecture:** Explain the intuition, execution model, and real-world use cases behind **Text & Signal Feature Extractors (`Tokenizer`, `StopWordsRemover`, `HashingTF`, `IDF`, `Word2Vec`, `DCT`)**.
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

This lesson covers **Distributed tokenization, n-grams, TF-IDF weighting, neural `Word2Vec` embeddings, and Discrete Cosine Transform (`DCT`)** within Apache Spark's DataFrame-based Machine Learning engine (`pyspark.ml`).

### Distributed Execution & Pipeline Topology

```mermaid
flowchart LR
    A["Raw Support Ticket Text"] --> B["RegexTokenizer + StopWordsRemover"]
    B --> C["NGram(n=2) + HashingTF / CountVectorizer"]
    C --> D["IDF(minDocFreq=1) -> Sparse TF-IDF Vector"]
    B --> E["Word2Vec(vectorSize=16) -> Dense Semantic Vector"]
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
| 🐍 **Standalone PySpark CLI Demo** | [`demo.py`](./demo.py) | `uv run --directory workshops/apache-spark-ml python 02-distributed-feature-engineering-and-lsh/01_text_and_signal_feature_extractors_tfidf_word2vec_and_dct/demo.py` |
| 🛠️ **Hands-On Exercise & Solution** | [`exercise.py`](./exercise.py) & [`solution.py`](./solution.py) | `uv run --directory workshops/apache-spark-ml python 02-distributed-feature-engineering-and-lsh/01_text_and_signal_feature_extractors_tfidf_word2vec_and_dct/solution.py` |

---

## 3. Official Apache Spark ML Documentation References (`14` URLs)

All official documentation URLs covered in this lesson:

| # | API / Guide Symbol | Documentation Category | Official Documentation URL |
| :---: | :--- | :--- | :--- |
| 1 | `pyspark.ml.feature.CountVectorizer` | PySpark Python API Reference | [pyspark.ml.feature.CountVectorizer.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.feature.CountVectorizer.html) |
| 2 | `pyspark.ml.feature.CountVectorizerModel` | PySpark Python API Reference | [pyspark.ml.feature.CountVectorizerModel.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.feature.CountVectorizerModel.html) |
| 3 | `pyspark.ml.feature.DCT` | PySpark Python API Reference | [pyspark.ml.feature.DCT.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.feature.DCT.html) |
| 4 | `pyspark.ml.feature.FeatureHasher` | PySpark Python API Reference | [pyspark.ml.feature.FeatureHasher.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.feature.FeatureHasher.html) |
| 5 | `pyspark.ml.feature.HashingTF` | PySpark Python API Reference | [pyspark.ml.feature.HashingTF.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.feature.HashingTF.html) |
| 6 | `pyspark.ml.feature.IDF` | PySpark Python API Reference | [pyspark.ml.feature.IDF.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.feature.IDF.html) |
| 7 | `pyspark.ml.feature.IDFModel` | PySpark Python API Reference | [pyspark.ml.feature.IDFModel.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.feature.IDFModel.html) |
| 8 | `pyspark.ml.feature.NGram` | PySpark Python API Reference | [pyspark.ml.feature.NGram.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.feature.NGram.html) |
| 9 | `pyspark.ml.feature.RegexTokenizer` | PySpark Python API Reference | [pyspark.ml.feature.RegexTokenizer.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.feature.RegexTokenizer.html) |
| 10 | `pyspark.ml.feature.StopWordsRemover` | PySpark Python API Reference | [pyspark.ml.feature.StopWordsRemover.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.feature.StopWordsRemover.html) |
| 11 | `pyspark.ml.feature.Tokenizer` | PySpark Python API Reference | [pyspark.ml.feature.Tokenizer.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.feature.Tokenizer.html) |
| 12 | `pyspark.ml.feature.Word2Vec` | PySpark Python API Reference | [pyspark.ml.feature.Word2Vec.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.feature.Word2Vec.html) |
| 13 | `pyspark.ml.feature.Word2VecModel` | PySpark Python API Reference | [pyspark.ml.feature.Word2VecModel.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.feature.Word2VecModel.html) |
| 14 | `ml-features` | Spark ML User Guide | [ml-features.html](https://spark.apache.org/docs/latest/ml-features.html) |
