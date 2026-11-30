# Lesson 01.4 — Leakage-Free Distributed ML Pipelines, Feature Transformers & Cloud Storage Model Persistence (`pyspark.ml`)

> **Lesson Metadata:** **Module 01 (`01_spark_connect_and_pipelines`)** · **Estimated Time:** 60 minutes · **Level:** Advanced Cloud AI Engineering · **Runtime:** Google Cloud Managed Service for Apache Spark `3.0` (Apache Spark `4.1.2` over gRPC Spark Connect) · **Est. Cloud Cost:** `\$0.05 – \$0.12` per shared 1-hour session (`ttl="3600s"`)

## 💡 Why This Matters

The most pervasive and expensive defect in enterprise tabular machine learning is **pre-split data leakage**. When engineers fit data-dependent feature preprocessors—such as `Imputer`, `TargetEncoder`, `RobustScaler`, `StandardScaler`, `MinMaxScaler`, `MaxAbsScaler`, `StringIndexer`, or `VectorIndexer`—across the full table $D$ before partitioning into `train_df` and `test_df`, information from future or held-out evaluation records leaks directly into training transformations:
1. **Target Leakage in Supervised Encoding (`TargetEncoder`):** Fitting `TargetEncoder` on $D_{\text{train}} \cup D_{\text{test}}$ incorporates the true test-set label outcomes $Y_{\text{test}}$ into the category posterior means, producing artificially inflated validation ROC-AUC scores that collapse in production.
2. **Distributional & Quantile Leakage (`Imputer`, `RobustScaler`, `StandardScaler`):** Computing medians, interquartile ranges ($\text{IQR} = Q_{0.75} - Q_{0.25}$), or sample variances across future periods masks temporal covariate shift and distorts tail anomaly thresholds.
3. **Unpersisted Ad-Hoc Preprocessing Graphs:** Deploying a bare classifier without bundling its upstream `SQLTransformer`, `ImputerModel`, `StringIndexerModel`, `OneHotEncoderModel`, `TargetEncoderModel`, `VectorAssembler`, `VectorSizeHint`, and `RobustScalerModel` inside a unified `PipelineModel` saved to Cloud Storage (`gs://my-project-id-spark-staging/models/...`) causes training-serving skew.

In this lesson, you will architect a zero-leakage `pyspark.ml.Pipeline` DAG over **BigLake Iceberg** tables, enforce temporal/stratified splitting strictly prior to `Pipeline.fit(train_df)`, inspect the full `Estimator` / `Transformer` / `Params` / `MLWritable` hierarchy, and persist the fitted `PipelineModel` to Google Cloud Storage.

## 🎯 Learning Objectives

By completing this lesson, you will be able to:
1. Distinguish stateless `Transformer` / `UnaryTransformer` stages (`SQLTransformer`, `Binarizer`, `Bucketizer`, `Normalizer`, `PolynomialExpansion`, `ElementwiseProduct`, `VectorAssembler`, `VectorSizeHint`, `VectorSlicer`, `IndexToString`) from stateful `Estimator` -> `Model` stages (`Imputer` -> `ImputerModel`, `StringIndexer` -> `StringIndexerModel`, `OneHotEncoder` -> `OneHotEncoderModel`, `TargetEncoder` -> `TargetEncoderModel`, `RobustScaler` -> `RobustScalerModel`, `StandardScaler` -> `StandardScalerModel`, `MinMaxScaler` -> `MinMaxScalerModel`, `MaxAbsScaler` -> `MaxAbsScalerModel`, `RFormula` -> `RFormulaModel`, `VectorIndexer` -> `VectorIndexerModel`).
2. Enforce the **Zero-Leakage Ordering Invariant**: partition `raw_df` into `train_df` and `test_df` via `.filter(...)` or `randomSplit(...)` strictly **before** invoking `pipeline.fit(train_df)`.
3. Formulate and tune m-estimate smoothed target encoding (`TargetEncoder(smoothing=m)`) and quantile-robust scaling (`RobustScaler`) on skewed tabular distributions.
4. Persist and reload a multi-stage `PipelineModel` to and from Google Cloud Storage (`gs://...`) using `MLWritable` / `MLReadable` (`model.write().overwrite().save(gcs_uri)` and `PipelineModel.load(gcs_uri)`).
5. Quantify the exact test-set optimism bias caused by pre-split `TargetEncoder` + `Imputer` leakage in **Stage 5 ("💥 Break-It at Scale")**.

