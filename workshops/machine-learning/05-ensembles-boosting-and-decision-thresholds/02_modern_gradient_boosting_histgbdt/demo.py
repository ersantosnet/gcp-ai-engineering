"""
Lesson 05.2 Demo: Modern Gradient Boosting (HistGradientBoostingClassifier & Regressor)
=======================================================================================
Demonstrates:
1. Speed & accuracy advantage of 256-bin HistGradientBoosting vs legacy GradientBoosting.
2. Zero-imputation native missing value (NaN) routing and native categorical dtype splitting.
3. Enforcing regulatory monotonicity via `monotonic_cst` on noisy credit/pricing curves.
"""

import time
import numpy as np
import pandas as pd
from sklearn.model_selection import train_test_split
from sklearn.metrics import roc_auc_score, root_mean_squared_error
from sklearn.ensemble import (
    GradientBoostingClassifier,
    HistGradientBoostingClassifier,
    HistGradientBoostingRegressor,
)


def create_credit_dataset(n_samples: int = 4000, seed: int = 42) -> tuple[pd.DataFrame, np.ndarray]:
    """Generate realistic mixed-type credit dataset with MNAR missingness and categoricals."""
    rng = np.random.default_rng(seed)
    income = rng.lognormal(mean=11.0, sigma=0.6, size=n_samples)
    debt_to_income = rng.uniform(0.05, 0.75, size=n_samples)
    credit_utilization = rng.beta(2.0, 5.0, size=n_samples)
    employment_sector = rng.choice(
        ["Tech", "Healthcare", "Finance", "Retail", "Hospitality", "Manufacturing"],
        size=n_samples,
        p=[0.22, 0.20, 0.18, 0.15, 0.13, 0.12],
    )

    sector_bonus = {"Tech": 0.45, "Finance": 0.40, "Healthcare": 0.35, "Manufacturing": 0.10, "Retail": -0.25, "Hospitality": -0.40}
    sector_effect = np.array([sector_bonus[s] for s in employment_sector])

    # True latent log-odds: strictly increasing in income, decreasing in debt_to_income & utilization
    latent_logit = (
        1.15 * ((np.log(income) - 11.0) / 0.6)
        - 2.60 * (debt_to_income - 0.38)
        - 1.80 * (credit_utilization - 0.30)
        + sector_effect
        + rng.normal(0, 0.65, size=n_samples)
    )
    prob = 1.0 / (1.0 + np.exp(-latent_logit))
    y = (rng.uniform(size=n_samples) < prob).astype(int)

    # Inject informative Missing Not At Random (MNAR) NaNs
    income_with_nan = income.copy()
    income_with_nan[debt_to_income > 0.62] = np.where(
        rng.uniform(size=np.sum(debt_to_income > 0.62)) < 0.45, np.nan, income_with_nan[debt_to_income > 0.62]
    )
    util_with_nan = credit_utilization.copy()
    util_with_nan[rng.uniform(size=n_samples) < 0.12] = np.nan

    df = pd.DataFrame({
        "income": income_with_nan,
        "debt_to_income": debt_to_income,
        "credit_utilization": util_with_nan,
        "employment_sector": pd.Series(employment_sector, dtype="category"),
    })
    return df, y


def count_monotonicity_violations(model, X_base: pd.DataFrame, feature: str, direction: int) -> int:
    """Scan a 100-point grid along `feature` for sample rows and count monotonicity violations."""
    grid = np.linspace(np.nanpercentile(X_base[feature], 5), np.nanpercentile(X_base[feature], 95), 60)
    violations = 0
    for idx in range(min(30, len(X_base))):
        probe = pd.concat([X_base.iloc[[idx]]] * len(grid), ignore_index=True)
        probe[feature] = grid
        probe["employment_sector"] = probe["employment_sector"].astype("category")
        preds = model.predict_proba(probe)[:, 1]
        diffs = np.diff(preds)
        if direction == 1:
            violations += int(np.sum(diffs < -1e-6))
        elif direction == -1:
            violations += int(np.sum(diffs > 1e-6))
    return violations


