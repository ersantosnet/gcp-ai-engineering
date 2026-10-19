"""Solutions to the two challenges of Folder 03 · Notebook 03 (dimensionality reduction).

Run from `learning/`:

    uv run python 03-unsupervised-learning/challenges/solutions/03_solutions.py

Challenge 1 — SVD PCA from scratch with sign alignment: exact parity vs `sklearn.decomposition.PCA`
(`max_abs_diff < 1e-6` up to column sign) on digits, plus out-of-sample projection verification.
Challenge 2 — Trustworthiness from scratch ($T(k)$ definition): match `sklearn.manifold.trustworthiness`
to machine precision, and evaluate neighborhood preservation across PCA, t-SNE, and UMAP embeddings.
"""

import learnkit  # noqa: I001  (import learnkit first: it points every cache at learning/.cache)

import matplotlib

matplotlib.use("Agg")  # headless (repo rule 04)

import numpy as np
import umap
from sklearn.datasets import load_digits
from sklearn.decomposition import PCA
from sklearn.manifold import TSNE, trustworthiness
from sklearn.model_selection import train_test_split


class ScratchPCA:
    """PCA via SVD from scratch, following scikit-learn's svd_flip sign convention."""

    def __init__(self, n_components: int = 2):
        self.n_components = n_components

    def fit(self, X: np.ndarray) -> "ScratchPCA":
        X = np.asarray(X, dtype=float)
        self.mean_ = X.mean(axis=0)
        Xc = X - self.mean_
        n, d = Xc.shape

        _, S, Vt = np.linalg.svd(Xc, full_matrices=False)
        # scikit-learn svd_flip: enforce that the largest absolute value in each row of Vt is positive
        max_abs_cols = np.argmax(np.abs(Vt[: self.n_components]), axis=1)
        signs = np.sign(Vt[: self.n_components, max_abs_cols][np.arange(self.n_components), np.arange(self.n_components)])
        signs[signs == 0] = 1.0

        self.components_ = Vt[: self.n_components] * signs[:, None]
        self.singular_values_ = S[: self.n_components]
        self.explained_variance_ = (S[: self.n_components] ** 2) / (n - 1)
        total_var = (S**2).sum() / (n - 1)
        self.explained_variance_ratio_ = self.explained_variance_ / total_var
        return self

    def transform(self, X: np.ndarray) -> np.ndarray:
        X = np.asarray(X, dtype=float)
        return (X - self.mean_) @ self.components_.T

    def inverse_transform(self, X_trans: np.ndarray) -> np.ndarray:
        return X_trans @ self.components_ + self.mean_


def scratch_trustworthiness(X: np.ndarray, X_embedded: np.ndarray, n_neighbors: int = 5) -> float:
    """Trustworthiness from scratch: penalizes points placed closer in the map than in the original space."""
    X, X_embedded = np.asarray(X, dtype=float), np.asarray(X_embedded, dtype=float)
    n = len(X)

    # Pairwise distances
    sq_high = (X**2).sum(axis=1)[:, None] - 2.0 * X @ X.T + (X**2).sum(axis=1)[None, :]
    D_high = np.sqrt(np.maximum(sq_high, 0.0))

    sq_low = (X_embedded**2).sum(axis=1)[:, None] - 2.0 * X_embedded @ X_embedded.T + (X_embedded**2).sum(axis=1)[None, :]
    D_low = np.sqrt(np.maximum(sq_low, 0.0))

    np.fill_diagonal(D_high, np.inf)
    np.fill_diagonal(D_low, np.inf)

    # High-dimensional ranks (1-based, excluding self)
    rank_high = np.argsort(np.argsort(D_high, axis=1), axis=1) + 1
    # Low-dimensional k nearest neighbors
    nn_low = np.argsort(D_low, axis=1)[:, :n_neighbors]

    penalty = 0.0
    for i in range(n):
        for j in nn_low[i]:
            r = rank_high[i, j]
            if r > n_neighbors:
                penalty += (r - n_neighbors)

    norm = 2.0 / (n * n_neighbors * (2 * n - 3 * n_neighbors - 1))
    return float(1.0 - norm * penalty)


