"""
Lesson 07.1 Reference Solution: Successive Halving & Unbiased Nested Cross-Validation.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.stats import loguniform, randint
from sklearn.datasets import make_classification
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.experimental import enable_halving_search_cv  # noqa: F401
from sklearn.model_selection import (
    HalvingRandomSearchCV,
    RandomizedSearchCV,
    StratifiedKFold,
    cross_val_score,
)


def run_halving_tournament(
    X: np.ndarray, y: np.ndarray
) -> tuple[HalvingRandomSearchCV, pd.DataFrame]:
    """
    Configures and fits a HalvingRandomSearchCV tournament and summarizes each round.
    """
    param_dist = {
        "learning_rate": loguniform(0.01, 0.3),
        "max_leaf_nodes": randint(7, 64),
        "min_samples_leaf": randint(5, 40),
        "l2_regularization": loguniform(1e-3, 10.0),
    }

    search = HalvingRandomSearchCV(
        estimator=HistGradientBoostingClassifier(max_iter=60, random_state=42),
        param_distributions=param_dist,
        n_candidates=18,
        factor=3,
        resource="n_samples",
        min_resources=150,
        cv=3,
        scoring="roc_auc",
        random_state=42,
        n_jobs=1,
    )
    search.fit(X, y)

    cv_df = pd.DataFrame(search.cv_results_)
    round_df = (
        cv_df.groupby("iter", as_index=False)
        .agg(
            candidates=("mean_test_score", "count"),
            n_resources=("n_resources", "first"),
            max_score=("mean_test_score", "max"),
        )
        .sort_values("iter")
        .reset_index(drop=True)
    )

    return search, round_df


def audit_nested_cv_optimism(
    X: np.ndarray, y: np.ndarray
) -> dict[str, float]:
    """
    Compares single-loop RandomizedSearchCV best_score_ against Nested CV outer scores.
    """
    inner_cv = StratifiedKFold(n_splits=3, shuffle=True, random_state=42)
    outer_cv = StratifiedKFold(n_splits=4, shuffle=True, random_state=101)

    param_dist = {
        "learning_rate": loguniform(0.01, 0.35),
        "max_leaf_nodes": randint(8, 64),
        "min_samples_leaf": randint(3, 30),
    }

    inner_search = RandomizedSearchCV(
        estimator=HistGradientBoostingClassifier(max_iter=50, random_state=42),
        param_distributions=param_dist,
        n_iter=20,
        cv=inner_cv,
        scoring="roc_auc",
        random_state=42,
        n_jobs=1,
    )
    inner_search.fit(X, y)
    non_nested_best_auc = float(inner_search.best_score_)

    outer_scores = cross_val_score(
        inner_search,
        X,
        y,
        cv=outer_cv,
        scoring="roc_auc",
        n_jobs=1,
    )
    nested_outer_mean_auc = float(np.mean(outer_scores))
    nested_outer_std_auc = float(np.std(outer_scores))
    optimism_bias = non_nested_best_auc - nested_outer_mean_auc

    return {
        "non_nested_best_auc": non_nested_best_auc,
        "nested_outer_mean_auc": nested_outer_mean_auc,
        "nested_outer_std_auc": nested_outer_std_auc,
        "optimism_bias": optimism_bias,
    }


if __name__ == "__main__":
    X_data, y_data = make_classification(
        n_samples=900,
        n_features=20,
        n_informative=6,
        n_redundant=4,
        flip_y=0.08,
        class_sep=0.75,
        random_state=42,
    )

    search_res, df_rounds = run_halving_tournament(X_data, y_data)
    assert search_res is not None, "HalvingRandomSearchCV must be instantiated and fitted."
    assert df_rounds is not None and len(df_rounds) >= 2, "Tournament must run at least 2 rounds."
    assert df_rounds.iloc[0]["candidates"] == 18, "Round 0 must evaluate 18 candidates."
    assert df_rounds.iloc[1]["candidates"] == 6, "Round 1 must promote 18 / 3 = 6 candidates."
    assert df_rounds.iloc[1]["n_resources"] == df_rounds.iloc[0]["n_resources"] * 3

    audit = audit_nested_cv_optimism(X_data[:450], y_data[:450])
    assert audit["non_nested_best_auc"] > 0.70, "Non-nested AUC should exceed 0.70."
    assert audit["nested_outer_mean_auc"] > 0.65, "Nested outer mean AUC should exceed 0.65."
    assert audit["optimism_bias"] > 0.0, (
        f"Expected positive selection optimism bias, got {audit['optimism_bias']:.4f}"
    )

    print("=== Tournament Progression ===")
    print(df_rounds.to_string(index=False))
    print("\n=== Nested CV Audit ===")
    for k, v in audit.items():
        print(f"  {k}: {v:.4f}")
    print("\nAll Lesson 07.1 Reference Solution assertions passed!")
