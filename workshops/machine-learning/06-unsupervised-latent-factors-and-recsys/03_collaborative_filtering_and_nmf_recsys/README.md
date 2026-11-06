# 🎬 Lesson 06.3: Matrix Factorization & Recommendation Engines (`NMF`, `TruncatedSVD`, `NearestNeighbors`)

> **Theme:** Scikit-Learn — P3: Unsupervised & Decomposition


> ⏱️ **Estimated Time:** 25–35 mins | 📊 **Level:** Intermediate | 💰 **Cost:** 100% Free (Runs Locally via `uv`)

## 💡 Why This Matters

In real-world machine learning, subtle mistakes like fitting preprocessors before splitting data or optimizing the wrong decision threshold can silently ruin production accuracy. **Lesson 06.3: Matrix Factorization & Recommendation Engines (`NMF`, `TruncatedSVD`, `NearestNeighbors`)** gives you an intuitive, mathematical, and leakage-free blueprint using modern **Scikit-Learn 1.9** pipelines that you can trust in production.

## 🎯 Learning Objectives

By completing **Lesson 06.3: Matrix Factorization & Recommendation Engines (`NMF`, `TruncatedSVD`, `NearestNeighbors`)**, you will be able to:
1. **Understand the Core Architecture:** Explain the intuition, execution model, and real-world use cases behind **Lesson 06.3: Matrix Factorization & Recommendation Engines (`NMF`, `TruncatedSVD`, `NearestNeighbors`)**.
2. **Write Production-Grade Code:** Implement and run the complete working examples (`demo.py` / `demo.ipynb`) following best-practice guardrails.
3. **Diagnose & Optimize Performance:** Avoid common anti-patterns (such as data leakage, memory bottlenecks, or uncalibrated outputs) and validate results on held-out exercises.

## 🛠️ Required Resources & Prerequisites

- **Local Python Environment (100% Free — No Cloud Account Required):**
  - Python `3.11+` and `uv` virtual environment (`workshops/machine-learning/.venv/bin/python`).
  - Core packages pre-configured in `pyproject.toml`: `scikit-learn>=1.9`, `pandas`, `numpy`, `scipy`, and `matplotlib`.
- **Optional Cloud Deployment (Module 08 MLOps Only):**
  - A Google Cloud Project with **Vertex AI** enabled if deploying custom prediction containers.

---

## 1. Theoretical Foundations: Latent Factor Collaborative Filtering

Modern recommendation engines predict how user $u \in \lbrace 1, \dots, U\rbrace$ will interact with item $i \in \lbrace 1, \dots, I\rbrace$ given a sparse user-item interaction matrix $R \in \mathbb{R}_+^{U \times I}$ (where 95%+ of entries are unobserved zeros).

### A. Non-Negative Matrix Factorization (`NMF`) vs. `TruncatedSVD`
While `TruncatedSVD` decomposes $R \approx U_k \Sigma_k V_k^T$ with **positive and negative** entries (meaning predicted ratings require cancellation of negative latent weights, which lack intuitive topic interpretability), **Non-Negative Matrix Factorization (`NMF`)** enforces a strict element-wise positivity constraint ($W \ge 0, H \ge 0$):

$$\min_{W \ge 0, H \ge 0} \quad \frac{1}{2} \Vert R - W H \Vert_F^2 + \alpha_W \rho \Vert W\Vert_1 + \frac{\alpha_W (1 - \rho)}{2} \Vert W\Vert_F^2$$

* **$W \in \mathbb{R}_+^{U \times k}$ (`nmf.transform(R)`)**: **User-Topic Affinity Matrix**. Row $W_{u, :}$ represents user $u$'s non-negative preference intensity across $k$ latent genres/topics (e.g., `[0.85 Sci-Fi, 0.00 Romance, 0.42 Action]`).
* **$H \in \mathbb{R}_+^{k \times I}$ (`nmf.components_`)**: **Topic-Item Loading Matrix**. Column $H_{:, i}$ represents how strongly item $i$ belongs to each of the $k$ latent topics.
* **Additive Parts-Based Reconstruction**: Because neither $W$ nor $H$ can be negative, every predicted interaction score $\hat{R}_{u, i} = \sum_{f=1}^k W_{u, f} H_{f, i}$ is a purely **additive sum of shared latent interests**!To recommend Top-$N$ unseen items for user $u$, we simply mask out already-interacted items ($R_{u, i} > 0$) and rank the remaining items by $\hat{R}_{u, i}$ descending.

### B. Item-to-Item Cosine Retrieval (`NearestNeighbors(metric="cosine")`)
When a user is viewing a specific product page $i$ ("Because you watched *Inception*..."), or when we combine **latent collaborative embeddings** $H^T \in \mathbb{R}^{I \times k}$ with **item metadata/TF-IDF content features** $C \in \mathbb{R}^{I \times m}$ to mitigate cold-start items, we index the hybrid item vectors in `NearestNeighbors(metric="cosine", algorithm="brute")`:

