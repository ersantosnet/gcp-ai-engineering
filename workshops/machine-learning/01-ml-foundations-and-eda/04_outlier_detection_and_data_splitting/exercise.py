"""Lesson 01.4 Exercise: Leakage-Free Outlier Filtering & StratifiedGroupKFold Evaluation."""
import numpy as np
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import StratifiedGroupKFold, StratifiedKFold
from sklearn.neighbors import LocalOutlierFactor


def evaluate_with_fold_isolated_lof(
    X: np.ndarray,
    y: np.ndarray,
    groups: np.ndarray,
    contamination: float = 0.04,
) -> dict[str, float]:
    """Compare leaky StratifiedKFold vs leakage-free StratifiedGroupKFold with in-fold LOF filtering.

    Steps for `clean_grouped_auc`:
    1. Instantiate `StratifiedGroupKFold(n_splits=5, shuffle=True, random_state=42)`.
    2. Inside each fold `(train_idx, val_idx)`:
       a. Fit `LocalOutlierFactor(n_neighbors=20, contamination=contamination, novelty=True)`
          on `X[train_idx]` ONLY.
       b. Identify training inliers where `lof.predict(X[train_idx]) == 1`.
       c. Fit `RandomForestClassifier(n_estimators=80, max_depth=10, random_state=42)` on
          the filtered training inliers `(X[train_idx][inliers], y[train_idx][inliers])`.
       d. Predict probabilities on the UNFILTERED validation fold `X[val_idx]` and compute `roc_auc_score`.
    3. Also compute `leaky_auc` using standard `StratifiedKFold(n_splits=5, shuffle=True, random_state=42)`
       (without group isolation).

    Returns `{'leaky_auc': float, 'clean_grouped_auc': float, 'avg_train_inliers_kept': float}`.
    """
    # TODO: Implement the leakage-free in-fold LOF + StratifiedGroupKFold evaluation
    raise NotImplementedError("Complete evaluate_with_fold_isolated_lof in exercise.py")


if __name__ == "__main__":
    from demo import generate_clinical_visits_dataset

    X_all, y_all, grp_all, _ = generate_clinical_visits_dataset()
    metrics = evaluate_with_fold_isolated_lof(X_all, y_all, grp_all, contamination=0.04)
    print("Evaluation Metrics:", {k: round(v, 4) for k, v in metrics.items()})

    assert metrics["leaky_auc"] > metrics["clean_grouped_auc"] + 0.02, (
        "Leaky StratifiedKFold should exhibit significant optimistic inflation over StratifiedGroupKFold!"
    )
    assert 0.94 <= metrics["avg_train_inliers_kept"] <= 0.98, (
        "Expected roughly 96% of training samples to be retained as inliers!"
    )
    print("All Lesson 01.4 Exercise assertions passed!")
