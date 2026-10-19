"""Solutions to the challenges of 05_linear_algebra_for_embeddings.ipynb.

Run from learning/: uv run --offline python 00-math-for-ai/challenges/solutions/05_solutions.py
"""

from __future__ import annotations

import learnkit  # noqa: I001
import matplotlib

matplotlib.use("Agg")  # headless (repo rule 04 & Q13)

import matplotlib.pyplot as plt  # noqa: E402, I001
import numpy as np  # noqa: E402, I001

# --------------------------------------------------------------------------------------------
# Challenge 1 — Halko–Martinsson–Tropp Randomized SVD for Fast Matrix Approximation
# --------------------------------------------------------------------------------------------
def randomized_svd(
    A: np.ndarray,
    rank: int,
    n_oversamples: int = 5,
    n_subspace_iters: int = 2,
    seed: int = 42,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Halko-Martinsson-Tropp randomized SVD algorithm from scratch.

    Returns:
        U_r: (m, r) left singular vectors
        s_r: (r,) singular values
        Vt_r: (r, n) right singular vectors
    """
    local_rng = np.random.default_rng(seed)
    m, n = A.shape
    k = min(rank + n_oversamples, min(m, n))

    # 1. Random Gaussian test matrix Omega of shape (n, k)
    Omega = local_rng.standard_normal((n, k))

    # 2. Form sample matrix Y = A @ Omega
    Y = A @ Omega

    # Optional power iterations to accentuate dominant singular vectors
    for _ in range(n_subspace_iters):
        Y = A @ (A.T @ Y)

    # 3. Orthonormalize Y to obtain orthonormal basis Q for range(A)
    Q, _ = np.linalg.qr(Y)

    # 4. Project A into the low-dimensional subspace: B = Q.T @ A of shape (k, n)
    B = Q.T @ A

    # 5. Compute deterministic SVD on the tiny matrix B
    U_tilde, s, Vt = np.linalg.svd(B, full_matrices=False)

    # 6. Reconstruct left singular vectors: U = Q @ U_tilde
    U = Q @ U_tilde

    # Truncate to exact target rank r
    return U[:, :rank], s[:rank], Vt[:rank, :]


def challenge_1() -> None:
    """Implement and verify randomized SVD against deterministic full SVD."""
    print("--- Running Challenge 1: Randomized SVD ---")
    local_rng = np.random.default_rng(42)
    m_dim, n_dim = 200, 100
    r_target = 8

    # Generate low-rank synthetic matrix with noise
    U_true = local_rng.standard_normal((m_dim, 10))
    V_true = local_rng.standard_normal((10, n_dim))
    A_mat = U_true @ V_true + local_rng.normal(scale=0.01, size=(m_dim, n_dim))

    # Full deterministic SVD
    U_det, s_det, Vt_det = np.linalg.svd(A_mat, full_matrices=False)
    A_det_recon = U_det[:, :r_target] @ np.diag(s_det[:r_target]) @ Vt_det[:r_target, :]
    err_det = float(np.linalg.norm(A_mat - A_det_recon, "fro"))

    # Randomized SVD
    U_rand, s_rand, Vt_rand = randomized_svd(A_mat, rank=r_target, n_oversamples=5, seed=42)
    A_rand_recon = U_rand @ np.diag(s_rand) @ Vt_rand
    err_rand = float(np.linalg.norm(A_mat - A_rand_recon, "fro"))

    print(f"Deterministic SVD rank-{r_target} Frobenius error: {err_det:.5f}")
    print(f"Randomized SVD rank-{r_target} Frobenius error:    {err_rand:.5f}")

    # Randomized error should be within 2% of the theoretical minimum
    learnkit.assert_close(err_rand, err_det, rtol=0.02, name="Randomized SVD reconstruction error matches full SVD")
    # Singular values should match very closely
    learnkit.assert_close(s_rand, s_det[:r_target], rtol=0.01, name="Randomized singular values match exact singular values")
    print("✅ Challenge 1 solved: Randomized SVD matches theoretical bounds")


# --------------------------------------------------------------------------------------------
# Challenge 2 — Cosine Similarity vs Dot Product & Euclidean Distance in Normalized Spaces
# --------------------------------------------------------------------------------------------
def challenge_2() -> None:
    """Prove and verify ||u - v||^2 = 2 - 2 * cos(u, v) and top-k retrieval equivalence."""
    print("--- Running Challenge 2: Geometric Equivalence in Normalized Spaces ---")
    local_rng = np.random.default_rng(99)
    n_vectors = 500
    d_dim = 64

    # Raw embedding vectors
    raw_embeddings = local_rng.standard_normal((n_vectors, d_dim))
    # L2 normalize vectors to unit sphere: ||x||_2 = 1.0
    norms = np.linalg.norm(raw_embeddings, axis=1, keepdims=True)
    embeddings = raw_embeddings / norms

    # Query vector
    query_raw = local_rng.standard_normal((1, d_dim))
    query = query_raw / np.linalg.norm(query_raw)

    # 1. Cosine similarity: <u, v> because ||u|| = ||v|| = 1
    cos_sims = (embeddings @ query.T).ravel()

    # 2. Squared Euclidean distance: ||u - v||^2
    diffs = embeddings - query
    sq_euclidean_dists = np.sum(diffs * diffs, axis=1)

    # Theoretical relationship: ||u - v||^2 == 2 - 2 * cos(u, v)
    theoretical_sq_dists = 2.0 - 2.0 * cos_sims
    learnkit.assert_close(sq_euclidean_dists, theoretical_sq_dists, atol=1e-12, name="Euclidean distance identity holds exactly")

    # 3. Top-k ranking equivalence
    k = 10
    top_k_cosine = np.argsort(cos_sims)[::-1][:k]  # Largest cosine similarity first
    top_k_euclidean = np.argsort(sq_euclidean_dists)[:k]  # Smallest Euclidean distance first

    print(f"Top-{k} nearest neighbor indices by Cosine Similarity:   {list(top_k_cosine)}")
    print(f"Top-{k} nearest neighbor indices by Euclidean Distance:  {list(top_k_euclidean)}")

    assert np.array_equal(top_k_cosine, top_k_euclidean), "Cosine and Euclidean rankings must be strictly identical!"

    # Visualize identity
    fig, ax = plt.subplots(figsize=(7, 4.5))
    ax.scatter(cos_sims, sq_euclidean_dists, alpha=0.5, color=learnkit.plots.PALETTE[0], s=15, label="Data points")
    grid_cos = np.linspace(-1, 1, 100)
    ax.plot(grid_cos, 2.0 - 2.0 * grid_cos, color=learnkit.plots.PALETTE[3], lw=2, label="Identity: $d^2 = 2 - 2\\cos(\\theta)$")
    ax.set_xlabel("Cosine Similarity $\\cos(\\theta)$")
    ax.set_ylabel("Squared Euclidean Distance $\\|u - v\\|_2^2$")
    ax.set_title("Exact Geometric Equivalence on the Unit Hypersphere")
    ax.legend()
    ax.grid(True, alpha=0.3)

    out_path = learnkit.artifact_path("00", "05_cosine_euclidean_identity.png")
    fig.savefig(out_path, dpi=100)
    plt.close(fig)

    print(f"✅ Challenge 2 solved: Geometric equivalence verified and saved to {out_path}")


if __name__ == "__main__":
    learnkit.setup()
    challenge_1()
    challenge_2()
    print("🎉 All 05 challenges completed successfully!")
