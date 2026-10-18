"""
Lesson 08.3 Exercise: Production Data Drift Monitoring (PSI / KS-Test) & Auto-Retraining.

Complete the TODO blocks to:
1. Implement `calculate_population_stability_index(ref, prod, n_bins=10)` using fixed
   reference decile boundaries (`[-inf, ..., +inf]`).
2. Implement `evaluate_drift_and_trigger_retraining(...)` that detects drift via PSI
   and KS-test, retrains a recency-weighted Challenger when triggered, and verifies
   whether the Challenger beats the Champion on a holdout validation slice.
"""

from __future__ import annotations

import numpy as np
from scipy.stats import ks_2samp
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.metrics import brier_score_loss, roc_auc_score


def calculate_population_stability_index(
    ref: np.ndarray,
    prod: np.ndarray,
    n_bins: int = 10,
    eps: float = 1e-4,
) -> float:
    """
    Computes PSI between 1D arrays `ref` and `prod` using `n_bins` reference quantile bins.
    """
    # TODO 1: Compute percentile bin edges on `ref`, set first edge to -np.inf and last to +np.inf,
    # compute normalized bin frequencies p and q (clipped at `eps`), and return sum((q - p) * ln(q / p)).
    raise NotImplementedError("TODO 1: Implement calculate_population_stability_index")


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
    1. Computes `psi_feature_0` between `X_ref[:, 0]` and `X_prod_train[:, 0]`.
    2. Computes `ks_statistic` between champion predicted probabilities on `X_ref` and `X_prod_train`.
    3. Sets `drift_triggered = (psi_feature_0 >= psi_threshold)`.
    4. If `drift_triggered`, fits a new `HistGradientBoostingClassifier(max_iter=80, random_state=42)`
       on `np.vstack([X_ref, X_prod_train])` and `np.concatenate([y_ref, y_prod_train])` with
       `sample_weight` giving weight 0.25 to `X_ref` rows and 2.0 to `X_prod_train` rows.
    5. Evaluates `champion_auc` and `challenger_auc` on `(X_prod_eval, y_prod_eval)` and sets
       `challenger_promoted = bool(challenger_auc > champion_auc + 0.02)`.
    """
    # TODO 2: Implement the drift detection and Challenger retraining workflow.
    return {
        "psi_feature_0": 0.0,
        "ks_statistic": 0.0,
        "drift_triggered": False,
        "champion_auc": 0.0,
        "challenger_auc": 0.0,
        "challenger_promoted": False,
    }


if __name__ == "__main__":
    rng = np.random.default_rng(42)
    X_r = rng.normal(0.0, 1.0, size=(1200, 5))
    y_r = (1.5 * X_r[:, 0] - 1.2 * X_r[:, 1] + rng.normal(0, 0.5, 1200) > 0).astype(int)

    # Shifted production distribution + reversed relationship on feature 1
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

    print("All Lesson 08.3 Exercise assertions passed!")