def challenge_1() -> None:
    """SVD PCA from scratch: exact parity against PCA on train and out-of-sample test splits."""
    print("--- Challenge 1: SVD PCA from Scratch ---")
    learnkit.seed_everything(42)
    X, _ = load_digits(return_X_y=True)
    X_train, X_test = train_test_split(X, test_size=0.3, random_state=42)

    k = 10
    scratch_pca = ScratchPCA(n_components=k).fit(X_train)
    ref_pca = PCA(n_components=k, svd_solver="full").fit(X_train)

    # Parity on explained variance
    learnkit.assert_close(
        scratch_pca.explained_variance_ratio_,
        ref_pca.explained_variance_ratio_,
        rtol=1e-6,
        atol=1e-6,
        name="Explained variance ratio vs PCA",
    )

    # Parity on training projections
    train_proj_scratch = scratch_pca.transform(X_train)
    train_proj_ref = ref_pca.transform(X_train)
    diff_train = np.max(np.abs(train_proj_scratch - train_proj_ref))
    print(f"Train projection max abs diff vs PCA: {diff_train:.2e}")
    learnkit.check(diff_train < 1e-6, f"Train projection matches sklearn PCA (diff = {diff_train:.2e} < 1e-6)")

    # Parity on out-of-sample test projections
    test_proj_scratch = scratch_pca.transform(X_test)
    test_proj_ref = ref_pca.transform(X_test)
    diff_test = np.max(np.abs(test_proj_scratch - test_proj_ref))
    print(f"Out-of-sample test projection max abs diff: {diff_test:.2e}")
    learnkit.check(diff_test < 1e-6, f"Out-of-sample projection matches sklearn PCA (diff = {diff_test:.2e} < 1e-6)")

    # Reconstruction error check
    recon_train = scratch_pca.inverse_transform(train_proj_scratch)
    recon_mse = float(((X_train - recon_train) ** 2).mean())
    print(f"PCA k={k} reconstruction MSE on digits: {recon_mse:.2f}")
    learnkit.check(recon_mse < 15.0, "Reconstruction MSE within expected range for 10 components")


def challenge_2() -> None:
    """Trustworthiness from scratch vs sklearn, and comparison across PCA, t-SNE, and UMAP."""
    print("\n--- Challenge 2: Trustworthiness & Manifold Comparison ---")
    learnkit.seed_everything(42)
    X, _ = load_digits(return_X_y=True)
    # Use 300 digits for fast, deterministic evaluation
    X_sub = X[:300]

    # Embeddings
    pca_2d = PCA(n_components=2, random_state=42).fit_transform(X_sub)
    tsne_2d = TSNE(n_components=2, perplexity=30, max_iter=500, random_state=42).fit_transform(X_sub)
    umap_2d = umap.UMAP(n_components=2, n_neighbors=15, min_dist=0.1, random_state=42).fit_transform(X_sub)

    # 1. Scratch vs Sklearn trustworthiness on PCA
    t_scratch = scratch_trustworthiness(X_sub, pca_2d, n_neighbors=5)
    t_sklearn = trustworthiness(X_sub, pca_2d, n_neighbors=5)
    diff_t = abs(t_scratch - t_sklearn)
    print(f"Trustworthiness PCA: scratch = {t_scratch:.6f}, sklearn = {t_sklearn:.6f}, diff = {diff_t:.2e}")
    learnkit.check(diff_t < 1e-10, f"Trustworthiness matches sklearn to 1e-10 (diff = {diff_t:.2e})")

    # 2. Evaluate across PCA, t-SNE, and UMAP
    t_tsne = float(trustworthiness(X_sub, tsne_2d, n_neighbors=5))
    t_umap = float(trustworthiness(X_sub, umap_2d, n_neighbors=5))
    print(f"Trustworthiness (k=5): PCA = {t_sklearn:.3f}, t-SNE = {t_tsne:.3f}, UMAP = {t_umap:.3f}")

    # Manifold techniques preserve local neighborhoods significantly better than linear PCA
    learnkit.check(t_tsne > t_sklearn, f"t-SNE local trustworthiness exceeds PCA ({t_tsne:.3f} > {t_sklearn:.3f})")
    learnkit.check(t_umap > t_sklearn, f"UMAP local trustworthiness exceeds PCA ({t_umap:.3f} > {t_sklearn:.3f})")
    print("Neighborhood preservation comparison verified.")


if __name__ == "__main__":
    challenge_1()
    challenge_2()
    print("✅ Notebook 03 challenge solutions passed")
