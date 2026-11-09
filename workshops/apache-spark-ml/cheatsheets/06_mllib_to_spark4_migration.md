# Cheatsheet 06: Legacy RDD `pyspark.mllib` to Spark 4.x DataFrame `pyspark.ml` Connect & Serverless Batch Migration Reference

> **Quick Navigation:** [Cheatsheets Index](./README.md) | [Workshop README](../README.md) | [Instructor Guide](../INSTRUCTOR_GUIDE.md) | [Architecture 04](../architectures/04_distributed_ml_rabit_gpu_xgboost_and_als_blocking_topology.md)

## 1. Architectural Shift: Why Legacy RDD `pyspark.mllib` Cannot Run on Spark Connect

Apache Spark's original machine learning API (`pyspark.mllib`) was built on low-level **Resilient Distributed Datasets (RDDs)** and requires direct in-process access to `spark.sparkContext` (`sc`) and Py4J Java RDD bridges. In **Apache Spark 4.x (`4.1.2`)**, `pyspark.mllib` is in maintenance-only mode and **cannot execute over Spark Connect gRPC sessions (`ManagedSparkSession`)** because Spark Connect replaces the monolithic driver `SparkContext` with a decoupled logical plan protocol (`ExecutePlanRequest`).

```mermaid
flowchart LR
    subgraph Legacy["1. Legacy RDD pyspark.mllib (Serverless Batch Only)"]
        R1["spark.sparkContext.parallelize() / RDD&lt;LabeledPoint&gt;"]
        R2["pyspark.mllib.linalg.Vectors (DenseVector / SparseVector)"]
        R3["LogisticRegressionWithLBFGS.train(rdd)"]
        R1 --> R2 --> R3
    end

    subgraph ParityAudit["2. Strangler Migration Parity Gate (Lesson 04.4)"]
        P1["Run Legacy mllib Baseline in Dataproc Serverless Batch"]
        P2["Run Modern pyspark.ml Pipeline over ManagedSparkSession"]
        P3["Verify Mathematical Equivalence: np.allclose(rtol=1e-4, atol=1e-4)"]
        P1 & P2 --> P3
    end

    subgraph Modern["3. Spark 4.x DataFrame pyspark.ml (Spark Connect Native)"]
        M1["Iceberg / BigQuery DataFrame + VectorAssembler"]
        M2["pyspark.ml.linalg.Vectors + vector_to_array()"]
        M3["Pipeline.fit(train_df) via @try_remote_fit & RemoteModelRef"]
        M1 --> M2 --> M3
    end

    Legacy --> P1
    Modern --> P2
```

## 2. Core Data Types & Linear Algebra Migration Matrix (`pyspark.mllib.linalg` -> `pyspark.ml.linalg`)

| Legacy RDD `pyspark.mllib` Construct | Spark 4.x DataFrame `pyspark.ml` Replacement | Conversion & Migration Pattern |
| :--- | :--- | :--- |
| `pyspark.mllib.linalg.Vector` / `Vectors` | `pyspark.ml.linalg.Vector` / `Vectors` + `VectorAssembler` | Assemble DataFrame numeric columns with `VectorAssembler` or convert arrays via `array_to_vector` |
| `pyspark.mllib.linalg.DenseVector` / `SparseVector` | `pyspark.ml.linalg.DenseVector` / `SparseVector` | Extract to Catalyst `ArrayType(DoubleType())` via `from pyspark.ml.functions import vector_to_array` |
| `pyspark.mllib.regression.LabeledPoint(label, features)` | Standard DataFrame with `labelCol="label"` and `featuresCol="features"` | Replace `RDD[LabeledPoint]` with a typed Spark SQL `DataFrame` |
| `pyspark.mllib.linalg.Matrix` / `DenseMatrix` / `SparseMatrix` | `pyspark.ml.linalg.Matrix` / `DenseMatrix` / `SparseMatrix` | Local parameter matrices returned by `model.coefficientMatrix` |
| `pyspark.mllib.linalg.distributed.RowMatrix` / `IndexedRowMatrix` / `CoordinateMatrix` / `BlockMatrix` | `pyspark.ml.feature.PCA`, `pyspark.ml.stat.Correlation`, or Spark SQL matrix aggregations | Use DataFrame `PCA(k=...)` or `Correlation.corr(df, "features")` over Spark Connect; run distributed SVD in Serverless Batch if raw `RowMatrix.computeSVD` is required |

