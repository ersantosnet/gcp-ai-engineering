# Lesson 04.1 — Distributed Linear Models (OWL-QN / IRLS GLM), PLANET Tree Ensembles & Weibull AFT Survival Analysis

> **Module 04 · Distributed Classical ML, L4 GPU-Accelerated XGBoost, Blocked ALS & Legacy MLlib Migration**
> **Cloud Runtime:** Managed Service for Apache Spark Serverless Runtime `3.0` (`Apache Spark 4.1.2`, `ManagedSparkSession`)
> **Lakehouse Assets:** `` `nyc_taxi_iceberg`.public_data.nyc_taxicab ``, `` `project_lakehouse`.silver.nyc_taxi_sample ``, and `` `project_lakehouse`.gold.trip_fare_survival_features ``
> **Companion Reference Hubs:** [`../../lectures/04_distributed_classical_ml_gpu_xgboost_als_and_migration.md`](../../lectures/04_distributed_classical_ml_gpu_xgboost_als_and_migration.md) · [`../../architectures/04_distributed_ml_rabit_gpu_xgboost_and_als_blocking_topology.md`](../../architectures/04_distributed_ml_rabit_gpu_xgboost_and_als_blocking_topology.md) · [`../../cheatsheets/03_pyspark_ml_connect_pipeline_and_tuning_patterns.md`](../../cheatsheets/03_pyspark_ml_connect_pipeline_and_tuning_patterns.md)

## 1. Learning Objectives

By the end of this lesson, you will be able to:
1. Formulate and train distributed ElasticNet linear and classification models (`LogisticRegression`, `LinearRegression`, `LinearSVC`, `FMClassifier`, `FMRegressor`, `MultilayerPerceptronClassifier`, `NaiveBayes`, `OneVsRest`) using distributed L-BFGS and Orthant-Wise Limited-memory Quasi-Newton (**OWL-QN**) gradient reductions over Spark Connect.
2. Model skewed, strictly positive continuous targets (such as NYC Taxi tip and fare amounts) using `GeneralizedLinearRegression` across exponential-family distributions (`family="gamma"`, `"poisson"`, `"tweedie"`, `"gaussian"`, `"binomial"`) via Iteratively Reweighted Least Squares (**IRLS**).
3. Predict right-censored time-to-event durations and conditional survival quantiles ($P(T \le t_q \mid \mathbf{x}) = q$) using `AFTSurvivalRegression` (Weibull Accelerated Failure Time model).
4. Scale distributed decision trees and ensembles (`DecisionTreeClassifier`, `DecisionTreeRegressor`, `RandomForestClassifier`, `RandomForestRegressor`, `GBTClassifier`, `GBTRegressor`, and `IsotonicRegression`) using the **PLANET / Yggdrasil** quantile-sketch histogram algorithm while bounding `maxBins` and `maxMemoryInMB`.

## 2. Architecture: Distributed OWL-QN / IRLS & PLANET Histogram Aggregation

```mermaid
flowchart LR
    subgraph Client["Spark Connect Thin Client (spark_ml_lab)"]
        Spec["pyspark.ml Estimator Specs<br/>LogisticRegression / GeneralizedLinearRegression<br/>AFTSurvivalRegression / RandomForest / GBT"]
    end

    subgraph Driver["Managed Spark 3.0 Driver (Spark 4.1.2)"]
        OWLQN["L-BFGS / OWL-QN Optimizer<br/>Two-Loop Inverse Hessian Update (m=10)"]
        IRLS["GLM Weighted Least Squares (IRLS)<br/>Cholesky Normal Equations (d <= 4096)"]
        PLANET["PLANET Tree Controller<br/>Level-Wise Split Gain Evaluation"]
        RemoteRef["RemoteModelRef Handle<br/>& TrainingSummary Metrics"]
    end

    subgraph Executors["Distributed Serverless Executors (BigLake Iceberg Scan)"]
        GradAgg["treeAggregate Gradient & Loss Reduction<br/>O(d) Vector Checksums per Partition"]
        WLS["Partition Gram Matrix X^T W X & X^T W z<br/>Exponential Family Working Responses"]
        Hist["Yggdrasil Quantile Histograms<br/>(maxBins=32, maxMemoryInMB=256)"]
    end

    Spec --> OWLQN & IRLS & PLANET
    OWLQN <--> GradAgg
    IRLS <--> WLS
    PLANET <--> Hist
    OWLQN & IRLS & PLANET --> RemoteRef
```

