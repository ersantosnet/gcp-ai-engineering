"""Solutions to the two challenges of Folder 03 · Notebook 01 (k-Means from scratch).

Run from `learning/`:

    uv run python 03-unsupervised-learning/challenges/solutions/01_solutions.py

Challenge 1 — Weighted k-means from scratch: add sample weights to update, inertia, Lloyd and k-means++,
with exact parity against `KMeans(..., sample_weight=w)` and verification of integer weights as row duplication.
Challenge 2 — Mini-batch k-means from scratch (Sculley 2010): per-center learning rate 1 / count, compared
with full Lloyd and `MiniBatchKMeans` on 100,000-point blobs.
"""

import learnkit  # noqa: I001  (import learnkit first: it points every cache at learning/.cache)

import matplotlib

matplotlib.use("Agg")  # headless (repo rule 04)

import numpy as np
from sklearn.cluster import KMeans, MiniBatchKMeans, kmeans_plusplus
from sklearn.datasets import make_blobs
from sklearn.metrics import adjusted_rand_score


def sq_dists(X: np.ndarray, C: np.ndarray) -> np.ndarray:
    """Squared Euclidean distances between every row of X (n × d) and C (k × d)."""
    d2 = (X**2).sum(axis=1)[:, None] - 2.0 * X @ C.T + (C**2).sum(axis=1)[None, :]
    return np.maximum(d2, 0.0)


def weighted_update(X: np.ndarray, labels: np.ndarray, w: np.ndarray, C_old: np.ndarray) -> np.ndarray:
    """Move every centroid to the weighted mean of its assigned points."""
    k = len(C_old)
    weights_sum = np.bincount(labels, weights=w, minlength=k)
    weighted_sums = np.zeros_like(C_old, dtype=float)
    np.add.at(weighted_sums, labels, X * w[:, None])
    C = np.array(C_old, dtype=float)
    filled = weights_sum > 0
    C[filled] = weighted_sums[filled] / weights_sum[filled, None]
    return C


def weighted_inertia(X: np.ndarray, C: np.ndarray, labels: np.ndarray, w: np.ndarray) -> float:
    """Within-cluster weighted sum of squared distances Σᵢ wᵢ ‖xᵢ − c_label(i)‖²."""
    return float((w * ((X - C[labels])**2).sum(axis=1)).sum())


def weighted_lloyd(X: np.ndarray, C0: np.ndarray, w: np.ndarray, max_iter: int = 300) -> tuple[np.ndarray, np.ndarray, int]:
    """Lloyd's algorithm with sample weights; strict convergence when assignments stabilize."""
    C, labels = np.array(C0, dtype=float), None
    for n_iter in range(1, max_iter + 1):
        D = sq_dists(X, C)
        new = np.argmin(D, axis=1)
        C = weighted_update(X, new, w, C)
        if labels is not None and np.array_equal(new, labels):
            return C, new, n_iter
        labels = new
    return C, np.argmin(sq_dists(X, C), axis=1), max_iter


def weighted_kmeans_pp(X: np.ndarray, k: int, w: np.ndarray, seed: int = 42) -> tuple[np.ndarray, np.ndarray]:
    """k-means++ seeding with sample weights: first center ~ w / w.sum(), subsequent ~ w * D^2."""
    rs = np.random.RandomState(seed)
    n = len(X)
    trials = 2 + int(np.log(k))
    w_norm = w / w.sum()
    idx = [int(rs.choice(n, p=w_norm))]
    closest = sq_dists(X, X[idx])[:, 0]
    for _ in range(1, k):
        weights = w * closest
        p_cum = np.cumsum(weights)
        p_total = p_cum[-1]
        uniforms = rs.uniform(size=trials) * p_total
        candidates = np.minimum(np.searchsorted(p_cum, uniforms), n - 1)

        d2_if = np.minimum(closest, sq_dists(X, X[candidates]).T)  # (trials, n)
        weighted_loss = (d2_if * w[None, :]).sum(axis=1)
        best = int(np.argmin(weighted_loss))
        idx.append(int(candidates[best]))
        closest = d2_if[best]
    return X[idx].copy(), np.array(idx)


def sculley_minibatch_kmeans(
    X: np.ndarray, k: int, batch_size: int = 512, n_batches: int = 100, seed: int = 42
) -> tuple[np.ndarray, np.ndarray]:
    """Mini-batch k-means (Sculley 2010): per-center learning rate 1 / count."""
    rs = np.random.RandomState(seed)
    C0, _ = kmeans_plusplus(X[:5000], k, random_state=seed)
    C = C0.copy()
    v = np.zeros(k, dtype=float)

    for _ in range(n_batches):
        batch_idx = rs.choice(len(X), size=batch_size, replace=False)
        X_b = X[batch_idx]
        dists = sq_dists(X_b, C)
        b_labels = np.argmin(dists, axis=1)
        for x, c_idx in zip(X_b, b_labels, strict=True):
            v[c_idx] += 1
            eta = 1.0 / v[c_idx]
            C[c_idx] = (1.0 - eta) * C[c_idx] + eta * x

    final_labels = np.argmin(sq_dists(X, C), axis=1)
    return C, final_labels


