"""
Lesson 08.3 Reference Solution: Production Data Drift Monitoring (PSI / KS-Test) & Auto-Retraining.
"""

from __future__ import annotations

import numpy as np
from scipy.stats import ks_2samp
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.metrics import roc_auc_score


def calculate_population_stability_index(
    ref: np.ndarray,
    prod: np.ndarray,
    n_bins: int = 10,
    eps: float = 1e-4,
) -> float:
    """
    Computes PSI between 1D arrays `ref` and `prod` using `n_bins` reference quantile bins.
    """
    edges = np.percentile(ref, np.linspace(0, 100, n_bins + 1))
    edges[0] = -np.inf
    edges[-1] = np.inf

    p_counts, _ = np.histogram(ref, bins=edges)
    q_counts, _ = np.histogram(prod, bins=edges)

    p = np.clip(p_counts / len(ref), eps, 1.0)
    q = np.clip(q_counts / len(prod), eps, 1.0)
    return float(np.sum((q - p) * np.log(q / p)))


def evaluate_drift_and_trigger_retraining(
    champion_model: HistGradientBoostingClassifier,
    X_ref: np.ndarray,
    y_ref: np.ndarray,
    X_prod_train: np.ndarray,
    y_prod_train: np.ndarray,
    X_prod_eval: np.ndarray,
    y_prod_eval: np.ndarray,
    psi_threshold: float = 0.25,
) -> dict[str, float | bool]:
    """
    Detects drift via PSI and KS-test, retrains a recency-weighted Challenger when
    triggered, and verifies whether Challenger beats Champion on `(X_prod_eval, y_prod_eval)`.
    """
    psi_f0 = calculate_population_stability_index(X_ref[:, 0], X_prod_train[:, 0])
    ref_probs = champion_model.predict_proba(X_ref)[:, 1]
    prod_probs = champion_model.predict_proba(X_prod_train)[:, 1]
    ks_stat, _ = ks_2samp(ref_probs, prod_probs)

    drift_triggered = bool(psi_f0 >= psi_threshold)
    champ_eval_probs = champion_model.predict_proba(X_prod_eval)[:, 1]
    champion_auc = float(roc_auc_score(y_prod_eval, champ_eval_probs))

    challenger_auc = champion_auc
    challenger_promoted = False

    if drift_triggered:
        X_comb = np.vstack([X_ref, X_prod_train])
        y_comb = np.concatenate([y_ref, y_prod_train])
        weights = np.concatenate(
            [np.full(len(y_ref), 0.25), np.full(len(y_prod_train), 2.0)]
        )
        challenger = HistGradientBoostingClassifier(max_iter=80, random_state=42)
        challenger.fit(X_comb, y_comb, sample_weight=weights)
        chall_eval_probs = challenger.predict_proba(X_prod_eval)[:, 1]
        challenger_auc = float(roc_auc_score(y_prod_eval, chall_eval_probs))
        challenger_promoted = bool(challenger_auc > champion_auc + 0.02)

    return {
        "psi_feature_0": psi_f0,
        "ks_statistic": float(ks_stat),
        "drift_triggered": drift_triggered,
        "champion_auc": champion_auc,
        "challenger_auc": challenger_auc,
        "challenger_promoted": challenger_promoted,
    }


if __name__ == "__main__":
    rng = np.random.default_rng(42)
    X_r = rng.normal(0.0, 1.0, size=(1200, 5))
    y_r = (1.5 * X_r[:, 0] - 1.2 * X_r[:, 1] + rng.normal(0, 0.5, 1200) > 0).astype(int)

    X_p = rng.normal(0.0, 1.0, size=(1000, 5))
    X_p[:, 0] += 1.25
    y_p = (0.7 * X_p[:, 0] + 1.6 * X_p[:, 1] - 1.4 * X_p[:, 2] + rng.normal(0, 0.5, 1000) > 0).astype(int)

    psi_same = calculate_population_stability_index(X_r[:, 0], X_r[:, 0])
    psi_shifted = calculate_population_stability_index(X_r[:, 0], X_p[:, 0])
    assert psi_same < 1e-5, f"Expected ~0 PSI on identical array, got {psi_same}"
    assert psi_shifted > 0.50, f"Expected >0.50 PSI on +1.25 std shift, got {psi_shifted}"

    champ = HistGradientBoostingClassifier(max_iter=80, random_state=42).fit(X_r, y_r)
    report = evaluate_drift_and_trigger_retraining(
        champ,
        X_r,
        y_r,
        X_p[:650],
        y_p[:650],
        X_p[650:],
        y_p[650:],
        psi_threshold=0.25,
    )
    assert report["drift_triggered"] is True
    assert report["challenger_auc"] > report["champion_auc"] + 0.05
    assert report["challenger_promoted"] is True

    print("=== Drift & Retraining Report ===")
    for k, v in report.items():
        print(f"  {k}: {v}")
    print("\nAll Lesson 08.3 Reference Solution assertions passed!")