## 🧠 Intuition First

### ElasticNet Linear Models & OWL-QN Orthant Clipping
- **What it does:** Blends smooth L2 ridge shrinkage with sparse L1 feature selection inside distributed `LogisticRegression` and `LinearRegression`, clipping weights that try to cross zero during quasi-Newton steps directly to `0.0`.
- **Why you care:** Standard L-BFGS chatters across the sharp L1 corner at zero, whereas Breeze's OWL-QN solver keeps fast `m = 10` quasi-Newton convergence while zeroing out noisy columns across wide feature vectors.
- **Knob to turn:** `regParam` ($\lambda \ge 0$, overall regularization strength; inverse to scikit-learn's `C`) and `elasticNetParam` ($\alpha \in [0, 1]$, matching scikit-learn's `l1_ratio`: `0.0` runs L-BFGS ridge, `1.0` runs OWL-QN lasso, and `(0, 1)` blends both). Keep `standardization=True` (default) so penalty scale stays independent of raw feature units.
- **Python intuition:**
  ```python
  l1_reg = reg_param * elastic_net_param
  l2_reg = 0.5 * reg_param * (1.0 - elastic_net_param)
  elastic_penalty = l1_reg * float(np.sum(np.abs(w))) + l2_reg * float(w @ w)
  ```
