"""
Lesson 06.4 Exercise: Gaussian Mixtures (BIC) & Semi-Supervised Learning (95% Unlabeled)
========================================================================================
Complete the TODO blocks below to:
1. Scan `GaussianMixture(n_components=k, covariance_type='full', random_state=42)` across
   `candidate_ks = [2, 3, 4, 5, 6]`, select the model with the lowest Bayesian Information
   Criterion (`gmm.bic(X)`), and return `(best_k, best_gmm)`.
2. Fit a `LabelSpreading(kernel='knn', n_neighbors=11, alpha=0.20)` model on a dataset where
   95% of labels are masked as `-1`, verifying that it beats a supervised model trained only
   on the 5% labeled subset by at least +4% test accuracy.
"""

import numpy as np
from sklearn.datasets import make_blobs, make_moons
from sklearn.preprocessing import StandardScaler
from sklearn.model_selection import train_test_split
from sklearn.metrics import accuracy_score
from sklearn.mixture import GaussianMixture
from sklearn.ensemble import RandomForestClassifier
from sklearn.semi_supervised import LabelSpreading


def select_best_gmm_by_bic(X: np.ndarray, candidate_ks: list[int]) -> tuple[int, GaussianMixture]:
    """
    Fit `GaussianMixture(n_components=k, covariance_type='full', n_init=3, random_state=42)`
    for each `k` in `candidate_ks`, evaluate `.bic(X)`, and return `(best_k, best_gmm)`
    minimizing BIC.
    """
    # TODO 1: Evaluate BIC for each k in candidate_ks and return (best_k, best_gmm).
    raise NotImplementedError("Complete TODO 1: select_best_gmm_by_bic")


def train_semi_supervised_label_spreader(X_train: np.ndarray, y_train_semi: np.ndarray) -> LabelSpreading:
    """
    Instantiate and fit `LabelSpreading(kernel='rbf', gamma=12.0, alpha=0.20)` on
    `(X_train, y_train_semi)` (where unlabeled entries in `y_train_semi` are `-1`).
    """
    # TODO 2: Fit and return the LabelSpreading(kernel='rbf', gamma=12.0, alpha=0.20) estimator.
    raise NotImplementedError("Complete TODO 2: train_semi_supervised_label_spreader")


if __name__ == "__main__":
    # Test 1: BIC Model Order Selection on 4 Anisotropic Ellipses
    X_blobs, _ = make_blobs(n_samples=900, centers=4, cluster_std=0.8, random_state=42)
    X_aniso = StandardScaler().fit_transform(X_blobs @ np.array([[0.65, -0.70], [-0.45, 0.85]]))

    best_k, best_gmm = select_best_gmm_by_bic(X_aniso, candidate_ks=[2, 3, 4, 5, 6])
    print(f"BIC-Selected Optimal Components K*: {best_k} (BIC = {best_gmm.bic(X_aniso):.1f})")
    assert best_k == 4, f"Expected BIC to select true K=4, got {best_k}"

    # Test 2: Semi-Supervised LabelSpreading with 95% Unlabeled Data
    rng = np.random.default_rng(42)
    X_m, y_m = make_moons(n_samples=1500, noise=0.14, random_state=42)
    X_m = StandardScaler().fit_transform(X_m)
    X_tr, X_te, y_tr_full, y_te = train_test_split(X_m, y_m, test_size=0.25, stratify=y_m, random_state=42)

    y_tr_semi = np.full_like(y_tr_full, -1)
    # Only 2% of training data (localized near the moon tips) is labeled by human analysts:
    c0_tips = np.where((y_tr_full == 0) & (X_tr[:, 0] < -0.6))[0][:12]
    c1_tips = np.where((y_tr_full == 1) & (X_tr[:, 0] > 0.6))[0][:12]
    y_tr_semi[c0_tips] = 0
    y_tr_semi[c1_tips] = 1

    labeled_only_rf = RandomForestClassifier(n_estimators=100, random_state=42).fit(
        X_tr[y_tr_semi != -1], y_tr_semi[y_tr_semi != -1]
    )
    spreader = train_semi_supervised_label_spreader(X_tr, y_tr_semi)

    sup_acc = accuracy_score(y_te, labeled_only_rf.predict(X_te))
    semi_acc = accuracy_score(y_te, spreader.predict(X_te))
    print(f"Scarce Supervised Test Acc: {sup_acc:.4f} | Semi-Supervised LabelSpreading Test Acc: {semi_acc:.4f}")

    assert semi_acc > sup_acc + 0.08, (
        f"Expected LabelSpreading ({semi_acc:.4f}) to beat scarce supervised baseline ({sup_acc:.4f}) by >8%!"
    )
    print("\n✅ All Lesson 06.4 Exercise assertions passed!")