## 🧠 Intuition First

### Split-Before-Fit Pipeline Isolation & Quantile Scaling (`RobustScaler`)

- **What it does:** Splits raw data into `train_df` and `test_df` before fitting any `Estimator`, freezing training medians, interquartile ranges, vocabularies, and weights inside a single `PipelineModel` saved to Cloud Storage.
- **Why you care:** Fitting `Imputer`, `RobustScaler`, `StandardScaler`, or `StringIndexer` on the full table before splitting leaks future quantiles and held-out distributions into training rows, inflating offline validation metrics while causing training-serving skew.
- **Knob to turn:** Partition `raw_df` via temporal `.filter(...)` or deterministic bucketing strictly before `pipeline.fit(train_df)`, set `handleInvalid="keep"` on categorical indexers/encoders so unseen production categories do not abort scoring, and tune `relativeError` (default `0.001`) on quantile-based `Imputer(strategy="median")` and `RobustScaler`.
- **Python intuition:**
  ```python
  # Estimate median & IQR on train_df only, then apply frozen stats to test_df:
  q25, med, q75 = np.percentile(x_train, [25.0, 50.0, 75.0])
  x_test_robust = (x_test - med) / max(q75 - q25, 1e-12)
  ```
- **Go deeper:** [Statistics for evaluation (`00/04`)](../../../../learning/00-math-for-ai/04_statistics_for_evaluation.ipynb) · [Distributed aggregation and parallelism (`00/09`)](../../../../learning/00-math-for-ai/09_distributed_aggregation_and_parallelism.ipynb) · [Generalization, CV, and model selection (`02/05`)](../../../../learning/02-supervised-learning/05_generalization_cv_and_model_selection.ipynb)

### Smoothed Target Encoding Shrinkage (`TargetEncoder`)

- **What it does:** Encodes each category as a sample-size-weighted blend between that category's training target rate and the global training prior.
- **Why you care:** Without shrinkage and strict split discipline, rare or singleton categories memorize their exact training label (`0.0` or `1.0`), turning high-cardinality IDs into severe target leakage that collapses on live traffic.
- **Knob to turn:** **Misleading default:** PySpark's `TargetEncoder` defaults to **`smoothing=0.0`** (zero shrinkage!) and performs **no internal cross-fitting** on `train_df`—unlike `sklearn.preprocessing.TargetEncoder(smooth="auto", cv=5)`, which automatically cross-fits out-of-fold target encodings with empirical-Bayes smoothing. Always split before `pipeline.fit(train_df)`, set `smoothing > 0` explicitly (for example `smoothing=5.0` with `handleInvalid="keep"`), and place the full `Pipeline` inside `CrossValidator` when tuning.
- **Formula:**
  $$\hat{e}(c) = \frac{n_c \bar{y}_c + m \bar{y}_{\text{train}}}{n_c + m} = w_c \bar{y}_c + (1 - w_c)\bar{y}_{\text{train}}, \qquad w_c = \frac{n_c}{n_c + m}$$
- **Python intuition:**
  ```python
  w = n_cat / (n_cat + smoothing)  # PySpark default smoothing=0.0 -> w=1.0 (memorizes singletons!)
  encoded = w * cat_mean + (1.0 - w) * global_mean
  ```
- **Worked example:** With global training positive rate `2/3` (`0.6667`) and `smoothing=2.0`, a `2`-row category with `cat_mean=1.0` encodes to `(2 * 1.0 + 2 * (2/3)) / 4 = 0.8333`, while a singleton (`n_cat=1`, `cat_mean=0.0`) shrinks safely to `0.4444` instead of memorizing `0.0000` under `smoothing=0.0`.
- **Go deeper:** [Probability and information (`00/03`)](../../../../learning/00-math-for-ai/03_probability_and_information.ipynb) · [First look and EDA checklist (`01/01`)](../../../../learning/01-exploratory-data-analysis/01_first_look_and_eda_checklist.ipynb) · [Generalization, CV, and model selection (`02/05`)](../../../../learning/02-supervised-learning/05_generalization_cv_and_model_selection.ipynb)

