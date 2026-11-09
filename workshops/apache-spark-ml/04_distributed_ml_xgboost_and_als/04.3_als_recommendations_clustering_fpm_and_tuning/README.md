# Lesson 04.3 — Blocked ALS Collaborative Filtering, Unsupervised Clustering, Frequent Pattern Mining & Parallel `CrossValidator`

> **Module 04 · Distributed Classical ML, L4 GPU-Accelerated XGBoost, Blocked ALS & Legacy MLlib Migration**
> **Cloud Runtime:** Managed Service for Apache Spark Serverless Runtime `3.0` (`Apache Spark 4.1.2`, `ManagedSparkSession`)
> **Lakehouse Assets:** `` `project_lakehouse`.silver.nyc_taxi_sample `` and `` `project_lakehouse`.gold.rider_zone_affinity_matrix ``
> **Companion Reference Hubs:** [`../../lectures/04_distributed_classical_ml_gpu_xgboost_als_and_migration.md`](../../lectures/04_distributed_classical_ml_gpu_xgboost_als_and_migration.md) · [`../../architectures/04_distributed_ml_rabit_gpu_xgboost_and_als_blocking_topology.md`](../../architectures/04_distributed_ml_rabit_gpu_xgboost_and_als_blocking_topology.md) · [`../../cheatsheets/03_pyspark_ml_connect_pipeline_and_tuning_patterns.md`](../../cheatsheets/03_pyspark_ml_connect_pipeline_and_tuning_patterns.md)

## 1. Learning Objectives

By the end of this lesson, you will be able to:
1. Train distributed matrix factorization models using Blocked Alternating Least Squares (**`ALS`**) for both explicit ratings and Hu-Koren-Volinsky implicit feedback (`implicitPrefs=True`, `alpha=40.0`, `nonnegative=True`), enforce **`coldStartStrategy="drop"`** to prevent `NaN` fold poisoning, and evaluate top-$K$ rankings with **`RankingEvaluator`** (`ndcgAtK`, `precisionAtK`, `meanAveragePrecision`).
2. Partition high-dimensional unlabeled feature spaces and graph similarity structures using **`KMeans`** (`k-means||`), **`BisectingKMeans`**, **`GaussianMixture`** (Expectation-Maximization), **`LDA`** (Online & EM Latent Dirichlet Allocation), and **`PowerIterationClustering`**.
3. Mine co-occurring itemsets and sequential trajectory patterns at scale using **`FPGrowth`** (distributed FP-tree projection without $O(2^{\lvert I \rvert})$ candidate explosion) and **`PrefixSpan`**.
4. Execute memory-bounded parallel hyperparameter search with **`CrossValidator`** and **`TrainValidationSplit`** (`ParamGridBuilder`, `parallelism=4`, `collectSubModels=False`).

## 2. Architecture: Blocked ALS In-Block/Out-Block Routing & Parallel `CrossValidator`

```mermaid
flowchart LR
    subgraph ALS["Blocked ALS Graph Factorization (numUserBlocks=16, numItemBlocks=16)"]
        Ratings["Sparse User-Zone Trips (u, i, r_ui)"]
        InOut["InBlock (CSR Ratings) & OutBlock (Destination Routing)<br/>checkpointInterval=5 (Truncates Lineage)"]
        Solve["Alternating Cholesky Normal Equations<br/>(Y^T C^u Y + lambda I) x_u = Y^T C^u p_u"]
        ColdDrop["ALSModel(coldStartStrategy='drop')<br/>recommendForAllUsers(10) -> RankingEvaluator"]
        Ratings --> InOut --> Solve --> ColdDrop
    end

    subgraph Unsup["Unsupervised Clustering & Frequent Pattern Mining"]
        Cluster["KMeans (k-means||) / BisectingKMeans<br/>GaussianMixture (EM) / LDA / PIC"]
        FPM["FPGrowth (Conditional FP-Trees)<br/>& PrefixSpan (Sequential Projections)"]
        Cluster --> FPM
    end

    subgraph Tuning["Memory-Bounded Parallel Model Selection"]
        Grid["ParamGridBuilder<br/>(rank x regParam x alpha)"]
        CV["CrossValidator / TrainValidationSplit<br/>(parallelism=4, collectSubModels=False)"]
        Grid --> CV
    end

    ALS --> Unsup --> Tuning
```

## 3. Mathematical Formulation of ALS, Clustering & Pattern Mining

