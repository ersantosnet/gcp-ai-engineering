"""Solution script for 14-evaluation-and-llm-as-judge / 03_llm_as_judge_from_scratch."""

import matplotlib
import numpy as np

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402


def compute_cohens_kappa(rater1: list[int], rater2: list[int]) -> float:
    n = len(rater1)
    matrix = np.zeros((2, 2))
    for r1, r2 in zip(rater1, rater2, strict=True):
        matrix[r1][r2] += 1
    po = np.trace(matrix) / n
    pe = np.sum(np.sum(matrix, axis=1) * np.sum(matrix, axis=0)) / (n * n)
    return float((po - pe) / (1.0 - pe))


def rogan_gladen(raw_prev: float, sens: float, spec: float) -> float:
    denom = sens + spec - 1.0
    return float(np.clip((raw_prev + spec - 1.0) / denom, 0.0, 1.0))


def main():
    print("Running 03_solutions.py...")
    r1 = [1, 1, 0, 1, 0, 1, 1, 0, 0, 1]
    r2 = [1, 1, 0, 1, 0, 1, 0, 0, 0, 1]
    kappa = compute_cohens_kappa(r1, r2)
    print(f"Cohen's Kappa: {kappa:.4f}")
    assert kappa > 0.70

    rg_est = rogan_gladen(0.60, 0.90, 0.85)
    print(f"Rogan-Gladen estimate: {rg_est:.4f}")
    assert 0.0 <= rg_est <= 1.0

    fig, ax = plt.subplots(figsize=(5, 3))
    ax.bar(["Kappa", "Rogan-Gladen"], [kappa, rg_est], color=["#2ca02c", "#d62728"])
    ax.set_ylim(0, 1)
    plt.tight_layout()
    plt.close(fig)
    print("✅ 03_solutions.py completed successfully.")


if __name__ == "__main__":
    main()