```python
# Side-by-Side Code Migration Example: Logistic Regression & Feature Scaling
# --- LEGACY (RDD pyspark.mllib — requires SparkContext in Serverless Batch) ---
# from pyspark.mllib.classification import LogisticRegressionWithLBFGS
# from pyspark.mllib.feature import StandardScaler as MllibStandardScaler
# from pyspark.mllib.regression import LabeledPoint
# model_mllib = LogisticRegressionWithLBFGS.train(scaled_labeled_point_rdd, iterations=50)

# --- MODERN (Spark 4.x DataFrame pyspark.ml — works on Spark Connect & Serverless Batch) ---
from pyspark.ml import Pipeline
from pyspark.ml.classification import LogisticRegression
from pyspark.ml.feature import StandardScaler, VectorAssembler
from pyspark.ml.functions import vector_to_array
from pyspark.sql import functions as F

pipeline = Pipeline(
    stages=[
        VectorAssembler(inputCols=["trip_distance", "fare_amount", "hour_of_day"], outputCol="raw_features"),
        StandardScaler(inputCol="raw_features", outputCol="features", withMean=True, withStd=True),
        LogisticRegression(featuresCol="features", labelCol="label", maxIter=50, regParam=0.01),
    ]
)
pipeline_model = pipeline.fit(train_df)
predictions_df = pipeline_model.transform(test_df).withColumn("prob_1", vector_to_array(F.col("probability"))[1])
```

## 3. Complete `110/110` Official Legacy `pyspark.mllib` & Migration Documentation Index

Every single legacy `pyspark.mllib` guide and Python API class from the official Apache Spark documentation (`110` URLs total) is cataloged below with its direct Spark 4.x `pyspark.ml` DataFrame migration target.

### 3.1 Migration Guides & Legacy `mllib-*.html` User Guides (`19` URLs)

