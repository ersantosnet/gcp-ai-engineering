# Cheatsheet 03: `pyspark.ml` Spark Connect Pipelines, Feature Engineering, Tuning & Arrow UDF Patterns

> **Quick Navigation:** [Cheatsheets Index](./README.md) | [Workshop README](../README.md) | [Instructor Guide](../INSTRUCTOR_GUIDE.md) | [Architecture 01](../architectures/01_spark_connect_ml_and_catalyst_execution_topology.md)

## 1. Golden Rules of Leakage-Free `pyspark.ml` Pipelines on Spark Connect

1. **Import Exclusively from Public `pyspark.ml.*`:** Never import `pyspark.ml.connect` (deprecated in Spark 4.x). Standard `pyspark.ml` estimators automatically dispatch remote training over gRPC via `@try_remote_fit`, cache server-side models via `RemoteModelRef`, and build lazy `AttributeRelation` plans.
2. **Split Before `.fit()` (Temporal or Stratified):** Never call `Imputer.fit()`, `StandardScaler.fit()`, `StringIndexer.fit()`, `TargetEncoder.fit()`, or `QuantileDiscretizer.fit()` on the unsplit DataFrame. Place every stateful transformer inside a single `Pipeline(stages=[...])` and call `pipeline.fit(train_df)` strictly after splitting `train_df` and `test_df`.
3. **Never Use Python UDFs to Unpack `VectorUDT`:** Always use `from pyspark.ml.functions import vector_to_array, array_to_vector` so conversions execute inside JVM/Tungsten `WholeStageCodegen` without Python pickling.
4. **Always Set `handleInvalid="keep"` on Encoders & Assemblers:** Production test streams inevitably contain unseen categories or late nulls; `handleInvalid="keep"` routes unseen categories to a dedicated `<numCategories>` bucket rather than crashing the batch job.

## 2. `scikit-learn` `ColumnTransformer` to `pyspark.ml.Pipeline` Stage Mapping

| Preprocessing Operation | `scikit-learn 1.9` Equivalent | `pyspark.ml.feature` Transformer / Estimator | Critical Production Parameters |
| :--- | :--- | :--- | :--- |
| **Missing Value Imputation** | `SimpleImputer(strategy="median")` | `Imputer(strategy="median")` | `inputCols=[...]`, `outputCols=[...]`, `missingValue=float("nan")` |
| **Categorical String Indexing** | `OrdinalEncoder(handle_unknown="use_encoded_value")` | `StringIndexer(handleInvalid="keep")` | `stringOrderType="frequencyDesc"`, `handleInvalid="keep"` |
| **One-Hot Encoding (Low Card)** | `OneHotEncoder(handle_unknown="ignore")` | `OneHotEncoder(dropLast=True, handleInvalid="keep")` | Outputs compact `SparseVector` (`12k + 4` bytes) |
| **Supervised Target Encoding (High Card)** | `TargetEncoder(smooth="auto")` | `TargetEncoder(targetType="binary", smoothing=10.0)` |Shrinks rare categories toward global prior: $\frac{n_c \bar{y}_c + m \bar{y}}{n_c + m}$ |
| **Continuous Feature Scaling** | `StandardScaler(with_mean=False)` | `StandardScaler(withMean=False, withStd=True)` | Keep `withMean=False` to preserve sparsity on `SparseVector` features! |
| **Robust / Quantile Bucketing** | `KBinsDiscretizer(encode="ordinal")` | `QuantileDiscretizer(numBuckets=10, handleInvalid="keep")` | `relativeError=0.001` (Greenwald-Khanna distributed quantiles) |
| **Feature Interaction Terms** | `PolynomialFeatures(interaction_only=True)` | `Interaction(inputCols=[...], outputCol=...)` | Computes sparse tensor outer product across indexed/vector columns |
| **Column Concatenation** | `ColumnTransformer` output concatenation | `VectorAssembler(handleInvalid="keep")` | Combines numeric, OHE, TargetEncoded, and `array_to_vector` embeddings |
| **Declarative R-Style Formula** | `patsy.dmatrices("y ~ x1 + x2:x3")` | `RFormula(formula="label ~ . + zone:hour", handleInvalid="keep")` | Automatically builds `features` vector and numeric `label` column |

## 3. End-to-End Leakage-Free `Pipeline` & `CrossValidator` Template

