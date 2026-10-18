# ⚡ Apache Spark ML & PySpark ML Mastery Workshop (`workshops/apache-spark-ml/`)

> **Theme:** Apache Spark ML & PySpark ML — Guides & Python API Reference


> ⏱️ **Estimated Time:** 90–120 mins (Module) | 📊 **Level:** Intermediate | 💰 **Cost:** Free Local Mode (`uv` + `local[*]`) / <$0.10 on GCP Dataproc Serverless

## 💡 Why This Matters

When datasets grow beyond single-node RAM into hundreds of millions of rows, single-machine ML pipelines fail with out-of-memory errors. **Apache Spark ML & PySpark ML Mastery Workshop (`workshops/apache-spark-ml/`)** lets you process, featurize, and train models across distributed partitions in parallel—without writing low-level MapReduce code or risking training-to-test data leakage.

## 🎯 Learning Objectives

By completing **Apache Spark ML & PySpark ML Mastery Workshop (`workshops/apache-spark-ml/`)**, you will be able to:
1. **Understand the Core Architecture:** Explain the intuition, execution model, and real-world use cases behind **Apache Spark ML & PySpark ML Mastery Workshop (`workshops/apache-spark-ml/`)**.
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

Welcome to the **Apache Spark ML & PySpark ML Mastery Workshop**, grounded **100%** in the **308 official URLs** of your consolidated **Official Documentation** knowledge base (**`Apache Spark ML & PySpark ML — Guides & Python API Reference`**, Notebook) and the Google Cloud **`gcp-spark` & `ml-best-practices` Skills**.

---

## 🌟 Pedagogical Architecture: The 4-File Sub-Module Bundle

Every lesson across all **6 Modules (24 Sub-Modules)** is self-contained in its own directory and includes **4 engineering deliverables** (plus the 1-click root setup notebook [`00_setup_spark_ml_environment.ipynb`](./00_setup_spark_ml_environment.ipynb)):

1. 📖 **`README.md` (Deep Technical Lecture & Documentation Index)**:
   - Architectural deep dive into Catalyst/Tungsten distributed execution, `Estimator` / `Transformer` / `PipelineModel` execution graphs, and numerical stability.
   - Visual **Mermaid DAG & execution diagrams**.
   - Production best practices (`from pyspark.ml.functions import vector_to_array`, strict `randomSplit` before `.fit()`, Spark-side aggregations before `.limit().toPandas()`, and `F.broadcast()` lookup joins).
   - **`## Official Apache Spark ML Documentation References`** table with direct clickable links to the underlying `https://spark.apache.org/docs/latest/...` guides and `pyspark.ml.*` / `pyspark.mllib.*` API reference pages (**all 308/308 URLs mapped across the 24 sub-modules**).
2. 📓 **`demo.ipynb` (Interactive Dual-Mode Jupyter Notebook)**:
   - Runs identically in **Local `uv` Mode** (`local[*]`) or **Google Cloud Managed Spark** (**Dataproc Serverless**, **BigQuery Studio Apache Spark Stored Procedures**, and **Colab Enterprise**).
   - Every code cell is followed by a **Markdown narrative cell** analyzing the mathematical and distributed systems results (`ml-best-practices`), Matplotlib charts, and an interactive **Hands-On Exercise (`TODO`) + Complete Reference Solution** at the bottom.
3. 🐍 **`demo.py` (Standalone Dual-Mode PySpark CLI Script)**:
   - Runnable immediately from the terminal (`uv run --directory workshops/apache-spark-ml python <module>/<submodule>/demo.py`) with headless Matplotlib output (`matplotlib.use("Agg")`).
4. 🛠️ **`exercise.py` & `solution.py` (Hands-On PySpark ML Engineering Challenge)**:
   - Standalone engineering exercise with guided `TODO` starter scaffolding and an automated verification harness.

---

## 🏛️ Dual-Mode Execution Engine (`local[*]` + GCP Dataproc Serverless)

```mermaid
flowchart LR
    subgraph SourceData["Enterprise Synthetic & Lakehouse Datasets"]
        D1["FinTech Fraud & Credit Telemetry"]
        D2["Omnichannel Retail & Catalog Reviews"]
        D3["Cloud Fleet Survival & Sensor Logs"]
    end

    subgraph PipelineDAG["Leakage-Free pyspark.ml.Pipeline"]
        P1["randomSplit([0.8, 0.2], seed=42)"]
        P2["Imputer + StringIndexer + OneHotEncoder"]
        P3["VectorAssembler + StandardScaler"]
        P4["Estimator (GBT / ALS / KMeans / CrossValidator)"]
    end

    subgraph Runtime["Dual-Mode SparkSession"]
        R1["Local: uv run python (local[*])"]
        R2["GCP: Dataproc Serverless & BigLake Iceberg"]
    end

    SourceData --> P1 --> P2 --> P3 --> P4 --> Runtime
```

