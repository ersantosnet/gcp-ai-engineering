# Lesson 01.3 — Distributed Statistical Hypothesis Testing & Single-Pass Exploratory Data Analysis (`pyspark.ml.stat`)

> **Lesson Metadata:** **Module 01 (`01_spark_connect_and_pipelines`)** · **Estimated Time:** 50 minutes · **Level:** Intermediate / Advanced Cloud AI Engineering · **Runtime:** Google Cloud Managed Service for Apache Spark `3.0` (Apache Spark `4.1.2` over gRPC Spark Connect) · **Est. Cloud Cost:** `\$0.05 – \$0.12` per shared 1-hour session (`ttl="3600s"`)

## 💡 Why This Matters

Before training a distributed gradient boosted tree or neural network over billions of Open Lakehouse records, AI engineers must audit feature distributions, collinearity, categorical independence, and parametric normality. Executing naive pandas-style exploratory data analysis (EDA) at cloud scale introduces three critical engineering failures:
1. **Multi-Pass Storage I/O Amplification:** Issuing separate queries for column means, variances, minimums, maximums, and non-zero counts forces Spark to scan the underlying Iceberg Parquet files $K$ times instead of consolidating all moments into a single tree-reduced pass.
2. **Spearman Global Rank-Sort Shuffle Explosion:** Computing Spearman rank correlation (`Correlation.corr(df, "features", "spearman")`) requires sorting every continuous feature column globally across partitions ($O(d \cdot N \log N)$ network shuffle), whereas Pearson correlation computes the Gramian matrix $\mathbf{X}^{\top}\mathbf{X}$ in a single map-side tree aggregation ($O(N d^2)$ with zero full-table sort).
3. **Uncleaned `NaN` / `NULL` Vector Poisoning:** Passing rows containing `NULL` or `NaN` into `VectorAssembler` with `handleInvalid="keep"` injects `NaN` entries into `Correlation.corr`, degenerating the entire $d \times d$ correlation matrix to `NaN`.

In this lesson, you will use all 6 public classes in `pyspark.ml.stat` (`Summarizer`, `SummaryBuilder`, `Correlation`, `ChiSquareTest`, `KolmogorovSmirnovTest`, and `MultivariateGaussian`) to run single-pass statistical diagnostics over **BigLake Iceberg** tables on **Google Cloud Managed Service for Apache Spark**.

## 🎯 Learning Objectives

By completing this lesson, you will be able to:
1. Compute multi-moment vector summaries (`mean`, `variance`, `std`, `count`, `numNonZeros`, `min`, `max`, `normL1`, `normL2`) in a single distributed table scan using `Summarizer` and `SummaryBuilder`.
2. Quantify the physical plan and shuffle trade-offs between **Pearson** ($O(N d^2)$ single-pass outer product) and **Spearman** ($O(d \cdot N \log N)$ rank shuffle) correlation matrices via `Correlation.corr`.
3. Test categorical feature-label independence at scale using Pearson's Chi-Square statistic (`ChiSquareTest.test(..., flatten=True)`).
4. Evaluate continuous empirical distribution goodness-of-fit against a theoretical Gaussian (`"norm"`) cumulative distribution function via `KolmogorovSmirnovTest.test`.
5. Score multivariate log-likelihoods and Mahalanobis anomaly distances using `MultivariateGaussian(mean, cov)`.
6. Diagnose and remediate `NaN` correlation poisoning and multi-pass scan bottlenecks in **Stage 5 ("💥 Break-It at Scale")**.

## 🧠 Intuition First

### Single-Pass Mergeable Summaries (`Summarizer` & Pearson Gramian)

- **What it does:** Summarizes each partition into compact `(count, mean, M2)` and outer-product accumulators, then merges those partition summaries across executors in a single table scan.
- **Why you care:** Separate `.agg()` calls rescan Iceberg Parquet files multiple times, naive one-pass `E[x^2] - E[x]^2` suffers catastrophic `float32` cancellation on large-mean columns, and `Correlation.corr(..., "spearman")` triggers $d$ global rank-sort shuffles instead of Pearson's single-pass outer-product tree reduce.
- **Knob to turn:** Request all needed moments at once in `Summarizer.metrics("mean", "variance", "std", "count", "numNonZeros", "min", "max", "normL1", "normL2")`, default `Correlation.corr` to `method="pearson"` (`"spearman"` only on non-Gaussian subsets), and filter or impute `NULL`/`NaN` values first because `VectorAssembler(handleInvalid="keep")` poisons every off-diagonal correlation entry with `NaN`.
- **Python intuition:**
  ```python
  # Numerically stable parallel partition merge inside Spark Summarizer:
  delta = mean_b - mean_a
  n_ab = n_a + n_b
  mean_ab = mean_a + (n_b / n_ab) * delta
  m2_ab = m2_a + m2_b + (n_a * n_b / n_ab) * (delta ** 2)  # var = m2_ab / (n_ab - 1)
  ```
