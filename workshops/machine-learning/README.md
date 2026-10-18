# 🎓 Scikit-Learn Mastery: From Statistical Foundations to Production MLOps 🚀


> ⏱️ **Estimated Time:** 90–120 mins (Module) | 📊 **Level:** Intermediate | 💰 **Cost:** 100% Free (Runs Locally via `uv`)

## 💡 Why This Matters

In real-world machine learning, subtle mistakes like fitting preprocessors before splitting data or optimizing the wrong decision threshold can silently ruin production accuracy. **Scikit-Learn Mastery: From Statistical Foundations to Production MLOps 🚀** gives you an intuitive, mathematical, and leakage-free blueprint using modern **Scikit-Learn 1.9** pipelines that you can trust in production.

## 🎯 Learning Objectives

By completing **Scikit-Learn Mastery: From Statistical Foundations to Production MLOps 🚀**, you will be able to:
1. **Understand the Core Architecture:** Explain the intuition, execution model, and real-world use cases behind **Scikit-Learn Mastery: From Statistical Foundations to Production MLOps 🚀**.
2. **Write Production-Grade Code:** Implement and run the complete working examples (`demo.py` / `demo.ipynb`) following best-practice guardrails.
3. **Diagnose & Optimize Performance:** Avoid common anti-patterns (such as data leakage, memory bottlenecks, or uncalibrated outputs) and validate results on held-out exercises.

## 🛠️ Required Resources & Prerequisites

- **Local Python Environment (100% Free — No Cloud Account Required):**
  - Python `3.11+` and `uv` virtual environment (`workshops/machine-learning/.venv/bin/python`).
  - Core packages pre-configured in `pyproject.toml`: `scikit-learn>=1.9`, `pandas`, `numpy`, `scipy`, and `matplotlib`.
- **Optional Cloud Deployment (Module 08 MLOps Only):**
  - A Google Cloud Project with **Vertex AI** enabled if deploying custom prediction containers.

---

Welcome to the **Definitive Scikit-Learn Machine Learning & MLOps Workshop**! This hands-on, end-to-end engineering curriculum bridges foundational mathematical intuition, modern feature engineering pipelines, state-of-the-art supervised and unsupervised algorithms, rigorous statistical evaluation, and industrial MLOps on Google Cloud.

---

## 🌟 Pedagogical Architecture: The 3-Stage Learning Loop

Every single lesson across all **8 Modules (32 Lessons)** strictly follows a proven **Lecture → Demo → Exercise** progression:

1. 📖 **Focused Lecture (`README.md`)**:
   * Concise 5–10 minute theoretical and architectural deep dive.
   * Visual **Mermaid architecture and data-flow diagrams**.
   * Mathematical loss surfaces, geometric intuition, and production anti-patterns (e.g., data leakage, unscaled distance distortion, uncalibrated probabilities).
2. 💻 **Guided Live Demo (`demo.py` & `demo.ipynb`)**:
   * **`demo.py`**: Self-contained, runnable CLI script printing formatted diagnostic tables and saving plots.
   * **`demo.ipynb`**: Interactive Jupyter Notebook adhering to the **Data Storytelling Standard**—every code cell is paired with a markdown analysis interpreting statistical outputs and business impact.
3. 🛠️ **Hands-On Exercise & Reference Solution (`exercise.py` & `solution.py`)**:
   * **`exercise.py`**: Real-world challenge with guided `TODO` blocks and built-in `assert` verification tests.
   * **`solution.py`**: Complete, production-hardened reference implementation.