| # | Legacy `mllib` Guide / Migration Document | Spark 4.x Cloud-Native Migration Target |
| :---: | :--- | :--- |
| 1 | https://spark.apache.org/docs/latest/ml-migration-guide.html | Official MLlib RDD-to-DataFrame (`pyspark.ml`) Migration Guide |
| 2 | https://spark.apache.org/docs/latest/api/python/reference/pyspark.mllib.html | Migrate package imports from `pyspark.mllib` to `pyspark.ml` |
| 3 | https://spark.apache.org/docs/latest/mllib-guide.html | Migrate to [`ml-guide.html`](https://spark.apache.org/docs/latest/ml-guide.html) (`pyspark.ml` DataFrame pipelines) |
| 4 | https://spark.apache.org/docs/latest/mllib-data-types.html | Migrate `LabeledPoint` & `IndexedRowMatrix` to DataFrame columns + `VectorAssembler` |
| 5 | https://spark.apache.org/docs/latest/mllib-statistics.html | Migrate `Statistics.colStats` / `corr` to `pyspark.ml.stat.Summarizer` & `Correlation` (`01.3`) |
| 6 | https://spark.apache.org/docs/latest/mllib-classification-regression.html | Migrate to `pyspark.ml.classification.*` & `pyspark.ml.regression.*` (`04.1`) |
| 7 | https://spark.apache.org/docs/latest/mllib-linear-methods.html | Migrate SGD linear models to L-BFGS / OWL-QN `LogisticRegression` & `LinearRegression` (`04.1`) |
| 8 | https://spark.apache.org/docs/latest/mllib-naive-bayes.html | Migrate to DataFrame `pyspark.ml.classification.NaiveBayes` (`04.1`) |
| 9 | https://spark.apache.org/docs/latest/mllib-decision-tree.html | Migrate to `DecisionTreeClassifier` & `DecisionTreeRegressor` (`04.1`) |
| 10 | https://spark.apache.org/docs/latest/mllib-ensembles.html | Migrate to `RandomForestClassifier`, `GBTClassifier`, or L4 GPU `SparkXGBClassifier` (`04.1`, `04.2`) |
| 11 | https://spark.apache.org/docs/latest/mllib-isotonic-regression.html | Migrate to `pyspark.ml.regression.IsotonicRegression` for probability calibration (`04.2`) |
| 12 | https://spark.apache.org/docs/latest/mllib-collaborative-filtering.html | Migrate to `pyspark.ml.recommendation.ALS(coldStartStrategy="drop")` (`04.3`) |
| 13 | https://spark.apache.org/docs/latest/mllib-clustering.html | Migrate to `pyspark.ml.clustering.KMeans`, `BisectingKMeans`, `GaussianMixture`, `LDA` (`04.3`) |
| 14 | https://spark.apache.org/docs/latest/mllib-dimensionality-reduction.html | Migrate to `pyspark.ml.feature.PCA` (`02.3`) |
| 15 | https://spark.apache.org/docs/latest/mllib-feature-extraction.html | Migrate to `pyspark.ml.feature.*` (`HashingTF`, `IDF`, `Word2Vec`, `StandardScaler`, `Normalizer`) |
| 16 | https://spark.apache.org/docs/latest/mllib-frequent-pattern-mining.html | Migrate to `pyspark.ml.fpm.FPGrowth` and `PrefixSpan` (`04.3`) |
| 17 | https://spark.apache.org/docs/latest/mllib-evaluation-metrics.html | Migrate to `BinaryClassificationEvaluator`, `MulticlassClassificationEvaluator`, `RegressionEvaluator`, `RankingEvaluator` |
| 18 | https://spark.apache.org/docs/latest/mllib-optimization.html | L-BFGS and limited-memory quasi-Newton solvers built into `pyspark.ml` estimators |
| 19 | https://spark.apache.org/docs/latest/mllib-pmml-model-export.html | Replace legacy PMML export with `PipelineModel.write().overwrite().save("gs://...")` & Vertex Model Registry |

### 3.2 Classification & Regression Legacy RDD APIs (`20` URLs)

