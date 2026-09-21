"""
Lesson 06.2 Reference Solution: SVD, PCA & Non-Linear Manifold Learning
=======================================================================
Complete runnable reference implementation passing all verification assertions.
"""

import os
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
os.environ.setdefault("OMP_NUM_THREADS", "1")

import numpy as np
import pandas as pd
from sklearn.datasets import make_swiss_roll
from sklearn.preprocessing import StandardScaler
from sklearn.decomposition import PCA
from sklearn.manifold import Isomap
from sklearn.neighbors import KNeighborsClassifier
from sklearn.model_selection import cross_val_score


def svd_explained_variance_ratio(X: np.ndarray) -> np.ndarray:
    """
    Mean-center `X` along axis 0, compute its Singular Value Decomposition via
    `np.linalg.svd(..., full_matrices=False)`, and return the 1D array of
    explained variance ratios: (S^2) / sum(S^2).
    """
    X_centered = X - np.mean(X, axis=0, keepdims=True)
    _, S, _ = np.linalg.svd(X_centered, full_matrices=False)
    sq_singular = S ** 2
    return sq_singular / np.sum(sq_singular)


def compare_pca_vs_isomap_embeddings(X_scaled: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """
    Compute and return `(Z_pca, Z_isomap)`.
    """
    Z_pca = PCA(n_components=2, random_state=42).fit_transform(X_scaled)
    Z_isomap = Isomap(n_neighbors=12, n_components=2).fit_transform(X_scaled)
    return Z_pca, Z_isomap


if __name__ == "__main__":
    rng = np.random.default_rng(42)
    X_3d, arc = make_swiss_roll(n_samples=750, noise=0.15, random_state=42)
    y_classes = pd.qcut(arc, q=4, labels=False)
    Q, _ = np.linalg.qr(rng.normal(size=(10, 3)))
    X_10d = StandardScaler().fit_transform(X_3d @ Q.T + rng.normal(0, 0.05, size=(750, 10)))

    # Test 1: SVD Explained Variance Ratio vs PCA
    svd_ratios = svd_explained_variance_ratio(X_10d)
    sk_pca = PCA(random_state=42).fit(X_10d)
    assert np.allclose(svd_ratios, sk_pca.explained_variance_ratio_, atol=1e-6), (
        "SVD explained variance ratio must match PCA.explained_variance_ratio_!"
    )
    print("✅ Test 1 Passed: NumPy SVD explained variance matches Scikit-Learn PCA!")

    # Test 2: Isomap vs PCA on Curved Swiss-Roll Manifold
    Z_pca, Z_iso = compare_pca_vs_isomap_embeddings(X_10d)
    acc_pca = float(np.mean(cross_val_score(KNeighborsClassifier(n_neighbors=7), Z_pca, y_classes, cv=5)))
    acc_iso = float(np.mean(cross_val_score(KNeighborsClassifier(n_neighbors=7), Z_iso, y_classes, cv=5)))
    print(f"2D KNN Classification Accuracy -> Linear PCA: {acc_pca:.4f} | Geodesic Isomap: {acc_iso:.4f}")

    assert acc_iso > acc_pca + 0.05, (
        f"Expected 2D Isomap ({acc_iso:.4f}) to substantially beat 2D Linear PCA ({acc_pca:.4f}) on Swiss Roll!"
    )
    print("✅ All Lesson 06.2 Solution assertions passed!")
