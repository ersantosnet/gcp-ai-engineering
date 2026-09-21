"""
Lesson 07.2 Reference Solution: Multi-Model Benchmarking, Bootstrapping & Slice Auditing.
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
    """
    rng = np.random.default_rng(random_state)
    n = len(y_true)
    cand_aucs = []
    diffs = []

    for _ in range(n_bootstraps):
        idx = rng.integers(0, n, size=n)
        if len(np.unique(y_true[idx])) < 2:
            continue
        auc_c = roc_auc_score(y_true[idx], prob_candidate[idx])
        auc_b = roc_auc_score(y_true[idx], prob_baseline[idx])
        cand_aucs.append(auc_c)
        diffs.append(auc_c - auc_b)

    cand_low = float(np.percentile(cand_aucs, 2.5))
    cand_high = float(np.percentile(cand_aucs, 97.5))
    diff_low = float(np.percentile(diffs, 2.5))
    diff_high = float(np.percentile(diffs, 97.5))

    return {
        "candidate_ci_low": cand_low,
        "candidate_ci_high": cand_high,
        "diff_ci_low": diff_low,
        "diff_ci_high": diff_high,
        "statistically_significant": bool(diff_low > 0.0),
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
    pareto_names: list[str] = []
    for i, row_i in benchmark_df.iterrows():
        dominated = False
        for j, row_j in benchmark_df.iterrows():
            if i == j:
                continue
            if (
                row_j[auc_col] >= row_i[auc_col]
                and row_j[latency_col] <= row_i[latency_col]
                and (
                    row_j[auc_col] > row_i[auc_col]
                    or row_j[latency_col] < row_i[latency_col]
                )
            ):
                dominated = True
                break
        if not dominated:
            pareto_names.append(str(row_i["model"]))
    return pareto_names


def audit_subgroup_slices(
    y_true: np.ndarray,
    y_prob: np.ndarray,
    slices: np.ndarray,
    max_auc_drop: float = 0.06,
) -> pd.DataFrame:
    """
    Evaluates ROC-AUC and Brier loss per unique slice in `slices`, and adds a boolean
    column 'alert_triggered' which is True when (global_auc - slice_auc) > max_auc_drop.
    """
    global_auc = float(roc_auc_score(y_true, y_prob))
    rows = []
    for s_val in sorted(np.unique(slices)):
        mask = slices == s_val
        s_auc = float(roc_auc_score(y_true[mask], y_prob[mask]))
        s_brier = float(brier_score_loss(y_true[mask], y_prob[mask]))
        drop = global_auc - s_auc
        rows.append(
            {
                "slice": str(s_val),
                "n_samples": int(mask.sum()),
                "slice_auc": s_auc,
                "slice_brier": s_brier,
                "auc_drop": drop,
                "alert_triggered": bool(drop > max_auc_drop),
            }
        )
    return pd.DataFrame(rows).sort_values("slice").reset_index(drop=True)


if __name__ == "__main__":
    rng = np.random.default_rng(42)
    y_test = rng.binomial(1, 0.30, size=800)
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
    prob_cand_sliced = prob_cand.copy()
    prob_cand_sliced[650:] = rng.uniform(0.2, 0.8, size=150)

    slice_report = audit_subgroup_slices(
        y_test, prob_cand_sliced, slice_labels, max_auc_drop=0.06
    )
    assert len(slice_report) == 2
    degraded_row = slice_report[slice_report["slice"] == "DegradedCohort"].iloc[0]
    assert bool(degraded_row["alert_triggered"]) is True

    print("=== Paired Bootstrap Result ===")
    print(boot_res)
    print("\n=== Pareto Optimal Models ===")
    print(pareto_models)
    print("\n=== Subgroup Slice Audit ===")
    print(slice_report.to_string(index=False))
    print("\nAll Lesson 07.2 Reference Solution assertions passed!")
