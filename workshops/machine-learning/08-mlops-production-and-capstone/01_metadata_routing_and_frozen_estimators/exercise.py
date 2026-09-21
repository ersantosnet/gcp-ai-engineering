"""
Lesson 08.1 Exercise: Declarative Metadata Routing & FrozenEstimator.

Complete the TODO blocks to:
1. Configure a Scikit-Learn Pipeline, `StratifiedGroupKFold`, and a weighted
   ROC-AUC `make_scorer` inside `sklearn.config_context(enable_metadata_routing=True)`.
2. Wrap a pre-trained estimator inside `FrozenEstimator` and calibrate it with
   `CalibratedClassifierCV` without altering the underlying fitted parameters.
"""

from __future__ import annotations

import numpy as np
import sklearn
from sklearn.calibration import CalibratedClassifierCV
from sklearn.datasets import make_classification
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.frozen import FrozenEstimator
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import make_scorer, roc_auc_score
from sklearn.model_selection import StratifiedGroupKFold, cross_validate
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler


def run_metadata_routed_cv(
    X: np.ndarray,
    y: np.ndarray,
    sample_weight: np.ndarray,
    groups: np.ndarray,
) -> dict[str, float]:
    """
    Uses `with sklearn.config_context(enable_metadata_routing=True):` to route
    `sample_weight` to both `LogisticRegression` (`.set_fit_request(sample_weight=True)`)
    and a weighted ROC-AUC scorer (`.set_score_request(sample_weight=True)`), while
    routing `groups` to `StratifiedGroupKFold(n_splits=4)`.

    Returns a dict with:
        'mean_weighted_auc': float
        'std_weighted_auc': float
    """
    # TODO 1: Enable metadata routing via config_context, configure requests on
    # LogisticRegression(random_state=42) and make_scorer(roc_auc_score, response_method="predict_proba"),
    # and execute cross_validate with params={"sample_weight": sample_weight, "groups": groups}.
    return {
        "mean_weighted_auc": 0.0,
        "std_weighted_auc": 0.0,
    }


def calibrate_with_frozen_estimator(
    fitted_clf: HistGradientBoostingClassifier,
    X_calib: np.ndarray,
    y_calib: np.ndarray,
) -> tuple[FrozenEstimator, CalibratedClassifierCV]:
    """
    Wraps `fitted_clf` in `FrozenEstimator` and fits a `CalibratedClassifierCV`
    (method="sigmoid", cv=3) on `(X_calib, y_calib)`.

    Returns `(frozen_est, calibrated_clf)`.
    """
    # TODO 2: Instantiate FrozenEstimator(fitted_clf) and fit CalibratedClassifierCV.
    return None, None


if __name__ == "__main__":
    X_all, y_all = make_classification(
        n_samples=1000, n_features=12, n_informative=6, random_state=42
    )
    rng = np.random.default_rng(42)
    weights_all = rng.uniform(1.0, 50.0, size=1000)
    groups_all = rng.integers(0, 100, size=1000)

    routed_stats = run_metadata_routed_cv(X_all, y_all, weights_all, groups_all)
    assert routed_stats["mean_weighted_auc"] > 0.75, (
        f"Expected mean_weighted_auc > 0.75, got {routed_stats['mean_weighted_auc']}"
    )
    assert routed_stats["std_weighted_auc"] >= 0.0

    base_hgb = HistGradientBoostingClassifier(max_iter=40, random_state=42).fit(
        X_all[:700], y_all[:700]
    )
    marker_val = float(base_hgb.predict_proba(X_all[:5])[0, 1])

    frozen_est, cal_clf = calibrate_with_frozen_estimator(
        base_hgb, X_all[700:], y_all[700:]
    )
    assert isinstance(frozen_est, FrozenEstimator)
    assert isinstance(cal_clf, CalibratedClassifierCV)
    # Verify frozen base estimator predictions did not change at all after calibration
    assert np.isclose(float(frozen_est.predict_proba(X_all[:5])[0, 1]), marker_val)
    cal_probs = cal_clf.predict_proba(X_all[700:710])
    assert cal_probs.shape == (10, 2)

    print("All Lesson 08.1 Exercise assertions passed!")
