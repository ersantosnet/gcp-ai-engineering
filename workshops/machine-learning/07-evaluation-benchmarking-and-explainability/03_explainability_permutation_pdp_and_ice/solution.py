"""
Lesson 07.3 Reference Solution: Permutation Importance vs Impurity Bias & PDP/ICE Interactions.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.inspection import partial_dependence, permutation_importance
from sklearn.model_selection import train_test_split


def compare_mdi_vs_permutation(
    rf_model: RandomForestClassifier,
    X_test: pd.DataFrame,
    y_test: np.ndarray,
) -> pd.DataFrame:
    """
    Computes training MDI (`rf_model.feature_importances_`) and held-out test
    `permutation_importance` (scoring="roc_auc", n_repeats=10, random_state=42).
    """
    perm = permutation_importance(
        rf_model,
        X_test,
        y_test,
        scoring="roc_auc",
        n_repeats=10,
        random_state=42,
        n_jobs=1,
    )
    return pd.DataFrame(
        {
            "mdi_importance": rf_model.feature_importances_,
            "perm_importance_mean": perm.importances_mean,
            "perm_importance_std": perm.importances_std,
        },
        index=X_test.columns,
    )


def quantify_pdp_vs_ice_heterogeneity(
    fitted_model: RandomForestClassifier,
    X_test: pd.DataFrame,
    feature_name: str,
    regime_col: str,
) -> dict[str, float]:
    """
    Calls `partial_dependence(..., features=[feature_name], kind="both", grid_resolution=15)`
    and computes PDP range and subgroup ICE slope divergence.
    """
    pd_res = partial_dependence(
        fitted_model,
        X_test,
        features=[feature_name],
        kind="both",
        grid_resolution=15,
    )
    pdp_avg = pd_res["average"][0]
    ice_curves = pd_res["individual"][0]

    pos_mask = (X_test[regime_col] > 0).to_numpy()
    neg_mask = (X_test[regime_col] < 0).to_numpy()

    pdp_range = float(np.max(pdp_avg) - np.min(pdp_avg))
    pos_delta = float(np.mean(ice_curves[pos_mask, -1] - ice_curves[pos_mask, 0]))
    neg_delta = float(np.mean(ice_curves[neg_mask, -1] - ice_curves[neg_mask, 0]))
    divergence = float(abs(pos_delta - neg_delta))

    return {
        "pdp_range": pdp_range,
        "pos_regime_mean_delta": pos_delta,
        "neg_regime_mean_delta": neg_delta,
        "abs_slope_divergence": divergence,
    }


if __name__ == "__main__":
    rng = np.random.default_rng(42)
    n = 1500
    x_signal = rng.uniform(-2.0, 2.0, size=n)
    regime = rng.choice([-1.0, 1.0], size=n)
    x_monotonic = rng.normal(0, 1, size=n)
    random_noise_id = rng.uniform(0, 50000, size=n)

    logits = 2.4 * (x_signal * regime) + 1.4 * x_monotonic + rng.normal(0, 1.15, size=n)
    y_all = (logits > 0.0).astype(int)

    df_all = pd.DataFrame(
        {
            "x_signal": x_signal,
            "regime": regime,
            "x_monotonic": x_monotonic,
            "random_noise_id": random_noise_id,
        }
    )

    X_tr, X_te, y_tr, y_te = train_test_split(
        df_all, y_all, test_size=0.30, stratify=y_all, random_state=42
    )
    rf_clf = RandomForestClassifier(n_estimators=100, random_state=42, n_jobs=1).fit(X_tr, y_tr)

    imp_df = compare_mdi_vs_permutation(rf_clf, X_te, y_te)
    assert not imp_df.empty, "Importance DataFrame must not be empty."
    assert imp_df.loc["random_noise_id", "mdi_importance"] > 0.12, (
        "MDI should inflate high-cardinality noise above 0.12."
    )
    assert imp_df.loc["random_noise_id", "perm_importance_mean"] < 0.02, (
        "Permutation importance on held-out test set must crush noise near 0."
    )

    het_metrics = quantify_pdp_vs_ice_heterogeneity(
        rf_clf, X_te, feature_name="x_signal", regime_col="regime"
    )
    assert het_metrics["pdp_range"] < 0.15, "Global PDP should be relatively flat due to cancellation."
    assert het_metrics["pos_regime_mean_delta"] > 0.25, "Positive regime ICE slope must be strongly positive."
    assert het_metrics["neg_regime_mean_delta"] < -0.25, "Negative regime ICE slope must be strongly negative."
    assert het_metrics["abs_slope_divergence"] > 0.50, "ICE divergence should exceed 0.50."

    print("=== MDI vs Held-Out Permutation Importance ===")
    print(imp_df.round(4))
    print("\n=== PDP vs ICE Heterogeneity Audit ===")
    for k, v in het_metrics.items():
        print(f"  {k}: {v:.4f}")
    print("\nAll Lesson 07.3 Reference Solution assertions passed!")
