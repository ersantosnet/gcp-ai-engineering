"""Lesson 03.4 Reference Solution: Classical Time Series Feature Engineering & Validation."""

import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.linear_model import RidgeCV
from sklearn.model_selection import TimeSeriesSplit, cross_val_score
from sklearn.pipeline import Pipeline, make_pipeline
from sklearn.preprocessing import SplineTransformer, StandardScaler


def add_causal_lag_features(df: pd.DataFrame, target_col: str = "demand") -> pd.DataFrame:
    """Adds strictly causal `lag_1`, `lag_24`, and `roll_mean_24` columns and drops warm-up NaNs."""
    out = df.copy()
    out["lag_1"] = out[target_col].shift(1)
    out["lag_24"] = out[target_col].shift(24)
    out["roll_mean_24"] = out[target_col].shift(1).rolling(window=24).mean()
    return out.dropna().reset_index(drop=True)


def create_periodic_hour_spline(n_splines: int = 12) -> SplineTransformer:
    """Returns a SplineTransformer over period=24.0 with `extrapolation='periodic'`."""
    knots = np.linspace(0.0, 24.0, n_splines + 1).reshape(-1, 1)
    return SplineTransformer(
        knots=knots, degree=3, extrapolation="periodic", include_bias=False
    )


def evaluate_timeseries_pipeline(
    df_features: pd.DataFrame, target_col: str = "demand"
) -> tuple[Pipeline, float]:
    """Builds a periodic-spline + causal-lag RidgeCV pipeline and evaluates with TimeSeriesSplit."""
    feature_cols = ["time_idx", "hour", "lag_1", "lag_24", "roll_mean_24"]
    X = df_features[feature_cols]
    y = df_features[target_col].to_numpy()

    preprocessor = ColumnTransformer(
        transformers=[
            ("hour_spline", create_periodic_hour_spline(12), ["hour"]),
            (
                "num_lags",
                StandardScaler(),
                ["time_idx", "lag_1", "lag_24", "roll_mean_24"],
            ),
        ]
    )
    pipe = make_pipeline(preprocessor, RidgeCV(alphas=np.logspace(-2, 2, 20)))
    tscv = TimeSeriesSplit(n_splits=4, gap=24, test_size=120)
    scores = cross_val_score(
        pipe, X, y, cv=tscv, scoring="neg_mean_absolute_error"
    )
    pipe.fit(X, y)
    return pipe, -float(np.mean(scores))


def run_verification() -> None:
    rng = np.random.default_rng(99)
    n = 1000
    t = np.arange(n, dtype=np.float64)
    hour = t % 24.0
    y = (
        80.0
        + 0.04 * t
        + 15.0 * np.sin(2 * np.pi * (hour - 6) / 24.0)
        + rng.normal(0.0, 1.8, size=n)
    )
    raw_df = pd.DataFrame({"time_idx": t, "hour": hour, "demand": y})

    # Test 1: Verify causal lag & rolling engineering has zero look-ahead leakage
    feat_df = add_causal_lag_features(raw_df, target_col="demand")
    assert len(feat_df) == n - 24, f"Expected {n - 24} rows after dropping 24 warm-up rows, got {len(feat_df)}"
    expected_first_roll = float(np.mean(raw_df["demand"].iloc[0:24]))
    assert np.isclose(feat_df["roll_mean_24"].iloc[0], expected_first_roll, atol=1e-6), (
        "Leakage detected! roll_mean_24 at index 24 must equal mean(demand[0:24]), excluding demand[24]!"
    )
    print("[PASS] Test 1: Causal lag and rolling window features verified leakage-free.")

    # Test 2: Periodic Spline Boundary Continuity (hour=0.0 must equal hour=24.0)
    sp = create_periodic_hour_spline(n_splines=12)
    sp.fit(np.arange(24, dtype=np.float64).reshape(-1, 1))
    b_0 = sp.transform([[0.0]])
    b_24 = sp.transform([[24.0]])
    assert np.allclose(b_0, b_24, atol=1e-7), (
        f"Periodic spline must wrap smoothly: transform(0.0) != transform(24.0)"
    )
    print("[PASS] Test 2: Periodic SplineTransformer boundary continuity verified (f(0) == f(24)).")

    # Test 3: TimeSeriesSplit Evaluation
    pipe, mean_mae = evaluate_timeseries_pipeline(feat_df, target_col="demand")
    assert mean_mae < 2.2, f"Expected TimeSeriesSplit MAE < 2.2, got {mean_mae:.3f}"
    print(f"[PASS] Test 3: TimeSeriesSplit (gap=24) Mean MAE = {mean_mae:.3f} MW.")
    print("\nAll Lesson 03.4 solution assertions passed successfully!")


if __name__ == "__main__":
    run_verification()
