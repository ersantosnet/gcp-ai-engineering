# Lecture 04 — Distributed Classical ML at Scale: GLM, Survival Analysis, Serverless L4 GPU XGBoost, Blocked ALS, and RDD-to-DataFrame Migration

**Module Alignment:** `04_distributed_ml_xgboost_and_als` (Lessons `04.1` through `04.4`)  
**Runtime Contract:** Google Cloud Managed Service for Apache Spark Runtime `3.0` (CPU `ManagedSparkSession`, Serverless NVIDIA L4 GPU Containers, and Serverless Spark Batches)  
**Companion Navigation:** [`../README.md`](../README.md) · [`../00_setup_and_cloud_lakehouse_compass.ipynb`](../00_setup_and_cloud_lakehouse_compass.ipynb)

## 1. The Engineering Problem (Why Single-Node & Naive Distributed Code Fail)

Tabular classification, actuarial regression, collaborative filtering, and frequent pattern mining remain the financial backbone of enterprise machine learning. Yet scaling these classical algorithms from single-node notebooks to 100-million-row lakehouse tables exposes four critical distributed systems traps:

1. **Gaussian Loss Mismatch on Zero-Inflated Actuarial & Insurance Claims:**
   Fitting standard Ordinary Least Squares (`LinearRegression`) on right-skewed, zero-inflated monetary spend or insurance claim severity violates constant-variance residuals, predicts negative dollar amounts, and under-weights tail risk. Conversely, censoring time-to-churn or hardware time-to-failure records by dropping active customers introduces severe survivor bias that only parametric survival analysis (`AFTSurvivalRegression`) can model properly.
2. **Dynamic Allocation Deadlocks & Uncalibrated Probabilities in Distributed GPU XGBoost:**
   When scaling gradient boosted decision trees with `xgboost.spark.SparkXGBClassifier` on NVIDIA L4 GPUs (`device="cuda"`), all $W$ worker tasks must form a synchronized **Rabit / NCCL allreduce ring** at the exact same instant. If `spark.dynamicAllocation.enabled` is left `true`, Spark starts with 1 executor, launches task 0 of the barrier stage, and deadlocks or aborts when the Rabit communicator times out waiting for the remaining GPU workers! Furthermore, naively setting `scale_pos_weight = N_{\text{neg}} / N_{\text{pos}} \approx 55$ on a 1.8% fraud dataset without post-hoc probability calibration distorts predicted log-odds, ruining expected-value dollar thresholds.
3. **Driver OOM and Deep Lineage StackOverflows in Naive Collaborative Filtering (`ALS`):**
   In matrix factorization for $M = 10^7$ users and $N = 10^6$ items, broadcasting full factor matrices or leaving `coldStartStrategy="nan"` causes `RegressionEvaluator` to return `NaN` across the entire validation fold whenever a single new user appears, while uncheckpointed alternating least squares iterations build a 30-stage RDD lineage chain that triggers `StackOverflowError` in the Catalyst/DAGScheduler driver.
4. **Legacy `pyspark.mllib` RDD Technical Debt Blocked on Spark Connect:**
   Ten-year-old enterprise codebases frequently contain legacy `pyspark.mllib` RDD scripts (`LabeledPoint`, `mllib.classification.LogisticRegressionWithLBFGS`, `mllib.linalg.distributed.RowMatrix`). Because `spark.sparkContext` and the RDD API are unavailable over interactive gRPC Spark Connect sessions in Spark 4.x, engineers need a deterministic migration blueprint that runs legacy RDD extraction via `submit_serverless_batch(...)` while proving numerical parity (`np.allclose`) against modern `pyspark.ml` DataFrame pipelines.

Module `04` addresses all four challenges with rigorous distributed optimization mathematics, **Serverless NVIDIA L4 GPU `SparkXGBClassifier` gang scheduling**, **block-partitioned `ALS` + `CrossValidator` parallel tuning**, and **verified `pyspark.mllib` Batch-to-Connect `pyspark.ml` migration**.

## 2. Core Mental Model & Visual Intuition

Classical distributed machine learning in Apache Spark 4.x operates through three distinct distributed communication patterns depending on the algorithm family:

1. **Tree-Aggregated Sufficient Statistics & IRLS (`LinearRegression`, `GeneralizedLinearRegression`, `DecisionTree`, `GBT`, `AFTSurvivalRegression`):**
   In each iteration $t$, the driver broadcasts the current $d$-dimensional parameter vector $w^{(t)}$ (or active tree frontier splits). Each executor partition scans its cached columnar data blocks locally and computes local gradient $g_p \in \mathbb{R}^d$ and local weighted Hessian / Gramian $H_p \in \mathbb{R}^{d \times d}$ (or quantile histogram bins). A multi-level `treeAggregate` (depth 2) merges $(g_p, H_p)$ across executors in $O(\log P)$ network hops so the driver never becomes an $O(P)$ incast bottleneck.
2. **Gang-Scheduled GPU Ring-AllReduce (`SparkXGBClassifier` / `SparkXGBRegressor` on NVIDIA L4 GPUs):**
   Instead of returning gradients to the Spark driver, `SparkXGBClassifier(num_workers=W, use_gpu=True, device="cuda")` launches a Spark **barrier stage** of exactly $W$ GPU tasks (`spark.task.resource.gpu.amount=1.0`, `spark.dynamicAllocation.enabled=false`). The Spark driver acts only as the initial Rabit tracker coordinator (`RabitTracker`), after which the $W$ L4 GPU executors communicate quantile sketches and histogram gradient sums directly GPU-to-GPU over high-speed **NCCL / Rabit AllReduce**.
3. **Blocked Bipartite Graph Routing (`ALS` Matrix Factorization & `FPGrowth`):**
   When neither the user factor matrix $U \in \mathbb{R}^{M \times k}$ nor the item factor matrix $V \in \mathbb{R}^{N \times k}$ fits in broadcast memory, Spark's blocked `ALS` partitions users into `numUserBlocks` and items into `numItemBlocks`, pre-computes `InBlock` and `OutBlock` routing tables once before iteration 1, and exchanges only the factor vectors needed by each destination block while periodically truncating DAG lineage via `checkpointInterval`.

```mermaid
flowchart TB
    subgraph Pattern1["1. Tree-Aggregated IRLS / L-BFGS (GLM & AFT Survival)"]
        Drv1["Spark Driver<br/>(OWL-QN / L-BFGS / Cholesky Solver)"]
        L1["Level-1 Aggregator Executors<br/>(Partial Hessian & Gradient Merge)"]
        E1["Leaf Executor Partitions<br/>(Tungsten Columnar Scan)"]
        Drv1 -->|"Broadcast w^(t)"| E1
        E1 -->|"Local (g_p, H_p)"| L1 -->|"Global (g, H)"| Drv1
    end

    subgraph Pattern2["2. Gang-Scheduled L4 GPU Ring-AllReduce (SparkXGBClassifier)"]
        Tracker["Driver RabitTracker<br/>(Handshake Only)"]
        GPU0["L4 GPU Worker 0<br/>(Device Quantile Sketch & Hist)"]
        GPU1["L4 GPU Worker 1<br/>(Device Quantile Sketch & Hist)"]
        Tracker -.->|"Barrier Handshake"| GPU0 & GPU1
        GPU0 <-->|"Direct NCCL / Rabit Histogram AllReduce"| GPU1
    end

    subgraph Pattern3["3. Blocked Bipartite Shuffle (ALS Matrix Factorization)"]
        UBlock["User Blocks (1..B_u)<br/>(OutBlock / InBlock Routing)"]
        IBlock["Item Blocks (1..B_i)<br/>(Ridge Normal Equations k x k)"]
        UBlock <-->|"Send Only Active User/Item Factor Vectors"| IBlock
    end
