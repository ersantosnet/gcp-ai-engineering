"""Lesson 01.1 Demo: CRISP-DM Problem Framing, Cost Matrices & Dummy Baselines."""
import numpy as np
import pandas as pd
from sklearn.dummy import DummyClassifier, DummyRegressor
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression, Ridge
from sklearn.metrics import class_likelihood_ratios, confusion_matrix, d2_log_loss_score, make_scorer, precision_score
from sklearn.model_selection import StratifiedKFold, cross_validate, KFold


def generate_saas_dataset(n_samples: int = 3000, random_state: int = 42) -> pd.DataFrame:
    """Synthesize enterprise B2B SaaS telemetry with ~8% churn and skewed ARR."""
    rng = np.random.default_rng(random_state)
    seats = rng.integers(5, 250, size=n_samples)
    weekly_active_ratio = rng.beta(a=4.0, b=2.0, size=n_samples)
    support_tickets_90d = rng.poisson(lam=2.5, size=n_samples)
    nps_score = rng.normal(loc=35.0, scale=25.0, size=n_samples).clip(-100, 100)

    # Latent log-odds of churn (approximately 8% positive class)
    logit = (
        -2.4
        - 2.8 * (weekly_active_ratio - 0.5)
        + 0.38 * support_tickets_90d
        - 0.025 * nps_score
        - 0.004 * seats
    )
    prob_churn = 1.0 / (1.0 + np.exp(-logit))
    churned = rng.binomial(1, prob_churn)

    # Skewed Annual Recurring Revenue (ARR in USD)
    arr_usd = np.exp(7.5 + 0.012 * seats + 0.4 * weekly_active_ratio + rng.normal(0, 0.55, size=n_samples))

    return pd.DataFrame({
        "seats": seats,
        "weekly_active_ratio": weekly_active_ratio,
        "support_tickets_90d": support_tickets_90d,
        "nps_score": nps_score,
        "arr_usd": arr_usd,
        "churned": churned,
    })


def net_profit_per_customer(y_true: np.ndarray, y_pred: np.ndarray) -> float:
    """Calculate expected financial impact per customer under a B2B retention matrix.
    - True Positive (TP): Intervene & save account -> +$1,800 net benefit
    - False Positive (FP): Unnecessary 10% discount -> -$250 cost
    - False Negative (FN): Missed churner loses ARR -> -$2,500 loss
    - True Negative (TN): Healthy customer continues -> $0
    """
    tn, fp, fn, tp = confusion_matrix(y_true, y_pred, labels=[0, 1]).ravel()
    total_dollars = (tp * 1800.0) + (fp * -250.0) + (fn * -2500.0) + (tn * 0.0)
    return float(total_dollars / len(y_true))