$$\text{Cosine Distance}(v_i, v_j) = 1 - \frac{v_i \cdot v_j}{\Vert v_i\Vert_2 \Vert v_j\Vert_2}$$

```mermaid
flowchart LR
    subgraph MATRIX_FACT["1. Collaborative Filtering (User-to-Item Discovery)"]
        SPARSE_R["Sparse User-Item Matrix R<br/>Shape: (U users x I items)"] --> NMF_OP["NMF(n_components=k, init='nndsvda')<br/>Enforces W >= 0, H >= 0"]
        SPARSE_R --> SVD_OP["TruncatedSVD(n_components=k)<br/>Orthogonal Spectral Factors"]
        NMF_OP --> RECON["Reconstructed Score Matrix<br/>R_hat = W @ H (Mask Seen Items -> Top-N)"]
    end

    subgraph HYBRID_KNN["2. Hybrid Item-to-Item Retrieval (Real-Time Serving)"]
        NMF_OP -->|"Item Latent Vectors H.T (I x k)"| CONCAT["L2-Normalized Hybrid Item Matrix<br/>[H.T + Content_Features]"]
        META["Item Content / Genre Metadata<br/>Shape: (I x m)"] --> CONCAT
        CONCAT --> KNN["NearestNeighbors(metric='cosine')<br/>Sub-millisecond Item-to-Item k-NN"]
    end
```

---

## 2. Scikit-Learn Implementation Patterns

```python
import numpy as np
from sklearn.decomposition import NMF, TruncatedSVD
from sklearn.preprocessing import normalize
from sklearn.neighbors import NearestNeighbors

# 1. Fit Additive Non-Negative Matrix Factorization on User-Item Matrix R
nmf = NMF(
    n_components=8,
    init="nndsvda",  # Non-negative Double SVD initialization (deterministic & fast)
    max_iter=400,
    l1_ratio=0.2,
    alpha_W=0.01,
    random_state=42,
)
W_user_topics = nmf.fit_transform(R_train)  # Shape: (n_users, 8)
H_topic_items = nmf.components_             # Shape: (8, n_items)
R_pred = W_user_topics @ H_topic_items      # Reconstructed affinity matrix

# 2. Build Item-to-Item Cosine Recommender over Latent Item Embeddings H.T
item_embeddings = normalize(H_topic_items.T, norm="l2")
item_knn = NearestNeighbors(n_neighbors=6, metric="cosine").fit(item_embeddings)
distances, neighbor_item_ids = item_knn.kneighbors(item_embeddings[[target_item_id]])
```

---

## 3. Production Pitfalls & Engineering Best Practices

1. **Pitfall: Using `init="random"` in `NMF`**:
   * Random initialization in `NMF` converges slowly to suboptimal local minima. Always use `init="nndsvda"` (Non-negative Double Singular Value Decomposition with zeros filled with the average of $R$) for deterministic, fast convergence on sparse data.
2. **Pitfall: Recommending Already-Purchased / Seen Items**:
   * Since $\hat{R} = W H$ approximates $R$, the highest entries in $\hat{R}_{u, :}$ will naturally be items user $u$ *already rated highly*! Always set `R_pred[R_train > 0] = -np.inf` before calling `np.argsort` for Top-$K$ recommendation.
3. **Pitfall: Euclidean Distance on Popularity-Skewed Item Vectors**:
   * Blockbuster items have much larger $L_2$ vector norms $\Vert v_i\Vert_2$ than niche items. Always use `metric="cosine"` (or `normalize(..., norm="l2")` before Euclidean search) so recommendations reflect **taste orientation** rather than raw popularity volume.

---

## Official Scikit-Learn Documentation References

> **Theme:** Scikit-Learn — P3: Unsupervised & Decomposition
### Key Grounded Engineering Notes (Scikit-Learn 1.8 / 1.9)
- **Parts-Based Non-Negative Matrix Factorization (`NMF(beta_loss='kullback-leibler')`)**: Enforcing $W \ge 0, H \ge 0$ yields additive, interpretable user-preference and item-topic factors. Setting `beta_loss='kullback-leibler'` with `solver='mu'` optimizes Poisson deviance for sparse count/click interaction matrices.

### Official User Guide Links
- [Non-negative matrix factorization (NMF)](https://scikit-learn.org/stable/modules/decomposition.html#non-negative-matrix-factorization-nmf-or-nnmf)

### Primary API Reference Links
- [`sklearn.decomposition.NMF`](https://scikit-learn.org/stable/modules/generated/sklearn.decomposition.NMF.html)
- [`sklearn.metrics.pairwise.cosine_similarity`](https://scikit-learn.org/stable/modules/generated/sklearn.metrics.pairwise.cosine_similarity.html)
- [`sklearn.metrics.ndcg_score`](https://scikit-learn.org/stable/modules/generated/sklearn.metrics.ndcg_score.html)

### Official Scikit-Learn Gallery (`auto_examples`)
- [Topic extraction with Non-negative Matrix Factorization and Latent Dirichlet Allocation](https://scikit-learn.org/stable/auto_examples/applications/plot_topics_extraction_with_nmf_lda.html)
