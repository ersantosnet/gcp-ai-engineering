"""Lesson 01.3 Exercise: Automated Missingness Mechanism Classifier (MCAR vs MAR vs MNAR)."""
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
    """Diagnose whether `missing_col` exhibits MCAR, MAR, or MNAR behavior.

    1. Create binary indicator `m = df[missing_col].isna().astype(int)`.
    2. Compute 5-fold StratifiedKFold `roc_auc` of `make_pipeline(StandardScaler(), LogisticRegression())`
       predicting `m` from `df[observed_cols]`.
    3. Compute `target_diff = abs(df.loc[m == 1, target_col].mean() - df.loc[m == 0, target_col].mean())`.
    4. Classify `mechanism`:
       - If `obs_auc >= 0.65`: return `"MAR"`
       - Else if `target_diff >= 0.08`: return `"MNAR"`
       - Else: return `"MCAR"`

    Returns a dictionary with keys: `'obs_auc'`, `'target_diff'`, and `'mechanism'`.
    """
    # TODO: Implement steps 1-4 and return the diagnostic dictionary
    raise NotImplementedError("Complete diagnose_column_missingness in exercise.py")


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
    print("All Lesson 01.3 Exercise assertions passed!")