| # | Legacy `pyspark.mllib.classification` / `regression` API URL | Spark 4.x `pyspark.ml` Replacement |
| :---: | :--- | :--- |
| 20 | https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.classification.LogisticRegressionModel.html | `pyspark.ml.classification.LogisticRegressionModel` |
| 21 | https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.classification.LogisticRegressionWithLBFGS.html | `pyspark.ml.classification.LogisticRegression` (uses L-BFGS/OWL-QN by default) |
| 22 | https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.classification.LogisticRegressionWithSGD.html | `pyspark.ml.classification.LogisticRegression` |
| 23 | https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.classification.NaiveBayes.html | `pyspark.ml.classification.NaiveBayes` |
| 24 | https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.classification.NaiveBayesModel.html | `pyspark.ml.classification.NaiveBayesModel` |
| 25 | https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.classification.SVMModel.html | `pyspark.ml.classification.LinearSVCModel` |
| 26 | https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.classification.SVMWithSGD.html | `pyspark.ml.classification.LinearSVC` |
| 27 | https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.classification.StreamingLogisticRegressionWithSGD.html | Structured Streaming `transformWithState` + online feature store / micro-batch `PipelineModel.transform` |
| 28 | https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.regression.IsotonicRegression.html | `pyspark.ml.regression.IsotonicRegression` |
| 29 | https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.regression.IsotonicRegressionModel.html | `pyspark.ml.regression.IsotonicRegressionModel` |
| 30 | https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.regression.LabeledPoint.html | DataFrame columns (`labelCol`, `featuresCol`) or `pyspark.ml.feature.LabeledPoint` |
| 31 | https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.regression.LassoModel.html | `pyspark.ml.regression.LinearRegressionModel` (`elasticNetParam=1.0`) |
| 32 | https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.regression.LassoWithSGD.html | `pyspark.ml.regression.LinearRegression(elasticNetParam=1.0, regParam=...)` |
| 33 | https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.regression.LinearModel.html | `pyspark.ml.regression.LinearRegressionModel` / `GeneralizedLinearRegressionModel` |
| 34 | https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.regression.LinearRegressionModel.html | `pyspark.ml.regression.LinearRegressionModel` |
| 35 | https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.regression.LinearRegressionWithSGD.html | `pyspark.ml.regression.LinearRegression(solver="auto")` |
| 36 | https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.regression.RidgeRegressionModel.html | `pyspark.ml.regression.LinearRegressionModel` (`elasticNetParam=0.0`) |
| 37 | https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.regression.RidgeRegressionWithSGD.html | `pyspark.ml.regression.LinearRegression(elasticNetParam=0.0, regParam=...)` |
| 38 | https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.regression.StreamingLinearAlgorithm.html | Structured Streaming micro-batch `PipelineModel.transform` or `transformWithState` (`07.1`) |
| 39 | https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.regression.StreamingLinearRegressionWithSGD.html | Structured Streaming micro-batch `LinearRegressionModel.transform` (`07.1`) |

### 3.3 Tree Ensembles, Clustering, Recommendation & Frequent Pattern Mining (`25` URLs)

| # | Legacy `pyspark.mllib.tree` / `clustering` / `recommendation` / `fpm` API URL | Spark 4.x `pyspark.ml` Replacement |
| :---: | :--- | :--- |
| 40 | https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.tree.DecisionTree.html | `pyspark.ml.classification.DecisionTreeClassifier` / `DecisionTreeRegressor` |
| 41 | https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.tree.DecisionTreeModel.html | `pyspark.ml.classification.DecisionTreeClassificationModel` / `DecisionTreeRegressionModel` |
| 42 | https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.tree.GradientBoostedTrees.html | `pyspark.ml.classification.GBTClassifier` / `GBTRegressor` / `SparkXGBClassifier` |
| 43 | https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.tree.GradientBoostedTreesModel.html | `pyspark.ml.classification.GBTClassificationModel` / `GBTRegressionModel` |
| 44 | https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.tree.RandomForest.html | `pyspark.ml.classification.RandomForestClassifier` / `RandomForestRegressor` |
| 45 | https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.tree.RandomForestModel.html | `pyspark.ml.classification.RandomForestClassificationModel` / `RandomForestRegressionModel` |
| 46 | https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.clustering.BisectingKMeans.html | `pyspark.ml.clustering.BisectingKMeans` |
| 47 | https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.clustering.BisectingKMeansModel.html | `pyspark.ml.clustering.BisectingKMeansModel` |
| 48 | https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.clustering.GaussianMixture.html | `pyspark.ml.clustering.GaussianMixture` |
| 49 | https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.clustering.GaussianMixtureModel.html | `pyspark.ml.clustering.GaussianMixtureModel` |
| 50 | https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.clustering.KMeans.html | `pyspark.ml.clustering.KMeans` |
| 51 | https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.clustering.KMeansModel.html | `pyspark.ml.clustering.KMeansModel` |
| 52 | https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.clustering.LDA.html | `pyspark.ml.clustering.LDA` |
| 53 | https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.clustering.LDAModel.html | `pyspark.ml.clustering.LDAModel` / `LocalLDAModel` / `DistributedLDAModel` |
| 54 | https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.clustering.PowerIterationClustering.html | `pyspark.ml.clustering.PowerIterationClustering` |
| 55 | https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.clustering.PowerIterationClusteringModel.html | `pyspark.ml.clustering.PowerIterationClustering.assignClusters(df)` |
| 56 | https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.clustering.StreamingKMeans.html | Structured Streaming micro-batch `KMeansModel.transform` or stateful centroids in `transformWithState` |
| 57 | https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.clustering.StreamingKMeansModel.html | `pyspark.ml.clustering.KMeansModel` |
| 58 | https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.recommendation.ALS.html | `pyspark.ml.recommendation.ALS(coldStartStrategy="drop")` |
| 59 | https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.recommendation.MatrixFactorizationModel.html | `pyspark.ml.recommendation.ALSModel` (`recommendForAllUsers`, `recommendForAllItems`) |
| 60 | https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.recommendation.Rating.html | DataFrame columns `(userCol, itemCol, ratingCol)` |
| 61 | https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.fpm.FPGrowth.html | `pyspark.ml.fpm.FPGrowth` |
| 62 | https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.fpm.FPGrowthModel.html | `pyspark.ml.fpm.FPGrowthModel` (`freqItemsets`, `associationRules`) |
| 63 | https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.fpm.PrefixSpan.html | `pyspark.ml.fpm.PrefixSpan` (`findFrequentSequentialPatterns(df)`) |
| 64 | https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.fpm.PrefixSpanModel.html | DataFrame returned by `pyspark.ml.fpm.PrefixSpan.findFrequentSequentialPatterns` |

