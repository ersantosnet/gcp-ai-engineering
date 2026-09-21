"""
Lesson 05.4 Exercise: Probability Calibration & Profit Threshold Tuning
=======================================================================
Complete the TODO blocks below to:
1. Calibrate an under-confident `RandomForestClassifier(max_depth=5)` using
   `CalibratedClassifierCV(method='sigmoid', cv=5)` and verify that the test
   Brier Score (`brier_score_loss`) strictly improves (decreases).
2. Wrap the calibrated classifier in a `TunedThresholdClassifierCV` using a custom
   fraud-prevention net savings scorer:
     - True Positive (Blocked Fraud): +$300 saved
     - False Positive (False Decline Friction): -$25 lost fee
     - False Negative (Uncaught Fraud): -$150 chargeback penalty
   and verify that the tuned threshold outperforms the default 0.50 cutoff on test data.
"""

import numpy as np
from sklearn.datasets import make_classification
from sklearn.model_selection import TunedThresholdClassifierCV, train_test_split
from sklearn.metrics import brier_score_loss, confusion_matrix, make_scorer
from sklearn.calibration import CalibratedClassifierCV
from sklearn.ensemble import RandomForestClassifier


def fraud_net_savings(y_true: np.ndarray, y_pred: np.ndarray) -> float:
    """Compute net dollar savings for fraud detection decisions."""
    tn, fp, fn, tp = confusion_matrix(y_true, y_pred, labels=[0, 1]).ravel()
    return float(tp * 300.0 - fp * 25.0 - fn * 150.0)


def calibrate_and_tune_threshold(
    raw_model, X_train: np.ndarray, y_train: np.ndarray
) -> tuple[CalibratedClassifierCV, TunedThresholdClassifierCV]:
    """
    1. Fit a `CalibratedClassifierCV(estimator=raw_model, method='sigmoid', cv=5)` on (X_train, y_train).
    2. Wrap the calibrated model in `TunedThresholdClassifierCV` using `make_scorer(fraud_net_savings)`,
       `cv=5`, `thresholds=100`, `random_state=42`, and fit it on (X_train, y_train).
    Return `(calibrated_model, tuned_threshold_model)`.
    """
    # TODO 1: Implement and fit both `calibrated_model` and `tuned_threshold_model`.
    raise NotImplementedError("Complete TODO 1: calibrate_and_tune_threshold")


if __name__ == "__main__":
    X, y = make_classification(
        n_samples=4000,
        n_features=18,
        n_informative=9,
        weights=[0.85, 0.15],
        class_sep=0.80,
        random_state=42,
    )
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.25, stratify=y, random_state=42
    )

    raw_rf = RandomForestClassifier(n_estimators=120, max_depth=5, random_state=42, n_jobs=-1).fit(
        X_train, y_train
    )
    raw_brier = brier_score_loss(y_test, raw_rf.predict_proba(X_test)[:, 1])

    cal_model, tuned_model = calibrate_and_tune_threshold(raw_rf, X_train, y_train)
    cal_brier = brier_score_loss(y_test, cal_model.predict_proba(X_test)[:, 1])

    print(f"Test Brier Score -> Raw RF: {raw_brier:.4f} | Sigmoid Calibrated RF: {cal_brier:.4f}")
    assert cal_brier < raw_brier, "Expected calibrated Brier score to be strictly lower than raw RF!"

    default_savings = fraud_net_savings(y_test, cal_model.predict(X_test))
    tuned_savings = fraud_net_savings(y_test, tuned_model.predict(X_test))
    print(f"Optimal Threshold t*: {tuned_model.best_threshold_:.3f}")
    print(f"Test Net Savings -> Default (t=0.50): ${default_savings:,.0f} | Tuned (t*={tuned_model.best_threshold_:.3f}): ${tuned_savings:,.0f}")

    assert tuned_model.best_threshold_ < 0.35, "Expected asymmetric fraud cost to shift threshold below 0.35!"
    assert tuned_savings > default_savings + 5000.0, "Expected TunedThresholdClassifierCV to gain >$5,000 on test set!"
    print("\n✅ All Lesson 05.4 Exercise assertions passed!")