- **Go deeper:** [Distributed aggregation and parallelism (`00/09`)](../../../../learning/00-math-for-ai/09_distributed_aggregation_and_parallelism.ipynb) · [Numerics and precision (`00/06`)](../../../../learning/00-math-for-ai/06_numerics_and_precision.ipynb) · [Linear algebra for embeddings (`00/05`)](../../../../learning/00-math-for-ai/05_linear_algebra_for_embeddings.ipynb) · [Relationships, correlation, and leakage (`01/04`)](../../../../learning/01-exploratory-data-analysis/04_relationships_correlation_and_leakage.ipynb)

### Distributed Hypothesis Tests & `MultivariateGaussian` Scoring

- **What it does:** Tests categorical feature-label association (`ChiSquareTest`), measures maximum empirical-to-Gaussian CDF gap (`KolmogorovSmirnovTest`), and evaluates elliptical log-density (`MultivariateGaussian`) via Cholesky factorization.
- **Why you care:** Screening features before model training catches uninformative categories and heavy-tailed skew early, while zero-variance or collinear columns make empirical covariance matrices singular and crash Cholesky `logpdf` scoring unless regularized.
- **Knob to turn:** Pass `flatten=True` to `ChiSquareTest.test` for one tidy row per feature, standardize continuous columns before `KolmogorovSmirnovTest.test(df, col, "norm", 0.0, 1.0)`, and add a small diagonal ridge (`cov + 1e-6 * np.eye(d)`) after pruning zero-variance features for `MultivariateGaussian`.
- **Formula:**
  $$\chi^2 = \sum_{r, c} \frac{(O_{r,c} - E_{r,c})^2}{E_{r,c}}, \qquad D_{\text{KS}} = \max_{x} \lvert \hat{F}_N(x) - \Phi(x) \rvert$$
- **Python intuition:**
  ```python
  chi2_stat = float(np.sum((observed - expected) ** 2 / expected))
  mahal_sq = float((x - mean) @ np.linalg.solve(cov + 1e-6 * np.eye(len(mean)), x - mean))
  ```
- **Go deeper:** [Statistics for evaluation (`00/04`)](../../../../learning/00-math-for-ai/04_statistics_for_evaluation.ipynb) · [Distributions, outliers, and transformations (`01/02`)](../../../../learning/01-exploratory-data-analysis/02_distributions_outliers_and_transformations.ipynb) · [Density, hierarchical, and probabilistic clustering (`03/02`)](../../../../learning/03-unsupervised-learning/02_density_hierarchical_and_probabilistic_clustering.ipynb) · [Dimensionality reduction (`03/03`)](../../../../learning/03-unsupervised-learning/03_dimensionality_reduction_pca_tsne_umap.ipynb)

### `pyspark.ml.stat` Capabilities & Complexity Matrix

| API Class | Input Column Types | Physical Execution Pattern | Network Shuffle Cost | Primary AI Engineering Use Case |
| :--- | :--- | :--- | :--- | :--- |
| **`Summarizer` / `SummaryBuilder`** | `VectorUDT` (`features`, optional `weightCol`) | Single-pass map-side tree aggregation | $O(d)$ per partition | Simultaneous mean, variance, std, min, max, $L_1$, $L_2$, and `nnz` audit |
| **`Correlation.corr(..., "pearson")`** | `VectorUDT` (`features`) | Single-pass Gramian outer-product tree reduce | $O(d^2)$ per partition | Fast linear collinearity & redundant feature pruning |
| **`Correlation.corr(..., "spearman")`** | `VectorUDT` (`features`) | Global sort + rank assignment per feature -> Pearson | $O(d \cdot N \log N)$ shuffle | Monotonic non-linear rank correlation on skewed features |
| **`ChiSquareTest.test`** | Categorical `VectorUDT` + discrete `label` | Distributed contingency table count aggregation | $O(d \cdot R \cdot C)$ | Categorical feature selection (`island`, `sex` vs `species`) |
| **`KolmogorovSmirnovTest.test`** | Continuous `DoubleType` column + `"norm"` params | Distributed empirical CDF partition boundary scan | $O(N \log N)$ sort | Verifying normality assumptions after z-score scaling |
| **`MultivariateGaussian`** | Local `Vector` (`mean`) + `Matrix` (`cov`) | Cholesky decomposition $\mathbf{\Sigma} = \mathbf{L}\mathbf{L}^{\top}$ | Driver / Broadcast $O(d^3)$ | Parametric density scoring (`pdf`, `logpdf`) & anomaly detection |