### 3.4 Feature Extraction, Evaluation Metrics, Statistics, Random & Utilities (`28` URLs)

| # | Legacy `pyspark.mllib.feature` / `evaluation` / `stat` / `random` / `util` API URL | Spark 4.x `pyspark.ml` Replacement |
| :---: | :--- | :--- |
| 65 | https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.feature.ChiSqSelector.html | `pyspark.ml.feature.UnivariateFeatureSelector` / `ChiSqSelector` (`02.3`) |
| 66 | https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.feature.ChiSqSelectorModel.html | `pyspark.ml.feature.UnivariateFeatureSelectorModel` / `ChiSqSelectorModel` |
| 67 | https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.feature.ElementwiseProduct.html | `pyspark.ml.feature.ElementwiseProduct` |
| 68 | https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.feature.HashingTF.html | `pyspark.ml.feature.HashingTF` (`02.4`) |
| 69 | https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.feature.IDF.html | `pyspark.ml.feature.IDF` (`02.4`) |
| 70 | https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.feature.IDFModel.html | `pyspark.ml.feature.IDFModel` |
| 71 | https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.feature.Normalizer.html | `pyspark.ml.feature.Normalizer` (`p=2.0`) |
| 72 | https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.feature.StandardScaler.html | `pyspark.ml.feature.StandardScaler` (`withMean=False, withStd=True`) |
| 73 | https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.feature.StandardScalerModel.html | `pyspark.ml.feature.StandardScalerModel` |
| 74 | https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.feature.Word2Vec.html | `pyspark.ml.feature.Word2Vec` (`02.4`) or Vertex AI `gemini-embedding-2` (`06.2`) |
| 75 | https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.feature.Word2VecModel.html | `pyspark.ml.feature.Word2VecModel` |
| 76 | https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.evaluation.BinaryClassificationMetrics.html | `pyspark.ml.evaluation.BinaryClassificationEvaluator` (`areaUnderROC`, `areaUnderPR`) |
| 77 | https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.evaluation.MulticlassMetrics.html | `pyspark.ml.evaluation.MulticlassClassificationEvaluator` (`f1`, `logLoss`, `accuracy`) |
| 78 | https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.evaluation.MultilabelMetrics.html | `pyspark.ml.evaluation.MultilabelClassificationEvaluator` |
| 79 | https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.evaluation.RankingMetrics.html | `pyspark.ml.evaluation.RankingEvaluator` (`ndcgAtK`, `meanAveragePrecisionAtK`) |
| 80 | https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.evaluation.RegressionMetrics.html | `pyspark.ml.evaluation.RegressionEvaluator` (`rmse`, `mae`, `r2`) |
| 81 | https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.stat.ChiSqTestResult.html | `pyspark.ml.stat.ChiSquareTest.test(df, "features", "label")` (`01.3`) |
| 82 | https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.stat.KernelDensity.html | DataFrame histogram aggregation / SciPy KDE over bounded `.toPandas()` sample |
| 83 | https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.stat.KolmogorovSmirnovTestResult.html | `pyspark.ml.stat.KolmogorovSmirnovTest.test(df, "sample", "norm", 0.0, 1.0)` (`01.3`) |
| 84 | https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.stat.MultivariateGaussian.html | `pyspark.ml.stat.MultivariateGaussian` (`01.3`) |
| 85 | https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.stat.MultivariateStatisticalSummary.html | `pyspark.ml.stat.Summarizer.metrics("mean", "variance", "count", "min", "max")` (`01.3`) |
| 86 | https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.stat.Statistics.html | `pyspark.ml.stat.Summarizer`, `Correlation`, `ChiSquareTest`, `KolmogorovSmirnovTest` |
| 87 | https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.random.RandomRDDs.html | `spark.range(N).select(F.randn(seed=42), F.rand(seed=42))` DataFrame generators |
| 88 | https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.util.JavaLoader.html | `pyspark.ml.util.MLReadable` / `DefaultParamsReadable` |
| 89 | https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.util.JavaSaveable.html | `pyspark.ml.util.MLWritable` / `DefaultParamsWritable` |
| 90 | https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.util.LinearDataGenerator.html | `spark.range(N)` with synthetic linear expression columns |
| 91 | https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.util.Loader.html | `pyspark.ml.util.MLReader` |
| 92 | https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.util.MLUtils.html | `spark.read.format("libsvm").load(...)` + `VectorAssembler` |
| 93 | https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.util.Saveable.html | `pyspark.ml.util.MLWriter` (`model.write().overwrite().save("gs://...")`) |

