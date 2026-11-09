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

## 3. Mathematical Formulation of Distributed Estimators

### 3.1 ElasticNet Regularization & OWL-QN Quasi-Newton Optimization
For standardized feature vectors $\tilde{\mathbf{x}}_i \in \mathbb{R}^d$ and labels $y_i$, `LogisticRegression` and `LinearRegression` minimize an ElasticNet-regularized empirical risk objective:

$$\mathcal{J}(\mathbf{w}, b) = \frac{1}{\sum_{i=1}^N \omega_i} \sum_{i=1}^N \omega_i \ell(\mathbf{w}^\top \tilde{\mathbf{x}}_i + b, y_i) + \lambda \left( \alpha \lVert \mathbf{w} \rVert_1 + \frac{1 - \alpha}{2} \lVert \mathbf{w} \rVert_2^2 \right)$$

where $\lambda = \text{regParam} \ge 0$ and $\alpha = \text{elasticNetParam} \in [0, 1]$:
- When $\alpha = 0$ (Ridge $L_2$), the objective is smooth everywhere and optimized via **L-BFGS** using the last $m = 10$ curvature pairs $(\mathbf{s}_k, \mathbf{y}_k)$.
- When $\alpha > 0$ (Lasso $L_1$ or ElasticNet), the $\lVert \mathbf{w} \rVert_1$ norm is non-differentiable at $w_j = 0$; Spark switches to **OWL-QN**, which restricts each quasi-Newton line search to a single orthant using the pseudo-gradient:

$$\tilde{\nabla}_j \mathcal{J}(\mathbf{w}) = \begin{cases} \nabla_j \mathcal{L}(\mathbf{w}) + \lambda (1 - \alpha) w_j + \lambda \alpha \cdot \text{sign}(w_j) & \text{if } w_j \neq 0 \cr \nabla_j \mathcal{L}(\mathbf{w}) + \lambda \alpha & \text{if } w_j = 0 \text{ and } \nabla_j \mathcal{L}(\mathbf{w}) < -\lambda \alpha \cr \nabla_j \mathcal{L}(\mathbf{w}) - \lambda \alpha & \text{if } w_j = 0 \text{ and } \nabla_j \mathcal{L}(\mathbf{w}) > \lambda \alpha \cr 0 & \text{otherwise} \end{cases}$$

### 3.2 `GeneralizedLinearRegression` (Exponential Family & IRLS)
`GeneralizedLinearRegression` models conditional expectations $g(\mu_i) = \eta_i = \mathbf{x}_i^\top \boldsymbol{\beta}$ via link function $g(\cdot)$ and variance function $V(\mu)$. At each IRLS iteration $t$, executors compute working weights $W_{ii}^{(t)}$ and working responses $z_i^{(t)}$:

$$z_i^{(t)} = \eta_i^{(t)} + (y_i - \mu_i^{(t)}) g'(\mu_i^{(t)}), \qquad W_{ii}^{(t)} = \frac{\omega_i}{\left[ g'(\mu_i^{(t)}) \right]^2 V(\mu_i^{(t)})}$$

and aggregate $\mathbf{X}^\top \mathbf{W}^{(t)} \mathbf{X} \in \mathbb{R}^{d \times d}$ and $\mathbf{X}^\top \mathbf{W}^{(t)} \mathbf{z}^{(t)} \in \mathbb{R}^d$ via `treeAggregate` for exact Cholesky decomposition on the driver ($d \le 4096$).

| GLM Family | Variance Function $V(\mu)$ | Canonical Link $g(\mu)$ | Supported Links in `pyspark.ml` | Primary Lakehouse Modeling Use Case |
| :--- | :---: | :---: | :--- | :--- |
| `gaussian` | $1$ | `identity` ($\mu$) | `identity`, `log`, `inverse` | Continuous symmetric targets ($y \in \mathbb{R}$) |
| `binomial` | $\mu(1 - \mu)$ | `logit` ($\ln \frac{\mu}{1-\mu}$) | `logit`, `probit`, `cloglog` | Binary classification probabilities ($y \in \lbrace 0, 1 \rbrace$) |
| `poisson` | $\mu$ | `log` ($\ln \mu$) | `log`, `identity`, `sqrt` | Non-negative event counts ($y \in \mathbb{N}_0$) |
| `gamma` | $\mu^2$ | `inverse` ($\mu^{-1}$) | `inverse`, `identity`, `log` | Strictly positive right-skewed costs ($y > 0$, e.g., trip fare) |
| `tweedie` | $\mu^p$ (`variancePower` $p$) | $\mu^{1-p}$ (`linkPower`) | Power link ($p \in [1, 2]$ Compound Poisson-Gamma) | Zero-inflated continuous amounts (e.g., tip amount with exact zeros) |

### 3.3 `AFTSurvivalRegression` (Weibull Accelerated Failure Time)
For right-censored duration data $(t_i, c_i, \mathbf{x}_i)$ where $t_i > 0$ is the observed duration and $c_i \in \lbrace 1.0 \text{ (uncensored event)}, 0.0 \text{ (right-censored)} \rbrace$ (`censorCol="censor"`), `AFTSurvivalRegression` models log-survival time as:

$$\ln T_i = \mathbf{x}_i^\top \boldsymbol{\beta} + \sigma \epsilon_i$$