### `pyspark.ml` Estimator vs. Transformer Architecture Matrix

| Category | `Estimator` Class (Learns $\hat{\theta}_{\text{train}}$) | Fitted `Model` / Stateless `Transformer` | Learned State Saved to GCS (`MLWritable`) |
| :--- | :--- | :--- | :--- |
| **Missing Value Imputation** | `Imputer` | `ImputerModel` | Per-feature training mean/median `surrogateDF` |
| **Categorical Indexing & One-Hot** | `StringIndexer`, `OneHotEncoder`, `VectorIndexer` | `StringIndexerModel`, `OneHotEncoderModel`, `VectorIndexerModel` | Ordered vocabulary arrays & category sizes |
| **Supervised Target Encoding** | `TargetEncoder` | `TargetEncoderModel` | Per-category smoothed target statistics & prior |
| **Continuous Feature Scaling** | `StandardScaler`, `RobustScaler`, `MinMaxScaler`, `MaxAbsScaler` | `StandardScalerModel`, `RobustScalerModel`, `MinMaxScalerModel`, `MaxAbsScalerModel` | Training $\boldsymbol{\mu}, \boldsymbol{\sigma}$, median/IQR, or $[\min, \max]$ bounds |
| **Declarative Formula & SQL** | `RFormula` | `RFormulaModel`, `SQLTransformer` | Resolved formula terms & SQL projection AST |
| **Stateless Feature Engineering** | *(Stateless `Transformer`)* | `Binarizer`, `Bucketizer`, `Normalizer`, `PolynomialExpansion`, `ElementwiseProduct` | Hyperparameter metadata (`Param` / `Params`) only |
| **Vector Assembly & Metadata** | *(Stateless `Transformer`)* | `VectorAssembler`, `VectorSizeHint`, `VectorSlicer`, `IndexToString` | Input column schema, vector dimension hints & label map |

## 🏗️ Distributed Execution & Architecture

```mermaid
flowchart LR
    subgraph Lakehouse["BigLake Iceberg Source"]
        Raw["project_lakehouse.silver.penguins_curated"]
    end

    subgraph Split["Step 1: Strict Pre-Fit Split"]
        Tr["train_df (80% / Temporal Train)"]
        Te["test_df (20% / Held-Out Test)"]
    end

    subgraph FitDAG["Step 2: Pipeline.fit(train_df) Only"]
        SQL["SQLTransformer<br/>(culmen_ratio derived feature)"]
        Imp["Imputer(strategy='median')<br/>-> ImputerModel"]
        Idx["StringIndexer(handleInvalid='keep')<br/>-> StringIndexerModel"]
        OHE["OneHotEncoder + TargetEncoder<br/>-> Encoded Features"]
        Asm["VectorAssembler + VectorSizeHint<br/>-> raw_features"]
        Scl["RobustScaler + StandardScaler<br/>-> scaled_features"]
        LR["LogisticRegression<br/>-> LogisticRegressionModel"]
    end

    subgraph Persist["Step 3: GCS Persistence & Test Evaluation"]
        GCS["PipelineModel.write().overwrite().save(gcs_uri)<br/>(gs://my-project-id-spark-staging/models/...)"]
        Load["PipelineModel.load(gcs_uri).transform(test_df)"]
    end

    Raw --> Split
    Tr --> SQL --> Imp --> Idx --> OHE --> Asm --> Scl --> LR --> GCS --> Load
    Te --> Load
```

## 🛠️ Google Cloud Managed Spark & Open Lakehouse Implementation

Notice how `train_df` and `test_df` are created **first**, before any estimator is fitted:

