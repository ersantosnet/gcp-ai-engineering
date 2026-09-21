"""
Lesson 08.1 Demo: Declarative Metadata Routing & FrozenEstimator.

Demonstrates:
1. Enabling SLEP006 Metadata Routing (`enable_metadata_routing=True`) to route
   both `sample_weight` (contract dollar value) and `groups` (parent account ID)
   simultaneously through `Pipeline`, `StratifiedGroupKFold`, and weighted scorers.
2. Comparing unweighted vs dollar-weighted model training on high-value accounts.
3. Wrapping a fitted pipeline in `FrozenEstimator` to run post-hoc probability
   calibration (`CalibratedClassifierCV`) without re-fitting the base estimator.
"""

from __future__ import annotations

import time
import numpy as np
import pandas as pd
import sklearn
from sklearn.base import BaseEstimator, TransformerMixin
from sklearn.calibration import CalibratedClassifierCV
from sklearn.datasets import make_classification
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.frozen import FrozenEstimator
from sklearn.impute import SimpleImputer
from sklearn.metrics import brier_score_loss, make_scorer, roc_auc_score
from sklearn.model_selection import StratifiedGroupKFold, cross_validate, train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.utils.estimator_checks import check_estimator
from sklearn.utils.validation import check_is_fitted, validate_data


class WinsorizerTransformer(TransformerMixin, BaseEstimator):
    """Scikit-Learn 1.6+ compliant custom transformer using validate_data & __sklearn_tags__."""

    def __init__(self, lower_quantile: float = 0.01, upper_quantile: float = 0.99) -> None:
        self.lower_quantile = lower_quantile
        self.upper_quantile = upper_quantile

    def __sklearn_tags__(self):
        tags = super().__sklearn_tags__()
        tags.input_tags.allow_nan = True
        return tags

    def fit(self, X, y=None):
        X = validate_data(self, X, dtype="numeric", ensure_all_finite="allow-nan", reset=True)
        self.lower_bounds_ = np.nanquantile(X, self.lower_quantile, axis=0)
        self.upper_bounds_ = np.nanquantile(X, self.upper_quantile, axis=0)
        return self

    def transform(self, X):
        check_is_fitted(self, attributes=["lower_bounds_", "upper_bounds_"])
        X = validate_data(self, X, dtype="numeric", ensure_all_finite="allow-nan", reset=False)
        return np.clip(X, self.lower_bounds_, self.upper_bounds_)


