"""
Lesson 06.1 Exercise: Clustering — K-Means from Scratch, DBSCAN & HDBSCAN
=========================================================================
Complete the TODO blocks below to:
1. Implement one complete iteration or full loop of Lloyd's K-Means in NumPy
   (`numpy_kmeans`) and verify it matches `KMeans` centroids.
2. Apply `HDBSCAN(min_cluster_size=20)` to a scaled non-convex dataset with
   background noise outliers, verifying that it isolates noise (`label == -1`)
   and achieves an Adjusted Rand Index > 0.95 on the true manifold points.
"""

import numpy as np
from sklearn.datasets import make_blobs, make_moons
from sklearn.preprocessing import StandardScaler
from sklearn.cluster import KMeans, HDBSCAN
from sklearn.metrics import adjusted_rand_score


def numpy_kmeans(X: np.ndarray, init_centroids: np.ndarray, max_iter: int = 100) -> tuple[np.ndarray, np.ndarray]:
    """
    Run Lloyd's K-Means algorithm in pure NumPy starting from `init_centroids`.
    Return `(labels, centroids)`.
    """
    # TODO 1: Repeatedly assign each point in X to the index of its closest centroid
    # in Euclidean distance, and update each centroid as the mean of its assigned points
    # until convergence or `max_iter` iterations. Return (labels, centroids).
    raise NotImplementedError("Complete TODO 1: numpy_kmeans")


def cluster_noisy_manifold_with_hdbscan(X_raw: np.ndarray) -> np.ndarray:
    """
    Standardize `X_raw` using `StandardScaler()` and fit `HDBSCAN(min_cluster_size=20, min_samples=8)`.
    Return the fitted integer cluster `labels_` array (where -1 indicates noise).
    """
    # TODO 2: Scale X_raw with StandardScaler and return HDBSCAN labels_.
    raise NotImplementedError("Complete TODO 2: cluster_noisy_manifold_with_hdbscan")


if __name__ == "__main__":
    # Test 1: NumPy K-Means vs Scikit-Learn KMeans
    X_b, _ = make_blobs(n_samples=600, centers=3, cluster_std=0.9, random_state=42)
    init_c = X_b[:3].copy()
    np_labels, np_centers = numpy_kmeans(X_b, init_c)
    sk_km = KMeans(n_clusters=3, init=init_c, n_init=1, random_state=42).fit(X_b)

    assert np.allclose(np_centers, sk_km.cluster_centers_, atol=1e-4), "NumPy centroids must match KMeans!"
    print("✅ Test 1 Passed: NumPy K-Means centroids match Scikit-Learn KMeans!")

    # Test 2: HDBSCAN on Noisy Moons
    rng = np.random.default_rng(42)
    X_m, y_m = make_moons(n_samples=700, noise=0.06, random_state=42)
    X_outliers = rng.uniform(low=[-1.8, -1.2], high=[2.8, 1.8], size=(45, 2))
    X_combined = np.vstack([X_m, X_outliers])

    hdb_labels = cluster_noisy_manifold_with_hdbscan(X_combined)
    noise_count = int(np.sum(hdb_labels == -1))
    ari_moons = adjusted_rand_score(y_m, hdb_labels[:700])
    print(f"HDBSCAN Noise Points Detected: {noise_count} | Moon Manifold ARI: {ari_moons:.4f}")

    assert noise_count >= 25, f"Expected HDBSCAN to flag >= 25 noise points (-1), got {noise_count}"
    assert ari_moons > 0.95, f"Expected ARI > 0.95 on moon manifold, got {ari_moons:.4f}"
    print("✅ All Lesson 06.1 Exercise assertions passed!")
