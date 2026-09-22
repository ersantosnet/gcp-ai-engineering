# 03.4 — Unsupervised Learning (KMEANS, PCA, AUTOENCODER) & Recommenders

> **Module**: [`03-bigquery-ml-tabular-and-explainability`](../README.md)
> **Grounded NotebookLM Partition**: `BigQuery Docs — P1: AI, BQML, Vector Search & BigFrames` (`12841aa1-4b61-4955-9146-ed32fafadf02`)

## 1. Executive Summary
Segmenting customers and products with KMEANS (k-means++ initialization), reducing high-dimensional feature spaces with PCA, scoring multivariate reconstruction anomalies with neural AUTOENCODER models, and building collaborative filtering recommenders with MATRIX_FACTORIZATION.

---

## 2. Architecture & Execution Flow

```mermaid
flowchart LR
    TAB["Unlabeled Feature Matrix"] --> KM["MODEL_TYPE='KMEANS'<br/>(Customer & SKU Clustering)"]
    TAB --> PCA["MODEL_TYPE='PCA'<br/>(Latent Orthogonal Components)"]
    TAB --> AE["MODEL_TYPE='AUTOENCODER'<br/>(Nonlinear Reconstruction Loss Outliers)"]
    TAB --> MF["MODEL_TYPE='MATRIX_FACTORIZATION'<br/>(User-Item Collaborative Filtering)"]
```

---

## 3. Technical Deep Dive & Best Practices

### 1. Unsupervised & Representation Learning in BigQuery ML
BigQuery ML provides four battle-tested unsupervised architectures:
1. **`KMEANS` (`kmeans_init_method = 'KMEANS++'`, `standardize_features = TRUE`)**:
   - Partitions observations into $k$ clusters (`num_clusters`) and evaluates Davies-Bouldin Index and Mean Squared Distance via `ML.EVALUATE`.
2. **`PCA` (`num_principal_components` or `pca_explained_variance_ratio`)**:
   - Projects correlated numerical/categorical features onto orthogonal principal components for visualization, compression, or downstream clustering.
3. **`AUTOENCODER` (Deep Bottleneck Neural Network)**:
   - Trains a symmetrical encoder-decoder network to reconstruct normal records; rows with high reconstruction error in `ML.DETECT_ANOMALIES` or `ML.PREDICT` represent complex multivariate anomalies.
4. **`MATRIX_FACTORIZATION` (Alternating Least Squares / WALS)**:
   - Factorizes sparse `(user_id, item_id, rating)` matrices to power personalized product recommendations (`ML.RECOMMEND`).

---

## 4. Hands-On Deliverables in This Sub-Module

1. **[`demo.sql`](./demo.sql)** — Complete, runnable BigQuery GoogleSQL script demonstrating `Unsupervised Learning (KMEANS, PCA, AUTOENCODER) & Recommenders`.
2. **[`demo.py`](./demo.py)** — Python / BigFrames runner supporting `--dry-run` (offline validation on Cloudtop) and `--live --project <PROJECT_ID>`.
3. **[`exercise_and_solution.sql`](./exercise_and_solution.sql)** — Hands-on practice exercise with starter `TODO` blocks and the full reference solution.

---

## Official BigQuery Documentation & NotebookLM References

| Official Documentation Guide / Syntax Reference | Path Slug in `BigQuery Docs — P1` |
| :--- | :--- |
| [End-to-end user journey for each BQML model type](https://docs.cloud.google.com/bigquery/docs/model-overview) | `model-overview` |
| [Model inference overview in BigQuery ML](https://docs.cloud.google.com/bigquery/docs/inference-overview) | `inference-overview` |
| [ML.PREDICT syntax reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-predict) | `reference/standard-sql/bigqueryml-syntax-predict` |
| [AI.PREDICT syntax reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-ai-predict) | `reference/standard-sql/bigqueryml-syntax-ai-predict` |


### Interactive Notebook
- [`demo.ipynb`](./demo.ipynb) — BigQuery Studio / Colab Enterprise Interactive Lab Notebook.