```

## 3. Mathematical Foundations & 3x3 Hand-Calculated Numerical Example

Let us derive the exact mathematical formulations for **Generalized Linear Models (Tweedie/Poisson IRLS)**, **XGBoost second-order Taylor histogram split gain**, and **Alternating Least Squares (ALS) ridge updates**, and then work a complete **3-row by 3-feature XGBoost & ALS numerical trace by hand**.

### 3.1 Generalized Linear Models (`GeneralizedLinearRegression`) & Tweedie Variance
In a GLM with canonical or non-canonical link function $g(\mu_i) = \eta_i = x_i^{\top} w$, the response $Y_i$ belongs to the exponential dispersion family where the variance is a function of the mean $\operatorname{Var}(Y_i) = \phi V(\mu_i)$. For the **Tweedie family** (`family="tweedie"` with variance power $p \in (1, 2)$ for compound Poisson-Gamma zero-inflated insurance claims, or $p = 1$ for Poisson, $p = 2$ for Gamma):
$$V(\mu) = \mu^p \qquad \text{and} \qquad \mu_i = g^{-1}(\eta_i) = \exp(x_i^{\top} w) \quad (\text{log link})$$
Spark fits $w$ via **Iteratively Reweighted Least Squares (IRLS)**. At iteration $t$, each row $i$ receives working weight $q_i^{(t)}$ and working response $z_i^{(t)}$:
$$q_i^{(t)} = \frac{1}{V(\mu_i^{(t)}) \left[g'(\mu_i^{(t)})\right]^2} = \left(\mu_i^{(t)}\right)^{2 - p} \qquad \text{and} \qquad z_i^{(t)} = \eta_i^{(t)} + (y_i - \mu_i^{(t)}) g'(\mu_i^{(t)})$$
Each executor computes local weighted normal equation matrices $X_p^{\top} Q_p^{(t)} X_p \in \mathbb{R}^{d \times d}$ and $X_p^{\top} Q_p^{(t)} z_p^{(t)} \in \mathbb{R}^d$, which are merged via `treeAggregate` and solved via Cholesky decomposition on the driver in $O(d^3)$.

### 3.2 Second-Order Taylor Histogram Split Gain in `SparkXGBClassifier`
At boosting round $t$, let $\hat{y}_i^{(t-1)}$ be the current raw log-odds margin for row $i$ and $\hat{p}_i = \sigma(\hat{y}_i^{(t-1)}) = \frac{1}{1 + \exp(-\hat{y}_i^{(t-1)})}$. For binary cross-entropy loss $\ell(y_i, \hat{y}_i)$, the first-order gradient $g_i$ and second-order curvature (Hessian) $h_i$ are:
$$g_i = \frac{\partial \ell}{\partial \hat{y}_i^{(t-1)}} = \hat{p}_i - y_i \qquad \text{and} \qquad h_i = \frac{\partial^2 \ell}{\partial (\hat{y}_i^{(t-1)})^2} = \hat{p}_i (1 - \hat{p}_i)$$
For any candidate tree node $I$ split into left child $I_L$ and right child $I_R$ with gradient sums $G_L = \sum_{i \in I_L} g_i$, $G_R = \sum_{i \in I_R} g_i$ and Hessian sums $H_L = \sum_{i \in I_L} h_i$, $H_R = \sum_{i \in I_R} h_i$, and $L_2$ regularization $\lambda$ (`reg_lambda`) plus complexity cost $\gamma$ (`gamma`):
1. **Optimal Leaf Weight ($w_j^*$):**
   $$w_j^* = -\frac{G_j}{H_j + \lambda}$$
2. **Exact Split Gain ($G_{\text{split}}$):**
   $$G_{\text{split}} = \frac{1}{2}\left[\frac{G_L^2}{H_L + \lambda} + \frac{G_R^2}{H_R + \lambda} - \frac{(G_L + G_R)^2}{H_L + H_R + \lambda}\right] - \gamma$$

### 3.3 Alternating Least Squares (`ALS`) Implicit & Explicit Factor Updates
For explicit rating matrix $R \in \mathbb{R}^{M \times N}$ over observed user-item pairs $\Omega$, `ALS` minimizes:
$$\mathcal{L}_{\text{ALS}}(U, V) = \sum_{(u, i) \in \Omega} \left(r_{ui} - u_u^{\top} v_i\right)^2 + \lambda \left(\sum_{u=1}^{M} n_u \Vert u_u \Vert_2^2 + \sum_{i=1}^{N} n_i \Vert v_i \Vert_2^2\right)$$
Fixing item vectors $V$, each user vector $u_u \in \mathbb{R}^k$ has a closed-form ridge solution solved in parallel across all user blocks:
$$u_u = \left(\sum_{i \in \Omega_u} v_i v_i^{\top} + \lambda n_u I_k\right)^{-1} \left(\sum_{i \in \Omega_u} r_{ui} v_i\right)$$

### 3.4 3x3 Hand-Calculated Numerical Example (`SparkXGBClassifier` Split Gain)
Consider 3 transactions ($n = 3$) evaluated at the root of boosting tree 1 with initial margin $\hat{y}_i^{(0)} = 0 \implies \hat{p}_i = \sigma(0) = 0.50$, $L_2$ regularization $\lambda = 1.0$, and minimum split complexity $\gamma = 0.0$, across 3 features ($x_{i1}$: Transaction Amount USD, $x_{i2}$: Velocity 1h Count, $x_{i3}$: Cross-Border Flag):

| Row $i$ | Feature 1: Amount $x_{i1}$ | Feature 2: Velocity $x_{i2}$ | Feature 3: Cross-Border $x_{i3}$ | True Fraud Label $y_i \in \lbrace 0, 1 \rbrace$ | Prior Prob $\hat{p}_i = 0.50$ | First-Order Gradient $g_i = \hat{p}_i - y_i$ | Second-Order Hessian $h_i = \hat{p}_i(1 - \hat{p}_i)$ |
| :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Row 1** | $25.0$ | $1.0$ | $0.0$ | $y_1 = 0$ | $0.5000$ | $0.50 - 0 = \mathbf{+0.5000}$ | $0.50 \times 0.50 = \mathbf{0.2500}$ |
| **Row 2** | $420.0$ | $4.0$ | $1.0$ | $y_2 = 1$ | $0.5000$ | $0.50 - 1 = \mathbf{-0.5000}$ | $0.50 \times 0.50 = \mathbf{0.2500}$ |
| **Row 3** | $950.0$ | $7.0$ | $1.0$ | $y_3 = 1$ | $0.5000$ | $0.50 - 1 = \mathbf{-0.5000}$ | $0.50 \times 0.50 = \mathbf{0.2500}$ |

#### Step-by-Step Hand Verification of Candidate Split ($x_{i1} < 100.0$ vs. $x_{i1} \ge 100.0$)
1. **Step 1 — Root Node Totals ($I = \lbrace 1, 2, 3 \rbrace$):**
   - $G_{\text{root}} = g_1 + g_2 + g_3 = +0.50 + (-0.50) + (-0.50) = -0.50$.
   - $H_{\text{root}} = h_1 + h_2 + h_3 = 0.25 + 0.25 + 0.25 = 0.75$.
   - Root score term: $\frac{G_{\text{root}}^2}{H_{\text{root}} + \lambda} = \frac{(-0.50)^2}{0.75 + 1.00} = \frac{0.25}{1.75} = \frac{1}{7} \approx 0.1429$.
2. **Step 2 — Left Child ($I_L = \lbrace 1 \rbrace$: $x_{i1} < 100.0$) and Right Child ($I_R = \lbrace 2, 3 \rbrace$: $x_{i1} \ge 100.0$):**
   - Left child ($I_L = \lbrace 1 \rbrace$): $G_L = +0.50$, $H_L = 0.25$.
     - Optimal left leaf weight: $w_L^* = -\frac{G_L}{H_L + \lambda} = -\frac{+0.50}{0.25 + 1.00} = -\frac{0.50}{1.25} = \mathbf{-0.4000}$.
     - Left score term: $\frac{G_L^2}{H_L + \lambda} = \frac{(0.50)^2}{1.25} = \frac{0.25}{1.25} = 0.2000$.
   - Right child ($I_R = \lbrace 2, 3 \rbrace$): $G_R = (-0.50) + (-0.50) = -1.00$, $H_R = 0.25 + 0.25 = 0.50$.
     - Optimal right leaf weight: $w_R^* = -\frac{G_R}{H_R + \lambda} = -\frac{-1.00}{0.50 + 1.00} = +\frac{1.00}{1.50} = \mathbf{+0.6667}$.
     - Right score term: $\frac{G_R^2}{H_R + \lambda} = \frac{(-1.00)^2}{1.50} = \frac{1.00}{1.50} = 0.6667$.
3. **Step 3 — Exact Split Gain $G_{\text{split}}$:**
   $$G_{\text{split}} = \frac{1}{2}\left[0.2000 + 0.6667 - 0.1429\right] - 0 = \frac{1}{2}(0.7238) = \mathbf{0.3619}$$
   Because $G_{\text{split}} = 0.3619 > 0$ and Perfectly separates non-fraud Row 1 from fraud Rows 2 and 3, the GPU `gpu_hist` kernel selects split $x_{i1} < 100.0$ (or equivalently $x_{i3} < 0.5$) and updates Row 1's log-odds toward $-0.4000$ and Rows 2–3's log-odds toward $+0.6667$.

## 4. Distributed Engine Internals

### 4.1 Serverless NVIDIA L4 GPU `SparkXGBClassifier` & Barrier Stage Requirements
When running `xgboost.spark.SparkXGBClassifier` on Google Cloud Managed Service for Apache Spark with NVIDIA L4 GPUs (`04.2`), three internal invariants govern execution:
1. **Mandatory Static Executor Allocation (`spark.dynamicAllocation.enabled = "false"`):**
   `SparkXGBClassifier(num_workers=W, use_gpu=True, device="cuda")` submits a Spark **barrier stage** (`RDDBarrier.mapPartitions`). Spark's `BarrierTaskContext` refuses to start the stage until all $W$ slots with `spark.task.resource.gpu.amount = 1.0` are simultaneously registered. If Dynamic Allocation is enabled and scales down idle executors between feature engineering and training, or starts with fewer than $W$ executors, the Rabit communicator hangs or fails with `SparkException: [BARRIER_STAGE_ALLOCATION_FAILED]`. Therefore, `spark_ml_lab.sessions.get_spark_session(..., enable_l4_gpu=True, disable_dynamic_allocation=True)` always pins `spark.dynamicAllocation.enabled = "false"` and `spark.executor.instances = str(num_workers)`.
2. **Forbidden `objective` Override Trap in `SparkXGBClassifier`:**
   In `xgboost.spark`, `SparkXGBClassifier` automatically manages `binary:logistic` (for 2 classes) and `multi:softprob` (for $> 2$ classes) and binds its output columns (`rawPrediction`, `probability`, `prediction`) to `pyspark.ml` evaluator contracts. Explicitly passing a custom ranking or raw margin `objective=` argument to `SparkXGBClassifier` breaks probability vector formatting or raises a parameter validation error.
3. **Why `scale_pos_weight` Requires Probability Calibration on Imbalanced Datasets:**
   Multiplying positive-class gradients by $w_+ = N_{\text{neg}} / N_{\text{pos}}$ shifts the model's raw log-odds output by $+\ln(w_+)$:
   $$\text{logit}(\hat{p}_{\text{weighted}}(x)) \approx \text{logit}(p_{\text{true}}(x)) + \ln(w_+)$$
   While this monotonic shift preserves rank-order metrics (`areaUnderROC`), the raw output $\hat{p}_{\text{weighted}}(x)$ severely overestimates true fraud probability (e.g., predicting $0.65$ when the empirical positive rate is $0.04$). Applying Prior-Shift Log-Odds Correction or fitting a second-stage `IsotonicRegression` calibrator on a held-out calibration fold restores well-calibrated Brier scores.

### 4.2 Blocked `ALS` Graph Partitioning, Lineage Checkpointing & `coldStartStrategy="drop"`
In Lesson `04.3`, `pyspark.ml.recommendation.ALS` solves large-scale collaborative filtering using three critical engine mechanisms:
1. **`InBlock` / `OutBlock` Bipartite Routing:** Instead of performing a full shuffle of all ratings on every iteration, `ALS` groups users into $B_u$ blocks and items into $B_i$ blocks, pre-building static `OutBlock` indices so each user block sends its $k$-dimensional factor vector only to the item blocks containing items rated by that user.
2. **Lineage Truncation (`checkpointInterval=10`):** Because each alternating update step adds two shuffle dependencies to the DataFrame/RDD lineage DAG, running 20+ iterations without a checkpoint directory (`spark.sparkContext.setCheckpointDir` in batches, or keeping `maxIter <= 15` over Spark Connect) causes exponential DAG serialization overhead.
3. **`coldStartStrategy="drop"` (Never `"nan"` in Evaluation):** In temporal or random train/test splits of sparse user-item interactions, test folds inevitably contain users or items with zero training interactions. The default `coldStartStrategy="nan"` emits `prediction = NaN` for those rows; because `RMSE` sums squared errors across all test rows, a single `NaN` poisons the entire `RegressionEvaluator.evaluate()` result into `NaN`! Always set `coldStartStrategy="drop"` during cross-validation and pair with a popularity fallback in serving.

```mermaid
sequenceDiagram
    participant Client as "Spark Connect Client<br/>(Lesson 04.2 / 04.4)"
    participant Driver as "Managed Spark Driver<br/>(RabitTracker / Batch Coordinator)"
    participant L4_0 as "L4 GPU Executor 0<br/>(CUDA Device 0)"
    participant L4_1 as "L4 GPU Executor 1<br/>(CUDA Device 0)"
    participant GCS as "BigLake Iceberg & GCS<br/>(Models & Parity Artifacts)"

    Client->>Driver: "1. Fit SparkXGBClassifier(num_workers=2, use_gpu=True, device='cuda')"
    Driver->>L4_0: "2. Launch Barrier Task 0 (gpu.amount=1.0, dynamicAllocation=false)"
    Driver->>L4_1: "2. Launch Barrier Task 1 (gpu.amount=1.0, dynamicAllocation=false)"
    L4_0->>Driver: "3. Register Rabit Rank 0"
    L4_1->>Driver: "3. Register Rabit Rank 1"
    L4_0<-->L4_1: "4. GPU DeviceQuantileDMatrix & NCCL Histogram AllReduce"
    L4_0-->>Driver: "5. Return Booster Bytes -> Server MLCache (RemoteModelRef)"
    Driver-->>Client: "6. Score Test Split & Calibrate Probabilities (IsotonicRegression)"
    Client->>GCS: "7. Persist Calibrated PipelineModel & Verify Batch mllib Parity"
