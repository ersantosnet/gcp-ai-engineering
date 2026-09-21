"""Lesson 03.1 Reference Solution: Robust Loss Functions & Gradient Descent."""

import numpy as np
from sklearn.linear_model import HuberRegressor, LinearRegression, QuantileRegressor
from sklearn.metrics import mean_absolute_error, mean_pinball_loss
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline, make_pipeline
from sklearn.preprocessing import StandardScaler


def compute_pinball_subgradient(
    y_true: np.ndarray, y_pred: np.ndarray, tau: float
) -> np.ndarray:
    """Computes the derivative of Pinball Loss with respect to y_pred: dL_tau / dy_pred."""
    residual = y_true - y_pred
    return np.where(residual > 0, -tau, np.where(residual < 0, 1.0 - tau, 0.0))


def fit_robust_vs_ols(
    X_train: np.ndarray, y_train: np.ndarray
) -> tuple[Pipeline, Pipeline]:
    """Fits both an OLS pipeline and a HuberRegressor pipeline with StandardScaler."""
    ols_pipe = make_pipeline(StandardScaler(), LinearRegression())
    huber_pipe = make_pipeline(
        StandardScaler(), HuberRegressor(epsilon=1.35, max_iter=500)
    )
    ols_pipe.fit(X_train, y_train)
    huber_pipe.fit(X_train, y_train)
    return ols_pipe, huber_pipe


def fit_p90_quantile_pipeline(X_train: np.ndarray, y_train: np.ndarray) -> Pipeline:
    """Fits a scaled QuantileRegressor targeting the 90th percentile (quantile=0.90)."""
    p90_pipe = make_pipeline(
        StandardScaler(),
        QuantileRegressor(quantile=0.90, alpha=0.005, solver="highs"),
    )
    p90_pipe.fit(X_train, y_train)
    return p90_pipe


def run_verification() -> None:
    rng = np.random.default_rng(101)
    X = rng.normal(size=(500, 4))
    true_coef = np.array([5.0, -2.5, 1.2, 0.0])
    y_clean = 10.0 + X @ true_coef + rng.normal(0.0, 1.0, size=500)

    X_train, X_test, y_train, y_test_clean = train_test_split(
        X, y_clean, test_size=0.25, random_state=42
    )
    y_train_noisy = y_train.copy()
    outlier_idx = rng.choice(len(y_train_noisy), size=30, replace=False)
    y_train_noisy[outlier_idx] += 85.0

    # Test 1: Pinball subgradient check
    subgrad = compute_pinball_subgradient(
        y_true=np.array([10.0, 10.0, 10.0]),
        y_pred=np.array([8.0, 12.0, 10.0]),
        tau=0.90,
    )
    assert np.allclose(subgrad, np.array([-0.90, 0.10, 0.0])), (
        f"Expected [-0.90, 0.10, 0.0], got {subgrad}"
    )
    print("[PASS] Test 1: Pinball subgradient matches analytical derivation.")

    # Test 2: HuberRegressor vs OLS on outlier-contaminated dataset
    ols_pipe, huber_pipe = fit_robust_vs_ols(X_train, y_train_noisy)
    mae_ols = mean_absolute_error(y_test_clean, ols_pipe.predict(X_test))
    mae_huber = mean_absolute_error(y_test_clean, huber_pipe.predict(X_test))
    assert mae_huber < 1.2, f"Huber MAE too high: {mae_huber:.3f}"
    assert mae_huber < 0.35 * mae_ols, (
        f"Huber MAE ({mae_huber:.3f}) should dramatically beat OLS MAE ({mae_ols:.3f})"
    )
    print(
        f"[PASS] Test 2: HuberRegressor Clean MAE ({mae_huber:.3f}) << OLS Clean MAE ({mae_ols:.3f})."
    )

    # Test 3: P90 QuantileRegressor SLA forecaster
    p90_pipe = fit_p90_quantile_pipeline(X_train, y_train_noisy)
    y_pred_p90 = p90_pipe.predict(X_test)
    p50_coverage = float(np.mean(y_test_clean <= huber_pipe.predict(X_test)))
    p90_coverage = float(np.mean(y_test_clean <= y_pred_p90))
    pb_p90 = mean_pinball_loss(y_test_clean, y_pred_p90, alpha=0.90)
    pb_huber_at_90 = mean_pinball_loss(
        y_test_clean, huber_pipe.predict(X_test), alpha=0.90
    )
    assert p90_coverage > 0.82, f"Expected P90 coverage > 82%, got {p90_coverage:.1%}"
    assert p90_coverage > p50_coverage + 0.25, "P90 coverage must exceed P50 coverage"
    assert pb_p90 < pb_huber_at_90, "QuantileRegressor(0.90) must minimize tau=0.90 Pinball Loss"
    print(
        f"[PASS] Test 3: P90 QuantileRegressor coverage = {p90_coverage:.1%}, Pinball Loss = {pb_p90:.3f}."
    )
    print("\nAll Lesson 03.1 solution assertions passed successfully!")


if __name__ == "__main__":
    run_verification()
