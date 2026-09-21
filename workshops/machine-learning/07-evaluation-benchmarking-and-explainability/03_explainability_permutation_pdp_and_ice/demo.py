"""
Lesson 07.3 Demo: Explainability — Impurity Bias, Permutation Importance, PDP & ICE.

Demonstrates:
1. Why Random Forest impurity importance (`feature_importances_` / MDI) falsely
   ranks high-cardinality random noise above true causal features.
2. How held-out `permutation_importance` eliminates high-cardinality noise bias.
3. Why a global Partial Dependence Plot (PDP) appears completely flat when a
   feature has opposite effects across subgroups, and how Individual Conditional
   Expectation (ICE) (`partial_dependence(..., kind="both")`) uncovers the interaction.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier
from sklearn.inspection import partial_dependence, permutation_importance
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import train_test_split


def generate_interaction_and_noise_dataset(
    n_samples: int = 2400, random_state: int = 42
) -> tuple[pd.DataFrame, np.ndarray]:
    """
    Constructs a dataset with:
      - `price_change_pct`: Continuous feature in [-2, 2] whose effect on churn
        flips sign depending on `contract_regime` (+1 vs -1).
      - `contract_regime`: Binary regime indicator (-1 = Enterprise Lock-In, +1 = Monthly Flex).
      - `support_latency_hrs`: Monotonic positive driver of churn.
      - `usage_intensity`: Monotonic negative driver of churn.
      - `random_noise_id`: High-cardinality continuous uniform noise (purely uninformative).
      - `low_card_noise`: Binary coin-flip noise (purely uninformative).
    """
    rng = np.random.default_rng(random_state)
    price_change_pct = rng.uniform(-2.0, 2.0, size=n_samples)
    contract_regime = rng.choice([-1.0, 1.0], size=n_samples, p=[0.5, 0.5])
    support_latency_hrs = rng.normal(0.0, 1.0, size=n_samples)
    usage_intensity = rng.normal(0.0, 1.0, size=n_samples)
    random_noise_id = rng.uniform(0.0, 100000.0, size=n_samples)
    low_card_noise = rng.binomial(1, 0.5, size=n_samples).astype(float)

    # True log-odds: strong symmetric interaction (price_change_pct * contract_regime)
    logits = (
        2.2 * (price_change_pct * contract_regime)
        + 1.3 * support_latency_hrs
        - 1.1 * usage_intensity
        + rng.normal(0.0, 1.25, size=n_samples)
    )
    probs = 1.0 / (1.0 + np.exp(-logits))
    y = (probs > 0.5).astype(int)

    df = pd.DataFrame(
        {
            "price_change_pct": price_change_pct,
            "contract_regime": contract_regime,
            "support_latency_hrs": support_latency_hrs,
            "usage_intensity": usage_intensity,
            "random_noise_id": random_noise_id,
            "low_card_noise": low_card_noise,
        }
    )
    return df, y


def main() -> None:
    print("=" * 84)
    print("LESSON 07.3: IMPURITY TRAP, HELD-OUT PERMUTATION IMPORTANCE, PDP & ICE")
    print("=" * 84)

    X_df, y = generate_interaction_and_noise_dataset(n_samples=2400, random_state=42)
    X_train, X_test, y_train, y_test = train_test_split(
        X_df, y, test_size=0.30, stratify=y, random_state=42
    )

    # 1. Fit unconstrained RandomForest to expose MDI impurity bias on high-cardinality noise
    rf = RandomForestClassifier(
        n_estimators=150, max_depth=None, min_samples_leaf=1, random_state=42, n_jobs=1
    )
    rf.fit(X_train, y_train)
    test_auc = roc_auc_score(y_test, rf.predict_proba(X_test)[:, 1])
    print(f"\n[1] Fitted RandomForestClassifier | Held-Out Test ROC-AUC = {test_auc:.4f}")

    # 2. Compare MDI (`feature_importances_`) vs Held-Out Permutation Importance
    mdi_series = pd.Series(rf.feature_importances_, index=X_df.columns)
    perm_res = permutation_importance(
        rf, X_test, y_test, scoring="roc_auc", n_repeats=15, random_state=42, n_jobs=1
    )
    perm_series = pd.Series(perm_res.importances_mean, index=X_df.columns)

    comp_df = pd.DataFrame(
        {
            "Feature": X_df.columns,
            "MDI Impurity Importance": mdi_series.values.round(4),
            "MDI Rank": mdi_series.rank(ascending=False).astype(int).values,
            "Held-Out Perm Importance (dAUC)": perm_series.values.round(4),
            "Perm Rank": perm_series.rank(ascending=False).astype(int).values,
        }
    ).sort_values("Perm Rank")

    print("\n[2] MDI Impurity Bias vs Held-Out Permutation Importance Audit:")
    print(comp_df.to_string(index=False))

    # 3. Fit HistGradientBoosting and inspect PDP vs ICE on `price_change_pct`
    hgb = HistGradientBoostingClassifier(max_iter=120, random_state=42)
    hgb.fit(X_train, y_train)

    pd_result = partial_dependence(
        hgb,
        X_test,
        features=["price_change_pct"],
        kind="both",
        grid_resolution=20,
    )
    grid_vals = pd_result["grid_values"][0]
    pdp_avg = pd_result["average"][0]
    ice_matrix = pd_result["individual"][0]  # shape: (n_test_samples, 20)

    # Separate ICE trajectories by contract_regime (+1 vs -1)
    pos_regime_mask = (X_test["contract_regime"] == 1.0).to_numpy()
    neg_regime_mask = (X_test["contract_regime"] == -1.0).to_numpy()

    ice_slope_pos = float(np.mean(ice_matrix[pos_regime_mask, -1] - ice_matrix[pos_regime_mask, 0]))
    ice_slope_neg = float(np.mean(ice_matrix[neg_regime_mask, -1] - ice_matrix[neg_regime_mask, 0]))
    pdp_global_range = float(np.max(pdp_avg) - np.min(pdp_avg))

    print("\n[3] Global PDP Cancellation vs Local ICE Regime Trajectories (`price_change_pct`):")
    print(f"    Global PDP Peak-to-Trough Range (Appears Flat!) : {pdp_global_range:.4f}")
    print(f"    Mean ICE Delta (Regime +1: Monthly Flex)        : +{ice_slope_pos:.4f} (Strong Positive)")
    print(f"    Mean ICE Delta (Regime -1: Enterprise Lock-In)  : {ice_slope_neg:.4f} (Strong Negative)")
    print("    -> Global PDP cancels opposite subgroup slopes; ICE exposes the exact interaction!")
    print("=" * 84)


if __name__ == "__main__":
    main()