### Quickstart Commands

```bash
# 1. Sync the dedicated uv virtual environment (PySpark + PyArrow + Pandas + Matplotlib)
uv sync --directory workshops/apache-spark-ml

# 2. Run any sub-module CLI demo locally on Cloudtop
uv run --directory workshops/apache-spark-ml python \
  01-spark-ml-pipelines-linalg-and-statistics/01_spark_ml_overview_dataframes_and_pipeline_architecture/demo.py

# 3. Run any sub-module hands-on exercise & verification suite
uv run --directory workshops/apache-spark-ml python \
  01-spark-ml-pipelines-linalg-and-statistics/01_spark_ml_overview_dataframes_and_pipeline_architecture/solution.py
```

---

## 🗺️ Complete 6-Module, 24-Sub-Module Curriculum (`308/308` Official URLs)

### [Module 01: Spark ML Architecture, Pipelines, Linear Algebra & Distributed Statistics](./01-spark-ml-pipelines-linalg-and-statistics/README.md)
| Lesson | Sub-Module Directory | Core Spark ML & PySpark ML Capabilities |
| :---: | :--- | :--- |
| **01.1** | [`01_spark_ml_overview_dataframes_and_pipeline_architecture`](./01-spark-ml-pipelines-linalg-and-statistics/01_spark_ml_overview_dataframes_and_pipeline_architecture/README.md) | `ml-guide.html`, `ml-pipeline.html`, `Pipeline`, `PipelineModel`, `Estimator`, `Transformer`, `Model`, `Predictor`, `PredictionModel`, `UnaryTransformer`, `Param`, `Params`, `TypeConverters`. |
| **01.2** | [`02_ml_data_sources_libsvm_images_and_vector_functions`](./01-spark-ml-pipelines-linalg-and-statistics/02_ml_data_sources_libsvm_images_and_vector_functions/README.md) | `ml-datasource.html`, `ImageSchema`, `vector_to_array`, `array_to_vector`, `MLReadable`, `MLWritable`, `MLReader`, `MLWriter`, `GeneralMLWriter`. |
| **01.3** | [`03_distributed_linear_algebra_vectors_and_matrices`](./01-spark-ml-pipelines-linalg-and-statistics/03_distributed_linear_algebra_vectors_and_matrices/README.md) | `ml-linalg-guide.html`, `Vectors`, `Vector`, `DenseVector`, `SparseVector`, `VectorUDT`, `Matrices`, `Matrix`, `DenseMatrix`, `SparseMatrix`, `MatrixUDT`. |
| **01.4** | [`04_distributed_statistics_correlations_hypothesis_testing_and_summarizer`](./01-spark-ml-pipelines-linalg-and-statistics/04_distributed_statistics_correlations_hypothesis_testing_and_summarizer/README.md) | `ml-statistics.html`, `Correlation`, `ChiSquareTest`, `Summarizer`, `KolmogorovSmirnovTest`, `ANOVATest`, `FValueTest`, `SummaryBuilder`. |

### [Module 02: Distributed Feature Engineering, Text/Signal Extraction, Selection & LSH](./02-distributed-feature-engineering-and-lsh/README.md)
| Lesson | Sub-Module Directory | Core Feature Engineering & LSH Capabilities |
| :---: | :--- | :--- |
| **02.1** | [`01_text_and_signal_feature_extractors_tfidf_word2vec_and_dct`](./02-distributed-feature-engineering-and-lsh/01_text_and_signal_feature_extractors_tfidf_word2vec_and_dct/README.md) | `ml-features.html`, `Tokenizer`, `RegexTokenizer`, `StopWordsRemover`, `NGram`, `HashingTF`, `IDF`, `CountVectorizer`, `Word2Vec`, `FeatureHasher`, `DCT`. |
| **02.2** | [`02_categorical_and_numerical_transformers_scalers_encoders_and_imputer`](./02-distributed-feature-engineering-and-lsh/02_categorical_and_numerical_transformers_scalers_encoders_and_imputer/README.md) | `StringIndexer`, `IndexToString`, `OneHotEncoder`, `TargetEncoder`, `StandardScaler`, `RobustScaler`, `MinMaxScaler`, `MaxAbsScaler`, `Normalizer`, `Imputer`, `Bucketizer`, `QuantileDiscretizer`, `Binarizer`, `PolynomialExpansion`, `Interaction`, `ElementwiseProduct`. |
| **02.3** | [`03_vector_assembly_sql_transformer_rformula_and_pca`](./02-distributed-feature-engineering-and-lsh/03_vector_assembly_sql_transformer_rformula_and_pca/README.md) | `VectorAssembler`, `VectorIndexer`, `VectorSizeHint`, `VectorSlicer`, `SQLTransformer`, `RFormula`, `PCA`, `PCAModel`. |
| **02.4** | [`04_feature_selection_and_locality_sensitive_hashing_lsh`](./02-distributed-feature-engineering-and-lsh/04_feature_selection_and_locality_sensitive_hashing_lsh/README.md) | `ChiSqSelector`, `VarianceThresholdSelector`, `UnivariateFeatureSelector`, `BucketedRandomProjectionLSH`, `MinHashLSH` (`approxSimilarityJoin`, `approxNearestNeighbors`). |

