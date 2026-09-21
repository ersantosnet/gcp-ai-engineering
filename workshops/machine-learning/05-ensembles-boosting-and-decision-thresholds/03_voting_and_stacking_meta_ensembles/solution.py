"""
Lesson 05.3 Reference Solution: Voting & Out-Of-Fold Stacking Meta-Ensembles
============================================================================
Complete runnable reference implementation passing all verification assertions.
"""

import numpy as np
from sklearn.datasets import make_classification
from sklearn.model_selection import StratifiedKFold, train_test_split
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import make_pipeline
from sklearn.metrics import roc_auc_score
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import (
    RandomForestClassifier,
    HistGradientBoostingClassifier,
    StackingClassifier,
)


def build_and_fit_stacking_ensemble(
    X_train: np.ndarray, y_train: np.ndarray
) -> StackingClassifier:
    """
    Construct and fit a 5-fold StackingClassifier with base estimators ('lr', 'rf', 'hgb')
    and a LogisticRegression() final_estimator.
    """
    base_estimators = [
        ("lr", make_pipeline(StandardScaler(), LogisticRegression(random_state=42))),
        ("rf", RandomForestClassifier(n_estimators=120, random_state=42, n_jobs=-1)),
        ("hgb", HistGradientBoostingClassifier(max_iter=120, random_state=42)),
    ]
    stacker = StackingClassifier(
        estimators=base_estimators,
        final_estimator=LogisticRegression(),
        cv=StratifiedKFold(n_splits=5, shuffle=True, random_state=42),
        stack_method="predict_proba",
        n_jobs=-1,
    )
    stacker.fit(X_train, y_train)
    return stacker


if __name__ == "__main__":
    X, _ = make_classification(n_samples=2600, n_features=14, n_informative=8, random_state=42)
    rng = np.random.default_rng(42)
    logit = (
        0.9 * X[:, 0]
        - 0.8 * X[:, 1]
        + np.where((X[:, 2] > 0.3) & (X[:, 3] < -0.1), 1.7, -0.6)
        + rng.normal(0, 0.9, size=2600)
    )
    y = (rng.uniform(size=2600) < (1.0 / (1.0 + np.exp(-logit)))).astype(int)
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.25, stratify=y, random_state=42
    )

    stacker = build_and_fit_stacking_ensemble(X_train, y_train)
    assert isinstance(stacker, StackingClassifier), "Must return a fitted StackingClassifier"
    assert set(stacker.named_estimators_.keys()) == {"lr", "rf", "hgb"}, "Must contain 'lr', 'rf', 'hgb'"

    base_aucs = {}
    for name, est in stacker.named_estimators_.items():
        base_aucs[name] = roc_auc_score(y_test, est.predict_proba(X_test)[:, 1])
        print(f"Base [{name.upper():3s}] Test ROC-AUC: {base_aucs[name]:.4f}")

    stack_auc = roc_auc_score(y_test, stacker.predict_proba(X_test)[:, 1])
    print(f"Stacked Ensemble Test ROC-AUC: {stack_auc:.4f}")

    best_single_auc = max(base_aucs.values())
    assert stack_auc > best_single_auc, (
        f"Expected StackingClassifier ({stack_auc:.4f}) to beat best single base model ({best_single_auc:.4f})!"
    )
    print("\n✅ All Lesson 05.3 Solution assertions passed!")
