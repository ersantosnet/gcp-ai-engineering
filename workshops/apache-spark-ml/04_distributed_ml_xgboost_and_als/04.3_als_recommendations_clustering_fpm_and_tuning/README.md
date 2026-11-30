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

## 🧠 Intuition First

### Blocked ALS-WR & Implicit-Feedback Factorization
- **What it does:** Alternates ridge-conditioned Cholesky solves between user factors and item factors over observed trips, splitting implicit counts into binary preference (`r_ui > 0`) and linear confidence (`c_ui = 1 + alpha * r_ui`) while precomputing a shared $k \times k$ item Gramian so unobserved pairs are never treated as hard zeros.
- **Why you care:** Zero-filling a sparse rider-zone table forces standard SVD to drag unseen corridors toward `0.0`, whereas Blocked `ALS` routes each factor vector at most once per destination block (`OutBlock -> InBlock`) and scales in observed interactions rather than total users times items.
- **Knob to turn:** `rank` ($k$), `alpha` (implicit confidence slope, e.g. `40.0` with `implicitPrefs=True`), `regParam` ($\lambda$), `checkpointInterval` (`5`–`10` to cut DAG lineage), and `coldStartStrategy`. **Two critical Spark `ALS` behaviors:**
  1. **`ALS-WR` interaction-count scaling:** Spark `ALS` implements **`ALS-WR`**, multiplying `regParam` by each user's and item's positive interaction count ($n_u$, $n_i$) in Cholesky normal equations—so one `regParam` value carries cleanly from dev samples to full production tables.
  2. **`coldStartStrategy` defaults to `"nan"`:** A single unseen user or item in a validation fold emits `NaN` and poisons `RegressionEvaluator` / `CrossValidator` `avgMetrics` to `NaN`; always set **`coldStartStrategy="drop"`** before running `RegressionEvaluator` or `RankingEvaluator`.
- **Python intuition:**
  ```python
  c_minus_1 = alpha * np.abs(r_obs)                          # Hu-Koren-Volinsky confidence c_ui - 1
  A = V_all.T @ V_all + (V_u * c_minus_1[:, None]).T @ V_u + (reg_param * n_u) * np.eye(rank)
  u_vec = np.linalg.solve(A, V_u.T @ (1.0 + c_minus_1))      # ALS-WR user half-step
  ```