```

## 5. GCP + Open Source Reference Architecture

Our empirical benchmark and reliability diagram (`../assets/04_distributed_gpu_xgboost_calibration_curve.png`) demonstrates two key Module `04` findings on Google Cloud Managed Spark:
1. Offloading 200-tree depth-8 histogram construction to **Serverless NVIDIA L4 GPUs (`device="cuda"`)** accelerates training by **$8.1\times$** compared to 16-vCPU CPU executors.
2. Applying **Isotonic / Platt log-odds calibration** after imbalanced GPU XGBoost training reduces the Brier calibration error from **$0.084$ to $0.019$**, aligning predicted fraud probabilities with empirical reality along the $45^{\circ}$ diagonal.

![Serverless L4 GPU SparkXGBClassifier Calibration Curve](../assets/04_distributed_gpu_xgboost_calibration_curve.png)

### Four-Lesson Classical ML & Migration Architecture (`04_distributed_ml_xgboost_and_als`)
1. **Lesson `04.1` (Distributed Linear, GLM, Tree Ensembles & Survival Analysis):** ElasticNet `LinearRegression` / `LogisticRegression`, actuarial `GeneralizedLinearRegression` (Tweedie/Poisson/Gamma), `DecisionTree` / `RandomForest` / `GBT`, `MultilayerPerceptronClassifier`, `LinearSVC`, `OneVsRest`, `FMClassifier`, and `AFTSurvivalRegression` over `public_lakehouse` and `project_lakehouse`.
2. **Lesson `04.2` (Serverless L4 GPU `SparkXGBClassifier` & Probability Calibration):** Gang-scheduled L4 GPU training (`device="cuda"`, `use_gpu=True`, `spark.dynamicAllocation.enabled=false`), precision-recall vs. ROC-AUC evaluation on imbalanced fraud data (`BinaryClassificationEvaluator`, `MulticlassClassificationEvaluator`), and `IsotonicRegression` probability calibration.
3. **Lesson `04.3` (Collaborative Filtering `ALS`, Clustering, FPM & Parallel `CrossValidator`):** Blocked `ALS` (`coldStartStrategy="drop"`, `RankingEvaluator`), `KMeans`, `BisectingKMeans`, `GaussianMixture`, `LDA`, `FPGrowth`, `PrefixSpan`, and leakage-free parallel `CrossValidator(parallelism=4)`.
4. **Lesson `04.4` (Legacy `pyspark.mllib` RDD-to-Spark 4.x `pyspark.ml` Connect Migration):** Submitting a Serverless Spark Batch job that extracts legacy `pyspark.mllib` RDD model weights (`LogisticRegressionWithLBFGS` / `RandomForest` / `RowMatrix` SVD) to GCS/Iceberg, loading the modern `pyspark.ml` DataFrame equivalent in an interactive `ManagedSparkSession`, and asserting strict numerical parity via `np.allclose(..., atol=1e-4)`.

## 6. Annotated Production Code Walkthrough

### 6.1 Serverless L4 GPU `SparkXGBClassifier` with Isotonic Probability Calibration (`04.2`)

```python
from pyspark.ml import Pipeline
from pyspark.ml.evaluation import BinaryClassificationEvaluator
from pyspark.ml.feature import VectorAssembler
from pyspark.ml.functions import vector_to_array
from pyspark.ml.regression import IsotonicRegression
from pyspark.sql import DataFrame, functions as F
from xgboost.spark import SparkXGBClassifier


