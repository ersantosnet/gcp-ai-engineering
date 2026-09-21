"""Lesson 02.3 Solution: Multivariate MICE Imputation & Indicator Pipeline."""
import numpy as np
from sklearn.experimental import enable_iterative_imputer  # noqa: F401
from sklearn.impute import IterativeImputer, SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import mean_squared_error
from sklearn.model_selection import StratifiedKFold, cross_val_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler


def build_mice_indicator_pipeline() -> Pipeline:
    """Construct a Pipeline with StandardScaler, IterativeImputer(add_indicator=True), and LogisticRegression."""
    return Pipeline([
        ("scaler", StandardScaler()),
        ("imputer", IterativeImputer(max_iter=10, add_indicator=True, random_state=42)),
        ("clf", LogisticRegression(max_iter=500, random_state=42)),
    ])


if __name__ == "__main__":
    from demo import generate_correlated_missing_dataset

    X_true, X_missing, y, _ = generate_correlated_missing_dataset()
    mask = np.isnan(X_missing)

    mice_pipe = build_mice_indicator_pipeline()
    simple_pipe = Pipeline([
        ("scaler", StandardScaler()),
        ("imputer", SimpleImputer(strategy="mean", add_indicator=False)),
        ("clf", LogisticRegression(max_iter=500, random_state=42)),
    ])

    X_mice = mice_pipe.named_steps["imputer"].fit_transform(X_missing)
    X_simp = simple_pipe.named_steps["imputer"].fit_transform(X_missing)
    assert X_mice.shape[1] == 6

    rmse_mice = np.sqrt(mean_squared_error(X_true[mask], X_mice[:, :4][mask]))
    rmse_simp = np.sqrt(mean_squared_error(X_true[mask], X_simp[:, :4][mask]))
    print(f"Reconstruction RMSE -> SimpleImputer: {rmse_simp:.4f} | MICE IterativeImputer: {rmse_mice:.4f}")
    assert rmse_mice < rmse_simp * 0.65

    cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
    auc_mice = cross_val_score(mice_pipe, X_missing, y, cv=cv, scoring="roc_auc").mean()
    auc_simp = cross_val_score(simple_pipe, X_missing, y, cv=cv, scoring="roc_auc").mean()
    print(f"Downstream ROC-AUC  -> Simple (no ind): {auc_simp:.4f} | MICE (+ indicator): {auc_mice:.4f}")
    assert auc_mice > auc_simp + 0.025
    print("All Lesson 02.3 Solution assertions passed!")
