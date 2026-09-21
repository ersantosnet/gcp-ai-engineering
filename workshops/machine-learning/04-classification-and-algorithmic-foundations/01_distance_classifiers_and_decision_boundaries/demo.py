"""Lesson 04.1 Demo: Distance Classifiers, Spatial Trees & Decision Boundaries.

Demonstrates:
1. Catastrophic failure of unscaled KNeighborsClassifier when feature units differ by 1000x.
2. Bias-Variance trade-off across k in {1, 5, 15, 75} and `uniform` vs `distance` weighting.
3. Empirical query latency & curse-of-dimensionality benchmark across `kd_tree`, `ball_tree`,
   and `brute` as feature dimensionality d grows from 4 to 64.
4. Plotting 2D decision boundaries via `DecisionBoundaryDisplay`.
"""

import time
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.datasets import make_moons
from sklearn.inspection import DecisionBoundaryDisplay
from sklearn.metrics import accuracy_score, log_loss, roc_auc_score
from sklearn.model_selection import train_test_split
from sklearn.neighbors import KNeighborsClassifier
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler


def demo_scaling_and_k_tradeoff() -> tuple[np.ndarray, np.ndarray]:
    """Benchmarks unscaled vs scaled KNN and k/weighting hyperparameter grid."""
    X_moons, y_moons = make_moons(n_samples=900, noise=0.28, random_state=42)
    # Distort coordinate 0 to represent 'annual_income_usd' (x 10,000) while coordinate 1 is 'ratio'
    X_distorted = X_moons.copy()
    X_distorted[:, 0] *= 10000.0

    X_train, X_test, y_train, y_test = train_test_split(
        X_distorted, y_moons, test_size=0.3, stratify=y_moons, random_state=42
    )

    configs = [
        ("Unscaled KNN (k=15, L2 - Distorted!)", KNeighborsClassifier(n_neighbors=15)),
        (
            "Scaled KNN (k=1, uniform - High Variance)",
            make_pipeline(StandardScaler(), KNeighborsClassifier(n_neighbors=1)),
        ),
        (
            "Scaled KNN (k=15, uniform - Balanced)",
            make_pipeline(StandardScaler(), KNeighborsClassifier(n_neighbors=15, weights="uniform")),
        ),
        (
            "Scaled KNN (k=15, distance, L2 Euclidean)",
            make_pipeline(StandardScaler(), KNeighborsClassifier(n_neighbors=15, weights="distance", p=2)),
        ),
        (
            "Scaled KNN (k=15, distance, L1 Manhattan)",
            make_pipeline(StandardScaler(), KNeighborsClassifier(n_neighbors=15, weights="distance", p=1)),
        ),
        (
            "Scaled KNN (k=120, uniform - High Bias)",
            make_pipeline(StandardScaler(), KNeighborsClassifier(n_neighbors=120, weights="uniform")),
        ),
    ]

    rows = []
    for label, clf in configs:
        clf.fit(X_train, y_train)
        acc_tr = accuracy_score(y_train, clf.predict(X_train))
        acc_te = accuracy_score(y_test, clf.predict(X_test))
        proba_te = clf.predict_proba(X_test)[:, 1]
        auc_te = roc_auc_score(y_test, proba_te)
        ll_te = log_loss(y_test, proba_te)
        rows.append(
            {
                "Classifier Configuration": label,
                "Train Acc": acc_tr,
                "Test Acc": acc_te,
                "Test ROC-AUC": auc_te,
                "Test Log-Loss": ll_te,
            }
        )

    print("\n[1] Scaling & Neighborhood Hyperparameter Benchmark (Distorted Moons Dataset):")
    print(pd.DataFrame(rows).to_string(index=False, float_format=lambda v: f"{v:8.4f}"))
    return X_moons, y_moons


def benchmark_spatial_trees() -> None:
    """Measures query time (ms) for kd_tree, ball_tree, and brute across dimensions d=3 vs d=48."""
    rng = np.random.default_rng(42)
    n_train, n_query = 6000, 800
    rows = []

    for d in [3, 12, 48]:
        X_tr = rng.normal(size=(n_train, d))
        y_tr = rng.integers(0, 2, size=n_train)
        X_q = rng.normal(size=(n_query, d))

        timings = {"Dimension d": d}
        for algo in ["kd_tree", "ball_tree", "brute"]:
            clf = KNeighborsClassifier(n_neighbors=10, algorithm=algo, n_jobs=1)
            clf.fit(X_tr, y_tr)
            t0 = time.perf_counter()
            _ = clf.predict(X_q)
            elapsed_ms = (time.perf_counter() - t0) * 1000.0
            timings[f"{algo} Query (ms)"] = elapsed_ms
        rows.append(timings)

    print("\n[2] Spatial Indexing Latency Benchmark (N_train=6,000, N_query=800, single thread):")
    print(pd.DataFrame(rows).to_string(index=False, float_format=lambda v: f"{v:8.2f}"))


def main() -> None:
    print("=" * 84)
    print("LESSON 04.1 DEMO: DISTANCE CLASSIFIERS, SPATIAL TREES & DECISION BOUNDARIES")
    print("=" * 84)

    X_moons, y_moons = demo_scaling_and_k_tradeoff()
    benchmark_spatial_trees()

    # 3. Plot DecisionBoundaryDisplay comparison for k=1, k=15 (distance), and k=120
    out_dir = Path(__file__).resolve().parent
    fig, axes = plt.subplots(1, 3, figsize=(14, 4.2))
    plot_specs = [
        (1, "uniform", "k=1 (Overfitting Islands)"),
        (15, "distance", "k=15, Distance-Weighted (Optimal)"),
        (120, "uniform", "k=120 (Underfitting Smooth)"),
    ]
    for ax, (k_val, w_mode, title) in zip(axes, plot_specs):
        pipe = make_pipeline(
            StandardScaler(), KNeighborsClassifier(n_neighbors=k_val, weights=w_mode)
        ).fit(X_moons, y_moons)
        DecisionBoundaryDisplay.from_estimator(
            pipe,
            X_moons,
            response_method="predict_proba",
            cmap="RdBu",
            alpha=0.65,
            ax=ax,
        )
        ax.scatter(
            X_moons[:, 0],
            X_moons[:, 1],
            c=y_moons,
            cmap="RdBu",
            edgecolors="k",
            s=15,
            alpha=0.7,
        )
        ax.set_title(title)

    plt.tight_layout()
    plot_path = out_dir / "knn_decision_boundaries_demo.png"
    plt.savefig(plot_path, dpi=120)
    plt.close(fig)
    print(f"\nSaved DecisionBoundaryDisplay comparison to: {plot_path}")


if __name__ == "__main__":
    main()
