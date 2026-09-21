"""Lesson 03.4 Demo: Time Series Decomposition, Periodic Splines & Causal Lag Forecasting.

Demonstrates:
1. Generating a realistic hourly cloud energy/compute demand time series with trend,
   dual seasonality (daily 24h + weekly 7d), and AR(1) autocorrelated innovations.
2. Comparing naive ordinal calendar features vs Fourier harmonics vs
   `SplineTransformer(extrapolation="periodic")` + causal lag/rolling features.
3. Evaluating with forward-chaining `TimeSeriesSplit(n_splits=5, gap=24)` and illustrating
   why tree models fail to extrapolate secular trends compared to `RidgeCV`.
"""

from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.linear_model import RidgeCV
from sklearn.metrics import mean_absolute_error, root_mean_squared_error
from sklearn.model_selection import TimeSeriesSplit, cross_validate
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import FunctionTransformer, SplineTransformer, StandardScaler


def generate_hourly_demand_series(n_hours: int = 24 * 60, random_state: int = 42) -> pd.DataFrame:
    """Generates 60 days (1,440 hours) of cloud compute demand with trend, seasonality & AR(1) noise."""
    rng = np.random.default_rng(random_state)
    t = np.arange(n_hours, dtype=np.float64)
    timestamps = pd.date_range("2026-01-01", periods=n_hours, freq="h")

    hour = timestamps.hour.to_numpy(dtype=np.float64)
    dow = timestamps.dayofweek.to_numpy(dtype=np.float64)

    # 1. Secular Trend: +0.035 MW per hour (~50 MW growth over 60 days)
    trend = 120.0 + 0.035 * t

    # 2. Asymmetric Daily Seasonality (sharp daytime ramp + secondary evening bump)
    daily_season = (
        18.0 * np.sin(2 * np.pi * (hour - 8) / 24.0)
        + 7.5 * np.cos(4 * np.pi * (hour - 14) / 24.0)
    )

    # 3. Weekly Seasonality (weekend dip)
    weekly_season = np.where(dow >= 5, -14.0, 5.5)

    # 4. Autocorrelated AR(1) innovations (phi = 0.72)
    ar_noise = np.zeros(n_hours)
    shocks = rng.normal(0.0, 2.8, size=n_hours)
    for i in range(1, n_hours):
        ar_noise[i] = 0.72 * ar_noise[i - 1] + shocks[i]

    demand = trend + daily_season + weekly_season + ar_noise

    df = pd.DataFrame(
        {
            "timestamp": timestamps,
            "time_idx": t,
            "hour": hour,
            "day_of_week": dow,
            "demand": demand,
        }
    )

    # Strictly causal autoregressive lag & rolling features (shifted by >= 1 hour!)
    df["lag_1"] = df["demand"].shift(1)
    df["lag_24"] = df["demand"].shift(24)
    df["roll_mean_24"] = df["demand"].shift(1).rolling(window=24).mean()
    df["roll_std_24"] = df["demand"].shift(1).rolling(window=24).std()

    return df.dropna().reset_index(drop=True)


def periodic_spline(period: int, n_splines: int) -> SplineTransformer:
    """Builds a periodic B-spline transformer wrapping smoothly at `period`."""
    knots = np.linspace(0.0, float(period), n_splines + 1).reshape(-1, 1)
    return SplineTransformer(
        knots=knots, degree=3, extrapolation="periodic", include_bias=False
    )


