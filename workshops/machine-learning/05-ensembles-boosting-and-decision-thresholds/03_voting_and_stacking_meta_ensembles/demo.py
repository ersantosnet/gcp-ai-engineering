"""
Lesson 05.3 Demo: Voting & Out-Of-Fold Stacking Meta-Ensembles
==============================================================
Demonstrates:
1. Why Naive In-Sample Stacking fails catastrophically due to Level-0 memorization leakage.
2. Combining diverse model families (Linear, Neural MLP, RandomForest, HistGBDT) via
   Hard Voting, Soft Voting, and 5-Fold Out-Of-Fold `StackingClassifier`.
3. Combining diverse regressors via `StackingRegressor` with `RidgeCV` meta-learning.
"""

import numpy as np
import pandas as pd
from sklearn.datasets import make_classification, make_friedman1
from sklearn.model_selection import StratifiedKFold, train_test_split
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import make_pipeline
from sklearn.metrics import accuracy_score, log_loss, roc_auc_score, root_mean_squared_error
from sklearn.linear_model import LogisticRegression, RidgeCV
from sklearn.neural_network import MLPClassifier, MLPRegressor
from sklearn.ensemble import (
    RandomForestClassifier,
    RandomForestRegressor,
    HistGradientBoostingClassifier,
    HistGradientBoostingRegressor,
    VotingClassifier,
    StackingClassifier,
    StackingRegressor,
)


def create_hybrid_boundary_dataset(n_samples: int = 3000, seed: int = 42) -> tuple[np.ndarray, np.ndarray]:
    """Generate dataset containing both global linear diagonal hyperplanes and localized step boxes."""
    X, _ = make_classification(
        n_samples=n_samples,
        n_features=16,
        n_informative=10,
        n_redundant=2,
        random_state=seed,
    )
    rng = np.random.default_rng(seed)
    # Mix a global linear combination + non-linear radial ring + localized tree-like step interactions
    linear_signal = 0.85 * X[:, 0] - 0.75 * X[:, 1] + 0.60 * X[:, 2]
    radial_signal = 0.90 * np.sin(X[:, 3] * X[:, 4])
    box_signal = np.where((X[:, 5] > 0.4) & (X[:, 6] < -0.2), 1.65, -0.55)
    logit = linear_signal + radial_signal + box_signal + rng.normal(0, 0.95, size=n_samples)
    prob = 1.0 / (1.0 + np.exp(-logit))
    y = (rng.uniform(size=n_samples) < prob).astype(int)
    return X, y


