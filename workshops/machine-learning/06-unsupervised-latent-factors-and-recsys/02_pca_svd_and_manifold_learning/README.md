# 📐 Lesson 06.2: SVD, PCA & Non-Linear Manifold Learning

> **Theme:** Scikit-Learn — P3: Unsupervised & Decomposition


> ⏱️ **Estimated Time:** 25–35 mins | 📊 **Level:** Intermediate | 💰 **Cost:** 100% Free (Runs Locally via `uv`)

## 💡 Why This Matters

In real-world machine learning, subtle mistakes like fitting preprocessors before splitting data or optimizing the wrong decision threshold can silently ruin production accuracy. **Lesson 06.2: SVD, PCA & Non-Linear Manifold Learning** gives you an intuitive, mathematical, and leakage-free blueprint using modern **Scikit-Learn 1.9** pipelines that you can trust in production.

## 🎯 Learning Objectives

By completing **Lesson 06.2: SVD, PCA & Non-Linear Manifold Learning**, you will be able to:
1. **Understand the Core Architecture:** Explain the intuition, execution model, and real-world use cases behind **Lesson 06.2: SVD, PCA & Non-Linear Manifold Learning**.
2. **Write Production-Grade Code:** Implement and run the complete working examples (`demo.py` / `demo.ipynb`) following best-practice guardrails.
3. **Diagnose & Optimize Performance:** Avoid common anti-patterns (such as data leakage, memory bottlenecks, or uncalibrated outputs) and validate results on held-out exercises.

## 🛠️ Required Resources & Prerequisites

- **Local Python Environment (100% Free — No Cloud Account Required):**
  - Python `3.11+` and `uv` virtual environment (`workshops/machine-learning/.venv/bin/python`).
  - Core packages pre-configured in `pyproject.toml`: `scikit-learn>=1.9`, `pandas`, `numpy`, `scipy`, and `matplotlib`.
- **Optional Cloud Deployment (Module 08 MLOps Only):**
  - A Google Cloud Project with **Vertex AI** enabled if deploying custom prediction containers.

---

## 1. Theoretical Foundations: Spectral Decomposition & The Manifold Hypothesis

High-dimensional feature spaces ($X \in \mathbb{R}^{N \times p}$, $p \gg 100$) suffer from the **Curse of Dimensionality** (pairwise distances concentrate around a constant value, collinearity inflates variance, and memory explodes). Fortunately, real-world signals almost always obey the **Manifold Hypothesis**: high-dimensional observations lie near a much lower-dimensional latent subspace or curved manifold of dimension $d \ll p$.

### A. Principal Component Analysis (`PCA`) via Singular Value Decomposition (SVD)
Given a **mean-centered** matrix $\tilde{X} = X - \mathbf{1}\mu^T \in \mathbb{R}^{N \times p}$, its sample covariance matrix is $\Sigma = \frac{1}{N-1}\tilde{X}^T \tilde{X}$. Rather than explicitly computing $\tilde{X}^T \tilde{X}$ (which squares the condition number $\kappa(\tilde{X})^2$), Scikit-Learn's `PCA` computes the **Singular Value Decomposition (SVD)** of $\tilde{X}$:

$$\tilde{X} = U S V^T$$

* **$V \in \mathbb{R}^{p \times p}$ (`pca.components_.T`)**: Orthonormal right singular vectors (principal axes / loadings) satisfying $V^T V = I_p$.
* **$S = \text{diag}(\sigma_1, \dots, \sigma_p)$ (`pca.singular_values_`)**: Singular values ordered $\sigma_1 \ge \sigma_2 \ge \dots \ge \sigma_p \ge 0$. The variance explained by component $k$ is:

$$\lambda_k = \frac{\sigma_k^2}{N - 1}, \qquad \text{Explained Variance Ratio}(k) = \frac{\sigma_k^2}{\sum_{j=1}^p \sigma_j^2}$$

* **Scree Plot & Cumulative Explained Variance**: Plotting `np.cumsum(pca.explained_variance_ratio_)` identifies the intrinsic linear dimension $d^*$ required to preserve e.g. **95% of total variance** (`PCA(n_components=0.95)`).

### B. `PCA` vs. `TruncatedSVD` for Sparse Matrices (`scipy.sparse`)
Why does `PCA` crash with `MemoryError` on a $100,000 \times 50,000$ sparse TF-IDF or user-item matrix?
* **Mean-Centering Destroys Sparsity**: Subtracting $\mu_j$ from every zero entry turns a 99.9% sparse matrix into a 100% dense matrix of floats (~40 GB of RAM!).
* **`TruncatedSVD`**: Computes the top-$k$ singular vectors directly on the **uncentered** sparse matrix $X$ using randomized Lanczos/Halko projections (`algorithm="randomized"`), running in seconds with minimal memory!

