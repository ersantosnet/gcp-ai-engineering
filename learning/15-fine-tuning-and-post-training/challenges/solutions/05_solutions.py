#!/usr/bin/env python3
"""Solutions for Folder 15 (Fine-Tuning & Post-Training) — Notebook 05 Challenges.

Challenge 1: McNemar's Discordance Matrix for Paired Model Comparison
Challenge 2: Out-of-Distribution Calibration Sweeper across Sequence Lengths
"""

from __future__ import annotations

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from scipy import stats  # noqa: E402

# ---------------------------------------------------------------------------
# Challenge 1: McNemar's Discordance Matrix
# ---------------------------------------------------------------------------

def compute_mcnemar_test(
    y_true: np.ndarray,
    pred_base: np.ndarray,
    pred_cand: np.ndarray,
) -> dict[str, float]:
    """Compute 2x2 contingency table and McNemar's chi-square test with continuity correction.

    Contingency cells:
      b: Base Correct, Candidate Incorrect (regressions)
      c: Base Incorrect, Candidate Correct (improvements)
    """
    base_corr = (pred_base == y_true)
    cand_corr = (pred_cand == y_true)

    # Contingency cells
    b = int(np.sum(base_corr & ~cand_corr))  # regressions
    c = int(np.sum(~base_corr & cand_corr))  # improvements
    a = int(np.sum(base_corr & cand_corr))   # both correct
    d = int(np.sum(~base_corr & ~cand_corr)) # both wrong

    # Edwards' continuity correction: (|b - c| - 1)^2 / (b + c)
    stat = 0.0
    p_value = 1.0
    if (b + c) > 0:
        stat = ((abs(b - c) - 1.0) ** 2) / (b + c)
        p_value = 1.0 - stats.chi2.cdf(stat, df=1)

    return {
        "both_correct": a,
        "regressions_b": b,
        "improvements_c": c,
        "both_wrong": d,
        "statistic": float(stat),
        "p_value": float(p_value),
        "net_gain": c - b,
    }


def run_challenge_1() -> None:
    print("=== Challenge 1: McNemar's Discordance Matrix ===")
    np.random.seed(42)
    n = 200
    y_true = np.ones(n, dtype=int)
    # Base model gets 75% correct
    pred_base = (np.random.rand(n) < 0.75).astype(int)
    # Candidate gets 85% correct, but regresses on 10 examples
    pred_cand = pred_base.copy()
    # 10 regressions (was 1, became 0)
    base_correct_idx = np.where(pred_base == 1)[0]
    pred_cand[base_correct_idx[:10]] = 0
    # 30 improvements (was 0, became 1)
    base_wrong_idx = np.where(pred_base == 0)[0]
    pred_cand[base_wrong_idx[:30]] = 1

    res = compute_mcnemar_test(y_true, pred_base, pred_cand)
    print(f"Regressions (b): {res['regressions_b']} | Improvements (c): {res['improvements_c']}")
    print(f"Net Gain: {res['net_gain']} | Chi2 Stat: {res['statistic']:.2f} | p-value: {res['p_value']:.4e}")
    assert res["improvements_c"] > res["regressions_b"], "Candidate should have net positive improvements!"
    assert res["p_value"] < 0.05, "Uplift should be statistically significant!"


# ---------------------------------------------------------------------------
# Challenge 2: Out-of-Distribution Calibration Sweeper
# ---------------------------------------------------------------------------

def evaluate_length_conditioned_ece(
    lengths: np.ndarray,
    confidences: np.ndarray,
    corrects: np.ndarray,
    n_length_bins: int = 4,
) -> list[tuple[float, float, float]]:
    """Compute ECE stratified across input sequence length bins."""
    quantiles = np.linspace(0, 100, n_length_bins + 1)
    bins = np.percentile(lengths, quantiles)
    results: list[tuple[float, float, float]] = []

    for i in range(n_length_bins):
        mask = (lengths >= bins[i]) & (lengths <= bins[i + 1])
        if np.sum(mask) == 0:
            continue
        sub_confs = confidences[mask]
        sub_corrects = corrects[mask]

        # Calculate ECE inside this length cohort
        bin_acc = float(np.mean(sub_corrects))
        bin_conf = float(np.mean(sub_confs))
        ece_gap = abs(bin_acc - bin_conf)
        median_len = float(np.median(lengths[mask]))
        results.append((median_len, bin_acc, ece_gap))

    return results


def run_challenge_2() -> None:
    print("\n=== Challenge 2: Length-Conditioned ECE Calibration ===")
    np.random.seed(101)
    n = 300
    seq_lengths = np.random.exponential(scale=256, size=n) + 32
    # Accuracy degrades with length, but model remains overconfident
    accs = np.clip(0.90 - (seq_lengths / 1000.0) * 0.35, 0.40, 0.95)
    corrects = (np.random.rand(n) < accs).astype(float)
    # Overconfident model outputs ~0.88 regardless of input length
    confs = np.clip(0.88 + np.random.normal(0, 0.05, size=n), 0.51, 0.99)

    stratified = evaluate_length_conditioned_ece(seq_lengths, confs, corrects, n_length_bins=4)
    for median_len, acc, ece_gap in stratified:
        print(f"  Length ~{median_len:4.0f} tokens | Accuracy: {acc*100:5.1f}% | ECE Gap: {ece_gap:.3f}")

    assert len(stratified) == 4, "Should have 4 length cohorts!"
    # Long sequences should have larger calibration gap
    assert stratified[-1][2] > stratified[0][2], "Long contexts should exhibit higher calibration gap!"


def main() -> None:
    run_challenge_1()
    run_challenge_2()

    # Headless plot validation (Q13)
    fig, ax = plt.subplots(figsize=(5, 3))
    ax.bar(["Regressions", "Improvements"], [10, 30], color=["#d93025", "#1e8e3e"])
    ax.set_title("McNemar Discordance Summary")
    plt.tight_layout()
    plt.close(fig)
    print("\nAll Folder 15 / Notebook 05 challenge solutions verified successfully!")


if __name__ == "__main__":
    main()
