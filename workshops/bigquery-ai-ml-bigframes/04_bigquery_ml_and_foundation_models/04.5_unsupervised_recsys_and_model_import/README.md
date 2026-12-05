# Lesson 04.5: Unsupervised Learning, Recommender Systems & External Model Import (`ONNX`, `TensorFlow`, `TFLite`, `XGBoost`)

> **Module:** [`04_bigquery_ml_and_foundation_models`](../README.md) | **Vertical:** Digital Media Recommendations & FinTech Cohort Segmentation (`media_user_ratings`, `fintech_credit_applications`, Multimodal Object Tables) | **Launch Stage:** GA | **Billing Guardrail:** `maximum_bytes_billed >= 50 MiB` (`52,428,800` B)

**Navigation:** [← Lesson 04.4](../04.4_xai_key_drivers_contribution_and_causal_effect/README.md) · [Module 04 Overview](../README.md) · [Lecture 04](../../lectures/04_bigquery_ml_and_tabfm_foundation_models.md) · [ADR 04](../../architectures/04_bqml_transform_and_tabfm_adr.md) · [Cheatsheet 04](../../cheatsheets/04_bqml_tabfm_and_timesfm3_decision_guide.md)

## 💡 Why This Matters

Not every enterprise ML workload has ground-truth labels—and not every production model was trained in SQL. Digital media platforms need personalized watch-next feeds from sparse user-item matrices, credit teams need unsupervised borrower segmentation and tabular anomaly scoring before fraud labels arrive, and ML engineering teams already maintain PyTorch, Scikit-Learn, TensorFlow, TFLite, and XGBoost artifacts on Cloud Storage that must score millions of BigQuery rows without egressing data.

BigQuery ML unifies all three workflows directly inside warehouse slots: unsupervised discovery (`KMEANS`, `PCA`, `AUTOENCODER`), collaborative filtering (`MATRIX_FACTORIZATION` for both explicit ratings and implicit watch counts via `ML.RECOMMEND`), and zero-egress external model import (`ONNX`, `TENSORFLOW`, `TENSORFLOW_LITE`, and `XGBOOST`, including image classification and custom embedding generation over BigLake Object Tables).

## 🎯 Learning Objectives

By completing Lesson `04.5`, you will be able to:

1. Segment FinTech and media cohorts using `KMEANS` (`KMEANS++`, `ML.CENTROIDS`, Davies-Bouldin Index, `ML.DISTANCE`) and compress correlated numeric features via `PCA` (`ML.PRINCIPAL_COMPONENT_INFO`, `ML.PRINCIPAL_COMPONENTS`).
2. Score tabular anomalies without labels using `AUTOENCODER` (`hidden_units` bottleneck + `ML.RECONSTRUCTION_LOSS`).
3. Build both **explicit** (`feedback_type = 'EXPLICIT'`) and **implicit** (`feedback_type = 'IMPLICIT'`, `wals_alpha`) collaborative filtering recommenders over `media_user_ratings` using `MATRIX_FACTORIZATION` and `ML.RECOMMEND`.
4. Import externally trained `ONNX` (PyTorch / Scikit-Learn), `TensorFlow`, `TFLite`, and `XGBoost` models from Cloud Storage into BigQuery for batch `ML.PREDICT`, Object Table image inference (ResNet / MobileNet), and custom `ML.GENERATE_EMBEDDING` pipelines.

## 🧠 Intuition First

### Cluster Separation (`KMEANS`) & Bottleneck Reconstruction (`PCA` / `AUTOENCODER`)

- **What it does:** `KMEANS` partitions rows into $K$ Voronoi cells minimizing within-cluster squared distance to centroids $\boldsymbol{\mu}_k$ (audited via the Davies-Bouldin Index, where lower means tighter, better-separated clusters). `PCA` projects standardized features onto orthogonal principal axes maximizing captured variance, while `AUTOENCODER` learns a non-linear low-dimensional bottleneck and flags anomalous applicants whose reconstruction MSE spikes.
- **Why you care:** Unsupervised models uncover customer segments and novel fraud patterns long before labeled chargebacks settle.
- **Knob to turn:** Always set `standardize_features = TRUE` in `KMEANS` and `scale_features = TRUE` in `PCA` so large-magnitude columns (`annual_income_usd`) never drown out bounded ratios (`debt_to_income`), and inspect `ML.RECONSTRUCTION_LOSS` quantiles to calibrate anomaly thresholds.
- **Operational Formula:**
  $$J_{\text{KMeans}} = \sum_{k=1}^{K} \sum_{\mathbf{x}_i \in C_k} \Vert\mathbf{x}_i - \boldsymbol{\mu}_k\Vert_2^2, \qquad \text{Loss}_{\text{AE}}(\mathbf{x}) = \frac{1}{d} \Vert\mathbf{x} - \hat{\mathbf{x}}\Vert_2^2$$
