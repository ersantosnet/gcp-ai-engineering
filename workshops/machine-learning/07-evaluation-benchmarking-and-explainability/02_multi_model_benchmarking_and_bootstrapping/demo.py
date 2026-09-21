"""
Lesson 07.2 Demo: Multi-Model Benchmarking, Bootstrapping & Subgroup Slice Auditing.

Benchmarks 6 core algorithm families (KNN, Logistic Regression, Decision Tree,
RBF SVM, Random Forest, HistGradientBoosting) + Dummy baseline using:
1. 95% Non-Parametric Bootstrap Confidence Intervals (ROC-AUC, PR-AUC, Brier).
2. Inference Latency (ms / 1k rows) vs ROC-AUC Pareto Frontier identification.
3. Granular Subgroup Slice Auditing across customer segments to expose hidden
   False Negative Rate (FNR) and Brier calibration disparities.
"""

from __future__ import annotations

import time
import numpy as np
import pandas as pd
from sklearn.calibration import CalibratedClassifierCV
from sklearn.datasets import make_classification
from sklearn.dummy import DummyClassifier
from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    average_precision_score,
    brier_score_loss,
    roc_auc_score,
)
from sklearn.model_selection import train_test_split
from sklearn.neighbors import KNeighborsClassifier
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVC
from sklearn.tree import DecisionTreeClassifier


