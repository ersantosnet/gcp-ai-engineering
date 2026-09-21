"""
Lesson 07.2 Exercise: Multi-Model Benchmarking, Bootstrapping & Slice Auditing.

Complete the TODO sections to:
1. Compute non-parametric 95% bootstrap confidence intervals and paired differences.
2. Compute the Pareto-optimal set of models trading off ROC-AUC vs Latency.
3. Audit model performance across customer subgroup slices and flag any slice where
   ROC-AUC drops by more than `max_drop` relative to global ROC-AUC.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.metrics import brier_score_loss, roc_auc_score


def compute_paired_bootstrap_test(
    y_true: np.ndarray,
    prob_candidate: np.ndarray,
    prob_baseline: np.ndarray,
    n_bootstraps: int = 300,
    random_state: int = 42,
) -> dict[str, float | bool]:
    """
    Computes 95% bootstrap confidence intervals for candidate ROC-AUC and for the
    paired difference (candidate_auc - baseline_auc).

    Returns a dict with keys:
        'candidate_ci_low': float (2.5th percentile)
        'candidate_ci_high': float (97.5th percentile)
        'diff_ci_low': float (2.5th percentile of paired difference)
        'diff_ci_high': float (97.5th percentile of paired difference)
        'statistically_significant': bool (True if diff_ci_low > 0.0)
    """
    # TODO 1: Resample indices with replacement `n_bootstraps` times using
    # np.random.default_rng(random_state), evaluate both models on identical resampled
    # indices (skipping degenerate single-class resamples), and compute the percentiles.
    return {
        "candidate_ci_low": 0.0,
        "candidate_ci_high": 0.0,
        "diff_ci_low": 0.0,
        "diff_ci_high": 0.0,
        "statistically_significant": False,
    }


def find_pareto_optimal_models(
    benchmark_df: pd.DataFrame,
    auc_col: str = "roc_auc",
    latency_col: str = "latency_ms",
) -> list[str]:
    """
    Given a DataFrame with columns ['model', auc_col, latency_col], returns the list
    of model names that lie on the Pareto frontier (maximize auc_col, minimize latency_col).
    """
    # TODO 2: Identify all models that are not dominated by any other model in benchmark_df.
    return []


def audit_subgroup_slices(
    y_true: np.ndarray,
    y_prob: np.ndarray,
    slices: np.ndarray,
    max_auc_drop: float = 0.06,
) -> pd.DataFrame:
    """
    Evaluates ROC-AUC and Brier loss per unique slice in `slices`, and adds a boolean
    column 'alert_triggered' which is True when (global_auc - slice_auc) > max_auc_drop.

    Returns a DataFrame sorted by 'slice' ascending with columns:
        ['slice', 'n_samples', 'slice_auc', 'slice_brier', 'auc_drop', 'alert_triggered']
    """
    # TODO 3: Compute global_auc and per-slice metrics, flagging degraded slices.
    return pd.DataFrame()


if __name__ == "__main__":
    rng = np.random.default_rng(42)
    y_test = rng.binomial(1, 0.30, size=800)
    # Candidate is strong globally; baseline is weaker
    prob_base = np.clip(y_test * 0.45 + rng.normal(0.25, 0.22, size=800), 0.01, 0.99)
    prob_cand = np.clip(y_test * 0.65 + rng.normal(0.18, 0.16, size=800), 0.01, 0.99)

    boot_res = compute_paired_bootstrap_test(y_test, prob_cand, prob_base, n_bootstraps=300)
    assert boot_res["candidate_ci_low"] < boot_res["candidate_ci_high"]
    assert boot_res["diff_ci_low"] > 0.0, "Candidate should significantly beat baseline."
    assert boot_res["statistically_significant"] is True

    df_models = pd.DataFrame(
        [
            {"model": "LogisticRegression", "roc_auc": 0.840, "latency_ms": 0.4},
            {"model": "KNN", "roc_auc": 0.815, "latency_ms": 14.2},
            {"model": "HistGBDT", "roc_auc": 0.912, "latency_ms": 2.1},
            {"model": "RBF_SVC", "roc_auc": 0.895, "latency_ms": 19.8},
        ]
    )
    pareto_models = find_pareto_optimal_models(df_models)
    assert set(pareto_models) == {"LogisticRegression", "HistGBDT"}, (
        f"Expected {{'LogisticRegression', 'HistGBDT'}}, got {pareto_models}"
    )

    slice_labels = np.array(["Core"] * 650 + ["DegradedCohort"] * 150)
    # Inject degraded predictions in DegradedCohort
    prob_cand_sliced = prob_cand.copy()
    prob_cand_sliced[650:] = rng.uniform(0.2, 0.8, size=150)

    slice_report = audit_subgroup_slices(
        y_test, prob_cand_sliced, slice_labels, max_auc_drop=0.06
    )
    assert len(slice_report) == 2
    degraded_row = slice_report[slice_report["slice"] == "DegradedCohort"].iloc[0]
    assert bool(degraded_row["alert_triggered"]) is True

    print("All Lesson 07.2 Exercise assertions passed!")