def challenge_1() -> None:
    """Weighted k-means: parity against KMeans(..., sample_weight=w) and equivalence to row duplication."""
    print("--- Challenge 1: Weighted k-Means from Scratch ---")
    learnkit.seed_everything(42)
    X, _ = make_blobs(n_samples=300, n_features=4, centers=3, random_state=42)
    w = np.random.RandomState(42).randint(1, 6, size=len(X)).astype(float)

    # 1. Exact start from kmeans_plusplus
    C0, _ = kmeans_plusplus(X, 3, sample_weight=w, random_state=42)
    ref_km = KMeans(n_clusters=3, init=C0.copy(), n_init=1, tol=0, max_iter=300, random_state=42).fit(
        X, sample_weight=w
    )

    C_scratch, lab_scratch, n_iter = weighted_lloyd(X, C0, w)
    inert_scratch = weighted_inertia(X, C_scratch, lab_scratch, w)

    ari = adjusted_rand_score(lab_scratch, ref_km.labels_)
    print(f"Parity vs KMeans: ARI = {ari:.4f}, scratch inertia = {inert_scratch:.2f}, ref inertia = {ref_km.inertia_:.2f}")
    learnkit.check(ari == 1.0, f"Weighted Lloyd matched KMeans assignments exactly (ARI = {ari:.4f})")
    learnkit.assert_close(inert_scratch, ref_km.inertia_, rtol=1e-6, atol=1e-6, name="Weighted inertia vs ref KMeans")

    # 2. Integer weights as row duplication test
    int_w = np.array([1, 2, 3, 1, 2], dtype=int)
    X_toy = np.array([[0.0, 0.0], [1.0, 1.0], [5.0, 5.0], [5.2, 4.8], [0.1, 0.2]])
    X_dup = np.repeat(X_toy, int_w, axis=0)

    C0_toy = np.array([[0.0, 0.0], [5.0, 5.0]])
    C_w, lab_w, _ = weighted_lloyd(X_toy, C0_toy, int_w.astype(float))
    C_dup, lab_dup, _ = weighted_lloyd(X_dup, C0_toy, np.ones(len(X_dup)))

    learnkit.assert_close(C_w, C_dup, rtol=1e-8, atol=1e-8, name="Weighted centroids equal duplicated row centroids")
    inert_w = weighted_inertia(X_toy, C_w, lab_w, int_w.astype(float))
    inert_dup = weighted_inertia(X_dup, C_dup, lab_dup, np.ones(len(X_dup)))
    learnkit.assert_close(inert_w, inert_dup, rtol=1e-8, atol=1e-8, name="Weighted inertia equals duplicated row inertia")
    print("Integer weight equivalence to row duplication verified.")


def challenge_2() -> None:
    """Mini-batch k-means from scratch: Sculley 2010 vs full Lloyd and MiniBatchKMeans."""
    print("\n--- Challenge 2: Mini-batch k-Means (Sculley 2010) ---")
    learnkit.seed_everything(42)
    n_pts = 100_000
    X, _ = make_blobs(n_samples=n_pts, n_features=2, centers=4, cluster_std=1.0, random_state=42)

    k = 4
    batch_size = 512
    n_batches = 60

    C_mbk, lab_mbk = sculley_minibatch_kmeans(X, k=k, batch_size=batch_size, n_batches=n_batches, seed=42)
    inert_mbk = float(((X - C_mbk[lab_mbk])**2).sum())

    # Sklearn MiniBatchKMeans
    sk_mbk = MiniBatchKMeans(
        n_clusters=k, batch_size=batch_size, max_iter=n_batches, n_init=1, random_state=42
    ).fit(X)

    # Full batch KMeans on subsample for baseline comparison
    sk_full = KMeans(n_clusters=k, n_init=10, random_state=42).fit(X[:10_000])
    inert_full = float(((X - sk_full.cluster_centers_[np.argmin(sq_dists(X, sk_full.cluster_centers_), axis=1)])**2).sum())

    points_seen = batch_size * n_batches
    print(f"Points seen by mini-batch: {points_seen:,} / {n_pts:,} ({points_seen / n_pts * 100:.1f}%)")
    print(f"Inertia on 100k points: Sculley scratch = {inert_mbk:,.0f}, sklearn MBK = {sk_mbk.inertia_:,.0f}, full Lloyd = {inert_full:,.0f}")

    rel_diff = abs(inert_mbk - inert_full) / inert_full
    learnkit.check(rel_diff < 0.05, f"Mini-batch inertia within 5% of full-batch ({rel_diff*100:.2f}%)")
    print("Mini-batch efficiency and convergence verified.")


if __name__ == "__main__":
    challenge_1()
    challenge_2()
    print("✅ Notebook 01 challenge solutions passed")
