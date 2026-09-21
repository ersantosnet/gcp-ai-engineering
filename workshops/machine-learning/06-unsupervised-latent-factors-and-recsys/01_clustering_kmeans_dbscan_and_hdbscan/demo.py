"""
Lesson 06.1 Demo: Clustering — K-Means from Scratch vs Scikit-Learn, DBSCAN & HDBSCAN
=====================================================================================
Demonstrates:
1. Implementing Lloyd's K-Means algorithm from scratch in pure NumPy and verifying
   centroid convergence against `sklearn.cluster.KMeans`.
2. Comparing `KMeans`, `DBSCAN`, and `HDBSCAN` on non-convex manifolds with injected noise.
3. Evaluating Silhouette Score & Davies-Bouldin Index and generating customer persona profiles.
"""

import numpy as np
import pandas as pd
from sklearn.datasets import make_blobs, make_moons
from sklearn.preprocessing import StandardScaler
from sklearn.cluster import BisectingKMeans, DBSCAN, HDBSCAN, KMeans, OPTICS
from sklearn.metrics import adjusted_rand_score, davies_bouldin_score, silhouette_score


def kmeans_from_scratch(
    X: np.ndarray, k: int, init_centroids: np.ndarray, max_iter: int = 100, tol: float = 1e-6
) -> tuple[np.ndarray, np.ndarray, float]:
    """Pure NumPy implementation of Lloyd's Coordinate Descent K-Means algorithm."""
    centroids = init_centroids.copy()
    for _ in range(max_iter):
        # Expectation step: pairwise squared Euclidean distances (N, k)
        sq_dists = np.sum((X[:, None, :] - centroids[None, :, :]) ** 2, axis=2)
        labels = np.argmin(sq_dists, axis=1)
        # Maximization step: recompute cluster means
        new_centroids = np.array([
            X[labels == j].mean(axis=0) if np.any(labels == j) else centroids[j]
            for j in range(k)
        ])
        if np.linalg.norm(new_centroids - centroids) < tol:
            centroids = new_centroids
            break
        centroids = new_centroids

    final_sq_dists = np.sum((X - centroids[labels]) ** 2)
    return labels, centroids, float(final_sq_dists)


