"""
Lesson 05.2 Exercise: Modern Gradient Boosting (HistGradientBoosting)
=====================================================================
Complete the TODO blocks below to:
1. Build and fit a `HistGradientBoostingRegressor` on a mixed-type housing/pricing
   DataFrame containing `np.nan` missing values and a `category` column, enforcing
   monotonic constraints (`monotonic_cst`):
     - `sqft` (+1: larger homes must never decrease predicted price)
     - `crime_index` (-1: higher crime index must never increase predicted price)
     - `age_years` (0: unconstrained non-linear vintage effect)
     - `neighborhood_tier` (0: categorical feature handled natively via `from_dtype`)
2. Verify zero monotonicity violations across a 1D sensitivity sweep of `sqft` and `crime_index`.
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

    # Inject missing values into sqft and crime_index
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
    Instantiate and fit a HistGradientBoostingRegressor with:
      - max_iter=150, max_bins=255, random_state=42
      - native categorical handling (`categorical_features="from_dtype"`)
      - monotonic constraints: +1 for 'sqft', -1 for 'crime_index', 0 for 'age_years' and 'neighborhood_tier'
    """
    # TODO 1: Configure and fit HistGradientBoostingRegressor with the required parameters.
    raise NotImplementedError("Complete TODO 1: fit_monotonic_histgbdt")


def verify_monotonic_predictions(
    model: HistGradientBoostingRegressor, sample_row: pd.DataFrame
) -> tuple[np.ndarray, np.ndarray]:
    """
    Given a 1-row DataFrame `sample_row`:
    1. Create a 40-row DataFrame sweeping `sqft` linearly from 700 to 4000 (keeping other columns fixed)
       and compute `preds_sqft = model.predict(...)`.
    2. Create a 40-row DataFrame sweeping `crime_index` linearly from 0.1 to 10.0 (keeping other columns fixed)
       and compute `preds_crime = model.predict(...)`.
    Return `(preds_sqft, preds_crime)`.
    """
    # TODO 2: Construct the two 40-row sensitivity sweeps and return (preds_sqft, preds_crime).
    raise NotImplementedError("Complete TODO 2: verify_monotonic_predictions")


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
    print("✅ All Lesson 05.2 Exercise assertions passed!")