- **Go deeper:** [OWL-QN orthant clipping (`concept_index.md`)](../../../../learning/00-math-for-ai/concept_index.md#owl-qn-orthant-clipping) · [Calculus for learning (`00/02`)](../../../../learning/00-math-for-ai/02_calculus_for_learning.ipynb) · [Linear and logistic regression from scratch (`02/02`)](../../../../learning/02-supervised-learning/02_linear_and_logistic_regression_from_scratch.ipynb) · [Folder 02 README](../../../../learning/02-supervised-learning/README.md) · [Optimizer zoo (`04/04`)](../../../../learning/04-gradient-descent/04_optimizer_zoo.ipynb)

### Generalized Linear Models (IRLS, Gamma & Tweedie)
- **What it does:** Links linear predictors $g(\mu) = \mathbf{x}^\top \boldsymbol{\beta}$ to exponential-family variance laws $V(\mu)$ and solves each Iteratively Reweighted Least Squares (`IRLS`) step via a distributed Gramian `treeAggregate` and driver Cholesky solve.
- **Why you care:** Squared-error regression predicts negative fares and over-reacts to tail outliers, whereas `family="gamma"` (`link="log"`) fits strictly positive right-skewed fares and `family="tweedie"` (`variancePower=1.5`) handles exact-zero plus positive tip distributions natively.
- **Knob to turn:** `family`, `link` (or `variancePower` / `linkPower`), and `regParam`. **Hard `4,096`-feature solver cap:** `GeneralizedLinearRegression` (`normal` / `irls` Cholesky solvers) **caps at `4,096` features** (`WeightedLeastSquares` driver Gramian limit); wider feature vectors (`d > 4,096`, such as hashed text or wide one-hot encodings) require switching to `LogisticRegression` or `LinearRegression` with `l-bfgs` or `owl-qn`.
- **Go deeper:** [Linear and logistic regression from scratch (`02/02`)](../../../../learning/02-supervised-learning/02_linear_and_logistic_regression_from_scratch.ipynb) · [Folder 02 README](../../../../learning/02-supervised-learning/README.md) · [Distributed aggregation (`00/09`)](../../../../learning/00-math-for-ai/09_distributed_aggregation_and_parallelism.ipynb)

| GLM Family | Variance $V(\mu)$ | Canonical Link $g(\mu)$ | Supported Links in `pyspark.ml` | Primary Lakehouse Modeling Use Case |
| :--- | :---: | :---: | :--- | :--- |
| `gaussian` | $1$ | `identity` ($\mu$) | `identity`, `log`, `inverse` | Continuous symmetric targets (`y` unrestricted) |
| `binomial` | $\mu(1 - \mu)$ | `logit` ($\ln(\mu / (1 - \mu))$) | `logit`, `probit`, `cloglog` | Binary classification probabilities (`y` in `{0, 1}`) |
| `poisson` | $\mu$ | `log` ($\ln \mu$) | `log`, `identity`, `sqrt` | Non-negative event counts (`y >= 0` integers) |
| `gamma` | $\mu^2$ | `inverse` ($\mu^{-1}$) | `inverse`, `identity`, `log` | Strictly positive right-skewed costs (`y > 0`, e.g., trip fare) |
| `tweedie` | $\mu^p$ (`variancePower`) | $\mu^{1-p}$ (`linkPower`) | Power link (`p` in `[1, 2]` Compound Poisson-Gamma) | Zero-inflated continuous amounts (e.g., tip amount with exact zeros) |

### Weibull AFT Survival Analysis & Right-Censoring
- **What it does:** Models log-duration with an extreme-value scale parameter so both completed trips and ongoing right-censored trips inform calibrated P25/P50/P75 duration quantiles.
- **Why you care:** Dropping active trips at snapshot cutoff (`censor=0.0`) biases long-corridor ETAs downward by `30%+`, whereas right-censored likelihood credits every ongoing trip with survival probability $P(T > t_i \mid \mathbf{x}_i)$.
- **Knob to turn:** `censorCol="censor"` (**`1.0` = uncensored finished event, `0.0` = right-censored** still active), `quantileProbabilities=[0.25, 0.5, 0.75]`, and strictly positive `labelCol` ($t_i > 0$).
- **Formula:**
  $$t_q(\mathbf{x}_i) = \exp\left(\mathbf{x}_i^\top \hat{\boldsymbol{\beta}} + \hat{\sigma} \ln(-\ln(1 - q))\right)$$
- **Python intuition:**
  ```python
  eta = 2.20 + 0.15 * miles + 0.25 * rush_hour
  q_probs = np.array([0.25, 0.50, 0.75])
  t_q = np.exp(eta + sigma * np.log(-np.log(1.0 - q_probs)))  # [P25, P50, P75] minutes
  ```
- **Worked example:** With $\beta_0 = 2.20$, $\beta_1 = 0.15\text{ mi}^{-1}$, $\beta_2 = 0.25$, and $\hat{\sigma} = 0.30$ ($\hat{\sigma}\ln(-\ln(1-q)) = [-0.3738, -0.1100, +0.0980]$), the table below gives the exact scale prediction $\exp(\eta_i)$ and duration quantiles across three NYC corridors.
- **Go deeper:** [Weibull AFT and right-censoring (`concept_index.md`)](../../../../learning/00-math-for-ai/concept_index.md#weibull-aft-and-right-censoring) · [Probability and information (`00/03`)](../../../../learning/00-math-for-ai/03_probability_and_information.ipynb) · [Distributions, outliers, and transformations (`01/02`)](../../../../learning/01-exploratory-data-analysis/02_distributions_outliers_and_transformations.ipynb) · [Folder 01 README](../../../../learning/01-exploratory-data-analysis/README.md)

### Factorization Machines & PLANET Histogram Tree Ensembles
- **What it does:** `FMClassifier` / `FMRegressor` score sparse pairwise feature interactions in linear $O(k \cdot d)$ time, while PLANET / Yggdrasil trees (`DecisionTree`, `RandomForest`, `GBT`) bin continuous columns via `approxQuantile` / `QuantileDiscretizer` sketches to evaluate Gini impurity, Shannon entropy, or variance splits level-by-level (with `IsotonicRegression` PAVA available for monotonic calibration).
- **Knob to turn:** `factorSize` ($k$, default `8`) on `FMClassifier` / `FMRegressor`; `maxBins` (default `32`) and `maxMemoryInMB` (`256 MB` batched split buffer) on tree ensembles.
- **Python intuition:**
  ```python
  pairwise = 0.5 * np.sum((X @ V) ** 2 - (X ** 2) @ (V ** 2), axis=1)  # O(k * d) FM identity
  ```
- **Go deeper:** [Linear algebra for embeddings (`00/05`)](../../../../learning/00-math-for-ai/05_linear_algebra_for_embeddings.ipynb) · [Trees, forests, and boosting (`02/03`)](../../../../learning/02-supervised-learning/03_trees_forests_and_boosting.ipynb) · [Metrics, thresholds, and calibration (`02/04`)](../../../../learning/02-supervised-learning/04_metrics_thresholds_and_calibration.ipynb)

## 4. Worked Example: Weibull AFT Survival Quantiles

| Trip Profile | Linear Predictor `eta` | Scale `exp(eta)` | P25 Duration `t_0.25` | Median `t_0.50` | P75 Duration `t_0.75` |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **1. Short Off-Peak (`2 mi, rush=0`)** | `2.50` | `12.18 min` | `8.38 min` | `10.91 min` | `13.44 min` |
| **2. Medium Rush-Hour (`4 mi, rush=1`)** | `3.05` | `21.12 min` | `14.53 min` | `18.92 min` | `23.29 min` |
| **3. Airport Express (`10 mi, rush=1`)** | `3.95` | `51.94 min` | `35.74 min` | `46.53 min` | `57.28 min` |

## 5. Stage 5 — 💥 Break-It at Scale: Non-Positive Durations in `AFTSurvivalRegression` & `Gamma` GLM

Both `AFTSurvivalRegression` ($\ln T_i$) and `GeneralizedLinearRegression(family="gamma", link="log")` require strictly positive response values ($y_i > 0$). Raw trip telemetry frequently contains zero-duration or zero-fare canceled records ($y_i \le 0$). Passing unfiltered $y_i \le 0$ rows causes log-likelihood evaluation to fail. In **Stage 5**, we trigger and catch the non-positive survival duration guardrail and remediate it by enforcing a positive domain filter (`F.col("duration_minutes") > F.lit(0.05)`) inside our leakage-free preprocessing stage.

## 6. Complete Official Apache Spark 4.x Classification & Regression Documentation Index

### 6.1 Classification Guide & Linear / Margin / Neural / Bayesian / Multiclass Classifiers
- [Classification and Regression — Official Spark ML Programming Guide](https://spark.apache.org/docs/latest/ml-classification-regression.html)
- [`LogisticRegression` — L-BFGS / OWL-QN Binomial & Multinomial Classifier](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.classification.LogisticRegression.html)
- [`LogisticRegressionModel` — Fitted Logistic Regression Transformer](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.classification.LogisticRegressionModel.html)
- [`LogisticRegressionSummary` — Multiclass Evaluation Summary](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.classification.LogisticRegressionSummary.html)
- [`LogisticRegressionTrainingSummary` — Objective History & Iteration Diagnostics](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.classification.LogisticRegressionTrainingSummary.html)
- [`BinaryLogisticRegressionSummary` — ROC, PR & Threshold F-Measure Curves](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.classification.BinaryLogisticRegressionSummary.html)
- [`BinaryLogisticRegressionTrainingSummary` — Binary Training Convergence Summary](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.classification.BinaryLogisticRegressionTrainingSummary.html)
- [`LinearSVC` — OWL-QN L2-Regularized Hinge-Loss Support Vector Classifier](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.classification.LinearSVC.html)
- [`LinearSVCModel` — Fitted Linear Support Vector Model](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.classification.LinearSVCModel.html)
- [`LinearSVCSummary` — Support Vector Evaluation Summary](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.classification.LinearSVCSummary.html)
- [`LinearSVCTrainingSummary` — Support Vector Optimization History](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.classification.LinearSVCTrainingSummary.html)
- [`FMClassifier` — Pairwise Interaction Factorization Machine Classifier](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.classification.FMClassifier.html)
- [`FMClassificationModel` — Fitted Factorization Machine Classification Model](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.classification.FMClassificationModel.html)
- [`FMClassificationSummary` — Factorization Machine Evaluation Metrics](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.classification.FMClassificationSummary.html)
- [`FMClassificationTrainingSummary` — Factorization Machine Objective History](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.classification.FMClassificationTrainingSummary.html)
- [`MultilayerPerceptronClassifier` — Feedforward Neural Network Classifier](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.classification.MultilayerPerceptronClassifier.html)
- [`MultilayerPerceptronClassificationModel` — Fitted MLP Model](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.classification.MultilayerPerceptronClassificationModel.html)
- [`MultilayerPerceptronClassificationSummary` — MLP Evaluation Summary](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.classification.MultilayerPerceptronClassificationSummary.html)
- [`MultilayerPerceptronClassificationTrainingSummary` — MLP Training Trajectory](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.classification.MultilayerPerceptronClassificationTrainingSummary.html)
- [`NaiveBayes` — Multinomial, Bernoulli, Complement & Gaussian Naive Bayes](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.classification.NaiveBayes.html)
- [`NaiveBayesModel` — Fitted Naive Bayes Model](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.classification.NaiveBayesModel.html)

### 6.2 Multiclass Meta-Estimators & Distributed Tree Classification Ensembles
- [`OneVsRest` — Parallel Binary-to-Multiclass Reduction Estimator](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.classification.OneVsRest.html)
- [`OneVsRestModel` — Fitted One-vs-Rest Multiclass Model](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.classification.OneVsRestModel.html)
- [`DecisionTreeClassifier` — PLANET Histogram Decision Tree Classifier](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.classification.DecisionTreeClassifier.html)
- [`DecisionTreeClassificationModel` — Fitted Decision Tree Classifier](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.classification.DecisionTreeClassificationModel.html)
- [`RandomForestClassifier` — Bagged PLANET Decision Tree Ensemble Classifier](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.classification.RandomForestClassifier.html)
- [`RandomForestClassificationModel` — Fitted Random Forest Classification Model](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.classification.RandomForestClassificationModel.html)
- [`RandomForestClassificationSummary` — Multiclass Random Forest Evaluation Summary](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.classification.RandomForestClassificationSummary.html)
- [`RandomForestClassificationTrainingSummary` — Random Forest Training Summary](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.classification.RandomForestClassificationTrainingSummary.html)
- [`BinaryRandomForestClassificationSummary` — Binary Random Forest ROC & PR Summary](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.classification.BinaryRandomForestClassificationSummary.html)
- [`BinaryRandomForestClassificationTrainingSummary` — Binary Random Forest Training Summary](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.classification.BinaryRandomForestClassificationTrainingSummary.html)
- [`GBTClassifier` — Log-Loss Gradient-Boosted Tree Classifier](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.classification.GBTClassifier.html)
- [`GBTClassificationModel` — Fitted Gradient-Boosted Tree Classification Model](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.classification.GBTClassificationModel.html)

### 6.3 Linear, GLM, Survival, Isotonic, FM & Tree Ensemble Regressors
- [`LinearRegression` — ElasticNet L-BFGS / OWL-QN / Normal-Equation Regressor](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.regression.LinearRegression.html)
- [`LinearRegressionModel` — Fitted Linear Regression Model](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.regression.LinearRegressionModel.html)
- [`LinearRegressionSummary` — Residuals, Deviance, RMSE, MAE & $R^2$ Summary](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.regression.LinearRegressionSummary.html)
- [`LinearRegressionTrainingSummary` — Convergence History & Standard Errors](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.regression.LinearRegressionTrainingSummary.html)
- [`GeneralizedLinearRegression` — Exponential-Family IRLS Generalized Linear Model](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.regression.GeneralizedLinearRegression.html)
- [`GeneralizedLinearRegressionModel` — Fitted GLM Transformer](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.regression.GeneralizedLinearRegressionModel.html)
- [`GeneralizedLinearRegressionSummary` — AIC, Null/Residual Deviance & Dispersion Summary](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.regression.GeneralizedLinearRegressionSummary.html)
- [`GeneralizedLinearRegressionTrainingSummary` — IRLS Solver T-Values & P-Values](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.regression.GeneralizedLinearRegressionTrainingSummary.html)
- [`AFTSurvivalRegression` — Weibull Accelerated Failure Time Survival Estimator](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.regression.AFTSurvivalRegression.html)
- [`AFTSurvivalRegressionModel` — Fitted Weibull Survival & Quantile Model](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.regression.AFTSurvivalRegressionModel.html)
- [`IsotonicRegression` — Distributed Pool-Adjacent-Violators Monotonic Regressor](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.regression.IsotonicRegression.html)
- [`IsotonicRegressionModel` — Piecewise-Linear Monotonic Calibration Model](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.regression.IsotonicRegressionModel.html)
- [`FMRegressor` — Factorization Machine Pairwise Interaction Regressor](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.regression.FMRegressor.html)
- [`FMRegressionModel` — Fitted Factorization Machine Regression Model](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.regression.FMRegressionModel.html)
- [`DecisionTreeRegressor` — Variance/Impurity PLANET Decision Tree Regressor](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.regression.DecisionTreeRegressor.html)
- [`DecisionTreeRegressionModel` — Fitted Decision Tree Regression Model](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.regression.DecisionTreeRegressionModel.html)
- [`RandomForestRegressor` — Bagged PLANET Random Forest Regressor](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.regression.RandomForestRegressor.html)
- [`RandomForestRegressionModel` — Fitted Random Forest Regression Model](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.regression.RandomForestRegressionModel.html)
- [`GBTRegressor` — Squared/Absolute Error Gradient-Boosted Tree Regressor](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.regression.GBTRegressor.html)
- [`GBTRegressionModel` — Fitted Gradient-Boosted Tree Regression Model](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.regression.GBTRegressionModel.html)

## 7. Lesson Artifacts & Execution Commands

| Artifact | Purpose | Verification / Execution Command |
| :--- | :--- | :--- |
| [`04.1_distributed_glm_tree_ensembles_and_survival.ipynb`](04.1_distributed_glm_tree_ensembles_and_survival.ipynb) | 5-badge, 8-stage interactive cloud notebook covering `LogisticRegression`, `GeneralizedLinearRegression`, `AFTSurvivalRegression`, and PLANET tree ensembles | Open in Colab / Colab Enterprise / Vertex AI Workbench / BigQuery Studio |
| [`demo.py`](demo.py) | Standalone Cloud PySpark CLI script validating OWL-QN `LogisticRegression`, IRLS `GeneralizedLinearRegression`, Weibull `AFTSurvivalRegression`, and PLANET tree ensembles | `workshops/apache-spark-ml/.venv/bin/python workshops/apache-spark-ml/04_distributed_ml_xgboost_and_als/04.1_distributed_glm_tree_ensembles_and_survival/demo.py --dry-run` |
| [`exercise.py`](exercise.py) | Learner `TODO` scaffold for configuring `GeneralizedLinearRegression`, `AFTSurvivalRegression`, and `GBTClassifier` | `workshops/apache-spark-ml/.venv/bin/python workshops/apache-spark-ml/04_distributed_ml_xgboost_and_als/04.1_distributed_glm_tree_ensembles_and_survival/exercise.py` |
| [`solution.py`](solution.py) | Complete reference solution for `exercise.py` | `workshops/apache-spark-ml/.venv/bin/python workshops/apache-spark-ml/04_distributed_ml_xgboost_and_als/04.1_distributed_glm_tree_ensembles_and_survival/solution.py --dry-run` |