```mermaid
flowchart TD
    subgraph PHASE1["Phase 1: Data Foundations & Feature Pipelines"]
        M1["01. ML Foundations, Statistics & EDA<br/>(CRISP-DM, CLT, Missingness, Outliers, Splits)"]
        M2["02. Feature Engineering & Pipelines<br/>(Scalers, TargetEncoder, MICE, ColumnTransformer, TF-IDF)"]
    end

    subgraph PHASE2["Phase 2: Optimization, Regression & Classification"]
        M3["03. Regression, Optimization & Time Series<br/>(L1/L2/Huber, Gradient Descent, Ridge/Lasso, GLM, TimeSeries)"]
        M4["04. Classification & Algorithmic Foundations<br/>(KNN, Logistic, Tree Pruning, Kernel SVM, MLP Neural Nets)"]
    end

    subgraph PHASE3["Phase 3: Modern Ensembles & Unsupervised Learning"]
        M5["05. Ensembles, Boosting & Thresholds<br/>(RandomForest, HistGBDT, Stacking, Calibration, Profit Tuning)"]
        M6["06. Unsupervised, Latent Factors & RecSys<br/>(K-Means/HDBSCAN, SVD/PCA/Manifold, NMF RecSys, GMM/Semi-Sup)"]
    end

    subgraph PHASE4["Phase 4: Rigorous Evaluation, MLOps & Capstone"]
        M7["07. Evaluation, Benchmarking & Explainability<br/>(HalvingSearch, Bootstrap CIs, Subgroup Slices, Permutation/PDP/ICE)"]
        M8["08. Production MLOps & Enterprise Capstone<br/>(Metadata Routing, skops, Drift PSI/KS, Vertex AI & Full Capstone)"]
    end

    M1 --> M2
    M2 --> M3
    M3 --> M4
    M4 --> M5
    M2 --> M6
    M5 --> M7
    M6 --> M7
    M7 --> M8
```

---

## 🗺️ Complete 8-Module (32-Lesson) Curriculum

### [Module 01: ML Foundations, Statistical Reasoning & EDA](./01-ml-foundations-and-eda/README.md)
| # | Lesson Title | Folder | Core Focus & Scikit-Learn Mechanisms |
| :---: | :--- | :--- | :--- |
| **01.1** | **Defining ML Problems & Baselines** | [`01_defining_ml_problems_and_crisp_dm`](./01-ml-foundations-and-eda/01_defining_ml_problems_and_crisp_dm/README.md) | CRISP-DM framing, cost matrices, custom `make_scorer`, `DummyClassifier` & `DummyRegressor`. |
| **01.2** | **Probability Distributions, CLT & Covariance** | [`02_probability_distributions_and_statistics`](./01-ml-foundations-and-eda/02_probability_distributions_and_statistics/README.md) | Empirical sampling (`scipy.stats`), Central Limit Theorem, skewness, sample covariance & VIF. |
| **01.3** | **Structured EDA & Missingness Diagnostics** | [`03_exploratory_data_analysis_and_missingness`](./01-ml-foundations-and-eda/03_exploratory_data_analysis_and_missingness/README.md) | Schema validation, diagnosing MCAR/MAR/MNAR missingness, and visual data storytelling. |
| **01.4** | **Outliers & Leakage-Free Data Splitting** | [`04_outlier_detection_and_data_splitting`](./01-ml-foundations-and-eda/04_outlier_detection_and_data_splitting/README.md) | Multivariate `IsolationForest`, `LocalOutlierFactor`, `StratifiedKFold`, and `GroupKFold`. |

