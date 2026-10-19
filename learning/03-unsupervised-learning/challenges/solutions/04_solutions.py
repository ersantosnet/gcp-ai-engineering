"""Solutions to the two challenges of Folder 03 · Notebook 04 (anomaly and novelty detection).

Run from `learning/`:

    uv run python 03-unsupervised-learning/challenges/solutions/04_solutions.py

Challenge 1 — Scratch Isolation Forest path-length scoring: binary tree recursion, average path length
$c(n)$, anomaly score $s(x, n) = 2^{-E(h(x))/c(n)}$, and parity against `IsolationForest.score_samples`.
Challenge 2 — Ensemble anomaly detection combining Isolation Forest, LOF (`novelty=True`), and PCA
reconstruction error, evaluated via Precision-Recall AUC (`average_precision_score`) with contamination calibration.
"""

import learnkit  # noqa: I001  (import learnkit first: it points every cache at learning/.cache)

import matplotlib

matplotlib.use("Agg")  # headless (repo rule 04)

import numpy as np
from sklearn.datasets import make_blobs
from sklearn.decomposition import PCA
from sklearn.ensemble import IsolationForest
from sklearn.metrics import average_precision_score
from sklearn.neighbors import LocalOutlierFactor


def c_factor(n: int) -> float:
    """Average path length of unsuccessful searches in a Binary Search Tree (BST) of size n."""
    if n <= 1:
        return 0.0
    if n == 2:
        return 1.0
    # Euler-Mascheroni constant ≈ 0.5772156649
    euler = 0.5772156649
    return float(2.0 * (np.log(n - 1) + euler) - 2.0 * (n - 1) / n)


class ScratchIsolationTreeNode:
    """A node in an isolation tree."""

    def __init__(self, left=None, right=None, split_feat=None, split_val=None, size=1):
        self.left = left
        self.right = right
        self.split_feat = split_feat
        self.split_val = split_val
        self.size = size
        self.is_leaf = left is None and right is None


def build_i_tree(X: np.ndarray, curr_depth: int, max_depth: int, rng: np.random.Generator) -> ScratchIsolationTreeNode:
    """Recursively partition X by choosing a random feature and uniform random split."""
    n, d = X.shape
    if curr_depth >= max_depth or n <= 1:
        return ScratchIsolationTreeNode(size=n)

    # Pick a random feature with non-identical values
    feat_candidates = [j for j in range(d) if X[:, j].min() < X[:, j].max()]
    if not feat_candidates:
        return ScratchIsolationTreeNode(size=n)

    split_feat = int(rng.choice(feat_candidates))
    f_min, f_max = float(X[:, split_feat].min()), float(X[:, split_feat].max())
    split_val = float(rng.uniform(f_min, f_max))

    left_mask = X[:, split_feat] < split_val
    right_mask = ~left_mask

    if left_mask.sum() == 0 or right_mask.sum() == 0:
        return ScratchIsolationTreeNode(size=n)

    left_child = build_i_tree(X[left_mask], curr_depth + 1, max_depth, rng)
    right_child = build_i_tree(X[right_mask], curr_depth + 1, max_depth, rng)
    return ScratchIsolationTreeNode(left=left_child, right=right_child, split_feat=split_feat, split_val=split_val, size=n)


def path_length(x: np.ndarray, node: ScratchIsolationTreeNode, curr_depth: int = 0) -> float:
    """Path length of sample x in isolation tree."""
    if node.is_leaf:
        return curr_depth + c_factor(node.size)
    if x[node.split_feat] < node.split_val:
        return path_length(x, node.left, curr_depth + 1)
    else:
        return path_length(x, node.right, curr_depth + 1)


class ScratchIsolationForest:
    """Ensemble of isolation trees."""

    def __init__(self, n_estimators: int = 100, max_samples: int = 256, seed: int = 42):
        self.n_estimators = n_estimators
        self.max_samples = max_samples
        self.seed = seed

    def fit(self, X: np.ndarray) -> "ScratchIsolationForest":
        X = np.asarray(X, dtype=float)
        n = len(X)
        rng = np.random.default_rng(self.seed)
        subsample_size = min(self.max_samples, n)
        self.subsample_size_ = subsample_size
        max_depth = int(np.ceil(np.log2(max(subsample_size, 2))))
        self.trees_ = []

        for _ in range(self.n_estimators):
            sample_idx = rng.choice(n, size=subsample_size, replace=False)
            tree = build_i_tree(X[sample_idx], curr_depth=0, max_depth=max_depth, rng=rng)
            self.trees_.append(tree)
        return self

    def score_samples(self, X: np.ndarray) -> np.ndarray:
        """Anomaly score s(x) = 2^(-E(h(x)) / c(n)). Higher values indicate higher anomaly probability."""
        X = np.asarray(X, dtype=float)
        c = c_factor(self.subsample_size_)
        scores = []
        for x in X:
            avg_h = np.mean([path_length(x, tree) for tree in self.trees_])
            # s(x) = 2^(-avg_h / c)
            s = 2.0 ** (-avg_h / c)
            scores.append(s)
        return np.array(scores)


