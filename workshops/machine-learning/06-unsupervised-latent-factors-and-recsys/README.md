# 🌌 Module 06: Unsupervised Learning, Latent Factors & Recommendation Systems


> ⏱️ **Estimated Time:** 25–35 mins | 📊 **Level:** Intermediate | 💰 **Cost:** 100% Free (Runs Locally via `uv`)

## 💡 Why This Matters

In real-world machine learning, subtle mistakes like fitting preprocessors before splitting data or optimizing the wrong decision threshold can silently ruin production accuracy. **Module 06: Unsupervised Learning, Latent Factors & Recommendation Systems** gives you an intuitive, mathematical, and leakage-free blueprint using modern **Scikit-Learn 1.9** pipelines that you can trust in production.

## 🛠️ Required Resources & Prerequisites

- **Local Python Environment (100% Free — No Cloud Account Required):**
  - Python `3.11+` and `uv` virtual environment (`workshops/machine-learning/.venv/bin/python`).
  - Core packages pre-configured in `pyproject.toml`: `scikit-learn>=1.9`, `pandas`, `numpy`, `scipy`, and `matplotlib`.
- **Optional Cloud Deployment (Module 08 MLOps Only):**
  - A Google Cloud Project with **Vertex AI** enabled if deploying custom prediction containers.

---

Welcome to **Module 06** of the Scikit-Learn Machine Learning & MLOps Workshop! In production machine learning, ground-truth labels are often expensive, delayed, or completely nonexistent. This module explores **Unsupervised Structure Discovery, Latent Representation Learning, Matrix Factorization Recommendation Systems, and Semi-Supervised Learning**—empowering you to extract actionable segments, low-dimensional manifolds, personalized product rankings, and high-accuracy classifiers from 95% unlabeled datasets.

---

## 🗺️ Architectural Progression & Data Flow

```mermaid
flowchart LR
    subgraph CLUSTERING["06.1 Geometric & Density Clustering"]
        RAW["High-Dimensional<br/>Unlabeled Data X"] --> KM["K-Means (Lloyd's EM)<br/>Voronoi Tessellation"]
        RAW --> DB["DBSCAN / HDBSCAN<br/>Density Core + Noise (-1)"]
        KM & DB --> PROF["Silhouette, Davies-Bouldin<br/>& Persona Profiling"]
    end

    subgraph MANIFOLD["06.2 Linear & Non-Linear Latent Spaces"]
        RAW --> SVD["PCA & TruncatedSVD<br/>(Spectral / Sparse Decomposition)"]
        RAW --> NL["KernelPCA, Isomap & t-SNE<br/>(Geodesic & KL-Divergence)"]
    end

    subgraph RECSYS["06.3 Latent Factor RecSys"]
        USER_ITEM["Sparse User-Item<br/>Interaction Matrix R"] --> NMF["Non-Negative Matrix<br/>Factorization (R ≈ W · H)"]
        USER_ITEM --> KNN_REC["Cosine NearestNeighbors<br/>Item-to-Item Similarity"]
    end

    subgraph SEMISUP["06.4 Probabilistic & Semi-Supervised"]
        RAW --> GMM["GaussianMixture (EM)<br/>BIC / AIC & Density Outliers"]
        GMM --> SEMI["SelfTrainingClassifier &<br/>Graph LabelSpreading (95% Unlabeled)"]
    end
```

---

## 📚 Module 06 Curriculum Table

| Lesson | Topic | Folder | Key Scikit-Learn Classes & Concepts |
| :---: | :--- | :--- | :--- |
| **06.1** | **Clustering: K-Means, DBSCAN & HDBSCAN** | [`01_clustering_kmeans_dbscan_and_hdbscan`](./01_clustering_kmeans_dbscan_and_hdbscan/README.md) | Lloyd's algorithm in NumPy vs `KMeans` (`k-means++`), convex Voronoi failure modes, density reachability with `DBSCAN` and hierarchical `HDBSCAN`, `silhouette_score`, `davies_bouldin_score`, and automated cluster persona cards. |
| **06.2** | **SVD, PCA & Non-Linear Manifold Learning** | [`02_pca_svd_and_manifold_learning`](./02_pca_svd_and_manifold_learning/README.md) | Singular Value Decomposition ($X = U \Sigma V^T$), Scree plots, `PCA`, sparse `TruncatedSVD`, `KernelPCA`, geodesic shortest-path `Isomap`, and stochastic neighborhood embedding (`TSNE`). |
| **06.3** | **Matrix Factorization & Recommendation Engines (`NMF`)** | [`03_collaborative_filtering_and_nmf_recsys`](./03_collaborative_filtering_and_nmf_recsys/README.md) | Additive parts-based representations via Non-Negative Matrix Factorization (`NMF`), SVD latent factor collaborative filtering (`TruncatedSVD`), and hybrid item-to-item cosine retrieval (`NearestNeighbors`). |
| **06.4** | **Gaussian Mixtures & Semi-Supervised Learning** | [`04_gaussian_mixtures_and_semi_supervised`](./04_gaussian_mixtures_and_semi_supervised/README.md) | Expectation-Maximization (EM) with full-covariance `GaussianMixture`, model order selection via `bic(X)` and `aic(X)`, log-likelihood anomaly detection (`score_samples`), and learning from 5% labeled data via `SelfTrainingClassifier` and `LabelSpreading`. |

---

## 🎯 Learning Objectives

By completing Module 06, you will be able to:
1. **Select and Validate Clustering Topologies**: Contrast isotropic centroid partitioning (`KMeans`) against arbitrary-shape density clustering (`DBSCAN`, `HDBSCAN`) with automatic noise rejection (`label = -1`).
2. **Compress High-Dimensional Spaces Without Leakage**: Apply `PCA` to dense features and mean-uncentered `TruncatedSVD` to sparse matrices while diagnosing non-linear manifolds with `Isomap`, `KernelPCA`, and `TSNE`.
3. **Build Production Recommendation Systems in Scikit-Learn**: Factorize sparse user-item matrices into interpretable user-preference ($W$) and item-topic ($H$) matrices using `NMF`, and serve real-time item-to-item recommendations with `NearestNeighbors(metric="cosine")`.
4. **Overcome Label Scarcity**: Fit full-covariance ellipsoidal clusters using `GaussianMixture` selected by BIC, and bootstrap high-accuracy classifiers when 95% of labels are missing using `SelfTrainingClassifier` and graph-based `LabelSpreading`.