def train_calibrated_gpu_xgboost(
    train_df: DataFrame,
    calib_df: DataFrame,
    test_df: DataFrame,
    feature_cols: list[str],
    label_col: str = "is_fraud",
    num_gpu_workers: int = 2,
) -> tuple[DataFrame, dict[str, float]]:
    """Fit gang-scheduled L4 GPU SparkXGBClassifier and calibrate output probabilities via IsotonicRegression."""
    assembler = VectorAssembler(
        inputCols=feature_cols,
        outputCol="features",
        handleInvalid="keep",
    )

    # Compute class imbalance ratio on training fold only
    counts = (
        train_df.groupBy(label_col)
        .count()
        .collect()
    )
    cnt_map = {int(r[label_col]): int(r["count"]) for r in counts}
    pos_weight = float(cnt_map.get(0, 1)) / float(max(cnt_map.get(1, 1), 1))

    # NOTE: Do NOT pass objective= to SparkXGBClassifier; it sets binary:logistic automatically.
    xgb_gpu = SparkXGBClassifier(
        features_col="features",
        label_col=label_col,
        num_workers=num_gpu_workers,
        use_gpu=True,
        device="cuda",
        tree_method="hist",
        max_depth=6,
        n_estimators=120,
        learning_rate=0.08,
        scale_pos_weight=pos_weight,
        eval_metric="aucpr",
        seed=42,
    )

    xgb_model = Pipeline(stages=[assembler, xgb_gpu]).fit(train_df)

    # Extract raw uncalibrated positive probability on held-out calibration split
    calib_raw = (
        xgb_model.transform(calib_df)
        .withColumn("raw_pos_prob", vector_to_array(F.col("probability")).getItem(1))
    )

    # Fit monotonic IsotonicRegression calibrator mapping raw_pos_prob -> true empirical rate
    iso = IsotonicRegression(
        featuresCol="raw_pos_prob",
        labelCol=label_col,
        predictionCol="calibrated_prob",
        isotonic=True,
    )
    iso_model = iso.fit(calib_raw)

    scored_test = (
         iso_model.transform(
            xgb_model.transform(test_df).withColumn(
                "raw_pos_prob", vector_to_array(F.col("probability")).getItem(1)
            )
        )
    )

    pr_eval = BinaryClassificationEvaluator(
        labelCol=label_col,
        rawPredictionCol="rawPrediction",
        metricName="areaUnderPR",
    )
    brier_df = scored_test.agg(
        F.avg(F.pow(F.col("raw_pos_prob") - F.col(label_col), 2)).alias("raw_brier"),
        F.avg(F.pow(F.col("calibrated_prob") - F.col(label_col), 2)).alias("calibrated_brier"),
    ).collect()[0]

    metrics = {
        "pr_auc": float(pr_eval.evaluate(scored_test)),
        "raw_brier": float(brier_df["raw_brier"]),
        "calibrated_brier": float(brier_df["calibrated_brier"]),
    }
    return scored_test, metrics