```python
from pyspark.ml import Pipeline
from pyspark.ml.classification import GBTClassifier
from pyspark.ml.evaluation import BinaryClassificationEvaluator
from pyspark.ml.feature import (
    Imputer,
    Interaction,
    OneHotEncoder,
    StandardScaler,
    StringIndexer,
    TargetEncoder,
    VectorAssembler,
)
from pyspark.ml.functions import vector_to_array
from pyspark.ml.tuning import CrossValidator, ParamGridBuilder
from pyspark.sql import functions as F

# 1. Strict temporal holdout split BEFORE fitting any transformer
train_df = raw_df.filter(F.col("pickup_datetime") < F.lit("2025-03-01"))
test_df = raw_df.filter(F.col("pickup_datetime") >= F.lit("2025-03-01"))

# 2. Define multi-type feature engineering stages
imputer = Imputer(
    strategy="median",
    inputCols=["trip_distance", "fare_amount", "passenger_count"],
    outputCols=["dist_imp", "fare_imp", "pass_imp"],
)
indexer = StringIndexer(
    inputCols=["payment_type", "PULocationID", "DOLocationID"],
    outputCols=["pay_idx", "pu_idx", "do_idx"],
    handleInvalid="keep",
)
ohe = OneHotEncoder(inputCols=["pay_idx"], outputCols=["pay_ohe"], handleInvalid="keep")
target_enc = TargetEncoder(
    inputCols=["pu_idx", "do_idx"],
    outputCols=["pu_te", "do_te"],
    labelCol="high_tip_label",
    targetType="binary",
    smoothing=20.0,
    handleInvalid="keep",
)
interaction = Interaction(inputCols=["pay_ohe", "dist_imp"], outputCol="pay_dist_inter")
assembler = VectorAssembler(
    inputCols=["dist_imp", "fare_imp", "pass_imp", "pay_ohe", "pu_te", "do_te", "pay_dist_inter"],
    outputCol="unscaled_features",
    handleInvalid="keep",
)
scaler = StandardScaler(inputCol="unscaled_features", outputCol="features", withMean=False, withStd=True)
gbt = GBTClassifier(featuresCol="features", labelCol="high_tip_label", maxIter=40, maxBins=64, seed=42)

pipeline = Pipeline(stages=[imputer, indexer, ohe, target_enc, interaction, assembler, scaler, gbt])

# 3. Distributed hyperparameter tuning with bounded fold parallelism
param_grid = (
    ParamGridBuilder()
    .addGrid(target_enc.smoothing, [10.0, 50.0])
    .addGrid(gbt.maxDepth, [4, 6])
    .addGrid(gbt.stepSize, [0.05, 0.10])
    .build()
)
evaluator = BinaryClassificationEvaluator(labelCol="high_tip_label", metricName="areaUnderPR")

cv = CrossValidator(
    estimator=pipeline,
    estimatorParamMaps=param_grid,
    evaluator=evaluator,
    numFolds=3,
    parallelism=4,  # Evaluates up to 4 (fold, paramMap) pairs concurrently
    seed=42,
)

# 4. Fit on train_df only; score test_df and extract positive class probability via vector_to_array
cv_model = cv.fit(train_df)
scored_test_df = cv_model.transform(test_df).withColumn(
    "p_high_tip", vector_to_array(F.col("probability"))[1]
)
```

## 4. Evaluators & Metrics Selection Matrix (`pyspark.ml.evaluation`)

| Evaluator Class | Task Type | Key `metricName` Options | When to Use |
| :--- | :--- | :--- | :--- |
| **`BinaryClassificationEvaluator`** | Binary Classification (`0/1`) | `"areaUnderROC"`, `"areaUnderPR"` | Use `"areaUnderPR"` (PR-AUC) whenever the positive class is imbalanced ($\pi_+ < 0.10$, under 10% positive rate) |
| **`MulticlassClassificationEvaluator`** | Multiclass / Thresholded Binary | `"f1"`, `"weightedPrecision"`, `"weightedRecall"`, `"logLoss"`, `"accuracy"` | Use `"logLoss"` to verify probability calibration and `"f1"` for operating-threshold quality |
| **`RegressionEvaluator`** | Continuous Regression | `"rmse"`, `"mae"`, `"r2"`, `"mse"`, `"var"` | Pair `"rmse"` (penalizes tail outliers) with `"mae"` (robust to extreme fare outliers) |
| **`RankingEvaluator`** | Top-$K$ Recommendations (`ALS`) | `"ndcgAtK"`, `"meanAveragePrecisionAtK"`, `"precisionAtK"`, `"recallAtK"` | Requires `predictionCol` and `labelCol` as `ArrayType(DoubleType())` of ranked item IDs |
| **`ClusteringEvaluator`** | Unsupervised Clustering (`KMeans`, `GMM`) | `"silhouette"` (`distanceMeasure="squaredEuclidean"` or `"cosine"`) | Evaluates intra-cluster cohesion vs. nearest-cluster separation in $[-1, 1]$ |

## 5. High-Throughput Arrow Batch Inference (`predict_batch_udf` + `ModelCache`)

```python
import numpy as np
from pyspark.ml.functions import predict_batch_udf
from pyspark.sql.types import ArrayType, FloatType

class WorkerModelCache:
    _cache: dict[str, object] = {}

    @classmethod
    def get(cls, key: str, loader):
        if key not in cls._cache:
            cls._cache[key] = loader()
        return cls._cache[key]

def make_batch_scorer():
    weights = WorkerModelCache.get("linear_proj_v1", lambda: np.array([[0.4, -0.1], [0.2, 0.8]], dtype=np.float32))
    def predict(batch_features: np.ndarray) -> np.ndarray:
        return (batch_features @ weights).astype(np.float32)
    return predict

arrow_infer_udf = predict_batch_udf(
    make_batch_fn=make_batch_scorer,
    return_type=ArrayType(FloatType()),
    batch_size=2048,
    input_tensor_shapes=[[2]],
)
```

## 6. Official Documentation References

- [Apache Spark 4.x Machine Learning Library (MLlib) Guide](https://spark.apache.org/docs/latest/ml-guide.html)
- [Apache Spark 4.x PySpark ML Python API Reference](https://spark.apache.org/docs/latest/api/python/reference/pyspark.ml.html)
- [Apache Spark 4.x Spark Connect Overview](https://spark.apache.org/docs/latest/spark-connect-overview.html)