### 3.5 Linear Algebra (`pyspark.mllib.linalg` & `linalg.distributed`) Legacy APIs (`17` URLs)

| # | Legacy `pyspark.mllib.linalg` API URL | Spark 4.x `pyspark.ml.linalg` / DataFrame Replacement |
| :---: | :--- | :--- |
| 94 | https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.linalg.DenseMatrix.html | `pyspark.ml.linalg.DenseMatrix` (`01.2`) |
| 95 | https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.linalg.DenseVector.html | `pyspark.ml.linalg.DenseVector` + `vector_to_array` (`01.2`) |
| 96 | https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.linalg.Matrices.html | `pyspark.ml.linalg.Matrices` (`01.2`) |
| 97 | https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.linalg.Matrix.html | `pyspark.ml.linalg.Matrix` (`01.2`) |
| 98 | https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.linalg.QRDecomposition.html | Distributed Gramian $X^{\top}X$ aggregation or `pyspark.ml.regression.LinearRegression` normal solver |
| 99 | https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.linalg.SparseMatrix.html | `pyspark.ml.linalg.SparseMatrix` (`01.2`) |
| 100 | https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.linalg.SparseVector.html | `pyspark.ml.linalg.SparseVector` (`12k + 4` byte sparse format, `01.2`) |
| 101 | https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.linalg.Vector.html | `pyspark.ml.linalg.Vector` (`01.2`) |
| 102 | https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.linalg.Vectors.html | `pyspark.ml.linalg.Vectors` + `array_to_vector` / `vector_to_array` (`01.2`) |
| 103 | https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.linalg.distributed.BlockMatrix.html | Blocked DataFrame join multiplication or Serverless Batch `BlockMatrix` (`04.4`) |
| 104 | https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.linalg.distributed.CoordinateMatrix.html | DataFrame `(row_id, col_id, value)` triplet format (`ALS` input format, `04.3`) |
| 105 | https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.linalg.distributed.DistributedMatrix.html | Spark SQL DataFrame with `VectorUDT` column (`features`) |
| 106 | https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.linalg.distributed.IndexedRow.html | DataFrame row `(id: Long, vector: VectorUDT)` |
| 107 | https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.linalg.distributed.IndexedRowMatrix.html | DataFrame `(row_id: Long, features: VectorUDT)` |
| 108 | https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.linalg.distributed.MatrixEntry.html | DataFrame row `(i: Long, j: Long, value: Double)` |
| 109 | https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.linalg.distributed.RowMatrix.html | DataFrame `VectorUDT` column + `pyspark.ml.feature.PCA` / `Correlation` |
| 110 | https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.linalg.distributed.SingularValueDecomposition.html | `pyspark.ml.feature.PCA` (`02.3`) or Serverless Batch `RowMatrix.computeSVD` (`04.4`) |