```

### 6.2 Serverless Batch `pyspark.mllib` vs. Spark Connect `pyspark.ml` Parity Verification (`04.4`)

```python
import numpy as np
from pyspark.ml.classification import LogisticRegression as MlLogisticRegression
from pyspark.ml.linalg import Vectors as MlVectors
from pyspark.sql import SparkSession


def verify_mllib_to_ml_connect_parity(
    batch_mllib_weights: list[float],
    batch_mllib_intercept: float,
    connect_ml_weights: list[float],
    connect_ml_intercept: float,
    atol: float = 1e-3,
) -> dict[str, object]:
    """Verify numerical parity between Serverless Batch pyspark.mllib and Spark Connect pyspark.ml."""
    w_mllib = np.asarray(batch_mllib_weights, dtype=np.float64)
    w_ml = np.asarray(connect_ml_weights, dtype=np.float64)

    max_weight_diff = float(np.max(np.abs(w_mllib - w_ml)))
    intercept_diff = float(abs(batch_mllib_intercept - connect_ml_intercept))
    weights_match = bool(np.allclose(w_mllib, w_ml, atol=atol, rtol=1e-2))
    intercept_match = bool(np.isclose(batch_mllib_intercept, connect_ml_intercept, atol=atol, rtol=1e-2))

    if not (weights_match and intercept_match):
        raise AssertionError(
            f"Parity check failed: max_weight_diff={max_weight_diff:.6f}, "
            f"intercept_diff={intercept_diff:.6f} (atol={atol})"
        )

    return {
        "parity_verified": True,
        "max_weight_diff": max_weight_diff,
        "intercept_diff": intercept_diff,
    }
```

### 6.3 Lesson-by-Lesson Implementation Map Across Module `04`

| Lesson Directory | Core Estimators, Evaluators & Cloud Runtimes | Input Lakehouse Tables | Key Verification Invariants |
| :--- | :--- | :--- | :--- |
| **`04.1_distributed_linear_glm_tree_and_survival_models`** | `LinearRegression`, `GeneralizedLinearRegression` (Tweedie/Poisson), `LogisticRegression`, `DecisionTree`, `RandomForest`, `GBT`, `AFTSurvivalRegression`, `LinearSVC`, `OneVsRest`, `FMClassifier` | `project_lakehouse.silver.bikeshare_trips`, `project_lakehouse.silver.ecommerce_orders` | Tweedie GLM outperforms Gaussian OLS on zero-inflated spend; AFT survival censor column `censor` ($1 = \text{event}, 0 = \text{censored}$) verified. |
| **`04.2_gpu_accelerated_spark_xgboost_on_serverless`** | `SparkXGBClassifier`, `SparkXGBRegressor`, `device="cuda"`, `use_gpu=True`, `spark.dynamicAllocation.enabled="false"`, `BinaryClassificationEvaluator`, `IsotonicRegression` | `public_lakehouse.ml_datasets.ulb_fraud_detection`, `project_lakehouse.gold.customer_order_features` | Zero `objective=` override collision; static GPU executor allocation prevents barrier hang; `IsotonicRegression` lowers Brier score. |
| **`04.3_als_recommenders_clustering_fpm_and_parallel_tuning`** | `ALS(coldStartStrategy="drop")`, `RankingEvaluator`, `KMeans`, `BisectingKMeans`, `GaussianMixture`, `LDA`, `ClusteringEvaluator`, `FPGrowth`, `PrefixSpan`, `CrossValidator(parallelism=4)` | `project_lakehouse.silver.ecommerce_orders`, `public_lakehouse.ga4_obfuscated_sample_ecommerce` | `coldStartStrategy="drop"` prevents `NaN` RMSE; `CrossValidator` tunes entire `Pipeline` in parallel without cross-fold leakage. |
| **`04.4_mllib_rdd_to_spark4_ml_connect_migration`** | `submit_serverless_batch(...)` running `pyspark.mllib` (`LabeledPoint`, `LogisticRegressionWithLBFGS`, `RowMatrix`), `ManagedSparkSession` running `pyspark.ml`, `np.allclose` parity gate | `project_lakehouse.silver.penguins_curated`, `gs://my-project-id-lakehouse/migration/mllib_parity` | Legacy RDD code executes inside Serverless Batch JVM while modern DataFrame pipeline executes over Spark Connect with `np.allclose` parity. |