### [Module 03: Supervised Learning at Scale — Classification, Regression & Survival Analysis](./03-supervised-classification-and-regression/README.md)
| Lesson | Sub-Module Directory | Core Supervised Learning Capabilities |
| :---: | :--- | :--- |
| **03.1** | [`01_linear_and_probabilistic_classifiers_logistic_svc_naive_bayes_and_fm`](./03-supervised-classification-and-regression/01_linear_and_probabilistic_classifiers_logistic_svc_naive_bayes_and_fm/README.md) | `ml-classification-regression.html`, `LogisticRegression`, `BinaryLogisticRegressionSummary`, `LinearSVC`, `NaiveBayes`, `FMClassifier`, `OneVsRest`. |
| **03.2** | [`02_tree_ensembles_and_multilayer_perceptron_classifiers`](./03-supervised-classification-and-regression/02_tree_ensembles_and_multilayer_perceptron_classifiers/README.md) | `DecisionTreeClassifier`, `RandomForestClassifier`, `GBTClassifier`, `MultilayerPerceptronClassifier`. |
| **03.3** | [`03_generalized_linear_and_tree_ensemble_regressors`](./03-supervised-classification-and-regression/03_generalized_linear_and_tree_ensemble_regressors/README.md) | `LinearRegression`, `GeneralizedLinearRegression`, `DecisionTreeRegressor`, `RandomForestRegressor`, `GBTRegressor`, `FMRegressor`. |
| **03.4** | [`04_survival_analysis_aft_and_isotonic_calibration_regression`](./03-supervised-classification-and-regression/04_survival_analysis_aft_and_isotonic_calibration_regression/README.md) | `AFTSurvivalRegression`, `AFTSurvivalRegressionModel`, `IsotonicRegression`, `IsotonicRegressionModel`. |

### [Module 04: Unsupervised Clustering, Topic Modeling (LDA), Recommenders (ALS) & Pattern Mining](./04-clustering-recommenders-and-pattern-mining/README.md)
| Lesson | Sub-Module Directory | Core Unsupervised & Recommendation Capabilities |
| :---: | :--- | :--- |
| **04.1** | [`01_centroid_and_hierarchical_clustering_kmeans_and_bisecting_kmeans`](./04-clustering-recommenders-and-pattern-mining/01_centroid_and_hierarchical_clustering_kmeans_and_bisecting_kmeans/README.md) | `ml-clustering.html`, `KMeans`, `KMeansModel`, `KMeansSummary`, `BisectingKMeans`, `BisectingKMeansModel`, `ClusteringSummary`. |
| **04.2** | [`02_probabilistic_clustering_gmm_latent_dirichlet_allocation_and_pic`](./04-clustering-recommenders-and-pattern-mining/02_probabilistic_clustering_gmm_latent_dirichlet_allocation_and_pic/README.md) | `GaussianMixture`, `GaussianMixtureModel`, `LDA`, `LocalLDAModel`, `DistributedLDAModel`, `PowerIterationClustering`. |
| **04.3** | [`03_collaborative_filtering_matrix_factorization_with_als`](./04-clustering-recommenders-and-pattern-mining/03_collaborative_filtering_matrix_factorization_with_als/README.md) | `ml-collaborative-filtering.html`, `ALS`, `ALSModel` (explicit vs. implicit feedback, `coldStartStrategy="drop"`, `recommendForAllUsers`). |
| **04.4** | [`04_frequent_pattern_mining_fpgrowth_association_rules_and_prefixspan`](./04-clustering-recommenders-and-pattern-mining/04_frequent_pattern_mining_fpgrowth_association_rules_and_prefixspan/README.md) | `ml-frequent-pattern-mining.html`, `FPGrowth`, `FPGrowthModel`, `PrefixSpan`. |