- **Go deeper:** [ALS-WR and implicit feedback (`concept_index.md`)](../../../../learning/00-math-for-ai/concept_index.md#als-wr-and-implicit-feedback) · [Linear algebra for embeddings (`00/05`)](../../../../learning/00-math-for-ai/05_linear_algebra_for_embeddings.ipynb) · [Generalization, CV, and model selection (`02/05`)](../../../../learning/02-supervised-learning/05_generalization_cv_and_model_selection.ipynb)

### Top-K Ranking (`NDCG@K`) & Frequent Pattern Lift (`FPGrowth`)
- **What it does:** `NDCG@K` scores top-$K$ recommendation lists with log-discounted position gains (`1 / log2(rank + 1)`), while `FPGrowth` and `PrefixSpan` mine frequent itemsets and sequential corridors scored by **lift** (rule confidence divided by baseline consequent popularity).
- **Why you care:** Count RMSE ignores whether relevant zones land in the top-3 slots a rider sees, and raw association `confidence` highlights universally busy hubs like Midtown even when co-occurrence is pure chance (`lift = 1.0`).
- **Knob to turn:** `k` on `RankingEvaluator(metricName="ndcgAtK")` and `minSupport` / `minConfidence` on `FPGrowth` and `PrefixSpan` (retain rules with `lift > 1.0`).
- **Formula:**
  $$\text{NDCG@}K = \frac{\sum_{r=1}^{K} \mathbb{I}(\hat{i}_r \in R_u) / \log_2(r + 1)}{\sum_{r=1}^{\min(K, \lvert R_u \rvert)} 1 / \log_2(r + 1)}, \qquad \text{lift}(X \Rightarrow Y) = \frac{\text{support}(X \cup Y)}{\text{support}(X) \cdot \text{support}(Y)}$$
- **Python intuition:**
  ```python
  dcg = sum(1.0 / math.log2(idx + 2) for idx, item in enumerate(recs[:k]) if item in relevant)
  idcg = sum(1.0 / math.log2(idx + 2) for idx in range(min(k, len(relevant))))
  ndcg_at_k, lift = (dcg / idcg if idcg > 0 else 0.0), support_xy / (support_x * support_y)
  ```
- **Worked example:** The table below summarizes the verified `NDCG@3 = 0.9197` (`R_u = {132, 161}` vs. `recs = [132, 237, 161]`) and `FPGrowth` `lift = 2.40` (`1,000` trips: JFK `200`, Midtown `250`, co-occurring `120`) benchmarks:

| Metric | Inputs | Intermediate Terms | Final Score |
| :--- | :--- | :--- | :---: |
| **`ALS` `NDCG@3`** | `recs = [132, 237, 161]`, `R_u = {132, 161}` | `DCG@3 = 1.0 + 0.0 + 0.5 = 1.5000`, `IDCG@3 = 1.6309` | **`0.9197`** |
| **`FPGrowth` `lift`** | `supp(JFK) = 0.20`, `supp(Midtown) = 0.25`, `supp(both) = 0.12` | `confidence = 0.12 / 0.20 = 0.60` | **`2.40`** |

- **Go deeper:** [Semantic search and NDCG (`08/04`)](../../../../learning/08-embeddings/04_semantic_search_from_scratch.ipynb) · [Metrics zoo (`14/02`)](../../../../learning/14-evaluation-and-llm-as-judge/02_metrics_zoo.ipynb) · [Probability and information (`00/03`)](../../../../learning/00-math-for-ai/03_probability_and_information.ipynb)

### Unsupervised Clustering & Topic Models (`KMeans`, `GMM`, `LDA`, `PIC`)
- **What it does:** Partitions unlabeled data into spherical centroids (`KMeans` via parallel `k-means||` seeding, `BisectingKMeans`), soft elliptical Gaussians (`GaussianMixture`), sparse Dirichlet topic mixtures (`LDA`), or normalized-affinity graph communities (`PowerIterationClustering`).
- **Why you care:** Matching cluster geometry to feature structure avoids forcing spherical boundaries onto elongated covariance clusters (`GMM`), high-dimensional count bags (`LDA`), or non-convex origin-destination flow graphs (`PIC`).
- **Knob to turn:** `k`, `initSteps` (defaults to `2` rounds in `k-means||`), `distanceMeasure` (`"euclidean"` vs. `"cosine"`), and `optimizer` (`"online"` variational Bayes vs. `"em"` on `LDA`).
- **Python intuition:**
  ```python
  row_norm_W = affinity_A / np.maximum(affinity_A.sum(axis=1, keepdims=True), 1e-12)
  v_next = (row_norm_W @ v) / np.linalg.norm(row_norm_W @ v, ord=1)  # PIC power iteration step
  ```
- **Go deeper:** [K-Means from scratch (`03/01`)](../../../../learning/03-unsupervised-learning/01_kmeans_from_scratch.ipynb) · [Density, hierarchical, and GMM clustering (`03/02`)](../../../../learning/03-unsupervised-learning/02_density_hierarchical_and_probabilistic_clustering.ipynb) · [Topic discovery on text (`03/05`)](../../../../learning/03-unsupervised-learning/05_topic_discovery_on_text.ipynb) · [Folder 03 README](../../../../learning/03-unsupervised-learning/README.md)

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

## 5. Complete Official Apache Spark 4.x Clustering, Recommendation, FPM & Tuning Documentation Index

### 5.1 Official Programming Guides
- [Collaborative Filtering (`ALS`) — Official Spark ML Guide](https://spark.apache.org/docs/latest/ml-collaborative-filtering.html)
- [Clustering (`KMeans`, `LDA`, `BisectingKMeans`, `GMM`, `PIC`) — Official Spark ML Guide](https://spark.apache.org/docs/latest/ml-clustering.html)
- [Frequent Pattern Mining (`FPGrowth`, `PrefixSpan`) — Official Spark ML Guide](https://spark.apache.org/docs/latest/ml-frequent-pattern-mining.html)
- [Model Selection and Hyperparameter Tuning (`CrossValidator`, `TrainValidationSplit`) — Official Spark ML Guide](https://spark.apache.org/docs/latest/ml-tuning.html)

### 5.2 Collaborative Filtering & Frequent Pattern Mining API Reference
- [`ALS` — Blocked Alternating Least Squares Matrix Factorization Estimator](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.recommendation.ALS.html)
- [`ALSModel` — Fitted ALS Recommendation Model (`recommendForAllUsers`, `recommendForAllItems`)](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.recommendation.ALSModel.html)
- [`FPGrowth` — Distributed FP-Tree Frequent Itemset & Association Rule Estimator](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.fpm.FPGrowth.html)
- [`FPGrowthModel` — Fitted Frequent Itemsets (`freqItemsets`) & Association Rules (`associationRules`)](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.fpm.FPGrowthModel.html)
- [`PrefixSpan` — Projected Database Sequential Pattern Mining Algorithm](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.fpm.PrefixSpan.html)

### 5.3 Distributed Clustering & Topic Modeling API Reference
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

### 5.4 Hyperparameter Tuning & Model Selection API Reference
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