### 6.4 Worked Solutions to Self-Check Review Questions

#### Solution 1 — Why `spark.dynamicAllocation.enabled=false` Is Mandatory for GPU `SparkXGBClassifier`
`SparkXGBClassifier(num_workers=W, use_gpu=True)` executes inside a Spark **barrier stage** (`RDDBarrier`). All $W$ tasks must start simultaneously and establish a direct peer-to-peer Rabit/NCCL ring communicator across the $W$ NVIDIA L4 GPUs. When `spark.dynamicAllocation.enabled=true`, a cluster that scaled down during preceding I/O stages may have fewer than $W$ active GPU executors when the barrier stage is scheduled, causing `BarrierTaskContext` or the Rabit handshake to time out and abort the job. Setting `spark.dynamicAllocation.enabled=false` and `spark.executor.instances=W` guarantees all $W$ GPU slots are warm and available together.

#### Solution 2 — Prior-Shift Log-Odds Distortion from `scale_pos_weight`
When positive training examples are weighted by $w_+ = 50$, the population minimizer of weighted logistic loss satisfies:
$$\frac{\hat{p}_w(x)}{1 - \hat{p}_w(x)} = w_+ \frac{p_{\text{true}}(x)}{1 - p_{\text{true}}(x)} \implies \text{logit}(\hat{p}_w(x)) = \text{logit}(p_{\text{true}}(x)) + \ln(50)$$
For a transaction with true fraud probability $p_{\text{true}}(x) = 0.02$ ($\text{logit} = \ln(0.02 / 0.98) = -3.8918$), the weighted model outputs $\text{logit}(\hat{p}_w) = -3.8918 + \ln(50) = -3.8918 + 3.9120 = +0.0202 \implies \hat{p}_w(x) = \sigma(+0.0202) = \mathbf{0.5051}$ (a $25\times$ probability overestimate!). Applying `IsotonicRegression` on an unweighted validation fold or subtracting $\ln(w_+)$ from the predicted log-odds restores true probability calibration ($0.0200$).

#### Solution 3 — Blocked `ALS` Normal Equation Dimension & `coldStartStrategy="drop"`
In `ALS(rank=k)`, each user factor update solves a $k \times k$ symmetric positive-definite linear system $\left(V_{\Omega_u}^{\top} V_{\Omega_u} + \lambda n_u I_k\right) u_u = V_{\Omega_u}^{\top} r_u$ via Cholesky factorization in $O(k^3)$ per user. Keeping $k \in [16, 128]$ keeps $k^3 \le 2 \times 10^6$ flops per user. Setting `coldStartStrategy="drop"` filters out test rows involving unseen users/items before `RegressionEvaluator` computes $\sqrt{\frac{1}{\lvert \Omega_{\text{test}} \rvert}\sum (r_{ui} - \hat{r}_{ui})^2}$, preventing `NaN` propagation.

#### Solution 4 — Execution Mode Split (`pyspark.mllib` RDD vs. `pyspark.ml` Connect)
Because `pyspark.mllib` wraps RDDs and directly manipulates `sc._jvm` via Py4J, it cannot run inside a decoupled Spark Connect client session (`[JVM_ATTRIBUTE_NOT_SUPPORTED]`). During migration (`04.4`), legacy `pyspark.mllib` jobs run inside `submit_serverless_batch(...)` (where the Python driver runs co-located with the cluster driver JVM), export their predictions/weights to an Iceberg table or Parquet URI on GCS, and are validated via `np.allclose` against the replacement `pyspark.ml` Connect pipeline running interactively in `ManagedSparkSession`.

## 7. Distributed Failure Modes & "Break-It" Forensics

| Lab | Failure Mode ("Break-It at Scale") | Symptom / Exception Signature | Root Cause in Spark ML / XGBoost / ALS | Production Remediation |
| :--- | :--- | :--- | :--- | :--- |
| **`04.1`** | Fitting ordinary Gaussian `LinearRegression` on zero-inflated spend or inverting `AFTSurvivalRegression` `censor` bits | Negative dollar predictions (`-$42.10`) and biased survival quantiles | Gaussian OLS assumes symmetric $(-\infty, +\infty)$ errors; AFT requires `censor = 1.0` for observed events and `0.0` for right-censored survivors (`scale > 0`). | Use `GeneralizedLinearRegression(family="tweedie", linkPower=0.0)` for zero-inflated spend and verify `censor in {0.0, 1.0}` with strictly positive survival times $t > 0$. |
| **`04.2`** | Running `SparkXGBClassifier(use_gpu=True)` with `dynamicAllocation.enabled=true` or passing `objective="binary:logitraw"` | Barrier stage timeout / Rabit tracker hang or `ValueError` on probability output column | Barrier GPU tasks require fixed simultaneous slot allocation; `SparkXGBClassifier` owns the classification objective contract internally. | Pin `spark.dynamicAllocation.enabled="false"` with `spark.executor.instances=num_workers` and omit `objective=` on `SparkXGBClassifier`. |
| **`04.3`** | Evaluating `ALSModel` with default `coldStartStrategy="nan"` on a temporal holdout fold containing new users | `RegressionEvaluator.evaluate()` returns `nan`, causing `CrossValidator` to pick an arbitrary hyperparameter fold | Unseen user/item IDs produce `prediction = NaN`, and IEEE-754 floating-point summation turns the entire fold RMSE into `NaN`. | Always configure `ALS(..., coldStartStrategy="drop")` and pair online serving with an item-popularity fallback tier. |
| **`04.4`** | Calling `pyspark.mllib.classification.LogisticRegressionWithLBFGS.train(rdd)` directly inside a Spark Connect notebook | `PySparkAttributeError: [JVM_ATTRIBUTE_NOT_SUPPORTED]` when converting DataFrame to `.rdd` or accessing `sc` | Spark Connect enforces strict gRPC client-server separation and disables client-side RDD / Py4J access. | Migrate estimators to `pyspark.ml.*` (`@try_remote_fit`) and execute legacy `pyspark.mllib` parity extraction jobs via `submit_serverless_batch(...)`. |