### [Module 05: Model Evaluation, Hyperparameter Tuning, `TorchDistributor` & GCP Dataproc Production](./05-evaluation-tuning-deep-learning-and-gcp-dataproc/README.md)
| Lesson | Sub-Module Directory | Core Evaluation, Tuning & Production Capabilities |
| :---: | :--- | :--- |
| **05.1** | [`01_model_evaluation_metrics_binary_multiclass_regression_and_ranking`](./05-evaluation-tuning-deep-learning-and-gcp-dataproc/01_model_evaluation_metrics_binary_multiclass_regression_and_ranking/README.md) | `Evaluator`, `BinaryClassificationEvaluator`, `MulticlassClassificationEvaluator`, `RegressionEvaluator`, `ClusteringEvaluator`, `MultilabelClassificationEvaluator`, `RankingEvaluator`. |
| **05.2** | [`02_hyperparameter_tuning_cross_validator_and_train_validation_split`](./05-evaluation-tuning-deep-learning-and-gcp-dataproc/02_hyperparameter_tuning_cross_validator_and_train_validation_split/README.md) | `ml-tuning.html`, `ParamGridBuilder`, `CrossValidator`, `CrossValidatorModel`, `TrainValidationSplit`, `TrainValidationSplitModel` (`parallelism`, `foldCol`, `stdMetrics`). |
| **05.3** | [`03_distributed_deep_learning_torch_distributor_and_deepspeed`](./05-evaluation-tuning-deep-learning-and-gcp-dataproc/03_distributed_deep_learning_torch_distributor_and_deepspeed/README.md) | `ml-advanced.html`, `TorchDistributor`, `DeepSpeedTorchDistributor`, custom `Estimator`/`Transformer` extensibility. |
| **05.4** | [`04_production_spark_ml_on_gcp_dataproc_serverless_biglake_and_security`](./05-evaluation-tuning-deep-learning-and-gcp-dataproc/04_production_spark_ml_on_gcp_dataproc_serverless_biglake_and_security/README.md) | `ml-security.html`, GCP `Dataproc Serverless`, `BigQuery Studio Apache Spark`, `BigLake Iceberg`, `SparkXGBClassifier` best practices, `F.broadcast()` optimization. |

### [Module 06: RDD-Based `spark.mllib` Architecture, Optimization, PMML & DataFrame Migration](./06-rdd-mllib-interop-optimization-and-migration/README.md)
| Lesson | Sub-Module Directory | Core RDD `spark.mllib` & Migration Capabilities |
| :---: | :--- | :--- |
| **06.1** | [`01_mllib_rdd_data_types_labeled_point_and_distributed_matrices`](./06-rdd-mllib-interop-optimization-and-migration/01_mllib_rdd_data_types_labeled_point_and_distributed_matrices/README.md) | `mllib-guide.html`, `mllib-data-types.html`, `mllib-statistics.html`, `mllib-feature-extraction.html`, `LabeledPoint`, `RowMatrix`, `IndexedRowMatrix`, `CoordinateMatrix`, `BlockMatrix`, `pyspark.mllib.linalg.*`, `pyspark.mllib.stat.*`, `pyspark.mllib.feature.*`, `pyspark.mllib.random.*`, `pyspark.mllib.util.*`. |
| **06.2** | [`02_mllib_supervised_classifiers_regressors_and_decision_trees`](./06-rdd-mllib-interop-optimization-and-migration/02_mllib_supervised_classifiers_regressors_and_decision_trees/README.md) | `mllib-classification-regression.html`, `mllib-linear-methods.html`, `mllib-decision-tree.html`, `mllib-ensembles.html`, `mllib-naive-bayes.html`, `mllib-isotonic-regression.html`, `pyspark.mllib.classification.*`, `pyspark.mllib.regression.*`, `pyspark.mllib.tree.*`. |
| **06.3** | [`03_mllib_clustering_svd_pca_als_and_evaluation_metrics`](./06-rdd-mllib-interop-optimization-and-migration/03_mllib_clustering_svd_pca_als_and_evaluation_metrics/README.md) | `mllib-clustering.html`, `mllib-dimensionality-reduction.html`, `mllib-collaborative-filtering.html`, `mllib-frequent-pattern-mining.html`, `mllib-evaluation-metrics.html`, `pyspark.mllib.clustering.*`, `pyspark.mllib.recommendation.*`, `pyspark.mllib.fpm.*`, `pyspark.mllib.evaluation.*`. |
| **06.4** | [`04_mllib_optimization_pmml_export_and_dataframe_ml_migration`](./06-rdd-mllib-interop-optimization-and-migration/04_mllib_optimization_pmml_export_and_dataframe_ml_migration/README.md) | `mllib-optimization.html`, `mllib-pmml-model-export.html`, `ml-migration-guide.html` (SGD, L-BFGS, PMML export, and converting `pyspark.mllib` RDD pipelines to `pyspark.ml` DataFrames). |

---

## Verify This Workshop

Run the unified verification suite for `apache-spark-ml` from the repository root:

```bash
uv run --project tools verify-workshop apache-spark-ml
```
