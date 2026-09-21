"""
Lesson 07.1 Demo: Hyperparameter Optimization, Successive Halving & Nested CV.

Demonstrates:
1. Speed and ROC-AUC comparison between GridSearchCV, RandomizedSearchCV, and
   HalvingRandomSearchCV on a HistGradientBoostingClassifier pipeline.
2. Tracking the Successive Halving tournament elimination across rounds.
3. Quantifying Winner's Curse (Optimism Bias) by comparing Non-Nested CV best
   scores against Unbiased Nested Cross-Validation scores.
"""

from __future__ import annotations

import time
import numpy as np
import pandas as pd
from scipy.stats import loguniform, randint
from sklearn.datasets import make_classification
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.experimental import enable_halving_search_cv  # noqa: F401
from sklearn.impute import SimpleImputer
from sklearn.model_selection import (
    GridSearchCV,
    HalvingRandomSearchCV,
    RandomizedSearchCV,
    StratifiedKFold,
    cross_val_score,
)
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler


def build_pipeline() -> Pipeline:
    """Constructs a leakage-free preprocessing + HistGBDT pipeline."""
    return Pipeline(
        steps=[
            ("imputer", SimpleImputer(strategy="median")),
            ("scaler", StandardScaler()),
            (
                "clf",
                HistGradientBoostingClassifier(
                    max_iter=80, random_state=42
                ),
            ),
        ]
    )