def generate_enterprise_grouped_data(
    n_samples: int = 2400, random_state: int = 42
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Generates tabular features, binary churn labels, contract dollar weights, and account groups."""
    X, y = make_classification(
        n_samples=n_samples,
        n_features=16,
        n_informative=8,
        n_redundant=4,
        weights=[0.74, 0.26],
        class_sep=0.85,
        random_state=random_state,
    )
    rng = np.random.default_rng(random_state)
    # 300 corporate parent accounts
    account_groups = rng.integers(1000, 1300, size=n_samples)
    # Pareto-distributed contract values ($1k to $250k)
    contract_weights = np.clip(rng.pareto(a=1.8, size=n_samples) * 10.0 + 1.0, 1.0, 250.0)

    # High-value enterprise contracts (> $40k) have a subtle shift in feature 0 & 1
    vip_mask = contract_weights > 40.0
    X[vip_mask, 0] += 1.1 * y[vip_mask]
    return X, y, contract_weights, account_groups


def main() -> None:
    print("=" * 84)
    print("LESSON 08.1: DECLARATIVE METADATA ROUTING & FROZEN ESTIMATORS")
    print("=" * 84)

    X, y, weights, groups = generate_enterprise_grouped_data(n_samples=2400, random_state=42)
    print(
        f"\n[1] Generated Enterprise Dataset: N={len(y)}, Unique Accounts={len(np.unique(groups))}, "
        f"Contract Weight Range=[${weights.min():.1f}k, ${weights.max():.1f}k]"
    )

    with sklearn.config_context(enable_metadata_routing=True):
        # Configure estimator and scorers with explicit metadata requests
        hgb_weighted = HistGradientBoostingClassifier(
            max_iter=100, learning_rate=0.08, random_state=42
        ).set_fit_request(sample_weight=True)

        pipe = Pipeline(
            steps=[
                ("imputer", SimpleImputer(strategy="median")),
                ("scaler", StandardScaler().set_fit_request(sample_weight=True)),
                ("clf", hgb_weighted),
            ]
        )

        weighted_roc_scorer = make_scorer(
            roc_auc_score, response_method="predict_proba"
        ).set_score_request(sample_weight=True)

        weighted_brier_scorer = make_scorer(
            brier_score_loss, greater_is_better=False, response_method="predict_proba"
        ).set_score_request(sample_weight=True)

        cv_splitter = StratifiedGroupKFold(n_splits=4)

        cv_results = cross_validate(
            estimator=pipe,
            X=X,
            y=y,
            cv=cv_splitter,
            scoring={
                "weighted_roc_auc": weighted_roc_scorer,
                "weighted_neg_brier": weighted_brier_scorer,
            },
            params={"sample_weight": weights, "groups": groups},
        )

        df_cv = pd.DataFrame(
            {
                "Fold": [f"Fold {i+1}" for i in range(4)],
                "Weighted ROC-AUC": np.round(cv_results["test_weighted_roc_auc"], 4),
                "Weighted Brier Loss": np.round(-cv_results["test_weighted_neg_brier"], 4),
            }
        )
        print("\n[2] Metadata-Routed StratifiedGroupKFold + Dollar-Weighted Scorers:")
        print(df_cv.to_string(index=False))
        print(
            f"    Mean Weighted ROC-AUC: {cv_results['test_weighted_roc_auc'].mean():.4f} | "
            f"Mean Weighted Brier: {(-cv_results['test_weighted_neg_brier']).mean():.4f}"
        )

    # 3. Demonstrate FrozenEstimator for Zero-Refit Probability Calibration
    X_train, X_temp, y_train, y_temp, w_train, w_temp = train_test_split(
        X, y, weights, test_size=0.40, stratify=y, random_state=42
    )
    X_calib, X_test, y_calib, y_test, w_calib, w_test = train_test_split(
        X_temp, y_temp, w_temp, test_size=0.50, stratify=y_temp, random_state=42
    )

    base_pipe = Pipeline(
        steps=[
            ("imputer", SimpleImputer(strategy="median")),
            ("scaler", StandardScaler()),
            ("clf", HistGradientBoostingClassifier(max_iter=150, random_state=42)),
        ]
    )
    base_pipe.fit(X_train, y_train, clf__sample_weight=w_train)
    original_tree_count = base_pipe.named_steps["clf"].n_iter_

    # Unfrozen calibration (re-fits base pipeline 3 times across CV folds)
    t0 = time.perf_counter()
    unfrozen_cal = CalibratedClassifierCV(estimator=base_pipe, method="sigmoid", cv=3)
    unfrozen_cal.fit(X_calib, y_calib)
    unfrozen_ms = (time.perf_counter() - t0) * 1000.0

    # Frozen calibration using FrozenEstimator (zero re-fitting of base_pipe!)
    t1 = time.perf_counter()
    frozen_base = FrozenEstimator(base_pipe)
    frozen_cal = CalibratedClassifierCV(estimator=frozen_base, method="sigmoid", cv=3)
    frozen_cal.fit(X_calib, y_calib)
    frozen_ms = (time.perf_counter() - t1) * 1000.0

    raw_brier = brier_score_loss(y_test, base_pipe.predict_proba(X_test)[:, 1], sample_weight=w_test)
    cal_brier = brier_score_loss(
        y_test, frozen_cal.predict_proba(X_test)[:, 1], sample_weight=w_test
    )

    print("\n[3] FrozenEstimator Zero-Refit Post-Hoc Calibration Benchmark:")
    print(f"    Base Estimator Fitted Iterations Preserved : {original_tree_count} trees")
    print(f"    Unfrozen CalibratedClassifierCV Fit Time   : {unfrozen_ms:.2f} ms (Re-fits base 3x)")
    print(f"    FrozenEstimator CalibratedClassifierCV Time: {frozen_ms:.2f} ms ({unfrozen_ms/max(frozen_ms, 0.1):.1f}x Speedup!)")
    print(f"    Dollar-Weighted Test Brier (Pre-Calib)     : {raw_brier:.4f}")
    print(f"    Dollar-Weighted Test Brier (Frozen Calib)  : {cal_brier:.4f}")

    # 4. NotebookLM P5 Grounding — Scikit-Learn 1.6+ Custom Estimator Contract (__sklearn_tags__ & validate_data)
    winsor = WinsorizerTransformer(lower_quantile=0.02, upper_quantile=0.98)
    tags = winsor.__sklearn_tags__()
    X_w = winsor.fit_transform(X_train)
    print("\n[4] Scikit-Learn 1.6+ Custom Estimator Compliance (`__sklearn_tags__` & `validate_data`):")
    print(f"    WinsorizerTransformer input_tags.allow_nan : {tags.input_tags.allow_nan}")
    print(f"    Fitted n_features_in_ (via validate_data)  : {winsor.n_features_in_} | Output shape={X_w.shape}")
    print("=" * 84)


if __name__ == "__main__":
    main()
