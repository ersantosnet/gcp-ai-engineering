"""Solution script for 14-evaluation-and-llm-as-judge / 04_agent_and_trajectory_evals."""

import collections

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402


def trajectory_precision_recall(actual: list[str], expected: list[str]) -> tuple[float, float]:
    if not actual and not expected:
        return 1.0, 1.0
    if not actual:
        return 0.0, 0.0
    if not expected:
        return 0.0, 1.0
    act_counts = collections.Counter(actual)
    exp_counts = collections.Counter(expected)
    overlap = sum((act_counts & exp_counts).values())
    return overlap / len(actual), overlap / len(expected)


def in_order_match(actual: list[str], expected: list[str]) -> bool:
    if not expected:
        return True
    idx = 0
    for item in actual:
        if item == expected[idx]:
            idx += 1
            if idx == len(expected):
                return True
    return False


def main():
    print("Running 04_solutions.py...")
    act = ["verify_id", "audit_log", "query_db"]
    exp = ["verify_id", "query_db"]

    assert in_order_match(act, exp)
    prec, rec = trajectory_precision_recall(act, exp)
    print(f"Trajectory Precision = {prec:.2f}, Recall = {rec:.2f}")
    assert rec == 1.0

    fig, ax = plt.subplots(figsize=(5, 3))
    ax.bar(["Precision", "Recall"], [prec, rec], color=["#9467bd", "#8c564b"])
    ax.set_ylim(0, 1.2)
    plt.tight_layout()
    plt.close(fig)
    print("✅ 04_solutions.py completed successfully.")


if __name__ == "__main__":
    main()