def main() -> None:
    print("=" * 78)
    print("LESSON 07.1: HYPERPARAMETER OPTIMIZATION, SUCCESSIVE HALVING & NESTED CV")
    print("=" * 78)

    # 1. Generate realistic noisy tabular classification dataset
    X, y = make_classification(
        n_samples=2400,
        n_features=24,
        n_informative=10,
        n_redundant=6,
        n_clusters_per_class=2,
        weights=[0.75, 0.25],
        flip_y=0.06,
        class_sep=0.85,
        random_state=42,
    )
    print(f"\n[1] Dataset Generated: X={X.shape}, Positive Class Rate={y.mean():.3f}")

    inner_cv = StratifiedKFold(n_splits=3, shuffle=True, random_state=42)
    pipe = build_pipeline()

    # 2. Define search spaces
    param_grid = {
        "clf__learning_rate": [0.01, 0.05, 0.15, 0.30],
        "clf__max_leaf_nodes": [15, 31, 63],
        "clf__min_samples_leaf": [10, 25, 50],
    }  # 4 * 3 * 3 = 36 combinations

    param_distributions = {
        "clf__learning_rate": loguniform(0.005, 0.35),
        "clf__max_leaf_nodes": randint(7, 70),
        "clf__min_samples_leaf": randint(5, 60),
        "clf__l2_regularization": loguniform(1e-4, 10.0),
    }

    # 3. Benchmark GridSearchCV vs RandomizedSearchCV vs HalvingRandomSearchCV
    searches = {
        "GridSearchCV (36 configs)": GridSearchCV(
            estimator=pipe,
            param_grid=param_grid,
            cv=inner_cv,
            scoring="roc_auc",
            n_jobs=1,
        ),
        "RandomizedSearchCV (27 configs)": RandomizedSearchCV(
            estimator=pipe,
            param_distributions=param_distributions,
            n_iter=27,
            cv=inner_cv,
            scoring="roc_auc",
            random_state=42,
            n_jobs=1,
        ),
        "HalvingRandomSearchCV (27 start)": HalvingRandomSearchCV(
            estimator=pipe,
            param_distributions=param_distributions,
            n_candidates=27,
            factor=3,
            resource="n_samples",
            min_resources=200,
            cv=inner_cv,
            scoring="roc_auc",
            random_state=42,
            n_jobs=1,
        ),
    }

    benchmark_rows = []
    fitted_searches = {}

    for name, search_obj in searches.items():
        t0 = time.perf_counter()
        search_obj.fit(X, y)
        elapsed = time.perf_counter() - t0
        fitted_searches[name] = search_obj
        benchmark_rows.append(
            {
                "Search Strategy": name,
                "Wall Time (s)": round(elapsed, 3),
                "Best Inner CV ROC-AUC": round(float(search_obj.best_score_), 4),
                "Total CV Fits": len(search_obj.cv_results_["mean_test_score"]) * 3,
            }
        )

    df_bench = pd.DataFrame(benchmark_rows)
    print("\n[2] HPO Strategy Benchmark (Wall-Clock Speed vs Inner CV ROC-AUC):")
    print(df_bench.to_string(index=False))

    # 4. Inspect Successive Halving Tournament Progression
    halving = fitted_searches["HalvingRandomSearchCV (27 start)"]
    cv_df = pd.DataFrame(halving.cv_results_)
    round_summary = (
        cv_df.groupby("iter")
        .agg(
            candidates=("mean_test_score", "count"),
            resource_n_samples=("n_resources", "first"),
            mean_roc_auc=("mean_test_score", "mean"),
            max_roc_auc=("mean_test_score", "max"),
        )
        .reset_index()
        .rename(columns={"iter": "Round"})
    )
    print("\n[3] Successive Halving Tournament Elimination Schedule:")
    print(round_summary.to_string(index=False))

    # 5. Quantify Optimism Bias: Non-Nested CV vs Unbiased Nested CV
    # Use a noisy moderate sample (n=450) where hyperparameter selection variance is pronounced
    X_noisy, y_noisy = make_classification(
        n_samples=450,
        n_features=20,
        n_informative=6,
        n_redundant=4,
        flip_y=0.08,
        class_sep=0.75,
        random_state=42,
    )
    outer_cv = StratifiedKFold(n_splits=4, shuffle=True, random_state=101)

    inner_search_for_nested = RandomizedSearchCV(
        estimator=HistGradientBoostingClassifier(max_iter=50, random_state=42),
        param_distributions={
            "learning_rate": loguniform(0.01, 0.35),
            "max_leaf_nodes": randint(8, 64),
            "min_samples_leaf": randint(3, 30),
        },
        n_iter=20,
        cv=inner_cv,
        scoring="roc_auc",
        random_state=42,
        n_jobs=1,
    )

    # Non-nested: fit search on X_noisy and read best_score_
    inner_search_for_nested.fit(X_noisy, y_noisy)
    non_nested_score = float(inner_search_for_nested.best_score_)

    # Nested: evaluate inner_search_for_nested across outer_cv held-out folds
    nested_scores = cross_val_score(
        inner_search_for_nested,
        X_noisy,
        y_noisy,
        cv=outer_cv,
        scoring="roc_auc",
        n_jobs=1,
    )
    nested_mean = float(np.mean(nested_scores))
    nested_std = float(np.std(nested_scores))
    optimism_bias = non_nested_score - nested_mean

    print("\n[4] Winner's Curse & Nested Cross-Validation Audit (n=450):")
    print(f"    Non-Nested CV Best Score (Optimistic): {non_nested_score:.4f}")
    print(f"    Nested CV Outer Mean +/- Std (Unbiased): {nested_mean:.4f} +/- {nested_std:.4f}")
    print(f"    Measured Selection Optimism Inflation : +{optimism_bias:.4f} ROC-AUC")

    # 6. NotebookLM P1 Grounding — Mitigating Nested Parallelism & OpenMP/BLAS Oversubscription
    import threadpoolctl
    default_pools = [(p["internal_api"], p["num_threads"]) for p in threadpoolctl.threadpool_info()]
    with threadpoolctl.threadpool_limits(limits=1):
        capped_pools = [(p["internal_api"], p["num_threads"]) for p in threadpoolctl.threadpool_info()]
    print("\n[5] Parallelism Oversubscription Control (`threadpoolctl.threadpool_limits(limits=1)`):")
    print(f"    Default Native BLAS/OpenMP Thread Pools : {default_pools}")
    print(f"    Capped Inner Thread Pools (for n_jobs>1): {capped_pools}")
    print("=" * 78)


if __name__ == "__main__":
    main()
