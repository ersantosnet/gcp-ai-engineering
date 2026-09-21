"""
Lesson 08.3 Demo: Data Drift Monitoring (PSI & KS-Test) & Automated Retraining.

Demonstrates:
1. Reference training baseline vs 3 sequential production deployment windows:
   - Window Q1: Stable Regime (Green: PSI < 0.10)
   - Window Q2: Moderate Covariate Shift (Amber: 0.10 <= PSI < 0.25)
   - Window Q3: Severe Covariate + Concept Shift (Red: PSI >= 0.25 & Brier spike)
2. Computing Feature PSI, Prediction Probability KS-Test (`scipy.stats.ks_2samp`),
   and Brier Calibration Decay across windows.
3. Automated Champion-Challenger Retraining Gate triggered on Window Q3.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.stats import ks_2samp
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.metrics import brier_score_loss, roc_auc_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler


def compute_psi(
    reference: np.ndarray, current: np.ndarray, n_bins: int = 10, eps: float = 1e-4
) -> float:
    """Computes Population Stability Index (PSI) using fixed reference decile bins."""
    bin_edges = np.percentile(reference, np.linspace(0, 100, n_bins + 1))
    bin_edges[0] = -np.inf
    bin_edges[-1] = np.inf

    ref_counts, _ = np.histogram(reference, bins=bin_edges)
    cur_counts, _ = np.histogram(current, bins=bin_edges)

    p = np.clip(ref_counts / len(reference), eps, 1.0)
    q = np.clip(cur_counts / len(current), eps, 1.0)
    return float(np.sum((q - p) * np.log(q / p)))


def generate_window_data(
    n_samples: int,
    mean_shift: float,
    concept_flip: bool,
    seed: int,
) -> tuple[np.ndarray, np.ndarray]:
    """Generates synthetic tabular telemetry under specified covariate and concept shifts."""
    rng = np.random.default_rng(seed)
    X = rng.normal(loc=0.0, scale=1.0, size=(n_samples, 6))
    # Apply covariate shift to primary drivers X[:, 0] and X[:, 1]
    X[:, 0] += mean_shift
    X[:, 1] += 0.6 * mean_shift

    if not concept_flip:
        logits = 1.6 * X[:, 0] - 1.3 * X[:, 1] + 0.8 * X[:, 2] + rng.normal(0, 0.7, n_samples)
    else:
        # Concept shift in Q3: X[:, 1] reverses relationship and X[:, 3] becomes dominant
        logits = 0.8 * X[:, 0] + 1.7 * X[:, 1] - 1.5 * X[:, 3] + rng.normal(0, 0.7, n_samples)

    probs = 1.0 / (1.0 + np.exp(-logits))
    y = (probs > 0.5).astype(int)
    return X, y


def main() -> None:
    print("=" * 86)
    print("LESSON 08.3: PRODUCTION DRIFT MONITORING (PSI / KS) & AUTO-RETRAINING")
    print("=" * 86)

    X_ref, y_ref = generate_window_data(2000, mean_shift=0.0, concept_flip=False, seed=42)
    champion = Pipeline(
        [
            ("scaler", StandardScaler()),
            ("clf", HistGradientBoostingClassifier(max_iter=100, random_state=42)),
        ]
    )
    champion.fit(X_ref, y_ref)
    ref_probs = champion.predict_proba(X_ref)[:, 1]
    ref_brier = float(brier_score_loss(y_ref, ref_probs))
    ref_auc = float(roc_auc_score(y_ref, ref_probs))
    print(
        f"\n[1] Champion Model Trained on Reference Baseline (N=2000): "
        f"ROC-AUC={ref_auc:.4f}, Brier={ref_brier:.4f}"
    )

    windows = [
        ("Q1 (Stable)", 0.05, False, 101),
        ("Q2 (Moderate Covariate Shift)", 0.48, False, 102),
        ("Q3 (Severe Drift + Concept Shift)", 1.15, True, 103),
    ]

    monitor_rows = []
    q3_data: tuple[np.ndarray, np.ndarray] | None = None

    for w_name, shift, c_flip, seed in windows:
        X_w, y_w = generate_window_data(1200, mean_shift=shift, concept_flip=c_flip, seed=seed)
        if "Q3" in w_name:
            q3_data = (X_w, y_w)

        w_probs = champion.predict_proba(X_w)[:, 1]
        psi_f0 = compute_psi(X_ref[:, 0], X_w[:, 0])
        psi_pred = compute_psi(ref_probs, w_probs)
        ks_stat, ks_pval = ks_2samp(ref_probs, w_probs)
        w_auc = float(roc_auc_score(y_w, w_probs))
        w_brier = float(brier_score_loss(y_w, w_probs))
        brier_decay = w_brier - ref_brier

        status = "GREEN (OK)"
        if psi_f0 >= 0.25 or brier_decay > 0.04:
            status = "RED (RETRAIN!)"
        elif psi_f0 >= 0.10:
            status = "AMBER (WARN)"

        monitor_rows.append(
            {
                "Window": w_name,
                "Feature0 PSI": round(psi_f0, 4),
                "Pred PSI": round(psi_pred, 4),
                "KS Stat": round(float(ks_stat), 4),
                "KS p-val": f"{ks_pval:.2e}",
                "ROC-AUC": round(w_auc, 4),
                "Brier": round(w_brier, 4),
                "Alert Status": status,
            }
        )

    df_mon = pd.DataFrame(monitor_rows)
    print("\n[2] Production Telemetry Drift & Calibration Decay Dashboard:")
    print(df_mon.to_string(index=False))

    # 3. Trigger Automated Challenger Retraining on Q3 Drift Alert
    assert q3_data is not None
    X_q3, y_q3 = q3_data
    X_retrain, y_retrain = X_q3[:800], y_q3[:800]
    X_eval, y_eval = X_q3[800:], y_q3[800:]

    # Combine Reference + Recent Q3 data with 4x recency weighting on Q3 samples
    X_combined = np.vstack([X_ref, X_retrain])
    y_combined = np.concatenate([y_ref, y_retrain])
    recency_weights = np.concatenate([np.ones(len(y_ref)) * 0.25, np.ones(len(y_retrain)) * 2.0])

    challenger = Pipeline(
        [
            ("scaler", StandardScaler()),
            ("clf", HistGradientBoostingClassifier(max_iter=100, random_state=42)),
        ]
    )
    challenger.fit(X_combined, y_combined, clf__sample_weight=recency_weights)

    champ_eval_probs = champion.predict_proba(X_eval)[:, 1]
    chall_eval_probs = challenger.predict_proba(X_eval)[:, 1]

    champ_auc = float(roc_auc_score(y_eval, champ_eval_probs))
    chall_auc = float(roc_auc_score(y_eval, chall_eval_probs))
    champ_brier = float(brier_score_loss(y_eval, champ_eval_probs))
    chall_brier = float(brier_score_loss(y_eval, chall_eval_probs))

    promoted = (chall_auc - champ_auc >= 0.02) and (chall_brier < champ_brier)
    print("\n[3] Automated Champion vs Challenger Promotion Gate (Evaluated on Q3 Holdout):")
    print(f"    Stale Champion   -> ROC-AUC: {champ_auc:.4f} | Brier Loss: {champ_brier:.4f}")
    print(f"    Fresh Challenger -> ROC-AUC: {chall_auc:.4f} | Brier Loss: {chall_brier:.4f}")
    print(f"    Net Improvement  -> dAUC: +{chall_auc - champ_auc:.4f} | dBrier: {chall_brier - champ_brier:.4f}")
    print(f"    Promotion Gate Decision: {'PROMOTED TO PRODUCTION' if promoted else 'REJECTED'}")
    print("=" * 86)


if __name__ == "__main__":
    main()
