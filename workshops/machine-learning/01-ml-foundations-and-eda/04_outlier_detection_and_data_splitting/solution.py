"""Lesson 01.4 Solution: Leakage-Free Outlier Filtering & StratifiedGroupKFold Evaluation."""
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
    """Compare leaky StratifiedKFold vs leakage-free StratifiedGroupKFold with in-fold LOF filtering."""
    sgkf = StratifiedGroupKFold(n_splits=5, shuffle=True, random_state=42)
    clean_aucs = []
    inlier_ratios = []

    for train_idx, val_idx in sgkf.split(X, y, groups=groups):
        X_tr, y_tr = X[train_idx], y[train_idx]
        X_val, y_val = X[val_idx], y[val_idx]

        lof = LocalOutlierFactor(n_neighbors=20, contamination=contamination, novelty=True)
        lof.fit(X_tr)
        inliers = lof.predict(X_tr) == 1
        inlier_ratios.append(float(np.mean(inliers)))

        clf = RandomForestClassifier(n_estimators=80, max_depth=10, random_state=42)
        clf.fit(X_tr[inliers], y_tr[inliers])
        preds = clf.predict_proba(X_val)[:, 1]
        clean_aucs.append(float(roc_auc_score(y_val, preds)))

    skf = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
    leaky_aucs = []
    for train_idx, val_idx in skf.split(X, y):
        clf = RandomForestClassifier(n_estimators=80, max_depth=10, random_state=42)
        clf.fit(X[train_idx], y[train_idx])
        preds = clf.predict_proba(X[val_idx])[:, 1]
        leaky_aucs.append(float(roc_auc_score(y[val_idx], preds)))

    return {
        "leaky_auc": float(np.mean(leaky_aucs)),
        "clean_grouped_auc": float(np.mean(clean_aucs)),
        "avg_train_inliers_kept": float(np.mean(inlier_ratios)),
    }


if __name__ == "__main__":
    from demo import generate_clinical_visits_dataset

    X_all, y_all, grp_all, _ = generate_clinical_visits_dataset()
    metrics = evaluate_with_fold_isolated_lof(X_all, y_all, grp_all, contamination=0.04)
    print("Evaluation Metrics:", {k: round(v, 4) for k, v in metrics.items()})

    assert metrics["leaky_auc"] > metrics["clean_grouped_auc"] + 0.02
    assert 0.94 <= metrics["avg_train_inliers_kept"] <= 0.98
    print("All Lesson 01.4 Solution assertions passed!")