def main() -> None:
    print("=" * 88)
    print("⚡ LESSON 05.2: MODERN GRADIENT BOOSTING (HistGradientBoostingClassifier & Regressor)")
    print("=" * 88)

    df, y = create_credit_dataset(n_samples=4000, seed=42)
    X_train, X_test, y_train, y_test = train_test_split(df, y, test_size=0.25, stratify=y, random_state=42)

    print(f"\n[1] Dataset Profile (N={len(df)}, Missing Income={df['income'].isna().mean()*100:.1f}%, "
          f"Missing Utilization={df['credit_utilization'].isna().mean()*100:.1f}%):")
    print(df.head(4).to_string())

    # Compare legacy GradientBoosting (requires manual imputation + one-hot) vs HistGradientBoosting
    X_train_legacy = pd.get_dummies(X_train.fillna(X_train.median(numeric_only=True)), drop_first=True)
    X_test_legacy = pd.get_dummies(X_test.fillna(X_train.median(numeric_only=True)), drop_first=True)

    t0 = time.perf_counter()
    legacy_gb = GradientBoostingClassifier(n_estimators=150, max_depth=5, random_state=42).fit(X_train_legacy, y_train)
    legacy_time = time.perf_counter() - t0
    legacy_auc = roc_auc_score(y_test, legacy_gb.predict_proba(X_test_legacy)[:, 1])

    t0 = time.perf_counter()
    unconstrained_hgb = HistGradientBoostingClassifier(
        max_iter=150,
        categorical_features="from_dtype",
        random_state=42,
    ).fit(X_train, y_train)
    hgb_time = time.perf_counter() - t0
    hgb_auc = roc_auc_score(y_test, unconstrained_hgb.predict_proba(X_test)[:, 1])

    # Fit Monotonically Constrained HistGradientBoostingClassifier
    # Features: [income (+1), debt_to_income (-1), credit_utilization (-1), employment_sector (0)]
    t0 = time.perf_counter()
    monotonic_hgb = HistGradientBoostingClassifier(
        max_iter=150,
        categorical_features="from_dtype",
        monotonic_cst=[1, -1, -1, 0],
        random_state=42,
    ).fit(X_train, y_train)
    mono_time = time.perf_counter() - t0
    mono_auc = roc_auc_score(y_test, monotonic_hgb.predict_proba(X_test)[:, 1])

    # Fit Monotonically + Interaction Constrained HistGradientBoostingClassifier
    # interaction_cst=[{0, 1}, {2, 3}] allows {income, debt_to_income} and {credit_utilization, employment_sector}
    # to interact within a tree branch, while prohibiting cross-group interactions!
    t0 = time.perf_counter()
    inter_mono_hgb = HistGradientBoostingClassifier(
        max_iter=150,
        categorical_features="from_dtype",
        monotonic_cst=[1, -1, -1, 0],
        interaction_cst=[{0, 1}, {2, 3}],
        random_state=42,
    ).fit(X_train, y_train)
    inter_time = time.perf_counter() - t0
    inter_auc = roc_auc_score(y_test, inter_mono_hgb.predict_proba(X_test)[:, 1])

    # Audit Monotonicity Violations on `debt_to_income` (-1) and `income` (+1)
    unconstrained_violations = (
        count_monotonicity_violations(unconstrained_hgb, X_test, "income", +1)
        + count_monotonicity_violations(unconstrained_hgb, X_test, "debt_to_income", -1)
    )
    constrained_violations = (
        count_monotonicity_violations(monotonic_hgb, X_test, "income", +1)
        + count_monotonicity_violations(monotonic_hgb, X_test, "debt_to_income", -1)
    )
    inter_violations = (
        count_monotonicity_violations(inter_mono_hgb, X_test, "income", +1)
        + count_monotonicity_violations(inter_mono_hgb, X_test, "debt_to_income", -1)
    )

    summary_df = pd.DataFrame([
        {
            "Model": "Legacy GradientBoosting (Imputed + OHE)",
            "Fit Time (s)": f"{legacy_time:.3f}s",
            "Native NaNs & Categoricals": "No",
            "Monotonic Violations": "Unchecked",
            "Test ROC-AUC": f"{legacy_auc:.4f}",
        },
        {
            "Model": "HistGradientBoosting (Unconstrained)",
            "Fit Time (s)": f"{hgb_time:.3f}s",
            "Native NaNs & Categoricals": "Yes (256 bins)",
            "Monotonic Violations": str(unconstrained_violations),
            "Test ROC-AUC": f"{hgb_auc:.4f}",
        },
        {
            "Model": "HistGradientBoosting (monotonic_cst=[+1,-1,-1,0])",
            "Fit Time (s)": f"{mono_time:.3f}s",
            "Native NaNs & Categoricals": "Yes (256 bins)",
            "Monotonic Violations": str(constrained_violations),
            "Test ROC-AUC": f"{mono_auc:.4f}",
        },
        {
            "Model": "HistGBDT (monotonic_cst + interaction_cst=[{0,1},{2,3}])",
            "Fit Time (s)": f"{inter_time:.3f}s",
            "Native NaNs & Categoricals": "Yes (256 bins)",
            "Monotonic Violations": str(inter_violations),
            "Test ROC-AUC": f"{inter_auc:.4f}",
        },
    ])

    print("\n[2] Benchmark & Regulatory Monotonicity + Interaction Constraints Audit:")
    print(summary_df.to_string(index=False))

    # 3. Demonstrate HistGradientBoostingRegressor with Monotonic Constraint
    reg = HistGradientBoostingRegressor(
        max_iter=120,
        categorical_features="from_dtype",
        monotonic_cst=[1, -1, -1, 0],
        random_state=42,
    ).fit(X_train, y_train.astype(float))
    reg_rmse = root_mean_squared_error(y_test.astype(float), reg.predict(X_test))
    print(f"\n[3] HistGradientBoostingRegressor (Monotonic Credit Score) Test RMSE: {reg_rmse:.4f}")
    print("=" * 88)


if __name__ == "__main__":
    main()
