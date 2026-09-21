"""Lesson 02.1 Demo: StandardScaler, RobustScaler, PowerTransformer, QuantileTransformer & SplineTransformer."""
import numpy as np
import pandas as pd
from scipy import stats
from sklearn.linear_model import Ridge
from sklearn.metrics import root_mean_squared_error
from sklearn.model_selection import KFold, cross_val_score
from sklearn.neighbors import KNeighborsRegressor
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import (
    PolynomialFeatures,
    PowerTransformer,
    QuantileTransformer,
    RobustScaler,
    SplineTransformer,
    StandardScaler,
)


def main() -> None:
    print("=" * 78)
    print("LESSON 02.1: SCALING, POWER TRANSFORMERS & PIECEWISE B-SPLINES")
    print("=" * 78)
    rng = np.random.default_rng(42)

    # Part 1: Skewness & Outlier Resilience on k-NN Regression
    n = 1200
    x_skewed = rng.lognormal(mean=1.8, sigma=1.15, size=(n, 1))
    x_uniform = rng.uniform(-2.0, 2.0, size=(n, 1))
    # Inject 2% extreme outliers in x_skewed
    outlier_idx = rng.choice(n, size=24, replace=False)
    x_skewed[outlier_idx, 0] *= 25.0

    X = np.hstack([x_skewed, x_uniform])
    y = 3.0 * np.log1p(x_skewed[:, 0]) + 2.5 * np.sin(x_uniform[:, 0]) + rng.normal(0, 0.35, size=n)

    scalers = {
        "Unscaled Raw": None,
        "StandardScaler": StandardScaler(),
        "RobustScaler": RobustScaler(),
        "PowerTransformer (Yeo-Johnson)": PowerTransformer(method="yeo-johnson"),
        "QuantileTransformer (normal)": QuantileTransformer(n_quantiles=500, output_distribution="normal", random_state=42),
    }

    kf = KFold(n_splits=5, shuffle=True, random_state=42)
    rows = []
    for name, scaler in scalers.items():
        if scaler is None:
            X_tr = X
            pipe = KNeighborsRegressor(n_neighbors=10)
        else:
            X_tr = scaler.fit_transform(X)
            pipe = make_pipeline(scaler, KNeighborsRegressor(n_neighbors=10))
        rmse = -cross_val_score(pipe, X, y, cv=kf, scoring="neg_root_mean_squared_error").mean()
        rows.append({
            "Preprocessing": name,
            "Feature 0 Skewness": f"{stats.skew(X_tr[:, 0]):+8.2f}",
            "5-Fold KNN RMSE": f"{rmse:.4f}",
        })

    print("--- PART 1: DISTRIBUTIONAL GAUSSIANIZATION & KNN REGRESSION RMSE ---")
    print(pd.DataFrame(rows).to_string(index=False))

    # Part 2: Non-Linear Curve Fitting — PolynomialFeatures(deg=6) vs SplineTransformer
    print("\n--- PART 2: NON-LINEAR BASIS EXPANSION (RUNGE'S PHENOMENON VS B-SPLINES) ---")
    x_train = rng.uniform(0.0, 10.0, size=(300, 1))
    y_train = np.sin(x_train[:, 0]) + 0.3 * np.cos(2.5 * x_train[:, 0]) + rng.normal(0, 0.12, size=300)

    # Test set includes slightly near-boundary and mild extrapolation region [0.0, 10.8]
    x_test = np.linspace(0.0, 10.8, 250).reshape(-1, 1)
    y_test = np.sin(x_test[:, 0]) + 0.3 * np.cos(2.5 * x_test[:, 0])

    basis_models = {
        "Linear Ridge (No Basis)": Ridge(alpha=0.1),
        "PolynomialFeatures (degree=8) + Ridge": make_pipeline(StandardScaler(), PolynomialFeatures(degree=8), Ridge(alpha=0.1)),
        "SplineTransformer (n_knots=8, deg=3) + Ridge": make_pipeline(
            SplineTransformer(n_knots=8, degree=3, include_bias=False, extrapolation="periodic"),
            Ridge(alpha=0.1),
        ),
    }

    basis_rows = []
    for name, model in basis_models.items():
        model.fit(x_train, y_train)
        pred_interior = model.predict(x_test[x_test[:, 0] <= 10.0])
        pred_boundary = model.predict(x_test[x_test[:, 0] > 9.5])
        basis_rows.append({
            "Basis Expansion Model": name,
            "Interior RMSE [0, 10]": f"{root_mean_squared_error(y_test[x_test[:, 0] <= 10.0], pred_interior):.4f}",
            "Boundary/Edge RMSE [9.5, 10.8]": f"{root_mean_squared_error(y_test[x_test[:, 0] > 9.5], pred_boundary):.4f}",
        })
    print(pd.DataFrame(basis_rows).to_string(index=False))

    # Part 3: NotebookLM P4 Grounding — SplineTransformer(handle_missing="zeros")
    print("\n--- PART 3: SPLINETRANSFORMER NATIVE MISSING VALUE ROUTING (handle_missing='zeros') ---")
    x_with_nan = x_train.copy()
    x_with_nan[:25, 0] = np.nan
    spline_nan = SplineTransformer(n_knots=6, degree=3, handle_missing="zeros")
    B_nan = spline_nan.fit_transform(x_with_nan)
    print(f"    Spline Basis Matrix Shape with 25 NaNs : {B_nan.shape}")
    print(f"    Max Absolute Basis Activation on NaN   : {np.max(np.abs(B_nan[:25])):.6f} (All B-spline bases evaluate to 0.0!)")


if __name__ == "__main__":
    main()