### 3.1 Implicit-Feedback Blocked Alternating Least Squares (`ALS`)
For implicit interaction counts $r_{ui} \ge 0$ (e.g., trip frequency between rider cohort $u$ and pickup/dropoff zone $i$), Hu, Koren & Volinsky define binary preference $p_{ui} = \mathbb{I}(r_{ui} > 0)$ and confidence $c_{ui} = 1 + \alpha r_{ui}$. `ALS(implicitPrefs=True)` minimizes:

$$\mathcal{L}_{\text{ALS}}(\mathbf{X}, \mathbf{Y}) = \sum_{u,i} c_{ui} \left( p_{ui} - \mathbf{x}_u^\top \mathbf{y}_i \right)^2 + \lambda \left( \sum_u n_{x_u} \lVert \mathbf{x}_u \rVert_2^2 + \sum_i n_{y_i} \lVert \mathbf{y}_i \rVert_2^2 \right)$$

Fixing item factors $\mathbf{Y} \in \mathbb{R}^{\lvert I \rvert \times k}$, each user factor $\mathbf{x}_u \in \mathbb{R}^k$ has the closed-form ridge solution:

$$\mathbf{x}_u = \left( \mathbf{Y}^\top \mathbf{Y} + \mathbf{Y}^\top (\mathbf{C}^u - \mathbf{I}) \mathbf{Y} + \lambda n_{x_u} \mathbf{I}_k \right)^{-1} \mathbf{Y}^\top \mathbf{C}^u \mathbf{p}_u$$

Because $\mathbf{Y}^\top \mathbf{Y} \in \mathbb{R}^{k \times k}$ is precomputed once per half-step and $(\mathbf{C}^u - \mathbf{I})$ has non-zeros only for the $nnz(u)$ items user $u$ interacted with, solving for $\mathbf{x}_u$ costs $O(k^2 \cdot nnz(u) + k^3)$ instead of $O(k^2 \lvert I \rvert)$. By grouping users into $B_U = \text{numUserBlocks}$ and items into $B_I = \text{numItemBlocks}$, Spark sends each factor vector at most once per destination block (`OutBlock` $\to$ `InBlock`), reducing shuffle traffic by up to average degree $\bar{d}$.

### 3.2 Top-$K$ Ranking Metrics (`RankingEvaluator`)
Given predicted top-$K$ item list $\hat{L}_u = [\hat{i}_1, \dots, \hat{i}_K]$ and ground-truth relevant set $R_u$:

$$\text{DCG@}K(u) = \sum_{r=1}^K \frac{\mathbb{I}(\hat{i}_r \in R_u)}{\log_2(r + 1)}, \qquad \text{NDCG@}K(u) = \frac{\text{DCG@}K(u)}{\sum_{r=1}^{\min(K, \lvert R_u \rvert)} \frac{1}{\log_2(r + 1)}}$$

### 3.3 Unsupervised Clustering & Topic Models (`KMeans`, `BisectingKMeans`, `GaussianMixture`, `LDA`, `PIC`)
- **`KMeans` & `BisectingKMeans`:** Minimize Within-Cluster Sum of Squares $\text{WCSS} = \sum_{c=1}^K \sum_{\mathbf{x}_i \in C_c} \lVert \mathbf{x}_i - \boldsymbol{\mu}_c \rVert_2^2$ using parallel `k-means||` oversampled seeding or top-down hierarchical bisection.
- **`GaussianMixture` (GMM):** Fits $K$ multivariate Gaussians $\sum_{c=1}^K \pi_c \mathcal{N}(\mathbf{x} \mid \boldsymbol{\mu}_c, \boldsymbol{\Sigma}_c)$ via distributed EM (`max(k) <= 4096` covariance dimension guard).
- **`LDA` (Latent Dirichlet Allocation):** Factorizes sparse document-term counts into document-topic mixtures $\boldsymbol{\theta}_d \sim \text{Dir}(\boldsymbol{\alpha})$ and topic-word distributions $\boldsymbol{\phi}_z \sim \text{Dir}(\beta)$ using `optimizer="online"` (variational Bayes) or `"em"` (`DistributedLDAModel` / `LocalLDAModel`).
- **`PowerIterationClustering` (PIC):** Computes the pseudo-eigenvector $\mathbf{v}^{t+1} = \frac{\mathbf{W} \mathbf{v}^t}{\lVert \mathbf{W} \mathbf{v}^t \rVert_1}$ of normalized affinity matrix $\mathbf{W} = \mathbf{D}^{-1}\mathbf{A}$ before running 1-D $K$-means.