```python
from pyspark.ml import Pipeline, PipelineModel
from pyspark.ml.classification import LogisticRegression
from pyspark.ml.evaluation import BinaryClassificationEvaluator
from pyspark.ml.feature import (
    Binarizer,
    Imputer,
    OneHotEncoder,
    RobustScaler,
    SQLTransformer,
    StandardScaler,
    StringIndexer,
    TargetEncoder,
    VectorAssembler,
    VectorSizeHint,
)

# 1. CRITICAL: Partition into train_df and test_df BEFORE fitting any Estimator!
train_df = base_df.filter("split_bucket < 8")
test_df = base_df.filter("split_bucket >= 8")

# 2. Compose the leakage-free multi-stage Pipeline
sql_tx = SQLTransformer(
    statement="SELECT *, (culmen_length_mm / culmen_depth_mm) AS culmen_ratio FROM __THIS__"
)
imputer = Imputer(
    strategy="median",
    inputCols=["culmen_length_mm", "culmen_depth_mm", "flipper_length_mm", "body_mass_g", "culmen_ratio"],
    outputCols=["culmen_len_imp", "culmen_dep_imp", "flipper_imp", "mass_imp", "ratio_imp"],
)
island_idx = StringIndexer(inputCol="island", outputCol="island_idx", handleInvalid="keep")
island_ohe = OneHotEncoder(inputCols=["island_idx"], outputCols=["island_ohe"])
island_te = TargetEncoder(
    inputCols=["island_idx"],
    outputCols=["island_te"],
    labelCol="binary_label",
    targetType="binary",
    smoothing=5.0,
    handleInvalid="keep",
)
mass_bin = Binarizer(threshold=4000.0, inputCol="mass_imp", outputCol="heavy_mass_flag")
assembler = VectorAssembler(
    inputCols=["culmen_len_imp", "culmen_dep_imp", "flipper_imp", "mass_imp", "ratio_imp", "island_te", "heavy_mass_flag", "island_ohe"],
    outputCol="assembled_features",
    handleInvalid="keep",
)
size_hint = VectorSizeHint(inputCol="assembled_features", size=10, handleInvalid="optimistic")
robust_scaler = RobustScaler(inputCol="assembled_features", outputCol="robust_features")
std_scaler = StandardScaler(inputCol="robust_features", outputCol="features", withMean=True, withStd=True)
clf = LogisticRegression(featuresCol="features", labelCol="binary_label", maxIter=30, regParam=0.02)

pipeline = Pipeline(
    stages=[sql_tx, imputer, island_idx, island_ohe, island_te, mass_bin, assembler, size_hint, robust_scaler, std_scaler, clf]
)
fitted_model: PipelineModel = pipeline.fit(train_df)
test_preds = fitted_model.transform(test_df)
```

## 💥 Stage 5: Break-It at Scale — Target Encoding & Imputation Pre-Split Leakage

### The Failure Mode
Suppose an engineer fits `TargetEncoder(smoothing=0.0)` and `Imputer` on the entire unsplit dataset $D$ for a high-cardinality identifier (such as `record_bucket_id`) before calling `randomSplit([0.8, 0.2])`:
- Because `TargetEncoder` memorizes the exact test-set target outcomes $y_i \in D_{\text{test}}$ during the pre-split pass, the evaluated test ROC-AUC jumps artificially toward $1.000$, masking a useless overfit feature.
- **Production Remediation:** Enforce AST and code-review guards ensuring that `train_df` / `test_df` splitting (`randomSplit` or temporal `.filter(...)`) always precedes every `.fit(train_df)` call, and encapsulate all stateful `Imputer`, `TargetEncoder`, `RobustScaler`, and `StandardScaler` stages inside `pyspark.ml.Pipeline`.

## 📂 Lesson Files & Execution Runbook

