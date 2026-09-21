"""
Lesson 05.4 Demo: Probability Calibration & Profit-Optimal Threshold Tuning
===========================================================================
Demonstrates:
1. Diagnosing probability distortion using Brier Score, Log-Loss, and Calibration Curve bins.
2. Comparing `CalibratedClassifierCV` with Platt Sigmoid (`method='sigmoid'`) vs
   Isotonic Regression (`method='isotonic'`).
3. Optimizing the exact decision cutoff `best_threshold_` for a custom asymmetric
   enterprise profit matrix using `TunedThresholdClassifierCV`.
"""

import numpy as np
import pandas as pd
from sklearn.datasets import make_classification
from sklearn.model_selection import train_test_split
from sklearn.metrics import (
    brier_score_loss,
    confusion_matrix,
    f1_score,
    log_loss,
    make_scorer,
    roc_auc_score,
)
from sklearn.calibration import CalibratedClassifierCV, calibration_curve
from sklearn.frozen import FrozenEstimator
from sklearn.model_selection import FixedThresholdClassifier, TunedThresholdClassifierCV
from sklearn.ensemble import RandomForestClassifier


def expected_calibration_error(y_true: np.ndarray, y_prob: np.ndarray, n_bins: int = 10) -> float:
    """Compute Expected Calibration Error (ECE) across uniform probability bins."""
    prob_true, prob_pred = calibration_curve(y_true, y_prob, n_bins=n_bins, strategy="uniform")
    # Weight each bin by empirical count
    bins = np.linspace(0.0, 1.0, n_bins + 1)
    bin_ids = np.digitize(y_prob, bins[1:-1])
    ece = 0.0
    for b_idx in range(n_bins):
        mask = bin_ids == b_idx
        if np.any(mask):
            ece += (np.sum(mask) / len(y_true)) * abs(np.mean(y_true[mask]) - np.mean(y_prob[mask]))
    return float(ece)


def churn_campaign_net_profit(y_true: np.ndarray, y_pred: np.ndarray) -> float:
    """
    Enterprise Churn Intervention Economics:
      - True Positive (Caught Churner): +$220 net saved LTV after $40 intervention discount
      - False Positive (Wasted Discount on Loyal Customer): -$40 discount cost
      - False Negative (Missed Churner): -$90 lost margin penalty
      - True Negative: $0
    """
    tn, fp, fn, tp = confusion_matrix(y_true, y_pred, labels=[0, 1]).ravel()
    return float(tp * 220.0 - fp * 40.0 - fn * 90.0)