def main() -> None:
    print("=" * 82)
    print("LESSON 03.4 DEMO: TIME SERIES DECOMPOSITION, PERIODIC SPLINES & CAUSAL FORECASTING")
    print("=" * 82)

    df = generate_hourly_demand_series()
    feature_cols = [
        "time_idx",
        "hour",
        "day_of_week",
        "lag_1",
        "lag_24",
        "roll_mean_24",
        "roll_std_24",
    ]
    X = df[feature_cols]
    y = df["demand"].to_numpy()

    print(f"\n[1] Engineered Causal Time Series Dataset ({len(df)} valid hourly records):")
    print(df[["timestamp", "demand", "lag_1", "lag_24", "roll_mean_24"]].head(4).to_string(index=False))

    # Define 4 competing forecasting pipelines
    # Model A: Raw Ordinal Calendar + Trend (No Periodic Wrapping, No Lags)
    ordinal_calendar_pipe = make_pipeline(
        ColumnTransformer(
            [("raw_cal", StandardScaler(), ["time_idx", "hour", "day_of_week"])]
        ),
        RidgeCV(alphas=np.logspace(-2, 2, 25)),
    )

    # Model B: Periodic B-Splines + Trend (Captures smooth seasonal wrap-around, No Lags)
    spline_calendar_pipe = make_pipeline(
        ColumnTransformer(
            [
                ("trend", StandardScaler(), ["time_idx"]),
                ("hour_sp", periodic_spline(24, 12), ["hour"]),
                ("dow_sp", periodic_spline(7, 6), ["day_of_week"]),
            ]
        ),
        RidgeCV(alphas=np.logspace(-2, 2, 25)),
    )

    # Model C: Periodic B-Splines + Causal Lags & Rolling Stats + RidgeCV
    full_ridge_pipe = make_pipeline(
        ColumnTransformer(
            [
                (
                    "num_lags",
                    StandardScaler(),
                    ["time_idx", "lag_1", "lag_24", "roll_mean_24", "roll_std_24"],
                ),
                ("hour_sp", periodic_spline(24, 12), ["hour"]),
                ("dow_sp", periodic_spline(7, 6), ["day_of_week"]),
            ]
        ),
        RidgeCV(alphas=np.logspace(-2, 2, 25)),
    )

    # Model D: Tree Baseline (HistGradientBoostingRegressor on Calendar + Trend only)
    tree_calendar_pipe = make_pipeline(
        ColumnTransformer(
            [("cal", "passthrough", ["time_idx", "hour", "day_of_week"])]
        ),
        HistGradientBoostingRegressor(max_iter=150, random_state=42),
    )

    # 2. Evaluate via TimeSeriesSplit with a 24-hour purge gap
    tscv = TimeSeriesSplit(n_splits=5, gap=24, test_size=168)
    models = {
        "1. Ordinal Calendar + Ridge (No Lags)": ordinal_calendar_pipe,
        "2. Tree on Trend+Calendar (Extrapolation Failure)": tree_calendar_pipe,
        "3. Periodic B-Splines + Ridge (No Lags)": spline_calendar_pipe,
        "4. Periodic B-Splines + Causal Lags + RidgeCV": full_ridge_pipe,
    }

    rows = []
    for name, pipe in models.items():
        cv_res = cross_validate(
            pipe,
            X,
            y,
            cv=tscv,
            scoring=["neg_mean_absolute_error", "neg_root_mean_squared_error"],
        )
        rows.append(
            {
                "Forecasting Pipeline": name,
                "TimeSeriesSplit MAE": -float(np.mean(cv_res["test_neg_mean_absolute_error"])),
                "TimeSeriesSplit RMSE": -float(np.mean(cv_res["test_neg_root_mean_squared_error"])),
                "Worst Fold RMSE": -float(np.min(cv_res["test_neg_root_mean_squared_error"])),
            }
        )

    print("\n[2] Forward-Chaining Validation (`TimeSeriesSplit(n_splits=5, gap=24, test_size=168h)`):")
    print(pd.DataFrame(rows).to_string(index=False, float_format=lambda v: f"{v:8.3f}"))

    # 3. Fit on first 50 days, forecast final 9 days (216 hours) and plot
    split_idx = len(df) - 216
    X_tr, X_te = X.iloc[:split_idx], X.iloc[split_idx:]
    y_tr, y_te = y[:split_idx], y[split_idx:]

    full_ridge_pipe.fit(X_tr, y_tr)
    tree_calendar_pipe.fit(X_tr, y_tr)
    pred_ridge = full_ridge_pipe.predict(X_te)
    pred_tree = tree_calendar_pipe.predict(X_te)

    out_dir = Path(__file__).resolve().parent
    fig, ax = plt.subplots(figsize=(12, 4.8))
    hours_axis = np.arange(len(y_te))
    ax.plot(hours_axis, y_te, label="Actual Demand (MW)", color="black", lw=1.8)
    ax.plot(
        hours_axis,
        pred_ridge,
        label=f"Periodic Splines + Lags + RidgeCV (MAE={mean_absolute_error(y_te, pred_ridge):.2f})",
        color="teal",
        lw=1.8,
        linestyle="--",
    )
    ax.plot(
        hours_axis,
        pred_tree,
        label=f"HistGBDT on Calendar/Trend (MAE={mean_absolute_error(y_te, pred_tree):.2f} - Capped Trend)",
        color="crimson",
        lw=1.5,
        linestyle=":",
    )
    ax.set_title("9-Day Out-of-Time Cloud Compute Demand Forecast (216 Hours)")
    ax.set_xlabel("Forecast Horizon (Hours into Future)")
    ax.set_ylabel("Compute Demand (MW)")
    ax.legend()
    ax.grid(True, alpha=0.3)

    plt.tight_layout()
    plot_path = out_dir / "timeseries_forecast_demo.png"
    plt.savefig(plot_path, dpi=120)
    plt.close(fig)
    print(f"\nSaved out-of-time forecast comparison plot to: {plot_path}")


if __name__ == "__main__":
    main()
