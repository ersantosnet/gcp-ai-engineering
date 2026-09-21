"""
Lesson 06.1 Reference Solution: Clustering — K-Means from Scratch, DBSCAN & HDBSCAN
===================================================================================
Complete runnable reference implementation passing all verification assertions.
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
    centroids = init_centroids.copy()
    k = len(centroids)
    labels = np.zeros(len(X), dtype=int)
    for _ in range(max_iter):
        sq_dists = np.sum((X[:, None, :] - centroids[None, :, :]) ** 2, axis=2)
        labels = np.argmin(sq_dists, axis=1)
        new_centroids = np.array([
            X[labels == j].mean(axis=0) if np.any(labels == j) else centroids[j]
            for j in range(k)
        ])
        if np.allclose(centroids, new_centroids, atol=1e-7):
            centroids = new_centroids
            break
        centroids = new_centroids
    return labels, centroids


def cluster_noisy_manifold_with_hdbscan(X_raw: np.ndarray) -> np.ndarray:
    """
    Standardize `X_raw` using `StandardScaler()` and fit `HDBSCAN(min_cluster_size=20, min_samples=8)`.
    Return the fitted integer cluster `labels_` array (where -1 indicates noise).
    """
    X_scaled = StandardScaler().fit_transform(X_raw)
    hdb = HDBSCAN(min_cluster_size=20, min_samples=8, copy=True).fit(X_scaled)
    return hdb.labels_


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
    print("✅ All Lesson 06.1 Solution assertions passed!")