```mermaid
flowchart TD
    INPUT["High-Dimensional Feature Matrix X (N x p)"] --> SPARSE{"Is X Sparse (TF-IDF / User-Item)<br/>or Dense?"}
    SPARSE -->|"Sparse CSR Matrix<br/>(Do NOT mean-center!)"| TSVD["TruncatedSVD(n_components=k)<br/>Uncentered Randomized SVD"]
    SPARSE -->|"Dense Tabular / Sensor Matrix<br/>(StandardScaler first!)"| LINEAR{"Linear Subspace or<br/>Curved Manifold?"}

    LINEAR -->|"Global Linear Variance<br/>+ Inverse Reconstruction"| PCA_NODE["PCA(n_components=0.95)<br/>X_centered = U * S * V^T"]
    LINEAR -->|"Smooth Non-Linear Kernel<br/>+ Out-of-Sample .transform()"| KPCA["KernelPCA(kernel='rbf', fit_inverse_transform=True)<br/>Eigen-Decomposition of Kernel Gram Matrix K"]
    LINEAR -->|"Geodesic Shortest-Path Graph<br/>+ Out-of-Sample .transform()"| ISO["Isomap(n_neighbors=12, n_components=2)<br/>Dijkstra Geodesics + Classical MDS"]
    LINEAR -->|"Local Neighborhood Visualization<br/>(NO .transform() on new data!)"| TSNE_NODE["TSNE(perplexity=30)<br/>Student-t KL-Divergence Minimization"]
```

---

## 2. Non-Linear Manifold Learning (`KernelPCA`, `Isomap`, `TSNE`)

When data lies on a curved surface (e.g., a 3D Swiss Roll or S-Curve), linear `PCA` projects opposite layers directly on top of one another:
1. **`KernelPCA`**: Applies the kernel trick ($K_{ij} = \exp(-\gamma \Vert x_i - x_j\Vert_2^2)$) to extract principal components in an infinite-dimensional Reproducing Kernel Hilbert Space (RKHS). Supports `.transform(X_test)` and denoising via `fit_inverse_transform=True`.
2. **`Isomap` (Isometric Mapping)**: Builds a $k$-Nearest Neighbor graph, computes shortest **geodesic paths** along the manifold surface via Dijkstra's algorithm, and applies Multidimensional Scaling (MDS). Supports `.transform(X_test)`.
3. **`TSNE` (t-Distributed Stochastic Neighbor Embedding)**: Converts high-dimensional Euclidean distances into conditional Gaussian probabilities $p_{j|i}$ and minimizes the Kullback-Leibler (KL) divergence against a heavy-tailed **Student-$t$ distribution (1 degree of freedom)** in 2D ($q_{ij}$). The heavy Student-$t$ tail resolves the "crowding problem," producing crisp visual cluster separation.
   * **Critical Limitation**: `TSNE` is a transductive visualization optimization—it **does not have a `.transform(X_new)` method** and cannot be used inside an inference `Pipeline`!

---

## 3. Scikit-Learn Implementation Patterns

```python
from sklearn.preprocessing import StandardScaler
from sklearn.decomposition import PCA, TruncatedSVD, KernelPCA
from sklearn.manifold import Isomap, TSNE

X_scaled = StandardScaler().fit_transform(X_dense)

# 1. Retain 95% of variance automatically via PCA
pca_95 = PCA(n_components=0.95, random_state=42).fit(X_scaled)
print(f"Reduced from {X_scaled.shape[1]} -> {pca_95.n_components_} dimensions")

# 2. Unroll curved manifold with Isomap (supports out-of-sample .transform)
iso = Isomap(n_neighbors=12, n_components=2).fit(X_scaled)
Z_test_iso = iso.transform(X_test_scaled)
```

---

## 4. Production Pitfalls & Engineering Best Practices

1. **Pitfall: Fitting `PCA` Without `StandardScaler` on Heterogeneous Units**:
   * `PCA` maximizes raw variance $\sigma^2$. A feature measured in milliseconds (`var = 1,000,000`) will completely monopolize PC1 over a feature measured in meters (`var = 1.0`). Always precede `PCA` with `StandardScaler()`.
2. **Pitfall: Interpreting `TSNE` Global Cluster Distances or Sizes**:
   * `TSNE` adapts its Gaussian bandwidth (`perplexity`) to local point density—it expands dense clusters and shrinks sparse ones, and global distances between far-apart t-SNE islands carry little geometric meaning.

---

## Official Scikit-Learn Documentation References

> **Theme:** Scikit-Learn — P3: Unsupervised & Decomposition
### Key Grounded Engineering Notes (Scikit-Learn 1.8 / 1.9)
- **Why `TSNE` Lacks a `.transform()` Method**: Unlike `PCA`, `TruncatedSVD`, or `Isomap` (which learn parametric bases or Nyström out-of-sample projections), `TSNE` optimizes point coordinates directly via non-convex KL divergence and cannot project new unseen test rows without re-running optimization.

### Official User Guide Links
- [Decomposing signals in components (PCA, TruncatedSVD, KernelPCA)](https://scikit-learn.org/stable/modules/decomposition.html)
- [Manifold learning (TSNE, Isomap, LocallyLinearEmbedding)](https://scikit-learn.org/stable/modules/manifold.html)

### Primary API Reference Links
- [`sklearn.decomposition.PCA`](https://scikit-learn.org/stable/modules/generated/sklearn.decomposition.PCA.html)
- [`sklearn.decomposition.TruncatedSVD`](https://scikit-learn.org/stable/modules/generated/sklearn.decomposition.TruncatedSVD.html)
- [`sklearn.manifold.TSNE`](https://scikit-learn.org/stable/modules/generated/sklearn.manifold.TSNE.html)
- [`sklearn.manifold.Isomap`](https://scikit-learn.org/stable/modules/generated/sklearn.manifold.Isomap.html)

### Official Scikit-Learn Gallery (`auto_examples`)
- [Comparison of Manifold Learning methods](https://scikit-learn.org/stable/auto_examples/manifold/plot_compare_methods.html)