### 3.4 Frequent Pattern Mining (`FPGrowth` & `PrefixSpan`)
For itemsets $X \Rightarrow Y$ over $N$ transactions:

$$\text{support}(X \cup Y) = \frac{\text{freq}(X \cup Y)}{N}, \qquad \text{confidence}(X \Rightarrow Y) = \frac{\text{support}(X \cup Y)}{\text{support}(X)}, \qquad \text{lift}(X \Rightarrow Y) = \frac{\text{confidence}(X \Rightarrow Y)}{\text{support}(Y)}$$

### Worked Numerical Example (`3x3` NDCG@3 & Association Rule Lift)
1. **NDCG@3 Calculation:** Suppose user $u$ has relevant zones $R_u = \lbrace 132, 161 \rbrace$ and `ALSModel.recommendForAllUsers(3)` returns $\hat{L}_u = [132, 237, 161]$ (hits at ranks $r=1$ and $r=3$):
   - $\text{DCG@}3 = \frac{1}{\log_2(2)} + \frac{0}{\log_2(3)} + \frac{1}{\log_2(4)} = 1.0 + 0 + 0.5 = 1.5000$.
   - $\text{IDCG@}3 = \frac{1}{\log_2(2)} + \frac{1}{\log_2(3)} = 1.0 + 0.6309 = 1.6309 \implies \text{NDCG@}3 = \frac{1.5000}{1.6309} = 0.9197$.
2. **`FPGrowth` Lift Calculation ($N = 1{,}000$ trips):** If zone pair $X = \lbrace \text{JFK} \rbrace$ occurs in $200$ trips ($\text{supp}(X)=0.20$), $Y = \lbrace \text{Midtown} \rbrace$ occurs in $250$ trips ($\text{supp}(Y)=0.25$), and $X \cup Y$ co-occurs in $120$ trips ($\text{supp}(X \cup Y)=0.12$):
   - $\text{confidence}(X \Rightarrow Y) = \frac{0.12}{0.20} = 0.60$, and $\text{lift}(X \Rightarrow Y) = \frac{0.60}{0.25} = 2.40 > 1.0$.

## 4. Stage 5 — 💥 Break-It at Scale: `ALS(coldStartStrategy="nan")` Fold Poisoning & Unbounded Lineage

By default, Spark sets `coldStartStrategy="nan"`. In cross-validation (`CrossValidator`), random fold splits inevitably place some rare users or items exclusively in the validation fold. Under `coldStartStrategy="nan"`, `ALSModel.transform()` emits `NaN` predictions for those rows, causing `RegressionEvaluator` to return `NaN` for the entire fold and breaking hyperparameter selection. Setting **`coldStartStrategy="drop"`** cleanly filters cold-start rows during validation evaluation.

### 4.1 Blocked ALS & Parallel Tuning Production Guardrails

| Subsystem | Parameter | Recommended Production Setting | Failure Prevented |
| :--- | :--- | :--- | :--- |
| **Cold-Start Handling** | `coldStartStrategy` | `"drop"` | Prevents `NaN` prediction propagation from poisoning `RegressionEvaluator` / `CrossValidator` fold averages |
| **Graph Block Partitioning** | `numUserBlocks`, `numItemBlocks` | `10`–`64` (match executor core count) | Deduplicates factor vector transfers across edges via `OutBlock` $\to$ `InBlock` routing |
| **Lineage Truncation** | `checkpointInterval` | `5`–`10` iterations | Truncates the alternating DAG lineage every $k$ iterations to prevent driver `StackOverflowError` |
| **Implicit Feedback Scaling** | `implicitPrefs`, `alpha`, `nonnegative` | `True`, `40.0`, `True` | Applies Hu-Koren-Volinsky linear confidence $c_{ui} = 1 + \alpha r_{ui}$ with non-negative Cholesky constraints |
| **Parallel Hyperparameter Search** | `parallelism`, `collectSubModels` | `4`, `False` | Evaluates up to 4 parameter grid points concurrently without retaining all sub-models in driver heap |

### 4.2 Distributed Clustering & Pattern Mining Algorithm Selection Matrix