| File | Role | How to Run |
| :--- | :--- | :--- |
| [`demo.ipynb`](./demo.ipynb) | 5-badge 8-stage interactive cloud notebook with sanitized live GCP outputs | Open in Colab / Colab Enterprise / Workbench / BigQuery Studio or run locally |
| [`demo.py`](./demo.py) | Headless CLI execution of pre-fit train/test split, leakage-free `Pipeline`, Stage 5 leakage comparison, and GCS `PipelineModel` persistence | `uv run --directory workshops/apache-spark-ml python 01_spark_connect_and_pipelines/01.4_leakage_free_ml_pipelines_and_persistence/demo.py` |
| [`exercise.py`](./exercise.py) | Learner exercise stub (`status == "EXERCISE_STUB"`) for leakage-free `Pipeline` construction | `uv run --directory workshops/apache-spark-ml python 01_spark_connect_and_pipelines/01.4_leakage_free_ml_pipelines_and_persistence/exercise.py` |
| [`solution.py`](./solution.py) | Complete reference solution with pre-fit split, `TargetEncoder`, `Imputer`, `RobustScaler`, `StandardScaler`, and GCS save/load round-trip | `uv run --directory workshops/apache-spark-ml python 01_spark_connect_and_pipelines/01.4_leakage_free_ml_pipelines_and_persistence/solution.py` |

## Official Apache Spark ML Documentation References

The tables below cover the official Apache Spark ML Pipeline, Parameter, Persistence Utility, Function, and Tabular Feature Transformer documentation references assigned to Lesson `01.4`:

### 1. Core Pipeline Guides, Abstractions, Functions & Parameters

| # | Symbol / Guide | Official Apache Spark Documentation URL |
| :- | :--- | :--- |
| 1 | **ML Pipelines Guide** | `https://spark.apache.org/docs/latest/ml-pipeline.html` |
| 2 | **Extracting, Transforming and Selecting Features Guide** | `https://spark.apache.org/docs/latest/ml-features.html` |
| 3 | **`pyspark.ml.Estimator`** | `https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.Estimator.html` |
| 4 | **`pyspark.ml.Model`** | `https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.Model.html` |
| 5 | **`pyspark.ml.Pipeline`** | `https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.Pipeline.html` |
| 6 | **`pyspark.ml.PipelineModel`** | `https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.PipelineModel.html` |
| 7 | **`pyspark.ml.PredictionModel`** | `https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.PredictionModel.html` |
| 8 | **`pyspark.ml.Predictor`** | `https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.Predictor.html` |
| 9 | **`pyspark.ml.Transformer`** | `https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.Transformer.html` |
| 10 | **`pyspark.ml.UnaryTransformer`** | `https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.UnaryTransformer.html` |
| 11 | **`pyspark.ml.functions.array_to_vector`** | `https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.functions.array_to_vector.html` |
| 12 | **`pyspark.ml.functions.vector_to_array`** | `https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.functions.vector_to_array.html` |
| 13 | **`pyspark.ml.param.Param`** | `https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.param.Param.html` |
| 14 | **`pyspark.ml.param.Params`** | `https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.param.Params.html` |
| 15 | **`pyspark.ml.param.TypeConverters`** | `https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.param.TypeConverters.html` |

### 2. Model Persistence & Read/Write Utilities

| # | Symbol | Official Apache Spark Documentation URL |
| :- | :--- | :--- |
| 16 | **`pyspark.ml.util.BaseReadWrite`** | `https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.util.BaseReadWrite.html` |
| 17 | **`pyspark.ml.util.DefaultParamsReadable`** | `https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.util.DefaultParamsReadable.html` |
| 18 | **`pyspark.ml.util.DefaultParamsReader`** | `https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.util.DefaultParamsReader.html` |
| 19 | **`pyspark.ml.util.DefaultParamsWritable`** | `https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.util.DefaultParamsWritable.html` |
| 20 | **`pyspark.ml.util.DefaultParamsWriter`** | `https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.util.DefaultParamsWriter.html` |
| 21 | **`pyspark.ml.util.GeneralMLWriter`** | `https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.util.GeneralMLWriter.html` |
| 22 | **`pyspark.ml.util.HasTrainingSummary`** | `https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.util.HasTrainingSummary.html` |
| 23 | **`pyspark.ml.util.Identifiable`** | `https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.util.Identifiable.html` |
| 24 | **`pyspark.ml.util.MLReadable`** | `https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.util.MLReadable.html` |
| 25 | **`pyspark.ml.util.MLReader`** | `https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.util.MLReader.html` |
| 26 | **`pyspark.ml.util.MLWritable`** | `https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.util.MLWritable.html` |
| 27 | **`pyspark.ml.util.MLWriter`** | `https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.util.MLWriter.html` |