### [Module 02: Feature Engineering & Heterogeneous Pipelines](./02-feature-engineering-and-pipelines/README.md)
| # | Lesson Title | Folder | Core Focus & Scikit-Learn Mechanisms |
| :---: | :--- | :--- | :--- |
| **02.1** | **Scaling, Power & Non-Linear Splines** | [`01_numerical_scaling_and_non_linear_features`](./02-feature-engineering-and-pipelines/01_numerical_scaling_and_non_linear_features/README.md) | `StandardScaler`, `RobustScaler`, `PowerTransformer`, `QuantileTransformer`, `SplineTransformer`. |
| **02.2** | **Categorical & Cross-Fitted Target Encoding** | [`02_categorical_and_target_encoding`](./02-feature-engineering-and-pipelines/02_categorical_and_target_encoding/README.md) | `OneHotEncoder(handle_unknown="infrequent_if_exist")`, `OrdinalEncoder`, and `TargetEncoder`. |
| **02.3** | **Imputation & Missingness Indicators** | [`03_imputation_and_missing_indicators`](./02-feature-engineering-and-pipelines/03_imputation_and_missing_indicators/README.md) | `SimpleImputer(add_indicator=True)`, `KNNImputer`, and multivariate MICE (`IterativeImputer`). |
| **02.4** | **Heterogeneous DAGs & `ColumnTransformer`** | [`04_heterogeneous_pipelines_and_column_transformer`](./02-feature-engineering-and-pipelines/04_heterogeneous_pipelines_and_column_transformer/README.md) | `Pipeline`, `ColumnTransformer`, `make_column_selector`, and `set_output(transform="pandas")`. |
| **02.5** | **Text (`TF-IDF`) & Automated Feature Selection** | [`05_text_tfidf_and_feature_selection`](./02-feature-engineering-and-pipelines/05_text_tfidf_and_feature_selection/README.md) | `TfidfVectorizer` inside tabular pipelines, custom `BaseEstimator`, `SelectFromModel` & `RFECV`. |

### [Module 03: Regression, Optimization & Classical Time Series](./03-regression-optimization-and-time-series/README.md)
| # | Lesson Title | Folder | Core Focus & Scikit-Learn Mechanisms |
| :---: | :--- | :--- | :--- |
| **03.1** | **Loss Surfaces & Gradient Descent** | [`01_loss_functions_and_gradient_descent`](./03-regression-optimization-and-time-series/01_loss_functions_and_gradient_descent/README.md) | $L2$ (MSE), $L1$ (MAE), Huber & Pinball losses; NumPy Gradient Descent vs `SGDRegressor` & `HuberRegressor`. |
| **03.2** | **Bias-Variance & Regularized Regression** | [`02_bias_variance_and_regularized_regression`](./03-regression-optimization-and-time-series/02_bias_variance_and_regularized_regression/README.md) | `LearningCurveDisplay`, `ValidationCurveDisplay`, `Ridge`, `Lasso`, and `ElasticNetCV`. |
| **03.3** | **GLMs & Non-Normal Target Distributions** | [`03_generalized_linear_models_and_targets`](./03-regression-optimization-and-time-series/03_generalized_linear_models_and_targets/README.md) | `PoissonRegressor`, `GammaRegressor`, `TweedieRegressor`, and `TransformedTargetRegressor`. |
| **03.4** | **Classical Time Series & Forecasting** | [`04_time_series_forecasting_with_sklearn`](./03-regression-optimization-and-time-series/04_time_series_forecasting_with_sklearn/README.md) | Decomposition, stationarity, lag/rolling transformers, periodic B-splines, and `TimeSeriesSplit`. |