def generate_segmented_dataset(
    n_samples: int = 3000, random_state: int = 42
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Generates tabular features, binary targets, and customer segment slices."""
    X, y = make_classification(
        n_samples=n_samples,
        n_features=18,
        n_informative=10,
        n_redundant=4,
        n_clusters_per_class=2,
        weights=[0.72, 0.28],
        class_sep=0.9,
        flip_y=0.04,
        random_state=random_state,
    )
    rng = np.random.default_rng(random_state)
    segments = rng.choice(
        ["Enterprise", "Mid-Market", "SMB", "New-Onboarding"],
        size=n_samples,
        p=[0.20, 0.35, 0.30, 0.15],
    )
    # Inject domain shift / non-linear interaction in "New-Onboarding" slice
    onboarding_mask = segments == "New-Onboarding"
    X[onboarding_mask, 0] *= -1.4
    X[onboarding_mask, 1] += 1.2
    y[onboarding_mask] = (
        (X[onboarding_mask, 2] * X[onboarding_mask, 3] + rng.normal(0, 0.6, onboarding_mask.sum()))
        > 0.1
    ).astype(int)
    return X, y, segments


def bootstrap_metrics(
    y_true: np.ndarray, y_prob: np.ndarray, n_bootstraps: int = 250, seed: int = 42
) -> dict[str, float]:
    """Computes point estimates and 95% bootstrap CIs for ROC-AUC, PR-AUC, and Brier."""
    rng = np.random.default_rng(seed)
    n = len(y_true)
    aucs = []
    for _ in range(n_bootstraps):
        idx = rng.integers(0, n, size=n)
        if len(np.unique(y_true[idx])) < 2:
            continue
        aucs.append(roc_auc_score(y_true[idx], y_prob[idx]))

    return {
        "roc_auc": float(roc_auc_score(y_true, y_prob)),
        "ci_low": float(np.percentile(aucs, 2.5)),
        "ci_high": float(np.percentile(aucs, 97.5)),
        "pr_auc": float(average_precision_score(y_true, y_prob)),
        "brier": float(brier_score_loss(y_true, y_prob)),
    }


def identify_pareto_frontier(df: pd.DataFrame) -> list[bool]:
    """Marks True for models not dominated on (Maximize ROC-AUC, Minimize Latency)."""
    is_pareto = []
    for i, row_i in df.iterrows():
        dominated = False
        for j, row_j in df.iterrows():
            if i == j:
                continue
            better_or_equal_auc = row_j["ROC-AUC"] >= row_i["ROC-AUC"]
            lower_or_equal_lat = row_j["Latency (ms/1k)"] <= row_i["Latency (ms/1k)"]
            strictly_better = (row_j["ROC-AUC"] > row_i["ROC-AUC"]) or (
                row_j["Latency (ms/1k)"] < row_i["Latency (ms/1k)"]
            )
            if better_or_equal_auc and lower_or_equal_lat and strictly_better:
                dominated = True
                break
        is_pareto.append(not dominated)
    return is_pareto


def main() -> None:
    print("=" * 84)
    print("LESSON 07.2: 6-MODEL BENCHMARKING, BOOTSTRAP CIs & SUBGROUP SLICE AUDITING")
    print("=" * 84)

    X, y, segments = generate_segmented_dataset(n_samples=3000, random_state=42)
    X_train, X_test, y_train, y_test, seg_train, seg_test = train_test_split(
        X, y, segments, test_size=0.30, stratify=y, random_state=42
    )

    models = {
        "0. DummyBaseline": DummyClassifier(strategy="prior"),
        "1. KNN (k=15)": make_pipeline(StandardScaler(), KNeighborsClassifier(n_neighbors=15)),
        "2. LogisticRegression": make_pipeline(
            StandardScaler(), LogisticRegression(C=1.0, random_state=42)
        ),
        "3. DecisionTree (ccp)": DecisionTreeClassifier(
            max_depth=6, min_samples_leaf=15, random_state=42
        ),
        "4. RBF SVC": make_pipeline(
            StandardScaler(),
            CalibratedClassifierCV(
                SVC(C=1.5, kernel="rbf", random_state=42), ensemble=False
            ),
        ),
        "5. RandomForest": RandomForestClassifier(
            n_estimators=120, max_depth=10, random_state=42, n_jobs=1
        ),
        "6. HistGradientBoosting": HistGradientBoostingClassifier(
            max_iter=120, learning_rate=0.08, max_leaf_nodes=31, random_state=42
        ),
    }

    records = []
    probs_by_model: dict[str, np.ndarray] = {}

    for name, model in models.items():
        t_fit0 = time.perf_counter()
        model.fit(X_train, y_train)
        fit_ms = (time.perf_counter() - t_fit0) * 1000.0

        # Warm-up inference call
        _ = model.predict_proba(X_test[:32])

        # Timed batch inference across 20 repeats
        t_inf0 = time.perf_counter()
        for _ in range(20):
            y_prob = model.predict_proba(X_test)[:, 1]
        inf_ms_per_1k = ((time.perf_counter() - t_inf0) / 20.0) * (1000.0 / len(X_test)) * 1000.0

        probs_by_model[name] = y_prob
        stats = bootstrap_metrics(y_test, y_prob, n_bootstraps=250, seed=42)

        records.append(
            {
                "Model Family": name,
                "ROC-AUC": round(stats["roc_auc"], 4),
                "95% CI": f"[{stats['ci_low']:.4f}, {stats['ci_high']:.4f}]",
                "PR-AUC": round(stats["pr_auc"], 4),
                "Brier": round(stats["brier"], 4),
                "Fit (ms)": round(fit_ms, 1),
                "Latency (ms/1k)": round(inf_ms_per_1k, 3),
            }
        )

    df_leaderboard = pd.DataFrame(records)
    df_leaderboard["Pareto Optimal"] = identify_pareto_frontier(df_leaderboard)
    print("\n[1] Multi-Model Tournament Leaderboard & Latency Pareto Frontier:")
    print(df_leaderboard.to_string(index=False))

    # Subgroup Slice Audit: Compare Linear LogisticRegression vs HistGradientBoosting
    print("\n[2] Subgroup Slice Audit (LogisticRegression vs HistGradientBoosting):")
    slice_rows = []
    for slice_name in ["Enterprise", "Mid-Market", "SMB", "New-Onboarding"]:
        mask = seg_test == slice_name
        y_s = y_test[mask]
        for m_label in ["2. LogisticRegression", "6. HistGradientBoosting"]:
            p_s = probs_by_model[m_label][mask]
            pred_s = (p_s >= 0.50).astype(int)
            positives = max(int((y_s == 1).sum()), 1)
            fnr = float(((pred_s == 0) & (y_s == 1)).sum() / positives)
            slice_rows.append(
                {
                    "Subgroup Slice": slice_name,
                    "Model": m_label.split(". ")[1],
                    "Slice N": int(mask.sum()),
                    "Slice ROC-AUC": round(float(roc_auc_score(y_s, p_s)), 4),
                    "Slice FNR": round(fnr, 4),
                    "Slice Brier": round(float(brier_score_loss(y_s, p_s)), 4),
                }
            )

    df_slices = pd.DataFrame(slice_rows)
    print(df_slices.to_string(index=False))
    print("=" * 84)


if __name__ == "__main__":
    main()
