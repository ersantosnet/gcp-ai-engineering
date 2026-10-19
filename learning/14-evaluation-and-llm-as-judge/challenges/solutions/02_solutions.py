"""Solution script for 14-evaluation-and-llm-as-judge / 02_metrics_zoo."""

import math

import matplotlib
import numpy as np

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402


def compute_unbiased_pass_at_k(n: int, c: int, k: int) -> float:
    """Chen et al. pass@k estimator."""
    if n - c < k:
        return 1.0
    prod = 1.0
    for i in range(k):
        prod *= (n - c - i) / (n - i)
    return 1.0 - prod


def compute_ece(confidences: np.ndarray, accuracies: np.ndarray, n_bins: int = 10) -> float:
    bins = np.linspace(0.0, 1.0, n_bins + 1)
    ece = 0.0
    for i in range(n_bins):
        low, high = bins[i], bins[i+1]
        mask = (confidences >= low) & (confidences <= high if i == n_bins - 1 else confidences < high)
        if np.sum(mask) > 0:
            acc = np.mean(accuracies[mask])
            conf = np.mean(confidences[mask])
            ece += (np.sum(mask) / len(confidences)) * abs(acc - conf)
    return float(ece)


def main():
    print("Running 02_solutions.py...")
    # Test pass@k
    p1 = compute_unbiased_pass_at_k(20, 5, 1)
    p5 = compute_unbiased_pass_at_k(20, 5, 5)
    assert math.isclose(p1, 0.25)
    assert p5 > p1
    print(f"pass@1 = {p1:.4f}, pass@5 = {p5:.4f}")

    # Test ECE
    confs = np.array([0.9, 0.8, 0.7, 0.6, 0.95])
    accs = np.array([1, 1, 0, 1, 0])
    ece = compute_ece(confs, accs, n_bins=5)
    print(f"ECE = {ece:.4f}")
    assert 0.0 <= ece <= 1.0

    fig, ax = plt.subplots(figsize=(5, 3))
    ax.plot([1, 2, 3, 4, 5], [compute_unbiased_pass_at_k(20, 5, k) for k in range(1, 6)], "o-")
    ax.set_title("pass@k vs k")
    plt.tight_layout()
    plt.close(fig)
    print("✅ 02_solutions.py completed successfully.")


if __name__ == "__main__":
    main()
