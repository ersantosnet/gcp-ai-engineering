"""Lesson 02.3 Demo: SimpleImputer, KNNImputer & IterativeImputer (MICE) with Missing Indicators."""
import numpy as np
import pandas as pd
from sklearn.experimental import enable_iterative_imputer  # noqa: F401
from sklearn.impute import IterativeImputer, KNNImputer, SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import mean_squared_error, roc_auc_score
from sklearn.model_selection import StratifiedKFold, cross_val_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler


def generate_correlated_missing_dataset(n: int = 1800, random_state: int = 42):
    """Generate correlated multivariate features with MAR + MNAR missingness."""
    rng = np.random.default_rng(random_state)
    cov = np.array([
        [1.0, 0.85, 0.75, 0.60],
        [0.85, 1.0, 0.80, 0.65],
        [0.75, 0.80, 1.0, 0.70],
        [0.60, 0.65, 0.70, 1.0],
    ])
    X_true = rng.multivariate_normal(mean=[0.0, 0.0, 0.0, 0.0], cov=cov, size=n)

    # Mask 25% of col 1 (MAR based on col 0) and 25% of col 2 (MNAR based on col 2 itself)
    X_missing = X_true.copy()
    mar_mask = rng.binomial(1, 1.0 / (1.0 + np.exp(-(X_true[:, 0] - 0.5)))) == 1
    mnar_mask = rng.binomial(1, 1.0 / (1.0 + np.exp(-(X_true[:, 2] - 0.4)))) == 1
    X_missing[mar_mask, 1] = np.nan
    X_missing[mnar_mask, 2] = np.nan

    # Downstream classification target depends on true values AND MNAR indicator
    logit = -1.0 + 0.8 * X_true[:, 1] + 0.9 * X_true[:, 2] + 1.35 * mnar_mask.astype(float)
    y = rng.binomial(1, 1.0 / (1.0 + np.exp(-logit)))
    return X_true, X_missing, y, (mar_mask | mnar_mask)


def main() -> None:
    print("=" * 78)
    print("LESSON 02.3: SIMPLE, KNN & MICE (ITERATIVE) IMPUTATION + MISSING INDICATORS")
    print("=" * 78)
    X_true, X_missing, y, any_masked = generate_correlated_missing_dataset()
    mask_positions = np.isnan(X_missing)
    print(f"Dataset Shape: {X_missing.shape} | Total Missing Cells: {mask_positions.sum()}\n")

    imputers = {
        "SimpleImputer (median, no indicator)": SimpleImputer(strategy="median", add_indicator=False),
        "SimpleImputer (median + add_indicator=True)": SimpleImputer(strategy="median", add_indicator=True),
        "KNNImputer (k=7 + add_indicator=True)": KNNImputer(n_neighbors=7, weights="distance", add_indicator=True),
        "IterativeImputer MICE (add_indicator=True)": IterativeImputer(max_iter=10, add_indicator=True, random_state=42),
    }

    cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
    rows = []
    for name, imp in imputers.items():
        X_imp = imp.fit_transform(X_missing)
        # First 4 columns are the reconstructed numerical features
        recon_rmse = np.sqrt(mean_squared_error(X_true[mask_positions], X_imp[:, :4][mask_positions]))
        pipe = make_pipeline(StandardScaler(), imp, LogisticRegression(max_iter=500))
        auc = cross_val_score(pipe, X_missing, y, cv=cv, scoring="roc_auc").mean()
        rows.append({
            "Imputation Strategy": name,
            "Out Shape": str(X_imp.shape),
            "Feature Recon RMSE": f"{recon_rmse:.4f}",
            "Downstream ROC-AUC": f"{auc:.4f}",
        })

    print(pd.DataFrame(rows).to_string(index=False))
    print("\nTakeaway: MICE (IterativeImputer) achieves the lowest feature reconstruction RMSE,")
    print("and setting add_indicator=True boosts downstream ROC-AUC by capturing MNAR signal!")


if __name__ == "__main__":
    main()
