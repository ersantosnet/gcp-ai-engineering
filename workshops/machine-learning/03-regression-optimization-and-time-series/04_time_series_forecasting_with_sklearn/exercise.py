"""Lesson 03.4 Exercise: Classical Time Series Feature Engineering & Validation.

Complete the TODO sections below to:
1. Engineer leakage-free causal lag (`lag_1`, `lag_24`) and rolling mean (`roll_mean_24`)
   features where the rolling window is strictly shifted by 1 step (`shift(1).rolling(24).mean()`).
2. Construct a periodic `SplineTransformer` with `extrapolation='periodic'` that wraps smoothly
   so that hour `0.0` and hour `24.0` yield identical basis representations.
3. Evaluate a `ColumnTransformer` + `RidgeCV` pipeline using `TimeSeriesSplit(n_splits=4, gap=24)`.
"""

import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.linear_model import RidgeCV
from sklearn.model_selection import TimeSeriesSplit, cross_val_score
from sklearn.pipeline import Pipeline, make_pipeline
from sklearn.preprocessing import SplineTransformer, StandardScaler


def add_causal_lag_features(df: pd.DataFrame, target_col: str = "demand") -> pd.DataFrame:
    """Adds strictly causal `lag_1`, `lag_24`, and `roll_mean_24` columns and drops warm-up NaNs.

    CRITICAL: `roll_mean_24` MUST be computed on `df[target_col].shift(1)` so that the current
    target value `y_t` is NEVER leaked into the feature row at time `t`!
    """
    # TODO: Copy `df`, create `lag_1`, `lag_24`, and `roll_mean_24` (using `.shift(1).rolling(24).mean()`),
    # then return `out.dropna().reset_index(drop=True)`.
    raise NotImplementedError("Complete add_causal_lag_features()")


def create_periodic_hour_spline(n_splines: int = 12) -> SplineTransformer:
    """Returns a SplineTransformer over period=24.0 with `extrapolation='periodic'`."""
    # TODO: Create knots = np.linspace(0.0, 24.0, n_splines + 1).reshape(-1, 1)
    # and return SplineTransformer(knots=knots, degree=3, extrapolation="periodic", include_bias=False)
    raise NotImplementedError("Complete create_periodic_hour_spline()")


def evaluate_timeseries_pipeline(
    df_features: pd.DataFrame, target_col: str = "demand"
) -> tuple[Pipeline, float]:
    """Builds a periodic-spline + causal-lag RidgeCV pipeline and returns `(fitted_pipe, mean_mae)`
    evaluated across `TimeSeriesSplit(n_splits=4, gap=24, test_size=120)`.
    """
    # TODO:
    # 1. Build a ColumnTransformer applying `create_periodic_hour_spline(12)` to `["hour"]`
    #    and `StandardScaler()` to `["time_idx", "lag_1", "lag_24", "roll_mean_24"]`.
    # 2. Wrap with `RidgeCV(alphas=np.logspace(-2, 2, 20))` in a Pipeline.
    # 3. Compute `cross_val_score` using `TimeSeriesSplit(n_splits=4, gap=24, test_size=120)`
    #    and `scoring="neg_mean_absolute_error"`.
    # 4. Fit the pipeline on all of `df_features` and return `(pipe, -float(np.mean(scores)))`.
    raise NotImplementedError("Complete evaluate_timeseries_pipeline()")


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
    print("\nAll Lesson 03.4 exercise assertions passed successfully!")


if __name__ == "__main__":
    run_verification()
