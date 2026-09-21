"""
Lesson 05.1 Exercise: Bagging, Random Forests & Out-Of-Bag Validation
=====================================================================
Complete the TODO blocks below to build a variance-reduction and OOB audit suite:
1. Compute mean pairwise tree correlation (rho) across an ensemble's sub-estimators.
2. Configure and fit a BaggingClassifier, RandomForestClassifier, and ExtraTreesClassifier
   with Out-Of-Bag validation enabled (`oob_score=True`).
3. Verify that feature subsampling and random split cuts progressively lower `rho`
   and that `oob_decision_function_` ROC-AUC closely tracks held-out test ROC-AUC.
"""

import numpy as np
from sklearn.datasets import make_classification
from sklearn.model_selection import train_test_split
from sklearn.metrics import roc_auc_score
from sklearn.tree import DecisionTreeClassifier
from sklearn.ensemble import (
    BaggingClassifier,
    RandomForestClassifier,
    ExtraTreesClassifier,
)


def compute_pairwise_correlation(estimators: list, X_eval: np.ndarray) -> float:
    """
    Compute the average pairwise Pearson correlation (rho) between the positive-class
    probability predictions (`predict_proba(X_eval)[:, 1]`) of all trees in `estimators`.
    """
    # TODO 1: Extract a 2D array of shape (n_estimators, n_samples) containing
    # positive class probabilities for each tree in `estimators`, compute `np.corrcoef`,
    # and return the mean of the strictly upper-triangular entries (`np.triu_indices(n, k=1)`).
    raise NotImplementedError("Complete TODO 1: compute_pairwise_correlation")


def train_oob_ensembles(X_train: np.ndarray, y_train: np.ndarray) -> dict:
    """
    Instantiate and fit three 120-tree ensembles on (X_train, y_train), all with
    Out-Of-Bag validation enabled (`oob_score=True`, `random_state=42`, `n_jobs=-1`):
      - 'bagging': BaggingClassifier with an unpruned DecisionTreeClassifier()
      - 'rf': RandomForestClassifier with max_features='sqrt'
      - 'et': ExtraTreesClassifier with max_features='sqrt' and bootstrap=True
    Return a dictionary mapping {'bagging': ..., 'rf': ..., 'et': ...}.
    """
    # TODO 2: Instantiate and fit the three models and return them in a dictionary.
    raise NotImplementedError("Complete TODO 2: train_oob_ensembles")


if __name__ == "__main__":
    X, y = make_classification(
        n_samples=2000,
        n_features=20,
        n_informative=8,
        n_redundant=6,
        flip_y=0.05,
        class_sep=0.85,
        random_state=42,
    )
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.25, stratify=y, random_state=42
    )

    ensembles = train_oob_ensembles(X_train, y_train)
    assert set(ensembles.keys()) == {"bagging", "rf", "et"}, "Must return keys: bagging, rf, et"

    rho_bag = compute_pairwise_correlation(ensembles["bagging"].estimators_, X_test)
    rho_rf = compute_pairwise_correlation(ensembles["rf"].estimators_, X_test)
    rho_et = compute_pairwise_correlation(ensembles["et"].estimators_, X_test)

    print(f"Pairwise Correlation (rho) -> Bagging: {rho_bag:.4f} | RF: {rho_rf:.4f} | ExtraTrees: {rho_et:.4f}")
    assert rho_bag > rho_rf > rho_et, "Expected correlation to decrease: Bagging > RF > ExtraTrees!"

    for key, model in ensembles.items():
        assert hasattr(model, "oob_decision_function_"), f"{key} must be fitted with oob_score=True!"
        oob_auc = roc_auc_score(y_train, model.oob_decision_function_[:, 1])
        test_auc = roc_auc_score(y_test, model.predict_proba(X_test)[:, 1])
        print(f"[{key.upper():7s}] OOB ROC-AUC: {oob_auc:.4f} | Test ROC-AUC: {test_auc:.4f}")
        assert abs(oob_auc - test_auc) < 0.05, f"OOB AUC and Test AUC diverged unexpectedly for {key}"

    print("\n✅ All Lesson 05.1 Exercise assertions passed!")
