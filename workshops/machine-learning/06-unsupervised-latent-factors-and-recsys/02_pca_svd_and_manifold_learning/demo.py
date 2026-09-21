"""
Lesson 06.2 Demo: SVD, PCA, TruncatedSVD & Non-Linear Manifold Learning
=======================================================================
Demonstrates:
1. Exact mathematical equivalence between `np.linalg.svd` on mean-centered data
   and `sklearn.decomposition.PCA` (singular values, loadings, explained variance).
2. `TruncatedSVD` on high-dimensional sparse CSR matrices (without mean-centering memory blowup).
3. Unrolling a non-linear 3D S-Curve manifold and evaluating downstream k-NN classification
   accuracy across `PCA`, `KernelPCA`, `Isomap`, and `TSNE`.
"""

import os
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
os.environ.setdefault("OMP_NUM_THREADS", "1")

import numpy as np
import pandas as pd
from scipy import sparse
from sklearn.datasets import make_s_curve
from sklearn.preprocessing import StandardScaler
from sklearn.decomposition import PCA, TruncatedSVD, KernelPCA
from sklearn.manifold import Isomap, TSNE
from sklearn.neighbors import KNeighborsClassifier
from sklearn.model_selection import cross_val_score


def main() -> None:
    print("=" * 90)
    print("📐 LESSON 06.2: SVD, PCA, TRUNCATED SVD & NON-LINEAR MANIFOLD LEARNING")
    print("=" * 90)

    # 1. Mathematical Equivalence: Pure NumPy SVD vs sklearn.decomposition.PCA
    rng = np.random.default_rng(42)
    # Create a 500x12 matrix with intrinsic rank ~4 plus small sensor noise
    latent_factors = rng.normal(size=(500, 4))
    mixing_matrix = rng.normal(size=(4, 12))
    X_raw = latent_factors @ mixing_matrix + rng.normal(0, 0.25, size=(500, 12))
    X_scaled = StandardScaler().fit_transform(X_raw)

    # Pure NumPy SVD on mean-centered matrix
    X_centered = X_scaled - X_scaled.mean(axis=0, keepdims=True)
    U, S, Vt = np.linalg.svd(X_centered, full_matrices=False)
    numpy_explained_var = (S ** 2) / (len(X_centered) - 1)
    numpy_explained_ratio = numpy_explained_var / np.sum(numpy_explained_var)

    pca = PCA(random_state=42).fit(X_scaled)
    pca_95 = PCA(n_components=0.95, random_state=42).fit(X_scaled)

    print("\n[1] Spectral Equivalence (np.linalg.svd vs sklearn.decomposition.PCA):")
    print(f"    Max Difference in Singular Values         : {np.max(np.abs(S - pca.singular_values_)):.2e}")
    print(f"    Max Difference in Explained Variance Ratio: {np.max(np.abs(numpy_explained_ratio - pca.explained_variance_ratio_)):.2e}")
    print(f"    Components Required for >=95% Variance    : {pca_95.n_components_} / {X_scaled.shape[1]} "
          f"(Cumulative Variance = {np.sum(pca_95.explained_variance_ratio_)*100:.2f}%)")

    scree_df = pd.DataFrame({
        "Component": [f"PC{i+1}" for i in range(6)],
        "Singular Value (sigma_k)": np.round(pca.singular_values_[:6], 3),
        "Eigenvalue (lambda_k)": np.round(pca.explained_variance_[:6], 4),
        "Var Explained (%)": np.round(pca.explained_variance_ratio_[:6] * 100, 2),
        "Cumulative Var (%)": np.round(np.cumsum(pca.explained_variance_ratio_[:6]) * 100, 2),
    })
    print("\n    Scree Table (Top 6 Principal Components):")
    print(scree_df.to_string(index=False))

    # 2. Sparse Matrix Compression with TruncatedSVD (99% Sparse CSR Matrix)
    dense_sim = rng.poisson(lam=0.04, size=(1500, 800)).astype(float)
    sparse_csr = sparse.csr_matrix(dense_sim)
    density_pct = (sparse_csr.nnz / (sparse_csr.shape[0] * sparse_csr.shape[1])) * 100
    tsvd = TruncatedSVD(n_components=25, algorithm="randomized", random_state=42).fit(sparse_csr)
    print(f"\n[2] Sparse CSR Compression via TruncatedSVD (Matrix Shape={sparse_csr.shape}, Non-Zero Density={density_pct:.2f}%):")
    print(f"    Top-25 TruncatedSVD Explained Variance Sum: {np.sum(tsvd.explained_variance_ratio_)*100:.2f}% (Zero Mean-Centering Memory Overhead)")

    # 3. Linear vs Non-Linear Manifold Unrolling on a 3D S-Curve with 10 Noisy Ambient Dimensions
    X_3d, manifold_pos = make_s_curve(n_samples=900, noise=0.08, random_state=42)
    # Discretize the true intrinsic 1D arc position along the S-Curve into 4 ordered manifold classes
    y_manifold = pd.qcut(manifold_pos, q=4, labels=False)
    # Embed the 3D S-Curve into a 10-dimensional ambient space via random orthogonal rotation
    ortho_proj, _ = np.linalg.qr(rng.normal(size=(10, 3)))
    X_ambient = StandardScaler().fit_transform(X_3d @ ortho_proj.T + rng.normal(0, 0.05, size=(900, 10)))

    embeddings = {
        "Linear PCA (2D)": PCA(n_components=2, random_state=42).fit_transform(X_ambient),
        "KernelPCA (RBF Kernel, 2D)": KernelPCA(n_components=2, kernel="rbf", gamma=0.25, random_state=42).fit_transform(X_ambient),
        "Isomap (Geodesic Graph, 2D)": Isomap(n_neighbors=12, n_components=2).fit_transform(X_ambient),
        "t-SNE (Student-t KL, 2D)": TSNE(n_components=2, perplexity=30, random_state=42).fit_transform(X_ambient),
    }

    manifold_rows = []
    for method_name, Z_2d in embeddings.items():
        knn_acc = float(np.mean(cross_val_score(KNeighborsClassifier(n_neighbors=7), Z_2d, y_manifold, cv=5)))
        supports_transform = "No (Transductive Only)" if "t-SNE" in method_name else "Yes (.transform(X_new))"
        manifold_rows.append({
            "2D Embedding Method": method_name,
            "Supports Out-Of-Sample .transform()": supports_transform,
            "2D Neighborhood Preservation (5-Fold KNN Acc)": f"{knn_acc:.4f}",
        })

    print("\n[3] Unrolling a Rotated S-Curve Manifold from 10D -> 2D:")
    print(pd.DataFrame(manifold_rows).to_string(index=False))
    print("=" * 90)


if __name__ == "__main__":
    main()
