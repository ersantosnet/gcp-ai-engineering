"""Lesson 01.3 Solution: Automated Missingness Mechanism Classifier (MCAR vs MAR vs MNAR)."""
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import StratifiedKFold, cross_val_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler


def diagnose_column_missingness(
    df: pd.DataFrame,
    missing_col: str,
    observed_cols: list[str],
    target_col: str,
) -> dict[str, float | str]:
    """Diagnose whether `missing_col` exhibits MCAR, MAR, or MNAR behavior."""
    m = df[missing_col].isna().astype(int).to_numpy()
    X_obs = df[observed_cols].to_numpy(dtype=float)

    cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
    clf = make_pipeline(StandardScaler(), LogisticRegression())
    obs_auc = float(cross_val_score(clf, X_obs, m, cv=cv, scoring="roc_auc").mean())

    target_missing = float(df.loc[m == 1, target_col].mean())
    target_present = float(df.loc[m == 0, target_col].mean())
    target_diff = abs(target_missing - target_present)

    if obs_auc >= 0.65:
        mechanism = "MAR"
    elif target_diff >= 0.08:
        mechanism = "MNAR"
    else:
        mechanism = "MCAR"

    return {
        "obs_auc": obs_auc,
        "target_diff": target_diff,
        "mechanism": mechanism,
    }


if __name__ == "__main__":
    from demo import build_fintech_eda_dataset

    data = build_fintech_eda_dataset()
    data.loc[data["bureau_score"] < 300, "bureau_score"] = 680.0
    obs_features = ["applicant_age", "credit_history_yrs", "bureau_score"]

    res_mcar = diagnose_column_missingness(data, "telemetry_mcar", obs_features, "loan_default")
    res_mar = diagnose_column_missingness(data, "dti_mar", obs_features, "loan_default")
    res_mnar = diagnose_column_missingness(data, "disclosed_debt_mnar", obs_features, "loan_default")

    print("MCAR Result:", res_mcar)
    print("MAR Result: ", res_mar)
    print("MNAR Result:", res_mnar)

    assert res_mcar["mechanism"] == "MCAR"
    assert res_mar["mechanism"] == "MAR" and res_mar["obs_auc"] > 0.70
    assert res_mnar["mechanism"] == "MNAR" and res_mnar["target_diff"] > 0.12
    print("All Lesson 01.3 Solution assertions passed!")
