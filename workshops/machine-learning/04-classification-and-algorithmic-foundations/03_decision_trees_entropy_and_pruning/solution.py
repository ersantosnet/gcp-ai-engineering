"""Lesson 04.3 Reference Solution: Decision Trees, Information Gain & Cost-Complexity Pruning."""

import numpy as np
from sklearn.datasets import make_classification
from sklearn.metrics import accuracy_score, log_loss, roc_auc_score
from sklearn.model_selection import train_test_split
from sklearn.tree import DecisionTreeClassifier


def _gini(y_node: np.ndarray) -> float:
    if len(y_node) == 0:
        return 0.0
    p = float(np.mean(y_node == 1))
    return 2.0 * p * (1.0 - p)


def compute_gini_information_gain(
    y_parent: np.ndarray, y_left: np.ndarray, y_right: np.ndarray
) -> float:
    """Computes the Gini Impurity reduction ΔG = G(parent) - (n_L/n * G(left) + n_R/n * G(right))."""
    n = len(y_parent)
    w_left = len(y_left) / n
    w_right = len(y_right) / n
    return _gini(y_parent) - (w_left * _gini(y_left) + w_right * _gini(y_right))


def prune_tree_via_ccp(
    X_train: np.ndarray,
    y_train: np.ndarray,
    X_val: np.ndarray,
    y_val: np.ndarray,
) -> tuple[DecisionTreeClassifier, DecisionTreeClassifier, float]:
    """Fits an unpruned DecisionTreeClassifier and selects the optimal `ccp_alpha` on validation data."""
    unpruned = DecisionTreeClassifier(random_state=42).fit(X_train, y_train)
    path = unpruned.cost_complexity_pruning_path(X_train, y_train)
    candidate_alphas = np.unique(path.ccp_alphas[:-1])
    candidate_alphas = candidate_alphas[candidate_alphas > 0.0]

    best_alpha = 0.0
    best_auc = -1.0
    best_tree = unpruned

    for alpha in candidate_alphas:
        clf = DecisionTreeClassifier(ccp_alpha=float(alpha), random_state=42).fit(
            X_train, y_train
        )
        auc = roc_auc_score(y_val, clf.predict_proba(X_val)[:, 1])
        if auc > best_auc:
            best_auc = auc
            best_alpha = float(alpha)
            best_tree = clf

    return unpruned, best_tree, best_alpha


def run_verification() -> None:
    # Test 1: Gini Information Gain calculation
    y_p = np.array([1, 1, 1, 1, 0, 0, 0, 0])
    y_l = np.array([1, 1, 1, 0])
    y_r = np.array([1, 0, 0, 0])
    gain = compute_gini_information_gain(y_p, y_l, y_r)
    assert np.isclose(gain, 0.125, atol=1e-6), f"Expected gain 0.125, got {gain:.4f}"
    print(f"[PASS] Test 1: Gini Information Gain ΔG = {gain:.4f} verified.")

    # Test 2: Cost-Complexity Pruning Path optimization
    X, y = make_classification(
        n_samples=1200,
        n_features=10,
        n_informative=4,
        flip_y=0.15,
        class_sep=1.0,
        random_state=42,
    )
    X_tr_full, X_te, y_tr_full, y_te = train_test_split(
        X, y, test_size=0.25, stratify=y, random_state=42
    )
    X_tr, X_val, y_tr, y_val = train_test_split(
        X_tr_full, y_tr_full, test_size=0.25, stratify=y_tr_full, random_state=42
    )

    unpruned, pruned, best_alpha = prune_tree_via_ccp(X_tr, y_tr, X_val, y_val)
    auc_unpruned = roc_auc_score(y_te, unpruned.predict_proba(X_te)[:, 1])
    auc_pruned = roc_auc_score(y_te, pruned.predict_proba(X_te)[:, 1])
    ll_unpruned = log_loss(y_te, unpruned.predict_proba(X_te)[:, 1])
    ll_pruned = log_loss(y_te, pruned.predict_proba(X_te)[:, 1])

    assert pruned.get_n_leaves() < 0.25 * unpruned.get_n_leaves(), (
        f"Pruned tree ({pruned.get_n_leaves()} leaves) should have <25% of unpruned leaves ({unpruned.get_n_leaves()})"
    )
    assert auc_pruned > auc_unpruned + 0.03, (
        f"Pruned ROC-AUC ({auc_pruned:.3f}) must beat unpruned ROC-AUC ({auc_unpruned:.3f}) by >0.03"
    )
    assert ll_pruned < 0.25 * ll_unpruned, (
        f"Pruned Log-Loss ({ll_pruned:.3f}) should be <25% of unpruned Log-Loss ({ll_unpruned:.3f})"
    )
    print(
        f"[PASS] Test 2: Pruned Tree (alpha={best_alpha:.4f}) reduced leaves from {unpruned.get_n_leaves()} -> {pruned.get_n_leaves()}, "
        f"improved Test ROC-AUC ({auc_unpruned:.3f} -> {auc_pruned:.3f}), and cut Log-Loss ({ll_unpruned:.2f} -> {ll_pruned:.3f})."
    )
    print("\nAll Lesson 04.3 solution assertions passed successfully!")


if __name__ == "__main__":
    run_verification()