- **Python Intuition:**
  ```python
  import numpy as np

  x_orig = np.array([0.45, 0.80, 0.20, 0.90])
  x_reconstructed = np.array([0.44, 0.77, 0.21, 0.35])  # Large residual on feature 4
  recon_mse = float(np.mean((x_orig - x_reconstructed) ** 2))
  ```

### Explicit vs. Implicit Collaborative Filtering (`MATRIX_FACTORIZATION` & `ML.RECOMMEND`)

- **What it does:** Factorizes a sparse user-item interaction matrix $R \in \mathbb{R}^{U \times I}$ into low-rank latent user factors $P \in \mathbb{R}^{U \times f}$ and item factors $Q \in \mathbb{R}^{I \times f}$ via Weighted Alternating Least Squares (WALS) so $\hat{r}_{ui} = \mathbf{p}_u^\top \mathbf{q}_i$ ranks unseen media items for every user.
- **Why you care:** Streaming media platforms have far more implicit signals (`watch_minutes`, clicks, skips) than explicit 5-star ratings. Running default `'EXPLICIT'` factorization on implicit watch counts treats unobserved titles as missing instead of low-confidence negatives, collapsing recommendation quality.
- **Knob to turn:** Choose `feedback_type = 'EXPLICIT'` for bounded star ratings (`media_user_ratings.rating`) and `feedback_type = 'IMPLICIT'` with `wals_alpha` (`10.0`–`40.0`) for watch-time or click telemetry (`media_user_ratings.watch_minutes`).
- **Operational Formula:**
  $$\hat{r}_{ui} = \mathbf{p}_u^\top \mathbf{q}_i + b_u + b_i + \mu, \qquad c_{ui} = 1 + \alpha \cdot w_{ui}$$
- **Python Intuition:**
  ```python
  import numpy as np

  user_vec = np.array([0.8, -0.2, 0.5])
  item_matrix = np.array([[0.9, -0.1, 0.4], [-0.5, 0.8, 0.1]])  # 2 candidate titles
  predicted_scores = item_matrix @ user_vec  # Rank highest dot-product first
  ```
- **Go deeper:** [Math for AI Concept Index](../../../../learning/00-math-for-ai/concept_index.md) · [Unsupervised Learning Overview (`03`)](../../../../learning/03-unsupervised-learning/README.md) · [K-Means from Scratch (`03/01`)](../../../../learning/03-unsupervised-learning/01_kmeans_from_scratch.ipynb) · [Dimensionality Reduction: PCA (`03/03`)](../../../../learning/03-unsupervised-learning/03_dimensionality_reduction_pca_tsne_umap.ipynb) · [Anomaly & Novelty Detection (`03/04`)](../../../../learning/03-unsupervised-learning/04_anomaly_and_novelty_detection.ipynb) · [Scale on GCP BigQuery ML Unsupervised (`03/07`)](../../../../learning/03-unsupervised-learning/07_scale_on_gcp_bigquery_ml_unsupervised.ipynb)

### External Model Import Matrix (`ONNX`, `TensorFlow`, `TFLite`, `XGBoost`)

| Imported Format (`model_type`) | Upstream Training Frameworks | Cloud Storage Artifact (`model_path`) | Primary BigQuery Scoring Pattern |
| :--- | :--- | :--- | :--- |
| **`ONNX`** | PyTorch (`torch.onnx.export`), Scikit-Learn (`skl2onnx`) | `gs://<bucket>/models/model.onnx` | Tabular `ML.PREDICT` and custom `ML.GENERATE_EMBEDDING` |
| **`TENSORFLOW`** | TensorFlow / Keras SavedModel (ResNet, MobileNet, custom) | `gs://<bucket>/models/tf_saved_model/*` | Tabular `ML.PREDICT`, Object Table image inference, custom embeddings |
| **`TENSORFLOW_LITE`** | Compact quantized TFLite graphs | `gs://<bucket>/models/model.tflite` | Low-memory batch `ML.PREDICT` inside BigQuery slots |
| **`XGBOOST`** | Native Python / Spark `xgboost.Booster` (`model.bst` / `.json`) | `gs://<bucket>/models/xgb_booster/*` | Zero-egress scoring of custom Python/Spark XGBoost boosters |