## 🏗️ Distributed Execution & Architecture

```mermaid
flowchart TB
    subgraph Source["BigLake Iceberg Source (Managed Spark 3.0)"]
        Ice["project_lakehouse.silver.penguins_curated<br/>(species, island, sex, 4 continuous morphometric columns)"]
    end

    subgraph Prep["Null-Safe Vector & Categorical Preparation"]
        NumVec["VectorAssembler(handleInvalid='skip')<br/>(4 Continuous Features -> num_features)"]
        CatVec["StringIndexer + VectorAssembler<br/>(island_idx, sex_idx -> cat_features)"]
    end

    subgraph StatEngine["pyspark.ml.stat Single-Pass & Hypothesis Testing Engine"]
        Sum["Summarizer.metrics('mean', 'variance', 'std', 'count', 'numNonZeros', 'normL2')<br/>(SummaryBuilder Single-Pass TreeAggregate)"]
        Corr["Correlation.corr(df, 'num_features', 'pearson' / 'spearman')<br/>(DenseMatrix 4x4 Correlation)"]
        Chi["ChiSquareTest.test(df, 'cat_features', 'label', flatten=True)<br/>(pValue, degreesOfFreedom, statistic)"]
        KS["KolmogorovSmirnovTest.test(df, 'body_mass_z', 'norm', 0.0, 1.0)<br/>(Supremum Distance D_KS & pValue)"]
        MVG["MultivariateGaussian(mean_vec, cov_matrix)<br/>(pdf(x) & logpdf(x) Density Scoring)"]
    end

    Ice --> NumVec
    Ice --> CatVec
    NumVec --> Sum --> MVG
    NumVec --> Corr
    NumVec --> KS
    CatVec --> Chi
```

## 🛠️ Google Cloud Managed Spark & Open Lakehouse Implementation

```python
from pyspark.ml.feature import StringIndexer, VectorAssembler
from pyspark.ml.linalg import DenseMatrix, Vectors
from pyspark.ml.stat import (
    ChiSquareTest,
    Correlation,
    KolmogorovSmirnovTest,
    MultivariateGaussian,
    Summarizer,
    SummaryBuilder,
)
from pyspark.sql import functions as F

# 1. Single-pass Summarizer via SummaryBuilder
builder: SummaryBuilder = Summarizer.metrics(
    "mean", "variance", "std", "count", "numNonZeros", "min", "max", "normL1", "normL2"
)
summary_row = vec_df.select(builder.summary(F.col("num_features")).alias("stats")).collect()[0]["stats"]

# 2. Distributed Pearson & Spearman correlation matrices
pearson_mat = Correlation.corr(vec_df, "num_features", method="pearson").collect()[0][0]
spearman_mat = Correlation.corr(vec_df, "num_features", method="spearman").collect()[0][0]

# 3. Flattened Chi-Square independence test on categorical features
chi_df = ChiSquareTest.test(cat_df, "cat_features", "label", flatten=True)

# 4. Kolmogorov-Smirnov normality test on z-scored body_mass_g
ks_row = KolmogorovSmirnovTest.test(z_df, "body_mass_z", "norm", 0.0, 1.0).collect()[0]

# 5. Parametric MultivariateGaussian density parameterization (.mean and .cov)
mvg = MultivariateGaussian(
    mean=Vectors.dense(summary_row["mean"].toArray()[:2]),
    cov=DenseMatrix(2, 2, [float(summary_row["variance"][0]), 0.0, 0.0, float(summary_row["variance"][1])]),
)
mean_arr, cov_arr = mvg.mean.toArray(), mvg.cov.toArray()
```

## 💥 Stage 5: Break-It at Scale — `NaN` Vector Poisoning & Spearman Shuffle Amplification

### Failure Mode 1: `VectorAssembler(handleInvalid="keep")` Poisoning `Correlation.corr`
- **Symptom:** When raw Lakehouse tables contain `NULL` or `NaN` sensor readings and `VectorAssembler(handleInvalid="keep")` is used, `Correlation.corr(df, "features", "pearson")` completes without throwing an exception—but returns a `DenseMatrix` filled with `NaN` across every off-diagonal entry!
- **Production Remediation:** Always audit missingness with `Summarizer` or filter/impute nulls prior to correlation (`VectorAssembler(handleInvalid="skip")` or `Imputer(strategy="median")` inside a post-split `Pipeline`).

