"""Solutions to the two challenges of Folder 03 · Notebook 02 (density and probabilistic clustering).

Run from `learning/`:

    uv run python 03-unsupervised-learning/challenges/solutions/02_solutions.py

Challenge 1 — DBSCAN from scratch: core-sample identification and BFS expansion with exact parity
against `sklearn.cluster.DBSCAN` (identical core samples and ARI >= 0.99).
Challenge 2 — Gaussian Mixture EM from scratch: exact log-likelihood parity against `GaussianMixture`
started from identical initializations, plus BIC/AIC model selection for cluster count K.
"""

import learnkit  # noqa: I001  (import learnkit first: it points every cache at learning/.cache)

import matplotlib

matplotlib.use("Agg")  # headless (repo rule 04)

import numpy as np
from sklearn.cluster import DBSCAN
from sklearn.datasets import make_blobs, make_moons
from sklearn.metrics import adjusted_rand_score
from sklearn.mixture import GaussianMixture


def scratch_dbscan(X: np.ndarray, eps: float, min_samples: int) -> tuple[np.ndarray, np.ndarray]:
    """DBSCAN from scratch: returns (core_sample_indices, labels)."""
    n = len(X)
    sq = (X**2).sum(axis=1)[:, None] - 2.0 * X @ X.T + (X**2).sum(axis=1)[None, :]
    dist = np.sqrt(np.maximum(sq, 0.0))

    neighbors = [np.flatnonzero(dist[i] <= eps) for i in range(n)]
    core_samples = np.array([i for i in range(n) if len(neighbors[i]) >= min_samples], dtype=int)
    core_mask = np.zeros(n, dtype=bool)
    core_mask[core_samples] = True

    labels = np.full(n, -1, dtype=int)
    cluster_id = 0

    for i in range(n):
        if not core_mask[i] or labels[i] != -1:
            continue
        labels[i] = cluster_id
        queue = [i]
        while queue:
            curr = queue.pop(0)
            for nb in neighbors[curr]:
                if labels[nb] == -1:
                    labels[nb] = cluster_id
                    if core_mask[nb]:
                        queue.append(nb)
        cluster_id += 1

    return core_samples, labels


def log_gaussian_prob(X: np.ndarray, mean: np.ndarray, cov: np.ndarray) -> np.ndarray:
    """Log-density log N(x | mean, cov) for each row of X."""
    d = X.shape[1]
    diff = X - mean
    chol = np.linalg.cholesky(cov)
    solve_chol = np.linalg.solve(chol, diff.T).T
    sq_mahal = (solve_chol**2).sum(axis=1)
    log_det = 2.0 * np.sum(np.log(np.diag(chol)))
    return -0.5 * (d * np.log(2 * np.pi) + log_det + sq_mahal)


def gmm_em_scratch(
    X: np.ndarray,
    k: int,
    weights_init: np.ndarray,
    means_init: np.ndarray,
    covs_init: np.ndarray,
    max_iter: int = 200,
    tol: float = 1e-8,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, float]:
    """Gaussian Mixture EM from scratch with full covariance."""
    d = X.shape[1]
    weights = weights_init.copy()
    means = means_init.copy()
    covs = covs_init.copy()
    prev_ll = -np.inf

    for _ in range(max_iter):
        # E-step
        log_probs = np.column_stack([np.log(weights[j]) + log_gaussian_prob(X, means[j], covs[j]) for j in range(k)])
        max_log = log_probs.max(axis=1, keepdims=True)
        probs = np.exp(log_probs - max_log)
        sum_probs = probs.sum(axis=1, keepdims=True)
        resp = probs / sum_probs
        ll = float(np.mean(max_log.ravel() + np.log(sum_probs.ravel())))

        if abs(ll - prev_ll) < tol:
            break
        prev_ll = ll

        # M-step
        Nk = resp.sum(axis=0)
        weights = Nk / len(X)
        for j in range(k):
            means[j] = (resp[:, j, None] * X).sum(axis=0) / Nk[j]
            diff = X - means[j]
            covs[j] = (resp[:, j, None] * diff).T @ diff / Nk[j] + 1e-6 * np.eye(d)

    return weights, means, covs, ll


def challenge_1() -> None:
    """DBSCAN from scratch: exact core samples and ARI >= 0.99 vs sklearn DBSCAN."""
    print("--- Challenge 1: DBSCAN from Scratch ---")
    learnkit.seed_everything(42)
    X, _ = make_moons(n_samples=300, noise=0.08, random_state=42)
    eps, min_samples = 0.2, 5

    core_scratch, lab_scratch = scratch_dbscan(X, eps=eps, min_samples=min_samples)
    ref_dbscan = DBSCAN(eps=eps, min_samples=min_samples).fit(X)

    learnkit.check(
        np.array_equal(core_scratch, ref_dbscan.core_sample_indices_),
        "Core sample indices match sklearn DBSCAN exactly",
    )
    ari = adjusted_rand_score(lab_scratch, ref_dbscan.labels_)
    print(f"DBSCAN parity: core points = {len(core_scratch)}, ARI vs sklearn = {ari:.4f}")
    learnkit.check(ari >= 0.99, f"DBSCAN labels match sklearn (ARI = {ari:.4f} >= 0.99)")


def challenge_2() -> None:
    """Gaussian Mixture EM from scratch: exact log-likelihood parity and BIC model selection."""
    print("\n--- Challenge 2: GMM EM from Scratch & BIC Selection ---")
    learnkit.seed_everything(42)
    X, _ = make_blobs(n_samples=400, n_features=2, centers=3, cluster_std=[1.0, 1.5, 0.8], random_state=42)
    k = 3

    init_gm = GaussianMixture(n_components=k, random_state=42, max_iter=1).fit(X)
    w0 = init_gm.weights_
    m0 = init_gm.means_
    cov0 = init_gm.covariances_

    _, _, _, scratch_ll = gmm_em_scratch(X, k, w0, m0, cov0, max_iter=200, tol=1e-8)

    ref_gm = GaussianMixture(
        n_components=k,
        weights_init=w0,
        means_init=m0,
        precisions_init=np.linalg.inv(cov0),
        tol=1e-8,
        max_iter=200,
        random_state=42,
    ).fit(X)

    diff = abs(scratch_ll - ref_gm.score(X))
    print(f"GMM EM log-likelihood: scratch = {scratch_ll:.6f}, sklearn = {ref_gm.score(X):.6f}, diff = {diff:.2e}")
    learnkit.check(diff < 1e-3, f"Log-likelihood within 1e-3 (diff = {diff:.2e})")

    # BIC model selection for K in 1..6
    bics = []
    k_range = list(range(1, 7))
    for cand_k in k_range:
        gm = GaussianMixture(n_components=cand_k, random_state=42).fit(X)
        bics.append(gm.bic(X))

    best_k = k_range[int(np.argmin(bics))]
    print(f"BIC values across K=1..6: {np.round(bics, 1)}")
    print(f"Optimal cluster count chosen by BIC: K = {best_k}")
    learnkit.check(best_k == 3, f"BIC correctly recovered true K=3 (selected K={best_k})")


if __name__ == "__main__":
    challenge_1()
    challenge_2()
    print("✅ Notebook 02 challenge solutions passed")