def main() -> None:
    print("=" * 88)
    print("🤝 LESSON 05.3: VOTING & OUT-OF-FOLD STACKING META-ENSEMBLES")
    print("=" * 88)

    X, y = create_hybrid_boundary_dataset(n_samples=3000, seed=42)
    X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.25, stratify=y, random_state=42)

    # Define 4 Structurally Diverse Base Pipelines
    base_estimators = [
        ("lr", make_pipeline(StandardScaler(), LogisticRegression(C=0.8, random_state=42))),
        ("mlp", make_pipeline(StandardScaler(), MLPClassifier(hidden_layer_sizes=(64, 32), max_iter=300, early_stopping=True, random_state=42))),
        ("rf", RandomForestClassifier(n_estimators=150, max_depth=None, random_state=42, n_jobs=-1)),
        ("hgb", HistGradientBoostingClassifier(max_iter=150, max_leaf_nodes=25, random_state=42)),
    ]

    # 1. Prove the Danger of Naive In-Sample Meta-Feature Leakage
    fitted_bases = [(name, est.fit(X_train, y_train)) for name, est in base_estimators]
    Z_in_sample = np.column_index if hasattr(np, "column_index") else np.column_stack(
        [est.predict_proba(X_train)[:, 1] for _, est in fitted_bases]
    )
    Z_test_from_in_sample = np.column_stack(
        [est.predict_proba(X_test)[:, 1] for _, est in fitted_bases]
    )
    leaky_meta = LogisticRegression().fit(Z_in_sample, y_train)
    leaky_auc = roc_auc_score(y_test, leaky_meta.predict_proba(Z_test_from_in_sample)[:, 1])

    # 2. Build Proper Voting & Out-Of-Fold Stacking Ensembles
    hard_voter = VotingClassifier(estimators=base_estimators, voting="hard", n_jobs=-1)
    soft_voter = VotingClassifier(estimators=base_estimators, voting="soft", n_jobs=-1)
    oof_stacker = StackingClassifier(
        estimators=base_estimators,
        final_estimator=LogisticRegression(C=1.0),
        cv=StratifiedKFold(n_splits=5, shuffle=True, random_state=42),
        stack_method="predict_proba",
        n_jobs=-1,
    )

    rows = []
    for name, est in base_estimators + [
        ("Hard VotingClassifier", hard_voter),
        ("Soft VotingClassifier", soft_voter),
        ("Leaky In-Sample Stacker (ANTI-PATTERN)", None),
        ("Out-Of-Fold StackingClassifier (5-Fold)", oof_stacker),
    ]:
        if est is not None:
            est.fit(X_train, y_train)
            acc = accuracy_score(y_test, est.predict(X_test))
            if hasattr(est, "predict_proba"):
                probs = est.predict_proba(X_test)[:, 1]
                auc = roc_auc_score(y_test, probs)
                ll = log_loss(y_test, probs)
            else:
                auc, ll = np.nan, np.nan
        else:
            probs = leaky_meta.predict_proba(Z_test_from_in_sample)[:, 1]
            acc = accuracy_score(y_test, (probs >= 0.5).astype(int))
            auc = leaky_auc
            ll = log_loss(y_test, probs)

        rows.append({
            "Model / Ensemble": name,
            "Test Accuracy": f"{acc:.4f}",
            "Test ROC-AUC": f"{auc:.4f}" if not np.isnan(auc) else "N/A (Hard Vote)",
            "Test Log-Loss": f"{ll:.4f}" if not np.isnan(ll) else "N/A",
        })

    print("\n[1] Individual Base Families vs. Voting & Out-Of-Fold Stacking:")
    print(pd.DataFrame(rows).to_string(index=False))

    # Compare Learned Meta-Weights: Leaky In-Sample vs Proper Out-Of-Fold Stacking
    names = [n for n, _ in base_estimators]
    weights_df = pd.DataFrame({
        "Base Model Family": names,
        "Leaky In-Sample Meta-Weight": np.round(leaky_meta.coef_[0], 3),
        "Proper OOF Stacking Meta-Weight": np.round(oof_stacker.final_estimator_.coef_[0], 3),
    })
    print("\n[2] Level-1 Meta-Learner Weights (Why In-Sample Stacking Fails):")
    print(weights_df.to_string(index=False))
    print("    -> Notice how Leaky In-Sample Stacking assigns nearly 100% weight to the unpruned")
    print("       RandomForest (which memorized training labels), whereas 5-Fold OOF Stacking")
    print("       distributes weight balancedly across Linear, MLP, RF, and HistGBDT!")

    # 3. StackingRegressor Demonstration on Non-Linear Friedman Benchmark
    X_reg, y_reg = make_friedman1(n_samples=2000, n_features=10, noise=1.2, random_state=42)
    Xr_tr, Xr_te, yr_tr, yr_te = train_test_split(X_reg, y_reg, test_size=0.25, random_state=42)

    reg_stacker = StackingRegressor(
        estimators=[
            ("ridge", make_pipeline(StandardScaler(), RidgeCV())),
            ("mlp", make_pipeline(StandardScaler(), MLPRegressor(hidden_layer_sizes=(64, 32), max_iter=350, early_stopping=True, random_state=42))),
            ("rf", RandomForestRegressor(n_estimators=120, random_state=42, n_jobs=-1)),
            ("hgb", HistGradientBoostingRegressor(max_iter=120, random_state=42)),
        ],
        final_estimator=RidgeCV(),
        cv=5,
        n_jobs=-1,
    ).fit(Xr_tr, yr_tr)

    print(f"\n[3] StackingRegressor (with RidgeCV Meta-Learner) Test RMSE: "
          f"{root_mean_squared_error(yr_te, reg_stacker.predict(Xr_te)):.4f}")
    print("=" * 88)


if __name__ == "__main__":
    main()
