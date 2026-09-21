"""Lesson 01.3 Demo: Schema Validation & Diagnosing MCAR, MAR, and MNAR Missingness."""
import numpy as np
import pandas as pd
from sklearn.impute import MissingIndicator
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import StratifiedKFold, cross_val_score
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import make_pipeline


def build_fintech_eda_dataset(n: int = 2500, random_state: int = 42) -> pd.DataFrame:
    """Synthesize loan underwriting dataset with sentinel corruptions and MCAR/MAR/MNAR nulls."""
    rng = np.random.default_rng(random_state)
    applicant_age = rng.uniform(21, 70, size=n)
    credit_history_yrs = np.maximum(0.5, (applicant_age - 20) * rng.uniform(0.3, 0.9, size=n))
    bureau_score = rng.normal(680, 55, size=n).clip(300, 850)

    # True underlying features before missingness
    true_telemetry = rng.normal(100, 15, size=n)
    true_dti = 0.45 - 0.0012 * (bureau_score - 600) + rng.normal(0, 0.08, size=n)
    true_hidden_debt = rng.exponential(scale=12_000, size=n)

    # Default target depends heavily on true_dti and true_hidden_debt
    logit_default = -2.2 + 4.5 * (true_dti - 0.35) + 0.00011 * true_hidden_debt - 0.008 * (bureau_score - 680)
    loan_default = rng.binomial(1, 1.0 / (1.0 + np.exp(-logit_default)))

    # 1. MCAR: 15% random drop completely independent of everything
    m_mcar = rng.binomial(1, 0.15, size=n).astype(bool)
    telemetry_mcar = np.where(m_mcar, np.nan, true_telemetry)

    # 2. MAR: Missingness depends on observed `applicant_age` & `credit_history_yrs`
    prob_mar = 1.0 / (1.0 + np.exp(-(-1.2 - 0.09 * (applicant_age - 35) - 0.15 * (credit_history_yrs - 8))))
    m_mar = rng.binomial(1, prob_mar).astype(bool)
    dti_mar = np.where(m_mar, np.nan, true_dti)

    # 3. MNAR: Applicants with huge `true_hidden_debt` refuse to disclose it!
    prob_mnar = 1.0 / (1.0 + np.exp(-(-2.6 + 0.00018 * true_hidden_debt)))
    m_mnar = rng.binomial(1, prob_mnar).astype(bool)
    disclosed_debt_mnar = np.where(m_mnar, np.nan, true_hidden_debt)

    df = pd.DataFrame({
        "applicant_age": applicant_age,
        "credit_history_yrs": credit_history_yrs,
        "bureau_score": bureau_score,
        "telemetry_mcar": telemetry_mcar,
        "dti_mar": dti_mar,
        "disclosed_debt_mnar": disclosed_debt_mnar,
        "loan_default": loan_default,
    })

    # Inject legacy sentinel corruptions (-999.0) into 25 rows of bureau_score
    df.loc[rng.choice(n, size=25, replace=False), "bureau_score"] = -999.0
    return df


def main() -> None:
    print("=" * 78)
    print("LESSON 01.3: STRUCTURED EDA, SCHEMA VALIDATION & MISSINGNESS DIAGNOSTICS")
    print("=" * 78)
    df = build_fintech_eda_dataset()

    # Step 1: Schema & Sentinel Validation
    sentinel_count = int((df["bureau_score"] == -999.0).sum())
    print(f"[Schema Audit] Detected {sentinel_count} sentinel (-999.0) values in 'bureau_score' -> Converting to median.")
    df.loc[df["bureau_score"] < 300, "bureau_score"] = df.loc[df["bureau_score"] >= 300, "bureau_score"].median()

    # Step 2: Diagnose Missingness Mechanisms via MissingIndicator + Classifier Predictability
    observed_X = df[["applicant_age", "credit_history_yrs", "bureau_score"]].to_numpy()
    missing_cols = ["telemetry_mcar", "dti_mar", "disclosed_debt_mnar"]
    indicator = MissingIndicator(features="missing-only")
    M_matrix = indicator.fit_transform(df[missing_cols])

    cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
    clf = make_pipeline(StandardScaler(), LogisticRegression())

    rows = []
    for idx, col in enumerate(missing_cols):
        m_vec = M_matrix[:, idx].astype(int)
        auc_obs = cross_val_score(clf, observed_X, m_vec, cv=cv, scoring="roc_auc").mean()
        default_when_missing = df.loc[m_vec == 1, "loan_default"].mean()
        default_when_present = df.loc[m_vec == 0, "loan_default"].mean()

        if auc_obs > 0.65:
            diagnosis = "MAR (Predictable from observed X)"
        elif abs(default_when_missing - default_when_present) > 0.08:
            diagnosis = "MNAR (Unpredictable from X_obs, strong target shift!)"
        else:
            diagnosis = "MCAR (Random noise, no target shift)"

        rows.append({
            "Column": col,
            "Null %": f"{m_vec.mean():.1%}",
            "AUC(X_obs -> M)": f"{auc_obs:.3f}",
            "Default(M=0)": f"{default_when_present:.1%}",
            "Default(M=1)": f"{default_when_missing:.1%}",
            "Diagnosis": diagnosis,
        })

    print("\n--- MISSINGNESS MECHANISM DIAGNOSTIC TABLE ---")
    print(pd.DataFrame(rows).to_string(index=False))

    # Step 3: Quantify Listwise Deletion (dropna) Bias
    full_default_rate = df["loan_default"].mean()
    dropna_default_rate = df.dropna()["loan_default"].mean()
    print(f"\n[Selection Bias Warning] True Population Default Rate: {full_default_rate:.2%} "
          f"vs df.dropna() Default Rate: {dropna_default_rate:.2%} (Severe underestimation!)")


if __name__ == "__main__":
    main()
