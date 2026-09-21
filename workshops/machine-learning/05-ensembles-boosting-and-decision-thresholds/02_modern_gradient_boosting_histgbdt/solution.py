"""
Lesson 05.2 Reference Solution: Modern Gradient Boosting (HistGradientBoosting)
===============================================================================
Complete runnable reference implementation passing all verification assertions.
"""

import numpy as np
import pandas as pd
from sklearn.model_selection import train_test_split
from sklearn.metrics import r2_score
from sklearn.ensemble import HistGradientBoostingRegressor


def make_pricing_dataset(n_samples: int = 2500, seed: int = 42) -> tuple[pd.DataFrame, np.ndarray]:
    rng = np.random.default_rng(seed)
    sqft = rng.uniform(600, 4200, size=n_samples)
    crime_index = rng.exponential(scale=2.5, size=n_samples)
    age_years = rng.uniform(0, 80, size=n_samples)
    tier = rng.choice(["Luxury", "MidMarket", "Economy", "Suburban"], size=n_samples)
    tier_map = {"Luxury": 140.0, "Suburban": 50.0, "MidMarket": 15.0, "Economy": -45.0}

    y = (
        180.0
        + 0.12 * sqft
        - 18.5 * crime_index
        + 15.0 * np.cos(age_years / 12.0)
        + np.array([tier_map[t] for t in tier])
        + rng.normal(0, 25.0, size=n_samples)
    )

    sqft_nan = sqft.copy()
    sqft_nan[rng.uniform(size=n_samples) < 0.10] = np.nan
    crime_nan = crime_index.copy()
    crime_nan[rng.uniform(size=n_samples) < 0.08] = np.nan

    df = pd.DataFrame({
        "sqft": sqft_nan,
        "crime_index": crime_nan,
        "age_years": age_years,
        "neighborhood_tier": pd.Series(tier, dtype="category"),
    })
    return df, y


def fit_monotonic_histgbdt(X_train: pd.DataFrame, y_train: np.ndarray) -> HistGradientBoostingRegressor:
    """
    Instantiate and fit a HistGradientBoostingRegressor with native categoricals and monotonic constraints.
    """
    model = HistGradientBoostingRegressor(
        max_iter=150,
        max_bins=255,
        categorical_features="from_dtype",
        monotonic_cst=[1, -1, 0, 0],
        random_state=42,
    )
    model.fit(X_train, y_train)
    return model


def verify_monotonic_predictions(
    model: HistGradientBoostingRegressor, sample_row: pd.DataFrame
) -> tuple[np.ndarray, np.ndarray]:
    """
    Evaluate 40-point sensitivity sweeps along `sqft` (+1) and `crime_index` (-1).
    """
    probe_sqft = pd.concat([sample_row] * 40, ignore_index=True)
    probe_sqft["sqft"] = np.linspace(700, 4000, 40)
    probe_sqft["neighborhood_tier"] = probe_sqft["neighborhood_tier"].astype("category")
    preds_sqft = model.predict(probe_sqft)

    probe_crime = pd.concat([sample_row] * 40, ignore_index=True)
    probe_crime["crime_index"] = np.linspace(0.1, 10.0, 40)
    probe_crime["neighborhood_tier"] = probe_crime["neighborhood_tier"].astype("category")
    preds_crime = model.predict(probe_crime)

    return preds_sqft, preds_crime


if __name__ == "__main__":
    X, y = make_pricing_dataset()
    X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.25, random_state=42)

    model = fit_monotonic_histgbdt(X_train, y_train)
    r2 = r2_score(y_test, model.predict(X_test))
    print(f"Constrained HistGradientBoostingRegressor Test R^2: {r2:.4f}")
    assert r2 > 0.85, f"Expected R^2 > 0.85, got {r2:.4f}"

    preds_sqft, preds_crime = verify_monotonic_predictions(model, X_test.iloc[[0]])
    assert len(preds_sqft) == 40 and len(preds_crime) == 40, "Must evaluate 40 grid points each!"
    assert np.all(np.diff(preds_sqft) >= -1e-7), "Monotonicity violated: sqft predictions decreased!"
    assert np.all(np.diff(preds_crime) <= 1e-7), "Monotonicity violated: crime_index predictions increased!"

    print("✅ Zero monotonicity violations detected across sqft (+1) and crime_index (-1)!")
    print("✅ All Lesson 05.2 Solution assertions passed!")