## 🏗️ Architecture & Unsupervised / Import Flow

```mermaid
flowchart TB
    Tab["Structured Tables: fintech_credit_applications and media_user_ratings"]
    Obj["GCS Artifacts and Object Tables: ONNX, SavedModel, TFLite, XGBoost, Images"]
    Unsup["Unsupervised BQML: KMEANS, PCA, AUTOENCODER ML.RECONSTRUCTION_LOSS"]
    Rec["Collaborative Filtering: MATRIX_FACTORIZATION Explicit and Implicit -> ML.RECOMMEND"]
    Imp["Imported Models: CREATE MODEL ONNX, TENSORFLOW, TENSORFLOW_LITE, XGBOOST"]
    Out["Warehouse Outputs: Segments, Anomaly Alerts, Top-N Recs, Batch Predictions"]

    Tab --> Unsup --> Out
    Tab --> Rec --> Out
    Obj --> Imp --> Out
```

### Annotated Reference SQL: External Model Import & Object Table Vision Inference

```sql
-- 1. Import a Scikit-Learn or PyTorch ONNX artifact from Cloud Storage
CREATE OR REPLACE MODEL `${PROJECT_ID}.${BQ_DATASET}.demo_imported_onnx`
OPTIONS (
  model_type = 'ONNX',
  model_path = 'gs://${GCS_BUCKET}/models/credit_pipeline.onnx'
);

-- 2. Import a TensorFlow SavedModel (e.g., ResNet / MobileNet) for Object Table image scoring
CREATE OR REPLACE MODEL `${PROJECT_ID}.${BQ_DATASET}.demo_imported_resnet`
OPTIONS (
  model_type = 'TENSORFLOW',
  model_path = 'gs://${GCS_BUCKET}/models/resnet_saved_model/*'
);

-- 3. Import compact TFLite or external Python/Spark XGBoost boosters
CREATE OR REPLACE MODEL `${PROJECT_ID}.${BQ_DATASET}.demo_imported_tflite`
OPTIONS (
  model_type = 'TENSORFLOW_LITE',
  model_path = 'gs://${GCS_BUCKET}/models/credit_edge.tflite'
);

CREATE OR REPLACE MODEL `${PROJECT_ID}.${BQ_DATASET}.demo_imported_xgboost`
OPTIONS (
  model_type = 'XGBOOST',
  model_path = 'gs://${GCS_BUCKET}/models/xgb_booster/*'
);
```

### Unsupervised & Recommender Evaluation Checklist

| Model Family | Primary Evaluation Function | Diagnostic Metric & Target Signal |
| :--- | :--- | :--- |
| **`KMEANS`** | `ML.EVALUATE` & `ML.CENTROIDS` | Lower `davies_bouldin_index` indicates compact, well-separated segments |
| **`PCA`** | `ML.PRINCIPAL_COMPONENT_INFO` | Select smallest $k$ whose cumulative `explained_variance_ratio >= 0.85` |
| **`AUTOENCODER`** | `ML.RECONSTRUCTION_LOSS` | Top-percentile `mean_squared_error` flags out-of-distribution tabular anomalies |
| **`MATRIX_FACTORIZATION`** | `ML.EVALUATE` & `ML.RECOMMEND` | RMSE on explicit star ratings; Mean Average Precision / NDCG on implicit `watch_minutes` |

## 💥 Break-It & Production Guardrails