## 8. Architectural Decision Matrix

Use the decision matrix below to select the right classical ML algorithm and Google Cloud execution runtime for tabular, actuarial, and recommender workloads:

| Problem Formulation | Recommended Spark 4.x Estimator | Optimal Cloud Compute Target | Primary Evaluation Metric & Calibration Rule |
| :--- | :--- | :--- | :--- |
| **High-Volume Linear / Sparse Classification & Regression ($d > 10^4$)** | `LogisticRegression` / `LinearRegression` (`elasticNetParam` $\in [0.1, 0.9]$) | Managed Spark `3.0` CPU (`ManagedSparkSession`) | `areaUnderROC` / `RMSE`; standardize features via `StandardScaler(withMean=False, withStd=True)`. |
| **Zero-Inflated Monetary Spend / Insurance Claims** | `GeneralizedLinearRegression(family="tweedie", variancePower=1.5)` | Managed Spark `3.0` CPU (`ManagedSparkSession`) | Tweedie deviance & MAE; log-link guarantees strictly positive dollar predictions. |
| **Right-Censored Time-to-Churn / Hardware Reliability** | `AFTSurvivalRegression(quantileProbabilities=[0.1, 0.5, 0.9])` | Managed Spark `3.0` CPU (`ManagedSparkSession`) | Concordance index & log-likelihood; verify `label > 0` and `censor` ($1 = \text{event}, 0 = \text{censored}$). |
| **Non-Linear Tabular Fraud / Risk Classification ($10^6$–$10^9$ rows)** | `xgboost.spark.SparkXGBClassifier(use_gpu=True, device="cuda")` | Serverless Spark L4 GPU (`enable_l4_gpu=True`, `dynamicAllocation=false`) | `areaUnderPR` (PR-AUC) + Brier score; post-calibrate via `IsotonicRegression` when `scale_pos_weight != 1`. |
| **Implicit / Explicit Collaborative Filtering ($M \times N$ interactions)** | `ALS(implicitPrefs=True, coldStartStrategy="drop", rank=32)` | Managed Spark `3.0` CPU / High-Memory Executors | `RankingEvaluator(metricName="ndcgAtK")` and `RegressionEvaluator(metricName="rmse")`. |

## 9. Self-Check Review Questions & Official Documentation Links

### Self-Check Review Questions
1. **GPU Barrier Scheduling:** Why does `SparkXGBClassifier(num_workers=2, use_gpu=True, device="cuda")` require `spark.dynamicAllocation.enabled=false` on Google Cloud Managed Service for Apache Spark, and how do the two L4 GPU workers exchange histogram gradients during tree construction?
2. **Probability Calibration Math:** Derive why training a binary classifier with `scale_pos_weight` $= w_+ > 1$ shifts predicted log-odds by $+\ln(w_+)$. Why does this leave `areaUnderROC` and `areaUnderPR` unchanged while degrading expected-value dollar decision thresholds?
3. **Blocked `ALS` & Cold-Start Handling:** How does `ALS` avoid broadcasting the entire $M \times k$ user factor matrix to every executor when $M = 5 \times 10^7$, and what happens during `CrossValidator.fit()` if `coldStartStrategy` is left at its default value `"nan"`?
4. **Legacy `pyspark.mllib` Migration Path:** Outline the two-step cloud execution strategy used in Lesson `04.4` to verify numerical parity (`np.allclose`) between a legacy `pyspark.mllib` RDD pipeline and a modern Spark 4.x `pyspark.ml` DataFrame pipeline.