### [Module 04: Classification & Algorithmic Foundations](./04-classification-and-algorithmic-foundations/README.md)
| # | Lesson Title | Folder | Core Focus & Scikit-Learn Mechanisms |
| :---: | :--- | :--- | :--- |
| **04.1** | **Distance Classifiers & Decision Boundaries** | [`01_distance_classifiers_and_decision_boundaries`](./04-classification-and-algorithmic-foundations/01_distance_classifiers_and_decision_boundaries/README.md) | `KNeighborsClassifier`, KDTree/BallTree indexing, distance metrics, and `DecisionBoundaryDisplay`. |
| **04.2** | **Probabilistic Logistic Regression & Multiclass** | [`02_probabilistic_classification_and_logistic_regression`](./04-classification-and-algorithmic-foundations/02_probabilistic_classification_and_logistic_regression/README.md) | Sigmoid/Softmax cross-entropy, log-odds interpretation, $L1$ sparsity, and `OneVsRestClassifier`. |
| **04.3** | **Decision Trees, Impurity & Cost Pruning** | [`03_decision_trees_entropy_and_pruning`](./04-classification-and-algorithmic-foundations/03_decision_trees_entropy_and_pruning/README.md) | Entropy / Information Gain vs Gini Impurity, `plot_tree`, and `cost_complexity_pruning_path` (`ccp_alpha`). |
| **04.4** | **Support Vector Machines & Kernel Trick** | [`04_support_vector_machines_and_kernels`](./04-classification-and-algorithmic-foundations/04_support_vector_machines_and_kernels/README.md) | Maximum-margin hyperplanes, soft-margin $C$, RBF/Polynomial kernels (`SVC`), and `Nystroem` approximation. |
| **04.5** | **Neural Networks & Multi-Layer Perceptrons** | [`05_neural_networks_and_mlp_foundations`](./04-classification-and-algorithmic-foundations/05_neural_networks_and_mlp_foundations/README.md) | `MLPClassifier` & `MLPRegressor`, ReLU/Softmax activations, backpropagation, Adam vs SGD, and early stopping. |

### [Module 05: Ensembles, Modern Boosting & Decision Thresholds](./05-ensembles-boosting-and-decision-thresholds/README.md)
| # | Lesson Title | Folder | Core Focus & Scikit-Learn Mechanisms |
| :---: | :--- | :--- | :--- |
| **05.1** | **Bagging, Random Forests & Out-Of-Bag Validation** | [`01_bagging_and_random_forests`](./05-ensembles-boosting-and-decision-thresholds/01_bagging_and_random_forests/README.md) | Variance reduction, bootstrap aggregation, `RandomForestClassifier`, `ExtraTrees`, and `oob_score=True`. |
| **05.2** | **Modern Gradient Boosting (`HistGradientBoosting`)** | [`02_modern_gradient_boosting_histgbdt`](./05-ensembles-boosting-and-decision-thresholds/02_modern_gradient_boosting_histgbdt/README.md) | 256-bin histograms, native `NaN` routing, native categoricals (`from_dtype`), and `monotonic_cst`. |
| **05.3** | **Voting & Out-of-Fold Stacking Meta-Ensembles** | [`03_voting_and_stacking_meta_ensembles`](./05-ensembles-boosting-and-decision-thresholds/03_voting_and_stacking_meta_ensembles/README.md) | Combining diverse model families via `VotingClassifier`, `StackingClassifier`, and `StackingRegressor`. |
| **05.4** | **Probability Calibration & Profit Threshold Tuning** | [`04_probability_calibration_and_threshold_tuning`](./05-ensembles-boosting-and-decision-thresholds/04_probability_calibration_and_threshold_tuning/README.md) | `CalibrationDisplay`, `CalibratedClassifierCV` (Sigmoid/Isotonic), and `TunedThresholdClassifierCV`. |

### [Module 06: Unsupervised Learning, Latent Factors & RecSys](./06-unsupervised-latent-factors-and-recsys/README.md)
| # | Lesson Title | Folder | Core Focus & Scikit-Learn Mechanisms |
| :---: | :--- | :--- | :--- |
| **06.1** | **Clustering: K-Means, DBSCAN & HDBSCAN** | [`01_clustering_kmeans_dbscan_and_hdbscan`](./06-unsupervised-latent-factors-and-recsys/01_clustering_kmeans_dbscan_and_hdbscan/README.md) | K-Means from scratch vs `KMeans`, density-based `DBSCAN` & `HDBSCAN`, Silhouette & persona profiling. |
| **06.2** | **SVD, PCA & Non-Linear Manifold Learning** | [`02_pca_svd_and_manifold_learning`](./06-unsupervised-latent-factors-and-recsys/02_pca_svd_and_manifold_learning/README.md) | Singular Value Decomposition, Scree plots, `PCA`, `TruncatedSVD`, `KernelPCA`, `Isomap`, and `TSNE`. |
| **06.3** | **Matrix Factorization & Recommendation Engines (`NMF`)** | [`03_collaborative_filtering_and_nmf_recsys`](./06-unsupervised-latent-factors-and-recsys/03_collaborative_filtering_and_nmf_recsys/README.md) | Collaborative & content filtering using Non-Negative Matrix Factorization (`NMF`) & `NearestNeighbors`. |
| **06.4** | **Gaussian Mixtures & Semi-Supervised Learning** | [`04_gaussian_mixtures_and_semi_supervised`](./06-unsupervised-latent-factors-and-recsys/04_gaussian_mixtures_and_semi_supervised/README.md) | EM clustering with `GaussianMixture` (BIC/AIC) and learning with 95% unlabeled data (`SelfTrainingClassifier`). |