def main() -> None:
    print("=" * 78)
    print("LESSON 01.1: CRISP-DM PROBLEM FRAMING, COST MATRICES & BASELINES")
    print("=" * 78)

    df = generate_saas_dataset()
    X = df[["seats", "weekly_active_ratio", "support_tickets_90d", "nps_score"]]
    y_cls = df["churned"].to_numpy()
    y_reg = df["arr_usd"].to_numpy()

    print(f"Dataset Shape: {df.shape} | Positive Churn Rate: {y_cls.mean():.2%}")
    print(f"ARR Target Mean: ${y_reg.mean():,.2f} | Median: ${np.median(y_reg):,.2f}\n")

    profit_scorer = make_scorer(net_profit_per_customer, greater_is_better=True)
    d2_logloss_scorer = make_scorer(d2_log_loss_score, response_method="predict_proba")
    scoring = {
        "accuracy": "accuracy",
        "f1": "f1",
        "roc_auc": "roc_auc",
        "d2_log_loss": d2_logloss_scorer,
        "net_profit_usd": profit_scorer,
    }

    models = {
        "Dummy (most_frequent)": DummyClassifier(strategy="most_frequent"),
        "Dummy (prior)": DummyClassifier(strategy="prior"),
        "Logistic (default 0.5)": LogisticRegression(max_iter=500),
        "Logistic (cost-balanced)": LogisticRegression(class_weight="balanced", max_iter=500),
        "RandomForest (balanced)": RandomForestClassifier(
            n_estimators=100, max_depth=6, class_weight="balanced", random_state=42
        ),
    }

    cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
    rows = []
    for name, clf in models.items():
        res = cross_validate(clf, X, y_cls, cv=cv, scoring=scoring)
        rows.append({
            "Model": name,
            "Accuracy": f"{res['test_accuracy'].mean():.4f}",
            "F1-Score": f"{res['test_f1'].mean():.4f}",
            "ROC-AUC": f"{res['test_roc_auc'].mean():.4f}",
            "D2 Log-Loss": f"{res['test_d2_log_loss'].mean():+.4f}",
            "Exp. Value ($/acct)": f"${res['test_net_profit_usd'].mean():+8.2f}",
        })

    results_df = pd.DataFrame(rows)
    print("--- PART 1: CLASSIFICATION BASELINES, D2 DEVIANCE & BUSINESS COST MATRIX ---")
    print(results_df.to_string(index=False))

    print("\n--- PART 2: REGRESSION BASELINES ON SKEWED ARR TARGET ---")
    reg_models = {
        "DummyRegressor (mean)": DummyRegressor(strategy="mean"),
        "DummyRegressor (median)": DummyRegressor(strategy="median"),
        "Ridge Regression": Ridge(alpha=1.0),
    }
    reg_rows = []
    kf = KFold(n_splits=5, shuffle=True, random_state=42)
    for name, reg in reg_models.items():
        res = cross_validate(
            reg, X, y_reg, cv=kf,
            scoring={"mae": "neg_mean_absolute_error", "rmse": "neg_root_mean_squared_error", "r2": "r2"},
        )
        reg_rows.append({
            "Regressor": name,
            "MAE ($)": f"${-res['test_mae'].mean():,.2f}",
            "RMSE ($)": f"${-res['test_rmse'].mean():,.2f}",
            "R2 Score": f"{res['test_r2'].mean():.4f}",
        })
    print(pd.DataFrame(reg_rows).to_string(index=False))

    # Part 3: NotebookLM P4 Grounding — Prevalence-Invariant class_likelihood_ratios (LR+, LR-)
    print("\n--- PART 3: PREVALENCE INVARIANCE OF CLASS LIKELIHOOD RATIOS (LR+, LR-) ---")
    rng = np.random.default_rng(42)
    # Fixed diagnostic classifier sensitivity=0.80, specificity=0.90 across two cohorts
    lr_rows = []
    for cohort_name, prev in [("Validation Cohort (25% Base Rate)", 0.25), ("Production Cohort (2% Base Rate)", 0.02)]:
        n_c = 10_000
        y_c = (rng.uniform(size=n_c) < prev).astype(int)
        y_hat = np.where(y_c == 1, rng.uniform(size=n_c) < 0.80, rng.uniform(size=n_c) < 0.10).astype(int)
        lr_plus, lr_minus = class_likelihood_ratios(y_c, y_hat, replace_undefined_by=1.0)
        lr_rows.append({
            "Evaluation Environment": cohort_name,
            "Prevalence": f"{prev:.1%}",
            "Precision (Prevalence-Sensitive)": f"{precision_score(y_c, y_hat):.4f}",
            "LR+ (Sens / (1-Spec))": f"{lr_plus:.3f}",
            "LR- ((1-Sens) / Spec)": f"{lr_minus:.3f}",
        })
    print(pd.DataFrame(lr_rows).to_string(index=False))
    print("\nTakeaway: Precision collapses under base-rate shift (0.72 -> 0.14), whereas LR+ and LR-")
    print("remain statistically invariant to class prevalence!")


if __name__ == "__main__":
    main()