## 4. Production Migration Verification Checklist (`Lesson 04.4`)

- [ ] **Step 1 (Audit):** Scan legacy repository imports for `pyspark.mllib` and map every class to its `pyspark.ml` DataFrame equivalent in Section 3 above.
- [ ] **Step 2 (Batch Baseline):** If a legacy `pyspark.mllib` model is currently running in production, run a reference inference pass in a Dataproc Serverless Batch (`spark_ml_lab.batches.submit_serverless_batch`) and write reference scores to `project_lakehouse`.
- [ ] **Step 3 (Connect Pipeline):** Build the equivalent leakage-free `pyspark.ml.Pipeline` over `ManagedSparkSession` (`@try_remote_fit`) and match regularization (`regParam`, `elasticNetParam`, `standardization=True`) and convergence (`tol`, `maxIter`) settings.
- [ ] **Step 4 (Mathematical Parity Gate):** Assert `np.allclose(legacy_scores, spark4_connect_scores, rtol=1e-4, atol=1e-4)` and verify ROC-AUC / RMSE parity before decommissioning the RDD batch job.

## 5. Architectural Comparison: Legacy `pyspark.mllib` (RDD) vs. Spark 4.x `pyspark.ml` (Connect)

| Architectural Dimension | Legacy `pyspark.mllib` (RDD API) | Spark 4.x `pyspark.ml` (DataFrame + Connect) |
| :--- | :--- | :--- |
| **Execution Transport** | Requires driver-local `SparkContext` (`sc._jvm` Py4J bridge) | Thin gRPC + Apache Arrow `SparkSession` (`@try_remote_fit`, `RemoteModelRef`) |
| **Query Optimization** | Opaque Python/JVM RDD closures; zero Catalyst or Tungsten optimization | Full Catalyst logical/physical optimization, AQE, and Meta Velox offload |
| **Pipeline Composition** | Manual procedural Python glue code across separate RDD transformations | Declarative `Pipeline(stages=[...])` with leakage-free `CrossValidator` |
| **Serialization Format** | Legacy Java/Pickled RDD directories tied to exact Spark minor versions | Language-neutral Parquet/JSON metadata (`MLWritable` / `MLReadable`) |

## 6. Official Documentation References

- [Apache Spark 4.x Machine Learning Library (MLlib) Guide](https://spark.apache.org/docs/latest/ml-guide.html)
- [Apache Spark 4.x MLlib Migration Guide (`ml-migration-guide.html`)](https://spark.apache.org/docs/latest/ml-migration-guide.html)
- [PySpark `pyspark.ml` DataFrame-Based API Reference](https://spark.apache.org/docs/latest/api/python/reference/pyspark.ml.html)
- [PySpark Legacy `pyspark.mllib` RDD-Based API Reference](https://spark.apache.org/docs/latest/api/python/reference/pyspark.mllib.html)