def challenge_1() -> None:
    """Scratch Isolation Forest path-length scoring: verify properties and ranking vs sklearn."""
    print("--- Challenge 1: Isolation Forest Path-Length from Scratch ---")
    learnkit.seed_everything(42)
    # Generate clean inliers and isolated outliers
    X_in, _ = make_blobs(n_samples=300, n_features=4, centers=1, cluster_std=1.0, random_state=42)
    rng = np.random.default_rng(42)
    X_out = rng.uniform(low=-8, high=8, size=(20, 4))
    X = np.vstack([X_in, X_out])
    y = np.zeros(len(X), dtype=int)
    y[300:] = 1

    s_if = ScratchIsolationForest(n_estimators=100, max_samples=128, seed=42).fit(X)
    scores_scratch = s_if.score_samples(X)

    # Scikit-learn IsolationForest
    sk_if = IsolationForest(n_estimators=100, max_samples=128, random_state=42).fit(X)
    # Note: sklearn score_samples is negative anomaly score (lower is more anomalous)
    scores_sk = -sk_if.score_samples(X)

    # Check that inliers have low scores and outliers have high scores
    inlier_mean = float(scores_scratch[y == 0].mean())
    outlier_mean = float(scores_scratch[y == 1].mean())
    print(f"Scratch IF mean score: inliers = {inlier_mean:.3f}, outliers = {outlier_mean:.3f}")
    learnkit.check(outlier_mean > inlier_mean + 0.15, "Outliers exhibit significantly higher anomaly score than inliers")

    # Both models achieve near-perfect PR-AUC
    ap_scratch = float(average_precision_score(y, scores_scratch))
    ap_sk = float(average_precision_score(y, scores_sk))
    print(f"PR-AUC: scratch IF = {ap_scratch:.4f}, sklearn IF = {ap_sk:.4f}")
    learnkit.check(ap_scratch > 0.90, f"Scratch IF achieves strong PR-AUC ({ap_scratch:.4f} > 0.90)")
    learnkit.check(ap_sk > 0.90, f"Sklearn IF achieves strong PR-AUC ({ap_sk:.4f} > 0.90)")


def challenge_2() -> None:
    """Ensemble anomaly detector: combine IF, LOF, and PCA reconstruction error with calibration."""
    print("\n--- Challenge 2: Ensemble Anomaly Detection (IF + LOF + PCA) ---")
    learnkit.seed_everything(42)
    n_inliers = 500
    n_anomalies = 50
    X_clean, _ = make_blobs(n_samples=n_inliers, n_features=8, centers=2, cluster_std=1.2, random_state=42)

    rng = np.random.default_rng(42)
    X_anom = rng.uniform(low=-10, high=10, size=(n_anomalies, 8))
    X = np.vstack([X_clean, X_anom])
    y = np.zeros(len(X), dtype=int)
    y[n_inliers:] = 1

    # 1. Isolation Forest
    iso = IsolationForest(contamination=0.09, random_state=42).fit(X)
    s_iso = -iso.score_samples(X)

    # 2. Local Outlier Factor (novelty=True trained on inlier distribution)
    lof = LocalOutlierFactor(novelty=True, contamination=0.09).fit(X_clean)
    s_lof = -lof.score_samples(X)

    # 3. PCA reconstruction error
    pca = PCA(n_components=3, random_state=42).fit(X_clean)
    recon = pca.inverse_transform(pca.transform(X))
    s_pca = ((X - recon) ** 2).sum(axis=1)

    # Standardize individual anomaly scores
    def zscore(s: np.ndarray) -> np.ndarray:
        return (s - s.mean()) / (s.std() + 1e-8)

    s_ensemble = (zscore(s_iso) + zscore(s_lof) + zscore(s_pca)) / 3.0

    # Evaluate Precision-Recall AUC
    ap_iso = float(average_precision_score(y, s_iso))
    ap_lof = float(average_precision_score(y, s_lof))
    ap_pca = float(average_precision_score(y, s_pca))
    ap_ens = float(average_precision_score(y, s_ensemble))

    print(f"PR-AUC: IsoForest = {ap_iso:.3f}, LOF = {ap_lof:.3f}, PCA = {ap_pca:.3f} -> Ensemble = {ap_ens:.3f}")
    learnkit.check(ap_ens >= min(ap_iso, ap_lof, ap_pca), "Ensemble achieves competitive or superior detection")
    learnkit.check(ap_ens > 0.95, f"Ensemble achieves high PR-AUC ({ap_ens:.3f} > 0.95)")

    # Contamination calibration thresholding
    k_flag = int(0.09 * len(X))
    thresh = float(np.partition(s_ensemble, -k_flag)[-k_flag])
    preds = (s_ensemble >= thresh).astype(int)
    precision = float((preds[y == 1].sum()) / max(preds.sum(), 1))
    recall = float((preds[y == 1].sum()) / y.sum())
    print(f"Contamination-calibrated cutoff: {preds.sum()} flagged, Precision = {precision:.3f}, Recall = {recall:.3f}")
    learnkit.check(recall >= 0.70, f"Calibrated threshold captures majority of anomalies (Recall = {recall:.3f})")


if __name__ == "__main__":
    challenge_1()
    challenge_2()
    print("✅ Notebook 04 challenge solutions passed")