### Failure Mode 2: Unnecessary Spearman Global Rank Sorts on High-Dimensional Vectors
- **Symptom:** Running `Correlation.corr(df, "features", "spearman")` on $d = 500$ continuous features triggers $500$ global sort-and-rank window operations, spilling gigabytes to shuffle disk.
- **Production Remediation:** Use single-pass `Correlation.corr(df, "features", "pearson")` for initial collinearity screening, and restrict Spearman rank correlation to the small subset of non-Gaussian features identified by `KolmogorovSmirnovTest.test`.

### Failure Mode 3: Rank-Deficient Covariance Singularity in `MultivariateGaussian`
- **Symptom:** Parameterizing `MultivariateGaussian(mean, cov)` with an empirical sample covariance matrix $\hat{\boldsymbol{\Sigma}}$ containing collinear or constant features causes Cholesky factorization failure or numerical underflow in `logpdf`.
- **Production Remediation:** Screen out zero-variance features via `Summarizer.metrics("variance")` and add a small Tikhonov diagonal ridge $\boldsymbol{\Sigma}_{\lambda} = \hat{\boldsymbol{\Sigma}} + \lambda \mathbf{I}_d$ ($\lambda = 10^{-6}$) before constructing `MultivariateGaussian`.

## 📂 Lesson Files & Execution Runbook

| File | Role | How to Run |
| :--- | :--- | :--- |
| [`demo.ipynb`](./demo.ipynb) | 5-badge 8-stage interactive cloud notebook with sanitized live GCP outputs | Open in Colab / Colab Enterprise / Workbench / BigQuery Studio or run locally |
| [`demo.py`](./demo.py) | Headless CLI execution of `Summarizer`, `Correlation`, `ChiSquareTest`, `KolmogorovSmirnovTest`, and `MultivariateGaussian` | `uv run --directory workshops/apache-spark-ml python 01_spark_connect_and_pipelines/01.3_distributed_statistical_testing_and_eda/demo.py` |
| [`exercise.py`](./exercise.py) | Learner exercise stub (`status == "EXERCISE_STUB"`) for single-pass `Summarizer` and hypothesis tests | `uv run --directory workshops/apache-spark-ml python 01_spark_connect_and_pipelines/01.3_distributed_statistical_testing_and_eda/exercise.py` |
| [`solution.py`](./solution.py) | Complete reference solution verifying single-pass moments, correlations, Chi-Square, KS, and `MultivariateGaussian` | `uv run --directory workshops/apache-spark-ml python 01_spark_connect_and_pipelines/01.3_distributed_statistical_testing_and_eda/solution.py` |

## Official Apache Spark ML Documentation References

The table below covers all **7** official Apache Spark ML Statistics (`ml-statistics.html` and `pyspark.ml.stat.*`) documentation references assigned to Lesson `01.3`:

| # | Symbol / Guide | Official Apache Spark Documentation URL | Primary Purpose |
| :- | :--- | :--- | :--- |
| 1 | **MLlib Basic Statistics Guide** | `https://spark.apache.org/docs/latest/ml-statistics.html` | Official guide to correlation, hypothesis testing, and `Summarizer` |
| 2 | **`pyspark.ml.stat.ChiSquareTest`** | `https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.stat.ChiSquareTest.html` | Pearson's Chi-Square test of independence for categorical features |
| 3 | **`pyspark.ml.stat.Correlation`** | `https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.stat.Correlation.html` | Distributed Pearson and Spearman correlation matrices |
| 4 | **`pyspark.ml.stat.KolmogorovSmirnovTest`** | `https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.stat.KolmogorovSmirnovTest.html` | Two-sided Kolmogorov-Smirnov continuous goodness-of-fit test |
| 5 | **`pyspark.ml.stat.MultivariateGaussian`** | `https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.stat.MultivariateGaussian.html` | Multivariate normal density (`pdf`, `logpdf`) with Cholesky covariance |
| 6 | **`pyspark.ml.stat.Summarizer`** | `https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.stat.Summarizer.html` | Factory for single-pass distributed vector summary statistics |
| 7 | **`pyspark.ml.stat.SummaryBuilder`** | `https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.stat.SummaryBuilder.html` | Builder expression returned by `Summarizer.metrics(...)` |

---
**Navigation:** [⬅️ Previous: Lesson 01.2 — Catalyst, Tungsten & Distributed Linear Algebra](../01.2_catalyst_tungsten_and_distributed_linalg/README.md) · [Back to Module 01 Overview](../README.md) · [Next: Lesson 01.4 — Leakage-Free ML Pipelines & Cloud Persistence ➡️](../01.4_leakage_free_ml_pipelines_and_persistence/README.md)