### [Module 07: Model Evaluation, Benchmarking & Explainability](./07-evaluation-benchmarking-and-explainability/README.md)
| # | Lesson Title | Folder | Core Focus & Scikit-Learn Mechanisms |
| :---: | :--- | :--- | :--- |
| **07.1** | **Successive Halving & Nested Cross-Validation** | [`01_hyperparameter_optimization_and_nested_cv`](./07-evaluation-benchmarking-and-explainability/01_hyperparameter_optimization_and_nested_cv/README.md) | `RandomizedSearchCV`, tournament `HalvingRandomSearchCV`, and unbiased Nested Cross-Validation. |
| **07.2** | **Statistical Benchmarking & Subgroup Slice Auditing** | [`02_multi_model_benchmarking_and_bootstrapping`](./07-evaluation-benchmarking-and-explainability/02_multi_model_benchmarking_and_bootstrapping/README.md) | 6-family algorithm tournament, 95% bootstrap confidence intervals, latency Pareto frontier, and slice auditing. |
| **07.3** | **Explainability: Permutation Importance, PDP & ICE** | [`03_explainability_permutation_pdp_and_ice`](./07-evaluation-benchmarking-and-explainability/03_explainability_permutation_pdp_and_ice/README.md) | Pitfalls of impurity importance; held-out `permutation_importance`, global PDP, and local ICE curves. |

### [Module 08: MLOps, Production Engineering & Enterprise Capstone](./08-mlops-production-and-capstone/README.md)
| # | Lesson Title | Folder | Core Focus & Scikit-Learn Mechanisms |
| :---: | :--- | :--- | :--- |
| **08.1** | **Metadata Routing & `FrozenEstimator`** | [`01_metadata_routing_and_frozen_estimators`](./08-mlops-production-and-capstone/01_metadata_routing_and_frozen_estimators/README.md) | `enable_metadata_routing=True` for dynamic sample weights/groups and `FrozenEstimator` partial retraining. |
| **08.2** | **Secure Serialization & Model Cards (`skops`)** | [`02_secure_serialization_and_model_cards_skops`](./08-mlops-production-and-capstone/02_secure_serialization_and_model_cards_skops/README.md) | Zero-pickle security with `skops.io`, untrusted type auditing, and automated `skops.card` governance cards. |
| **08.3** | **Data Drift Monitoring (PSI/KS) & Auto-Retraining** | [`03_data_drift_monitoring_and_retraining`](./08-mlops-production-and-capstone/03_data_drift_monitoring_and_retraining/README.md) | Covariate & prediction drift detection (PSI, KS-test), calibration decay alerts, and automated retraining. |
| **08.4** | **Enterprise Capstone: End-to-End ML System** | [`04_capstone_end_to_end_ml_system`](./08-mlops-production-and-capstone/04_capstone_end_to_end_ml_system/README.md) | Full-lifecycle multi-modal pipeline, profit-threshold tuning, `.skops` packaging, FastAPI/Vertex AI & Executive Report. |

---

## 🛠️ Quickstart & Running Any Lesson

1. **Install Dependencies**:
   ```bash
   cd workshops/machine-learning
   uv sync   # or: pip install -e .
   ```