| Algorithm | Geometry / Model Family | Complexity per Iteration | Primary Lakehouse Use Case |
| :--- | :--- | :--- | :--- |
| **`KMeans` (`initMode="k-means\|\|"`)** | Voronoï spherical centroids ($\ell_2$ or cosine) | $O(N \cdot K \cdot d)$ | High-throughput rider/zone spatial segmentation |
| **`BisectingKMeans`** | Top-down hierarchical divisive tree | $O(N \cdot d)$ per level | Hierarchical taxi zone taxonomy discovery |
| **`GaussianMixture` (GMM)** | Full-covariance multivariate normal mixture ($\boldsymbol{\Sigma}_c \in \mathbb{R}^{d \times d}$) | $O(N \cdot K \cdot d^2 + K \cdot d^3)$ | Soft probabilistic cluster assignment with elliptical covariance (`d <= 64`) |
| **`LDA` (`optimizer="online"` / `"em"`)** | Dirichlet-multinomial simplex over sparse count vectors | $O(nnz \cdot K)$ | Unsupervised latent trip-context or text topic extraction |
| **`PowerIterationClustering` (PIC)** | Normalized affinity graph spectral embedding ($\mathbf{W} = \mathbf{D}^{-1}\mathbf{A}$) | $O(\lvert E \rvert)$ per power iteration | Non-convex graph community detection over origin-destination edge weights |
| **`FPGrowth` & `PrefixSpan`** | Conditional FP-Tree / Projected sequence database | Linear in compressed tree / projection depth | Co-occurring multi-stop zone bundles (`FPGrowth`) and ordered corridor trajectories (`PrefixSpan`) |

## 5. Complete Official Apache Spark 4.x Clustering, Recommendation, FPM & Tuning Documentation Index (`28` URLs)