1. **Unstandardized `KMEANS` / `PCA` Distortion:** Leaving `standardize_features = FALSE` causes `annual_income_usd` (range `42,000`–`187,000`) to dominate `debt_to_income` (`0.10`–`0.52`) by `10^5`, collapsing clusters onto income alone.
2. **Reservation Gate on `MATRIX_FACTORIZATION`:** BigQuery ML `MATRIX_FACTORIZATION` training requires a BigQuery Enterprise/Flex Slots reservation (on-demand billing rejects live training, though dry-run validation succeeds). Our `demo.py`, `solution.py`, and `demo.ipynb` automatically execute `KMEANS` and `PCA` live while validating `AUTOENCODER` and `MATRIX_FACTORIZATION` via free live dry-run (or gracefully catching reservation errors).
3. **Explicit vs. Implicit Feedback Mismatch:** Training `MATRIX_FACTORIZATION` with default `feedback_type = 'EXPLICIT'` on implicit `watch_minutes` count logs yields degenerate rankings. Always set `feedback_type = 'IMPLICIT'` and tune `wals_alpha` for engagement logs.
4. **External Model Size & GCS Path Validation:** Imported `ONNX` / `TensorFlow` / `TFLite` / `XGBoost` artifacts must already exist at `model_path` in a Cloud Storage bucket accessible to the caller and stay within BigQuery ML's model-size limits (`250 MB`–`1 GB` depending on format). Verify GCS blob presence before issuing `CREATE MODEL`.
5. **`AUTOENCODER` Option Lock & Model Inventory API:** BigQuery ML `AUTOENCODER` rejects `DATA_SPLIT_METHOD` options during training (`400 Option(s) DATA_SPLIT_METHOD are not supported for AUTOENCODER model training`). For model inventory, BigQuery has no SQL `INFORMATION_SCHEMA` view for ML models—list dataset models via `bigquery.Client.list_models()` in Python and audit SQL convergence via `ML.TRAINING_INFO(MODEL ...)`.

## 📂 Lesson Files & Execution Runbook

| File | Role | Execution Mode |
| :--- | :--- | :--- |
| [`demo.ipynb`](./demo.ipynb) | Interactive 5-badge notebook running `KMEANS`, `ML.CENTROIDS`, `ML.DISTANCE`, and `PCA` (`ML.PRINCIPAL_COMPONENT_INFO`) live, validating `AUTOENCODER` / `MATRIX_FACTORIZATION` / external import DDL templates, and plotting PCA variance (`dpi=100`) | Colab / Colab Enterprise / Workbench / BigQuery Studio / Local `uv` |
| [`demo.sql`](./demo.sql) | Complete SQL covering `KMEANS`, `PCA`, `AUTOENCODER`, Explicit & Implicit `MATRIX_FACTORIZATION` (`ML.RECOMMEND`), `ML.TRAINING_INFO` audit, and documented `ONNX` / `TensorFlow` / `TFLite` / `XGBoost` import templates | Validated by `tools/bq_dry_run.py` (`demo_` prefix) |
| [`demo.py`](./demo.py) | Live-first Python runner (`--print-plan`, `--sql-dry-run`, guarded live execution with automatic dry-run gating for reservation-bound MF and multi-minute Autoencoder DDL) | `workshops/bigquery-ai-ml-bigframes/.venv/bin/python demo.py` |
| [`exercise.sql`](./exercise.sql) & [`exercise.py`](./exercise.py) | Guided challenge: cluster digital media users by engagement profile with `KMEANS`, reduce dimensions with `PCA`, and build explicit + implicit `MATRIX_FACTORIZATION` SQL templates | `--print-plan` offline; live raises `NotImplementedError` |
| [`solution.sql`](./solution.sql) & [`solution.py`](./solution.py) | Reference solution (`solution_` prefix) verifying `KMEANS` Davies-Bouldin Index, `ML.CENTROIDS`, and `PCA` cumulative variance | `workshops/bigquery-ai-ml-bigframes/.venv/bin/python solution.py` |

```bash
# Offline rendered SQL, guardrail checks & ONNX/TF/TFLite/XGBoost import templates ($0)
workshops/bigquery-ai-ml-bigframes/.venv/bin/python \
  workshops/bigquery-ai-ml-bigframes/04_bigquery_ml_and_foundation_models/04.5_unsupervised_recsys_and_model_import/demo.py --print-plan

# Free live BigQuery dry-run ($0)
workshops/bigquery-ai-ml-bigframes/.venv/bin/python \
  workshops/bigquery-ai-ml-bigframes/04_bigquery_ml_and_foundation_models/04.5_unsupervised_recsys_and_model_import/demo.py --sql-dry-run

# Live BigQuery execution (KMEANS + PCA + ML.DISTANCE live; Autoencoder/MF dry-run verified)
workshops/bigquery-ai-ml-bigframes/.venv/bin/python \
  workshops/bigquery-ai-ml-bigframes/04_bigquery_ml_and_foundation_models/04.5_unsupervised_recsys_and_model_import/demo.py
```

## 📚 Official BigQuery Documentation References