### 3. Tabular Feature Transformers, Encoders, Imputers & Scalers

| # | Symbol | Official Apache Spark Documentation URL |
| :- | :--- | :--- |
| 28 | **`pyspark.ml.feature.Binarizer`** | `https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.feature.Binarizer.html` |
| 29 | **`pyspark.ml.feature.Bucketizer`** | `https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.feature.Bucketizer.html` |
| 30 | **`pyspark.ml.feature.ElementwiseProduct`** | `https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.feature.ElementwiseProduct.html` |
| 31 | **`pyspark.ml.feature.Imputer`** | `https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.feature.Imputer.html` |
| 32 | **`pyspark.ml.feature.ImputerModel`** | `https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.feature.ImputerModel.html` |
| 33 | **`pyspark.ml.feature.IndexToString`** | `https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.feature.IndexToString.html` |
| 34 | **`pyspark.ml.feature.MaxAbsScaler`** | `https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.feature.MaxAbsScaler.html` |
| 35 | **`pyspark.ml.feature.MaxAbsScalerModel`** | `https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.feature.MaxAbsScalerModel.html` |
| 36 | **`pyspark.ml.feature.MinMaxScaler`** | `https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.feature.MinMaxScaler.html` |
| 37 | **`pyspark.ml.feature.MinMaxScalerModel`** | `https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.feature.MinMaxScalerModel.html` |
| 38 | **`pyspark.ml.feature.Normalizer`** | `https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.feature.Normalizer.html` |
| 39 | **`pyspark.ml.feature.OneHotEncoder`** | `https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.feature.OneHotEncoder.html` |
| 40 | **`pyspark.ml.feature.OneHotEncoderModel`** | `https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.feature.OneHotEncoderModel.html` |
| 41 | **`pyspark.ml.feature.PolynomialExpansion`** | `https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.feature.PolynomialExpansion.html` |
| 42 | **`pyspark.ml.feature.RFormula`** | `https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.feature.RFormula.html` |
| 43 | **`pyspark.ml.feature.RFormulaModel`** | `https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.feature.RFormulaModel.html` |
| 44 | **`pyspark.ml.feature.RobustScaler`** | `https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.feature.RobustScaler.html` |
| 45 | **`pyspark.ml.feature.RobustScalerModel`** | `https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.feature.RobustScalerModel.html` |
| 46 | **`pyspark.ml.feature.SQLTransformer`** | `https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.feature.SQLTransformer.html` |
| 47 | **`pyspark.ml.feature.StandardScaler`** | `https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.feature.StandardScaler.html` |
| 48 | **`pyspark.ml.feature.StandardScalerModel`** | `https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.feature.StandardScalerModel.html` |
| 49 | **`pyspark.ml.feature.StringIndexer`** | `https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.feature.StringIndexer.html` |
| 50 | **`pyspark.ml.feature.StringIndexerModel`** | `https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.feature.StringIndexerModel.html` |
| 51 | **`pyspark.ml.feature.TargetEncoder`** | `https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.feature.TargetEncoder.html` |
| 52 | **`pyspark.ml.feature.TargetEncoderModel`** | `https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.feature.TargetEncoderModel.html` |
| 53 | **`pyspark.ml.feature.VectorAssembler`** | `https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.feature.VectorAssembler.html` |
| 54 | **`pyspark.ml.feature.VectorIndexer`** | `https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.feature.VectorIndexer.html` |
| 55 | **`pyspark.ml.feature.VectorIndexerModel`** | `https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.feature.VectorIndexerModel.html` |
| 56 | **`pyspark.ml.feature.VectorSizeHint`** | `https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.feature.VectorSizeHint.html` |
| 57 | **`pyspark.ml.feature.VectorSlicer`** | `https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.feature.VectorSlicer.html` |

---
**Navigation:** [⬅️ Previous: Lesson 01.3 — Distributed Statistical Testing & Single-Pass EDA](../01.3_distributed_statistical_testing_and_eda/README.md) · [Back to Module 01 Overview](../README.md)