where $\epsilon_i$ follows the standard extreme-value distribution ($f_\epsilon(u) = \exp(u - e^u)$, $S_\epsilon(u) = \exp(-e^u)$) and $\sigma > 0$ is the scale parameter. Calling `transform()` outputs the median survival scale $\hat{\mu}_i = \exp(\mathbf{x}_i^\top \hat{\boldsymbol{\beta}})$ in `predictionCol` and the requested survival time quantiles $t_q(\mathbf{x}_i)$ in `quantilesCol` (`quantileProbabilities=[0.25, 0.5, 0.75]`):

$$t_q(\mathbf{x}_i) = \exp\left( \mathbf{x}_i^\top \hat{\boldsymbol{\beta}} + \hat{\sigma} \ln(-\ln(1 - q)) \right)$$

### 3.4 Factorization Machines (`FMClassifier` / `FMRegressor`) & PLANET Tree Ensembles
- **Factorization Machines (`factorSize` $k$):** Capture pairwise feature interactions in $O(k \cdot d)$ linear time using low-rank factor vectors $\mathbf{v}_j \in \mathbb{R}^k$:

$$\hat{y}(\mathbf{x}) = w_0 + \sum_{j=1}^d w_j x_j + \frac{1}{2} \sum_{f=1}^k \left[ \left( \sum_{j=1}^d v_{j,f} x_j \right)^2 - \sum_{j=1}^d v_{j,f}^2 x_j^2 \right]$$

- **PLANET / Yggdrasil Tree Ensembles (`DecisionTree`, `RandomForest`, `GBT`):** Discretize continuous features into $B = \text{maxBins}$ quantile buckets (`maxBins=32`) and batch node split evaluations across tree levels until each level subtree reaches `maxMemoryInMB` (`256 MB`).

## 4. Worked Numerical Example (`3x3` Weibull AFT Survival Quantiles)

Consider a trained `AFTSurvivalRegressionModel` predicting trip completion time (in minutes) with intercept $\beta_0 = 2.20$, distance coefficient $\beta_1 = 0.15\text{ mi}^{-1}$, congestion coefficient $\beta_2 = 0.25$, and scale $\hat{\sigma} = 0.30$. Since $\ln(-\ln(1 - 0.25)) \approx -1.2459$, $\ln(-\ln(1 - 0.50)) \approx -0.3665$, and $\ln(-\ln(1 - 0.75)) \approx +0.3266$:

| Trip Profile | Linear Predictor $\eta_i = \mathbf{x}_i^\top \hat{\boldsymbol{\beta}}$ | Scale Prediction $\hat{y}_i = \exp(\eta_i)$ | 25th Percentile $t_{0.25}$ | Median Duration $t_{0.50}$ | 75th Percentile $t_{0.75}$ |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **1. Short Off-Peak ($d=2\text{ mi}, c=0$)** | $2.20 + 0.30 + 0 = 2.50$ | $\exp(2.50) = 12.18\text{ min}$ | $\exp(2.50 - 0.3738) = 8.38\text{ min}$ | $\exp(2.50 - 0.1100) = 10.91\text{ min}$ | $\exp(2.50 + 0.0980) = 13.44\text{ min}$ |
| **2. Medium Rush-Hour ($d=4\text{ mi}, c=1$)** | $2.20 + 0.60 + 0.25 = 3.05$ | $\exp(3.05) = 21.12\text{ min}$ | $\exp(3.05 - 0.3738) = 14.53\text{ min}$ | $\exp(3.05 - 0.1100) = 18.92\text{ min}$ | $\exp(3.05 + 0.0980) = 23.29\text{ min}$ |
| **3. Airport Express ($d=10\text{ mi}, c=1$)** | $2.20 + 1.50 + 0.25 = 3.95$ | $\exp(3.95) = 51.94\text{ min}$ | $\exp(3.95 - 0.3738) = 35.74\text{ min}$ | $\exp(3.95 - 0.1100) = 46.53\text{ min}$ | $\exp(3.95 + 0.0980) = 57.28\text{ min}$ |

## 5. Stage 5 — 💥 Break-It at Scale: Non-Positive Durations in `AFTSurvivalRegression` & `Gamma` GLM

Both `AFTSurvivalRegression` ($\ln T_i$) and `GeneralizedLinearRegression(family="gamma", link="log")` require strictly positive response values ($y_i > 0$). Raw trip telemetry frequently contains zero-duration or zero-fare canceled records ($y_i \le 0$). Passing unfiltered $y_i \le 0$ rows causes log-likelihood evaluation to fail. In **Stage 5**, we trigger and catch the non-positive survival duration guardrail and remediate it by enforcing a positive domain filter (`F.col("duration_minutes") > F.lit(0.05)`) inside our leakage-free preprocessing stage.

## 6. Complete Official Apache Spark 4.x Classification & Regression Documentation Index (`53` URLs)

### 6.1 Classification Guide & Linear / Margin / Neural / Bayesian / Multiclass Classifiers (`21` URLs)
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

### 6.2 Multiclass Meta-Estimators & Distributed Tree Classification Ensembles (`12` URLs)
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

### 6.3 Linear, GLM, Survival, Isotonic, FM & Tree Ensemble Regressors (`20` URLs)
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