2. **Run Any Guided Demo (`demo.py`)**:
   ```bash
   python3 01-ml-foundations-and-eda/01_defining_ml_problems_and_crisp_dm/demo.py
   ```

3. **Explore Storytelling Notebooks (`demo.ipynb`)**:
   Open any `demo.ipynb` in VS Code or JupyterLab to step through visual narratives and markdown interpretations.

4. **Solve Exercises & Verify Solutions (`exercise.py` & `solution.py`)**:
   ```bash
   # Complete TODOs in exercise.py and run built-in verification assertions:
   python3 02-feature-engineering-and-pipelines/04_heterogeneous_pipelines_and_column_transformer/exercise.py

   # Or run the complete reference solution:
   python3 02-feature-engineering-and-pipelines/04_heterogeneous_pipelines_and_column_transformer/solution.py
   ```

---

## Grounded Theme Partition Index (1,062 Official Scikit-Learn 1.9 Sources)

Every lecture's `README.md`, `demo.py`, and `demo.ipynb` in this workshop is grounded against the **5 Scikit-Learn 1.9 Theme partitions** (`1,062` official documentation & gallery URLs, `294` audited source citations):

| Partition | Theme Title & ID | Sources | Core Scikit-Learn 1.8 / 1.9 Topics Grounded |
| :--- | :--- | :---: | :--- |
| **P1** | **`Scikit-Learn — P1: Core & User Guides`**<br> | 158 | [`common_pitfalls.html`](https://scikit-learn.org/stable/common_pitfalls.html), `sklearn.base.clone()` RNG semantics (`int` vs `RandomState`), `threadpoolctl` OpenMP/BLAS oversubscription, [`metadata_routing.html`](https://scikit-learn.org/stable/metadata_routing.html), `set_output(transform="pandas" \| "polars")`, [`array_api.html`](https://scikit-learn.org/stable/modules/array_api.html) |
| **P2** | **`Scikit-Learn — P2: Supervised Learning & Examples`**<br> | 247 | `LogisticRegression` v1.8+ unified `l1_ratio` & `solver="newton-cholesky"`, `HistGradientBoosting` (`categorical_features="from_dtype"`, `monotonic_cst`, `interaction_cst`), `CalibratedClassifierCV(method="temperature")`, `TunedThresholdClassifierCV` & `FixedThresholdClassifier` |
| **P3** | **`Scikit-Learn — P3: Unsupervised & Decomposition`**<br> | 212 | `HDBSCAN` special negative labels (`-1` noise, `-2` infinite, `-3` missing `NaN`) & core-point `min_samples`, `BisectingKMeans`, `OPTICS`, covariance shrinkage (`LedoitWolf`, `OAS`), sparse precision (`GraphicalLassoCV`) |
| **P4** | **`Scikit-Learn — P4: Preprocessing, Pipelines & Metrics`**<br> | 238 | `TargetEncoder.fit_transform()` cross-fitting vs `.fit().transform()` leakage trap, `target_type="continuous" \| "multiclass"`, `SplineTransformer(handle_missing="zeros")`, $D^2$ deviance scores (`d2_tweedie_score`, `d2_pinball_score`, `d2_log_loss_score`), prevalence-invariant `class_likelihood_ratios` ($LR^+, LR^-$), and all 9 `Display` classes |
| **P5** | **`Scikit-Learn — P5: Releases & Dev (v1.4–v1.9)`**<br> | 207 | Scikit-Learn 1.6+ custom estimator contract (`__sklearn_tags__()` & `sklearn.utils.validation.validate_data`), `FrozenEstimator`, `Pipeline(transform_input=...)`, out-of-core `HashingVectorizer` + `partial_fit`, and `skops.io` / `skops.card` |

---

## Verify This Workshop

Run the unified verification suite for `machine-learning` from the repository root:

```bash
uv run --project tools verify-workshop machine-learning
```