def main() -> None:
    print("=" * 90)
    print("🎯 LESSON 05.4: PROBABILITY CALIBRATION & PROFIT-OPTIMAL THRESHOLD TUNING")
    print("=" * 90)

    # 1. Generate Imbalanced Enterprise Churn Dataset (18% Positive Rate)
    X, y = make_classification(
        n_samples=5000,
        n_features=20,
        n_informative=10,
        n_redundant=6,
        weights=[0.82, 0.18],
        class_sep=0.80,
        random_state=42,
    )
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.25, stratify=y, random_state=42
    )

    # Base Estimator: Shallow/Compressed RandomForest (classic S-curve under-confidence)
    raw_rf = RandomForestClassifier(n_estimators=150, max_depth=6, random_state=42, n_jobs=-1)
    raw_rf.fit(X_train, y_train)

    # Calibrated Estimators (Platt Sigmoid vs Isotonic Regression vs Temperature Scaling + FrozenEstimator)
    cal_sigmoid = CalibratedClassifierCV(estimator=raw_rf, method="sigmoid", cv=5, n_jobs=-1).fit(X_train, y_train)
    cal_isotonic = CalibratedClassifierCV(estimator=raw_rf, method="isotonic", cv=5, n_jobs=-1).fit(X_train, y_train)
    cal_temp = CalibratedClassifierCV(estimator=FrozenEstimator(raw_rf), method="temperature").fit(X_train, y_train)

    cal_rows = []
    for label, clf in [
        ("Uncalibrated RandomForest", raw_rf),
        ("CalibratedClassifierCV (Sigmoid / Platt)", cal_sigmoid),
        ("CalibratedClassifierCV (Isotonic PAVA)", cal_isotonic),
        ("CalibratedClassifierCV (Temperature + FrozenEstimator)", cal_temp),
    ]:
        probs = clf.predict_proba(X_test)[:, 1]
        cal_rows.append({
            "Model": label,
            "Test ROC-AUC (Rank)": f"{roc_auc_score(y_test, probs):.4f}",
            "Brier Score (Lower=Better)": f"{brier_score_loss(y_test, probs):.4f}",
            "Log-Loss (Lower=Better)": f"{log_loss(y_test, probs):.4f}",
            "Expected Calib Error (ECE)": f"{expected_calibration_error(y_test, probs):.4f}",
        })

    print("\n[1] Calibration Audit (Notice ROC-AUC stays ~constant while Brier/Log-Loss/ECE drop):")
    print(pd.DataFrame(cal_rows).to_string(index=False))

    # 2. Optimize Decision Threshold for Net Dollar Profit via TunedThresholdClassifierCV & FixedThresholdClassifier
    profit_scorer = make_scorer(churn_campaign_net_profit, greater_is_better=True)

    fixed_25_clf = FixedThresholdClassifier(estimator=cal_sigmoid, threshold=0.25).fit(X_train, y_train)

    tuned_f1_clf = TunedThresholdClassifierCV(
        estimator=cal_sigmoid,
        scoring="f1",
        cv=5,
        thresholds=100,
        random_state=42,
    ).fit(X_train, y_train)

    tuned_profit_clf = TunedThresholdClassifierCV(
        estimator=cal_sigmoid,
        scoring=profit_scorer,
        cv=5,
        thresholds=100,
        random_state=42,
    ).fit(X_train, y_train)

    # Compare Default 0.50 Threshold vs FixedThresholdClassifier(0.25) vs F1-Tuned vs Profit-Tuned
    default_preds = (cal_sigmoid.predict_proba(X_test)[:, 1] >= 0.50).astype(int)
    fixed_preds = fixed_25_clf.predict(X_test)
    f1_preds = tuned_f1_clf.predict(X_test)
    profit_preds = tuned_profit_clf.predict(X_test)

    policy_rows = []
    for policy_name, thr, preds in [
        ("Default Threshold (t = 0.500)", 0.500, default_preds),
        ("FixedThresholdClassifier (Manual Business Rule t = 0.250)", 0.250, fixed_preds),
        (f"F1-Optimal Threshold (t* = {tuned_f1_clf.best_threshold_:.3f})", tuned_f1_clf.best_threshold_, f1_preds),
        (f"Profit-Optimal Threshold (t* = {tuned_profit_clf.best_threshold_:.3f})", tuned_profit_clf.best_threshold_, profit_preds),
    ]:
        tn, fp, fn, tp = confusion_matrix(y_test, preds, labels=[0, 1]).ravel()
        net_dollars = churn_campaign_net_profit(y_test, preds)
        policy_rows.append({
            "Decision Policy": policy_name,
            "Threshold (t*)": f"{thr:.3f}",
            "TP / FP / FN": f"{tp:3d} / {fp:3d} / {fn:3d}",
            "Test F1-Score": f"{f1_score(y_test, preds):.4f}",
            "Test Net Profit ($)": f"${net_dollars:,.0f}",
        })

    print("\n[2] Decision Policy Comparison (TunedThresholdClassifierCV & FixedThresholdClassifier):")
    print(pd.DataFrame(policy_rows).to_string(index=False))

    default_profit = churn_campaign_net_profit(y_test, default_preds)
    optimal_profit = churn_campaign_net_profit(y_test, profit_preds)
    print(f"\n[3] Business Bottom-Line Impact:")
    print(f"    Lowering the decision threshold from 0.500 -> {tuned_profit_clf.best_threshold_:.3f} via")
    print(f"    TunedThresholdClassifierCV increased Net Campaign Profit by +${optimal_profit - default_profit:,.0f}")
    print("    on the test cohort WITHOUT changing a single tree weight!")
    print("=" * 90)


if __name__ == "__main__":
    main()
