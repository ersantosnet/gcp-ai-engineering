"""Solutions to the challenges of 04_statistics_for_evaluation.ipynb.

Run from learning/: uv run --offline python 00-math-for-ai/challenges/solutions/04_solutions.py
"""

from __future__ import annotations

import learnkit  # noqa: I001
import matplotlib

matplotlib.use("Agg")  # headless (repo rule 04 & Q13)

import matplotlib.pyplot as plt  # noqa: E402, I001
import numpy as np  # noqa: E402, I001
import scipy.stats  # noqa: E402, I001

# --------------------------------------------------------------------------------------------
# Challenge 1 — Simulation-Based Power Curve for LLM Benchmark Sizing
# --------------------------------------------------------------------------------------------
def power_simulation(
    delta: float,
    std_diff: float,
    n: int,
    alpha: float = 0.05,
    n_sims: int = 1000,
    seed: int = 42,
) -> float:
    """Compute empirical statistical power to detect delta on sample size n."""
    local_rng = np.random.default_rng(seed)
    # Generate differences ~ Normal(delta, std_diff)
    diffs = local_rng.normal(loc=delta, scale=std_diff, size=(n_sims, n))
    means = np.mean(diffs, axis=1)
    stds = np.std(diffs, axis=1, ddof=1)
    se = stds / np.sqrt(n)
    t_stats = means / se

    t_crit = scipy.stats.t.ppf(1.0 - alpha / 2.0, df=n - 1)
    # Power = fraction of simulations rejecting the null hypothesis H0: delta == 0
    power = float(np.mean(np.abs(t_stats) >= t_crit))
    return power


def challenge_1() -> None:
    """Compute and plot power curves across effect sizes and benchmark sample sizes."""
    print("--- Running Challenge 1: Simulation-Based Power Curve ---")
    std_diff = 0.30
    deltas = [0.02, 0.04, 0.06, 0.08]
    sample_sizes = [50, 100, 200, 400, 800]

    power_matrix = np.zeros((len(deltas), len(sample_sizes)))

    for i, d in enumerate(deltas):
        for j, n in enumerate(sample_sizes):
            power_matrix[i, j] = power_simulation(delta=d, std_diff=std_diff, n=n, n_sims=500)

    # Assert that power is monotonically non-decreasing with sample size
    for i in range(len(deltas)):
        assert np.all(np.diff(power_matrix[i, :]) >= -0.05), "Power should generally increase with sample size"

    # Assert that larger effect sizes require smaller sample sizes for >80% power
    assert power_matrix[-1, 1] > 0.70, "Large delta should have high power even with n=100"

    fig, ax = plt.subplots(figsize=(8, 5))
    palette = learnkit.plots.PALETTE
    for i, d in enumerate(deltas):
        ax.plot(sample_sizes, power_matrix[i, :], "o-", color=palette[i % len(palette)], label=f"$\\Delta = {d * 100:.0f}\\%$ gain")

    ax.axhline(0.80, color="gray", ls="--", lw=1.5, label="80% Target Power")
    ax.set_xlabel("Benchmark Sample Size ($n$)")
    ax.set_ylabel("Statistical Power ($1 - \\beta$)")
    ax.set_title("LLM Benchmark Sizing: Power vs Sample Size")
    ax.legend()
    ax.grid(True, alpha=0.3)

    out_path = learnkit.artifact_path("00", "04_power_curve.png")
    fig.savefig(out_path, dpi=100)
    plt.close(fig)
    print(f"✅ Challenge 1 solved: Power curve saved to {out_path}")


# --------------------------------------------------------------------------------------------
# Challenge 2 — Step-Down Holm-Bonferroni Correction & Sequential Stopping
# --------------------------------------------------------------------------------------------
def holm_bonferroni(p_values: np.ndarray, alpha: float = 0.05) -> tuple[np.ndarray, np.ndarray]:
    """Step-down Holm-Bonferroni procedure to control FWER with more power than Bonferroni."""
    p_vals = np.asarray(p_values, dtype=float)
    m = len(p_vals)
    if m == 0:
        return np.array([], dtype=bool), np.array([], dtype=float)

    sorted_indices = np.argsort(p_vals)
    sorted_p = p_vals[sorted_indices]

    rejected_sorted = np.zeros(m, dtype=bool)
    for i in range(m):
        threshold = alpha / (m - i)
        if sorted_p[i] <= threshold:
            rejected_sorted[i] = True
        else:
            # Step down stops at the first failure to reject
            break

    rejected = np.zeros(m, dtype=bool)
    rejected[sorted_indices] = rejected_sorted

    # Adjusted p-values: adj_p_i = max_{j <= i} (min(1, (m - j + 1) * p_(j)))
    raw_adj = np.minimum(1.0, sorted_p * (m - np.arange(m)))
    adj_p_sorted = np.maximum.accumulate(raw_adj)
    adjusted_p = np.empty(m, dtype=float)
    adjusted_p[sorted_indices] = adj_p_sorted

    return rejected, adjusted_p


def challenge_2() -> None:
    """Demonstrate Holm-Bonferroni vs Bonferroni and the danger of naive sequential stopping."""
    print("--- Running Challenge 2: Holm-Bonferroni & Sequential Stopping ---")
    local_rng = np.random.default_rng(123)

    # 1. Compare Holm-Bonferroni vs Standard Bonferroni
    test_p = np.array([0.005, 0.012, 0.018, 0.040, 0.120, 0.450])
    m = len(test_p)
    bonf_thresh = 0.05 / m  # 0.00833
    bonf_rejected = test_p <= bonf_thresh

    holm_rejected, adj_p = holm_bonferroni(test_p, alpha=0.05)

    print(f"Raw p-values: {test_p}")
    print(f"Bonferroni rejected count:      {int(np.sum(bonf_rejected))} (thresh = {bonf_thresh:.4f})")
    print(f"Holm-Bonferroni rejected count: {int(np.sum(holm_rejected))}")

    # Holm-Bonferroni should reject at least as many as Bonferroni
    assert np.sum(holm_rejected) >= np.sum(bonf_rejected), "Holm-Bonferroni must be at least as powerful as Bonferroni"
    learnkit.assert_close(adj_p[0], test_p[0] * m, atol=1e-5, name="First adjusted p-value matches m * p1")

    # 2. Sequential early stopping p-hacking simulation
    # Under null hypothesis (delta = 0), peeking every 10 samples up to 100 samples
    sim_runs = 500
    early_stop_false_positives = 0

    for _ in range(sim_runs):
        stream = local_rng.normal(0.0, 1.0, size=100)
        # Peek at n = 10, 20, ..., 100
        for step in range(10, 101, 10):
            sub = stream[:step]
            t_stat = np.mean(sub) / (np.std(sub, ddof=1) / np.sqrt(step))
            p_val = 2.0 * (1.0 - scipy.stats.t.cdf(np.abs(t_stat), df=step - 1))
            if p_val < 0.05:
                early_stop_false_positives += 1
                break  # Peeking and stopping early!

    false_pos_rate = early_stop_false_positives / sim_runs
    print(f"Sequential peeking false positive rate without alpha-spending: {false_pos_rate * 100:.1f}% (nominal: 5%)")
    assert false_pos_rate > 0.12, "Sequential peeking must noticeably inflate false positive rate above 5%"
    print("✅ Challenge 2 solved: Holm-Bonferroni and sequential inflation verified")


if __name__ == "__main__":
    learnkit.setup()
    challenge_1()
    challenge_2()
    print("🎉 All 04 challenges completed successfully!")