### 5.1 Official Programming Guides (`4` URLs)
- [Collaborative Filtering (`ALS`) — Official Spark ML Guide](https://spark.apache.org/docs/latest/ml-collaborative-filtering.html)
- [Clustering (`KMeans`, `LDA`, `BisectingKMeans`, `GMM`, `PIC`) — Official Spark ML Guide](https://spark.apache.org/docs/latest/ml-clustering.html)
- [Frequent Pattern Mining (`FPGrowth`, `PrefixSpan`) — Official Spark ML Guide](https://spark.apache.org/docs/latest/ml-frequent-pattern-mining.html)
- [Model Selection and Hyperparameter Tuning (`CrossValidator`, `TrainValidationSplit`) — Official Spark ML Guide](https://spark.apache.org/docs/latest/ml-tuning.html)

### 5.2 Collaborative Filtering & Frequent Pattern Mining API Reference (`5` URLs)
- [`ALS` — Blocked Alternating Least Squares Matrix Factorization Estimator](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.recommendation.ALS.html)
- [`ALSModel` — Fitted ALS Recommendation Model (`recommendForAllUsers`, `recommendForAllItems`)](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.recommendation.ALSModel.html)
- [`FPGrowth` — Distributed FP-Tree Frequent Itemset & Association Rule Estimator](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.fpm.FPGrowth.html)
- [`FPGrowthModel` — Fitted Frequent Itemsets (`freqItemsets`) & Association Rules (`associationRules`)](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.fpm.FPGrowthModel.html)
- [`PrefixSpan` — Projected Database Sequential Pattern Mining Algorithm](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.fpm.PrefixSpan.html)

### 5.3 Distributed Clustering & Topic Modeling API Reference (`14` URLs)
- [`KMeans` — Distributed `k-means||` Centroid Clustering Estimator](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.clustering.KMeans.html)
- [`KMeansModel` — Fitted K-Means Clustering Transformer](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.clustering.KMeansModel.html)
- [`KMeansSummary` — K-Means Cluster Sizes & Training Cost Summary](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.clustering.KMeansSummary.html)
- [`BisectingKMeans` — Hierarchical Divisive Clustering Estimator](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.clustering.BisectingKMeans.html)
- [`BisectingKMeansModel` — Fitted Bisecting K-Means Model](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.clustering.BisectingKMeansModel.html)
- [`BisectingKMeansSummary` — Bisecting K-Means Clustering Summary](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.clustering.BisectingKMeansSummary.html)
- [`GaussianMixture` — Multivariate Gaussian Mixture Expectation-Maximization Estimator](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.clustering.GaussianMixture.html)
- [`GaussianMixtureModel` — Fitted GMM Responsibilities, Weights, Means & Covariances](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.clustering.GaussianMixtureModel.html)
- [`GaussianMixtureSummary` — GMM Log-Likelihood & Cluster Assignment Summary](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.clustering.GaussianMixtureSummary.html)
- [`LDA` — Online Variational Bayes & EM Latent Dirichlet Allocation Estimator](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.clustering.LDA.html)
- [`LDAModel` — Abstract Base Class for Fitted Topic Models](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.clustering.LDAModel.html)
- [`LocalLDAModel` — Driver-Resident Online Variational LDA Topic Model](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.clustering.LocalLDAModel.html)
- [`DistributedLDAModel` — Graph-Backed EM Distributed LDA Topic Model](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.clustering.DistributedLDAModel.html)
- [`PowerIterationClustering` — Spectral Graph Affinity Power Iteration Clustering](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.clustering.PowerIterationClustering.html)

### 5.4 Hyperparameter Tuning & Model Selection API Reference (`5` URLs)
- [`CrossValidator` — Parallel $K$-Fold Cross-Validation Estimator (`parallelism`)](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.tuning.CrossValidator.html)
- [`CrossValidatorModel` — Fitted Best Model & Average Fold Metrics (`avgMetrics`)](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.tuning.CrossValidatorModel.html)
- [`ParamGridBuilder` — Cartesian Hyperparameter Grid Builder](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.tuning.ParamGridBuilder.html)
- [`TrainValidationSplit` — Single Hold-Out Split Parallel Hyperparameter Tuner](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.tuning.TrainValidationSplit.html)
- [`TrainValidationSplitModel` — Fitted Hold-Out Validation Model (`validationMetrics`)](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.tuning.TrainValidationSplitModel.html)

## 6. Lesson Artifacts & Execution Commands

| Artifact | Purpose | Verification / Execution Command |
| :--- | :--- | :--- |
| [`04.3_als_recommendations_clustering_fpm_and_tuning.ipynb`](04.3_als_recommendations_clustering_fpm_and_tuning.ipynb) | 5-badge, 8-stage interactive cloud notebook covering Blocked `ALS(coldStartStrategy="drop")`, `RankingEvaluator`, `KMeans`, `FPGrowth`, and `CrossValidator` | Open in Colab / Colab Enterprise / Vertex AI Workbench / BigQuery Studio |
| [`demo.py`](demo.py) | Standalone Cloud PySpark CLI script configuring Blocked `ALS(coldStartStrategy="drop")`, `RankingEvaluator`, `KMeans`, `FPGrowth`, and `CrossValidator` | `workshops/apache-spark-ml/.venv/bin/python workshops/apache-spark-ml/04_distributed_ml_xgboost_and_als/04.3_als_recommendations_clustering_fpm_and_tuning/demo.py --dry-run` |
| [`exercise.py`](exercise.py) | Learner `TODO` scaffold for Blocked `ALS(coldStartStrategy="drop")`, `KMeans`, `FPGrowth`, and `CrossValidator` | `workshops/apache-spark-ml/.venv/bin/python workshops/apache-spark-ml/04_distributed_ml_xgboost_and_als/04.3_als_recommendations_clustering_fpm_and_tuning/exercise.py` |
| [`solution.py`](solution.py) | Complete reference solution for `exercise.py` | `workshops/apache-spark-ml/.venv/bin/python workshops/apache-spark-ml/04_distributed_ml_xgboost_and_als/04.3_als_recommendations_clustering_fpm_and_tuning/solution.py --dry-run` |

## 7. Key Engineering Takeaways

1. **Always Configure `coldStartStrategy="drop"` on `ALS` Inside `CrossValidator`:** Leaving the default `"nan"` causes a single unseen validation user or item ID to propagate `NaN` across the entire fold metric (`avgMetrics`), invalidating automated hyperparameter selection.
2. **Pair `ALSModel.recommendForAllUsers(k)` with `RankingEvaluator(metricName="ndcgAtK")`:** Evaluating top-$K$ recommendation lists with rank-aware metrics (`ndcgAtK`, `precisionAtK`, `meanAveragePrecision`) aligns offline model selection with user-facing recommendation quality.
3. **Bound `CrossValidator` Driver Memory with `collectSubModels=False` and `parallelism=4`:** Retaining only `bestModel` while evaluating up to 4 parameter grid points concurrently keeps driver heap usage constant across large hyperparameter grids.