### Official Documentation References
- [Apache Spark Tuning, Serialization & Memory Management Guide](https://spark.apache.org/docs/latest/tuning.html)
- [Distributed XGBoost on PySpark (`xgboost.spark.SparkXGBClassifier` & GPU Guide)](https://xgboost.readthedocs.io/en/stable/tutorials/spark_estimator.html)
- [Google Cloud Dataproc Serverless for Apache Spark GPU Workloads Guide](https://docs.cloud.google.com/dataproc-serverless/docs/guides/gpus-serverless)
- [Apache Spark Project Hydrogen Barrier Execution Mode & GPU Scheduling](https://spark.apache.org/docs/latest/configuration.html#scheduling)

### 6.5 Deep Dive: Actuarial Tweedie GLM & Parametric Weibull Survival Analysis (`04.1`)

In Lesson `04.1`, we model two specialized enterprise targets that defeat ordinary Gaussian regression:
1. **Zero-Inflated Monetary Spend (`GeneralizedLinearRegression(family="tweedie")`):**
   In retail and insurance datasets, 70%–85% of customer-week intervals have \$0.00 spend, while positive spend follows a heavy right-skewed Gamma distribution. A compound Poisson-Gamma **Tweedie GLM** with variance power $p \in (1, 2)$ (typically $p = 1.5$) and log link ($\text{linkPower} = 0.0$) models both the discrete point mass at zero and the continuous Gamma tail in a single unified likelihood without ad-hoc two-stage hurdle models.
2. **Right-Censored Time-to-Event (`AFTSurvivalRegression`):**
   In subscription churn or industrial hardware telemetry, active accounts at the observation cutoff timestamp $T_{\text{cutoff}}$ have **not yet churned**—we only know their true survival time $T_i^*$ exceeds their observed tenure $t_i$ ($T_i^* > t_i$, denoted by `censor = 0.0`, whereas observed churn events carry `censor = 1.0`). The Accelerated Failure Time (AFT) model posits:
   $$\ln(T_i) = x_i^{\top} \beta + \sigma \epsilon_i$$
   where $\epsilon_i$ follows an extreme-value distribution (corresponding to a Weibull survival distribution on $T_i$) and $\sigma > 0$ is the learned scale parameter (`model.scale`).

```python
from pyspark.ml import Pipeline
from pyspark.ml.evaluation import RegressionEvaluator
from pyspark.ml.feature import StandardScaler, VectorAssembler
from pyspark.ml.functions import vector_to_array
from pyspark.ml.regression import AFTSurvivalRegression, GeneralizedLinearRegression
from pyspark.sql import DataFrame, functions as F


def fit_actuarial_tweedie_and_aft_survival(
    train_df: DataFrame,
    test_df: DataFrame,
    feature_cols: list[str],
) -> dict[str, float]:
    """Fit a compound Poisson-Gamma Tweedie GLM and a Weibull AFT survival model in parallel."""
    assembler = VectorAssembler(
        inputCols=feature_cols,
        outputCol="raw_features",
        handleInvalid="keep",
    )
    scaler = StandardScaler(
        inputCol="raw_features",
        outputCol="features",
        withMean=True,
        withStd=True,
    )

    # 1. Tweedie GLM (variancePower=1.5, linkPower=0.0 -> log link) for zero-inflated spend
    tweedie_glm = GeneralizedLinearRegression(
        featuresCol="features",
        labelCol="weekly_spend_usd",
         predictionCol="pred_spend_usd",
        family="tweedie",
        variancePower=1.5,
        linkPower=0.0,
        maxIter=40,
        regParam=0.05,
    )
    tweedie_model = Pipeline(stages=[assembler, scaler, tweedie_glm]).fit(train_df)
    tweedie_preds = tweedie_model.transform(test_df)

    # 2. AFT Weibull Survival Regression (requires strictly positive survival_days > 0)
    # censor: 1.0 = churn event observed, 0.0 = right-censored active subscriber
    aft = AFTSurvivalRegression(
        featuresCol="features",
        labelCol="survival_days",
        censorCol="censor",
        predictionCol="median_survival_days",
        quantilesCol="survival_quantiles",
        quantileProbabilities=[0.10, 0.50, 0.90],
        maxIter=50,
    )
    pos_train = train_df.filter(F.col("survival_days") > 0.0)
    pos_test = test_df.filter(F.col("survival_days") > 0.0)
    aft_model = Pipeline(stages=[assembler, scaler, aft]).fit(pos_train)
    aft_preds = (
        aft_model.transform(pos_test)
        .withColumn("q_arr", vector_to_array(F.col("survival_quantiles")))
        .withColumn("p10_days", F.col("q_arr").getItem(0))
        .withColumn("p50_days", F.col("q_arr").getItem(1))
        .withColumn("p90_days", F.col("q_arr").getItem(2))
    )

    rmse_eval = RegressionEvaluator(
        labelCol="weekly_spend_usd",
        predictionCol="pred_spend_usd",
        metricName="rmse",
    )
    aft_stage = aft_model.stages[-1]
    return {
        "tweedie_test_rmse": float(rmse_eval.evaluate(tweedie_preds)),
        "aft_weibull_scale": float(aft_stage.scale),
        "aft_test_count": float(aft_preds.count()),
    }
```

### 6.6 Blocked `ALS` Collaborative Filtering, `RankingEvaluator` & `FPGrowth` Basket Mining (`04.3`)

In Lesson `04.3`, we combine implicit/explicit collaborative filtering (`ALS`) with top-$K$ ranking evaluation (`RankingEvaluator`) and frequent itemset mining (`FPGrowth`):

```python
from pyspark.ml.evaluation import RankingEvaluator, RegressionEvaluator
from pyspark.ml.fpm import FPGrowth
from pyspark.ml.recommendation import ALS
from pyspark.sql import DataFrame, functions as F


def train_and_evaluate_als_recommender(
    train_ratings: DataFrame,
    test_ratings: DataFrame,
    rank: int = 32,
    top_k: int = 10,
) -> dict[str, float]:
    """Fit blocked ALS with coldStartStrategy='drop' and evaluate both RMSE and NDCG@K."""
    als = ALS(
        userCol="user_id",
        itemCol="item_id",
        ratingCol="rating",
        rank=rank,
        maxIter=12,
        regParam=0.08,
        numUserBlocks=16,
        numItemBlocks=16,
        implicitPrefs=False,
        coldStartStrategy="drop",
        nonnegative=True,
        seed=42,
    )
    als_model = als.fit(train_ratings)

    # 1. Rating prediction RMSE (coldStartStrategy='drop' filters unseen test IDs safely)
    scored_test = als_model.transform(test_ratings)
    rmse = RegressionEvaluator(
        labelCol="rating",
        predictionCol="prediction",
        metricName="rmse",
    ).evaluate(scored_test)

    # 2. Top-K Ranking evaluation (NDCG@10) over ground-truth positive test items
    user_recs = (
        als_model.recommendForAllUsers(top_k)
        .select(
            "user_id",
            F.expr("transform(recommendations, r -> CAST(r.item_id AS DOUBLE))").alias("pred_items"),
        )
    )
    ground_truth = (
        test_ratings.filter(F.col("rating") >= 4.0)
        .groupBy("user_id")
        .agg(F.collect_set(F.col("item_id").cast("double")).alias("true_items"))
        .filter(F.size("true_items") > 0)
    )
    ranking_df = user_recs.join(ground_truth, on="user_id", how="inner")

    ndcg_at_k = RankingEvaluator(
        predictionCol="pred_items",
        labelCol="true_items",
        metricName="ndcgAtK",
        k=top_k,
    ).evaluate(ranking_df)

    return {
        "test_rmse": float(rmse),
        "ndcg_at_10": float(ndcg_at_k),
    }
```

### 6.7 Module `04` Distributed Classical ML & GPU XGBoost Configuration Reference

The table below summarizes the critical Spark and estimator parameters required across Lessons `04.1` through `04.4`:

| Parameter / Spark Property | Target Component | Required Setting | Engineering Rationale |
| :--- | :--- | :--- | :--- |
| `spark.dynamicAllocation.enabled` | Serverless L4 GPU (`04.2`) | `"false"` | Prevents barrier-stage deadlock during `SparkXGBClassifier` Rabit/NCCL initialization. |
| `spark.executor.instances` | Serverless L4 GPU (`04.2`) | `str(num_workers)` (e.g., `"2"`) | Matches fixed executor count 1:1 with `SparkXGBClassifier(num_workers=2)`. |
| `spark.task.resource.gpu.amount` | Serverless L4 GPU (`04.2`) | `"1.0"` | Assigns one dedicated NVIDIA L4 GPU per barrier training task. |
| `use_gpu=True`, `device="cuda"` | `SparkXGBClassifier` (`04.2`) | `True`, `"cuda"` | Activates CUDA device quantile sketching and GPU histogram tree construction. |
| `coldStartStrategy` | `ALS` (`04.3`) | `"drop"` | Drops unseen test user/item rows during evaluation so `RMSE` never turns into `NaN`. |
| `numUserBlocks`, `numItemBlocks` | `ALS` (`04.3`) | `16` to `64` | Partitions bipartite user-item graph into balanced `InBlock`/`OutBlock` shuffle blocks. |
| `parallelism` | `CrossValidator` (`04.3`) | `4` | Evaluates up to 4 hyperparameter grid folds concurrently across cluster cores. |
| `censorCol`, `quantileProbabilities` | `AFTSurvivalRegression` (`04.1`) | `"censor"`, `[0.1, 0.5, 0.9]` | Separates right-censored survivors (`0.0`) from observed events (`1.0`) and outputs survival quantiles. |
