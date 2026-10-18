# 📋 Apache Spark ML & PySpark 4.0+ Reference Cheatsheet (`apache-spark-ml`)

> **Theme:** Apache Spark ML & PySpark ML — Guides & Python API Reference

---

## 1. Core `pyspark.ml` Pipeline & Feature Transformer Selection Matrix

| Task / Feature Type | Recommended Estimator / Transformer | Key Parameters | Anti-Pattern to Avoid |
| :--- | :--- | :--- | :--- |
| **Missing Value Imputation** | `pyspark.ml.feature.Imputer` | `inputCols`, `outputCols`, `strategy="median"` | Calling `.fillna()` on the full DataFrame before `randomSplit([0.8, 0.2])`. |
| **Low-Cardinality Categorical (`< 30` levels)** | `StringIndexer(handleInvalid="keep")` -> `OneHotEncoder` | `dropLast=True` (linear models), `dropLast=False` (trees) | Fitting `StringIndexer` outside `Pipeline(stages=[...])`. |
| **High-Cardinality Categorical (`30–100k` levels)** | `StringIndexer` -> `TargetEncoder` | `labelCol`, `smoothing=10.0`, `handleInvalid="keep"` | High-dimensional sparse `OneHotEncoder` vectors that blow up tree split memory. |
| **Outlier-Heavy Numeric Scaling** | `VectorAssembler` -> `RobustScaler` | `withCentering=True`, `withScaling=True` | `MinMaxScaler` on skewed financial columns without clipping. |
| **Unpacking `VectorUDT` Predictions** | `pyspark.ml.functions.vector_to_array` | `vector_to_array("probability")` | Importing `vector_to_array` from `pyspark.sql.functions` (raises `ImportError`). |
| **Spark 4.0+ Remote Execution** | `SparkSession.builder.remote("sc://...")` / `DataprocSparkSession` | `spark.api.mode="connect"` | Accessing `spark.sparkContext` or RDD `.map()` inside Spark Connect sessions. |

---

## 2. Production `pyspark.ml.Pipeline` Blueprint

```python
from pyspark.ml import Pipeline
from pyspark.ml.classification import GBTClassifier
from pyspark.ml.feature import Imputer, StandardScaler, StringIndexer, TargetEncoder, VectorAssembler
from pyspark.ml.functions import vector_to_array

train_df, test_df = raw_df.randomSplit([0.8, 0.2], seed=42)
pipeline = Pipeline(stages=[
    Imputer(inputCols=["spend", "tenure"], outputCols=["spend_imp", "tenure_imp"]).setStrategy("median"),
    StringIndexer(inputCol="segment", outputCol="segment_idx", handleInvalid="keep"),
    TargetEncoder(inputCols=["segment_idx"], outputCols=["segment_te"], labelCol="label", handleInvalid="keep"),
    VectorAssembler(inputCols=["spend_imp", "tenure_imp", "segment_te"], outputCol="raw_features"),
    StandardScaler(inputCol="raw_features", outputCol="features"),
    GBTClassifier(featuresCol="features", labelCol="label", maxIter=30),
])
model = pipeline.fit(train_df)
predictions = model.transform(test_df).withColumn("prob_array", vector_to_array("probability"))
```