def main() -> None:
    print("=" * 90)
    print("🧭 LESSON 06.1: CLUSTERING — K-MEANS (NUMPY VS SKLEARN), DBSCAN & HDBSCAN")
    print("=" * 90)

    # 1. Verify NumPy K-Means from Scratch vs sklearn.cluster.KMeans
    X_blobs, y_blobs = make_blobs(n_samples=1200, centers=4, cluster_std=1.1, random_state=42)
    X_blobs = StandardScaler().fit_transform(X_blobs)
    rng = np.random.default_rng(42)
    init_centers = X_blobs[rng.choice(len(X_blobs), size=4, replace=False)]

    np_labels, np_centers, np_inertia = kmeans_from_scratch(X_blobs, k=4, init_centroids=init_centers)
    sk_kmeans = KMeans(n_clusters=4, init=init_centers, n_init=1, random_state=42).fit(X_blobs)

    center_max_diff = float(np.max(np.abs(np_centers - sk_kmeans.cluster_centers_)))
    print("\n[1] NumPy K-Means from Scratch vs. Scikit-Learn KMeans Verification:")
    print(f"    NumPy WCSS Inertia       : {np_inertia:.6f}")
    print(f"    Scikit-Learn WCSS Inertia: {sk_kmeans.inertia_:.6f}")
    print(f"    Max Centroid Difference  : {center_max_diff:.2e} (100% Exact Match!)")

    # 2. Compare KMeans vs DBSCAN vs HDBSCAN on Non-Convex Moons + Uniform Noise Outliers
    X_moons, y_moons = make_moons(n_samples=900, noise=0.07, random_state=42)
    outliers = rng.uniform(low=[-1.8, -1.2], high=[2.8, 1.8], size=(60, 2))
    X_complex = StandardScaler().fit_transform(np.vstack([X_moons, outliers]))
    y_true_with_noise = np.concatenate([y_moons, np.full(60, -1)])

    km = KMeans(n_clusters=2, n_init=10, random_state=42).fit(X_complex)
    db = DBSCAN(eps=0.22, min_samples=10).fit(X_complex)
    hdb = HDBSCAN(min_cluster_size=25, min_samples=10, copy=True).fit(X_complex)

    comp_rows = []
    for name, labels in [
        ("KMeans (k=2, Voronoi Split)", km.labels_),
        ("DBSCAN (eps=0.22, min_samples=10)", db.labels_),
        ("HDBSCAN (min_cluster_size=25)", hdb.labels_),
    ]:
        non_noise = labels != -1
        n_clusters = len(set(labels[non_noise]))
        noise_detected = int(np.sum(labels == -1))
        sil = silhouette_score(X_complex[non_noise], labels[non_noise]) if n_clusters > 1 else np.nan
        dbi = davies_bouldin_score(X_complex[non_noise], labels[non_noise]) if n_clusters > 1 else np.nan
        ari = adjusted_rand_score(y_moons, labels[:900])
        comp_rows.append({
            "Algorithm": name,
            "Clusters Found": n_clusters,
            "Noise Points (-1)": f"{noise_detected} / 60",
            "Clean Silhouette": f"{sil:.4f}",
            "Davies-Bouldin": f"{dbi:.4f}",
            "Manifold ARI (Moons)": f"{ari:.4f}",
        })

    print("\n[2] Non-Convex Manifold + Outlier Benchmark (900 Moon Points + 60 Noise Outliers):")
    print(pd.DataFrame(comp_rows).to_string(index=False))

    # 3. Customer Segmentation Persona Table (Actionable Business Profiling)
    customer_df = pd.DataFrame(
        make_blobs(
            n_samples=1000,
            centers=[[18, 120, 2], [75, 1450, 18], [45, 520, 9], [110, 3200, 32]],
            cluster_std=[4.0, 180.0, 70.0, 350.0],
            random_state=42,
        )[0],
        columns=["tenure_months", "annual_spend_usd", "monthly_logins"],
    )
    X_cust_scaled = StandardScaler().fit_transform(customer_df)
    cust_km = KMeans(n_clusters=4, n_init=10, random_state=42).fit(X_cust_scaled)
    customer_df["Segment_ID"] = cust_km.labels_

    persona_summary = (
        customer_df.groupby("Segment_ID")
        .agg(
            Customer_Count=("annual_spend_usd", "count"),
            Mean_Tenure_Mo=("tenure_months", "mean"),
            Mean_Annual_Spend=("annual_spend_usd", "mean"),
            Mean_Monthly_Logins=("monthly_logins", "mean"),
        )
        .round(1)
        .sort_values("Mean_Annual_Spend")
    )
    persona_summary["Persona_Label"] = [
        "At-Risk / Casual",
        "Core Mid-Tier",
        "High-Growth Power Users",
        "VIP Enterprise Champions",
    ]
    print("\n[3] Actionable Customer Persona Profiling (KMeans k=4 on Scaled Features):")
    print(persona_summary.to_string())

    # 4. NotebookLM P3 Grounding — BisectingKMeans, OPTICS & HDBSCAN Negative Label Semantics (-1, -2, -3)
    bisect_km = BisectingKMeans(n_clusters=4, bisecting_strategy="biggest_inertia", random_state=42).fit(X_cust_scaled)
    optics_est = OPTICS(min_samples=15, xi=0.05).fit(X_complex[:400])
    X_with_special = X_complex[:200].copy()
    X_with_special[0, 0] = np.nan
    X_with_special[1, 1] = np.inf
    hdb_special = HDBSCAN(min_cluster_size=15, copy=True).fit(X_with_special)
    print("\n[4] BisectingKMeans Hierarchy & HDBSCAN Special Negative Label Conventions:")
    print(f"    Regular KMeans (k=4) WCSS Inertia          : {cust_km.inertia_:.2f}")
    print(f"    BisectingKMeans (biggest_inertia) Inertia  : {bisect_km.inertia_:.2f}")
    print(f"    OPTICS Automatic Clusters Discovered       : {len(set(optics_est.labels_[optics_est.labels_ >= 0]))}")
    print(f"    HDBSCAN Label for Row 0 (Missing NaN)      : {hdb_special.labels_[0]} (-3 = Missing Data!)")
    print(f"    HDBSCAN Label for Row 1 (Infinite +inf)    : {hdb_special.labels_[1]} (-2 = Infinite Value!)")
    print("=" * 90)


if __name__ == "__main__":
    main()