| Documentation Guide / Reference | Focus Area |
| :--- | :--- |
| [K-Means Clustering Tutorial](https://docs.cloud.google.com/bigquery/docs/kmeans-tutorial) | Unsupervised customer and portfolio segmentation workflow |
| [`CREATE MODEL` for K-Means](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-create-kmeans) | `KMEANS` `num_clusters`, `kmeans_init_method`, and `standardize_features` |
| [`ML.CENTROIDS` Syntax Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-centroids) | Inspecting learned numeric and categorical cluster centers |
| [`ML.DISTANCE` Syntax Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-distance) | Computing Euclidean, Cosine, and Manhattan distances in SQL |
| [`CREATE MODEL` for PCA](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-create-pca) | Principal component dimensionality reduction (`scale_features = TRUE`) |
| [`ML.PRINCIPAL_COMPONENTS` Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-principal-components) | Inspecting eigenvector feature loadings per principal component |
| [`ML.PRINCIPAL_COMPONENT_INFO` Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-principal-component-info) | Inspecting eigenvalues and explained variance ratio |
| [`CREATE MODEL` for Autoencoder](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-create-autoencoder) | Unsupervised neural bottleneck architecture for tabular anomaly detection |
| [`ML.RECONSTRUCTION_LOSS` Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-reconstruction-loss) | Scoring per-row autoencoder reconstruction MSE for anomaly ranking |
| [Matrix Factorization (Explicit) Tutorial](https://docs.cloud.google.com/bigquery/docs/bigqueryml-mf-explicit-tutorial) | Collaborative filtering over explicit user star ratings |
| [Matrix Factorization (Implicit) Tutorial](https://docs.cloud.google.com/bigquery/docs/bigqueryml-mf-implicit-tutorial) | Implicit engagement WALS recommender (`feedback_type = 'IMPLICIT'`) |
| [`CREATE MODEL` for Matrix Factorization](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-create-matrix-factorization) | `num_factors`, `wals_alpha`, `l2_reg`, and explicit/implicit DDL options |
| [`ML.RECOMMEND` Syntax Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-recommend) | Generating top-N user-item recommendations in SQL |
| [`CREATE MODEL` for Imported ONNX Models](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-create-onnx) | Importing `.onnx` artifacts from Cloud Storage |
| [Predictions with PyTorch ONNX Models](https://docs.cloud.google.com/bigquery/docs/making-predictions-with-pytorch-models-in-onnx-format) | Exporting PyTorch models to ONNX and scoring via `ML.PREDICT` |
| [Predictions with Scikit-Learn ONNX Models](https://docs.cloud.google.com/bigquery/docs/making-predictions-with-sklearn-models-in-onnx-format) | Importing `skl2onnx` pipelines for warehouse batch scoring |
| [Generate Embeddings with ONNX Models](https://docs.cloud.google.com/bigquery/docs/generate-embeddings-onnx-format) | Running custom ONNX encoders inside `ML.GENERATE_EMBEDDING` |
| [`CREATE MODEL` for Imported TensorFlow Models](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-create-tensorflow) | Importing TensorFlow SavedModel directories from GCS |
| [Predictions with Imported TensorFlow Models](https://docs.cloud.google.com/bigquery/docs/making-predictions-with-imported-tensorflow-models) | End-to-end batch inference over imported TensorFlow graphs |
| [Generate Embeddings with TensorFlow Models](https://docs.cloud.google.com/bigquery/docs/generate-embedding-with-tensorflow-models) | Computing custom vector embeddings via imported TensorFlow models |
| [`CREATE MODEL` for Imported TFLite Models](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-create-tflite) | Importing compact `.tflite` models for low-overhead warehouse scoring |
| [`CREATE MODEL` for Imported XGBoost Models](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-create-xgboost) | Importing externally trained XGBoost boosters from Cloud Storage |
| [Object Table Inference Guide](https://docs.cloud.google.com/bigquery/docs/object-table-inference) | Scoring unstructured GCS images directly over BigLake Object Tables |
| [Inference Tutorial: ResNet](https://docs.cloud.google.com/bigquery/docs/inference-tutorial-resnet) | Imported ResNet image classification over Object Tables |
| [Inference Tutorial: MobileNet](https://docs.cloud.google.com/bigquery/docs/inference-tutorial-mobilenet) | Lightweight MobileNet vision inference in BigQuery slots |

## License

Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
Licensed under the Apache License, Version 2.0. See the repository [`LICENSE`](../../../../LICENSE) for details.
