"""Solution script for 14-evaluation-and-llm-as-judge / 01_eval_driven_development."""

import matplotlib
import numpy as np

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402


def generate_synthetic_stress_suite(n_items: int = 100) -> list[dict]:
    """Generates synthetic stress items with perturbations."""
    np.random.seed(42)
    suite = []
    typos = ["cuzt", "cuust", "csut", "custt"]
    for i in range(n_items):
        prefix = np.random.choice(typos) if np.random.rand() < 0.3 else "cust"
        num = np.random.randint(100, 999)
        suite.append({
            "id": f"synthetic_{i:03d}",
            "prompt": f"Check balance for {prefix}-{num}",
            "expected_id": f"cust-{num}",
        })
    return suite


def main():
    print("Running 01_solutions.py...")
    suite = generate_synthetic_stress_suite(100)
    assert len(suite) == 100
    print(f"Generated {len(suite)} synthetic stress test cases.")

    fig, ax = plt.subplots(figsize=(5, 3))
    ax.bar(["Happy", "Stress"], [40, 100], color=["#1f77b4", "#ff7f0e"])
    ax.set_title("Evaluation Test Suite Sizes")
    plt.tight_layout()
    plt.close(fig)
    print("✅ 01_solutions.py completed successfully.")


if __name__ == "__main__":
    main()
