"""Lesson 03.3 Reference Solution: Generalized Linear Models & Jensen's Inequality Correction."""

import numpy as np
from sklearn.linear_model import PoissonRegressor, Ridge, TweedieRegressor
from sklearn.metrics import mean_poisson_deviance, mean_tweedie_deviance
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline, make_pipeline
from sklearn.preprocessing import StandardScaler


def fit_poisson_count_pipeline(X_train: np.ndarray, y_train: np.ndarray) -> Pipeline:
    """Fits a scaled PoissonRegressor pipeline on non-negative count targets."""
    pipe = make_pipeline(StandardScaler(), PoissonRegressor(alpha=0.05, max_iter=500))
    pipe.fit(X_train, y_train)
    return pipe


def predict_log_ols_with_smearing(
    X_train: np.ndarray, y_train: np.ndarray, X_test: np.ndarray
) -> tuple[np.ndarray, np.ndarray, float]:
    """Fits Ridge on z = ln(y_train) and applies Duan's Smearing Estimator."""
    z_train = np.log(y_train)
    pipe = make_pipeline(StandardScaler(), Ridge(alpha=1.0))
    pipe.fit(X_train, z_train)
    res_log = z_train - pipe.predict(X_train)
    smearing_factor = float(np.mean(np.exp(res_log)))
    z_test_pred = pipe.predict(X_test)
    naive_pred = np.exp(z_test_pred)
    corrected_pred = smearing_factor * naive_pred
    return naive_pred, corrected_pred, smearing_factor


def fit_tweedie_zero_inflated_pipeline(
    X_train: np.ndarray, y_train: np.ndarray
) -> Pipeline:
    """Fits a scaled TweedieRegressor(power=1.5, link='log') pipeline."""
    pipe = make_pipeline(
        StandardScaler(),
        TweedieRegressor(power=1.5, link="log", alpha=0.05, max_iter=500),
    )
    pipe.fit(X_train, y_train)
    return pipe


def run_verification() -> None:
    rng = np.random.default_rng(123)
    X = rng.normal(size=(800, 3))

    # Test 1: PoissonRegressor
    y_counts = rng.poisson(np.exp(0.5 + 0.8 * X[:, 0] - 0.4 * X[:, 1]))
    X_tr, X_te, y_tr, y_te = train_test_split(X, y_counts, test_size=0.3, random_state=42)
    pois_pipe = fit_poisson_count_pipeline(X_tr, y_tr)
    preds_pois = pois_pipe.predict(X_te)
    assert np.all(preds_pois > 0), "Poisson predictions must be strictly positive!"
    dev_p = mean_poisson_deviance(y_te, preds_pois)
    assert dev_p < 1.25, f"Poisson deviance too high: {dev_p:.4f}"
    print(f"[PASS] Test 1: PoissonRegressor strictly positive predictions, Mean Deviance = {dev_p:.4f}.")

    # Test 2: Jensen's Inequality & Duan Smearing Correction
    mu_true = np.exp(4.0 + 0.6 * X[:, 0] - 0.5 * X[:, 1])
    y_gamma = rng.gamma(shape=1.8, scale=mu_true / 1.8)
    X_tr_g, X_te_g, y_tr_g, y_te_g = train_test_split(
        X, y_gamma, test_size=0.3, random_state=42
    )
    naive_pred, smeared_pred, smear_factor = predict_log_ols_with_smearing(
        X_tr_g, y_tr_g, X_te_g
    )
    actual_sum = float(np.sum(y_te_g))
    naive_err_pct = abs(float(np.sum(naive_pred)) - actual_sum) / actual_sum
    smeared_err_pct = abs(float(np.sum(smeared_pred)) - actual_sum) / actual_sum
    assert smear_factor > 1.15, f"Expected smearing factor > 1.15, got {smear_factor:.3f}"
    assert smeared_err_pct < 0.35 * naive_err_pct, (
        f"Smearing error ({smeared_err_pct:.1%}) should be much smaller than naive error ({naive_err_pct:.1%})"
    )
    print(
        f"[PASS] Test 2: Duan Smearing (factor={smear_factor:.3f}) reduced total sum error "
        f"from {naive_err_pct:.1%} to {smeared_err_pct:.1%}."
    )

    # Test 3: TweedieRegressor on Zero-Inflated Data
    n_ev = rng.poisson(np.exp(-0.4 + 0.6 * X[:, 0]))
    y_tw = np.array(
        [
            np.sum(rng.gamma(2.0, np.exp(3.0 + 0.5 * X[i, 1]) / 2.0, size=n_ev[i]))
            if n_ev[i] > 0
            else 0.0
            for i in range(len(X))
        ]
    )
    X_tr_t, X_te_t, y_tr_t, y_te_t = train_test_split(
        X, y_tw, test_size=0.3, random_state=42
    )
    tw_pipe = fit_tweedie_zero_inflated_pipeline(X_tr_t, y_tr_t)
    preds_tw = tw_pipe.predict(X_te_t)
    assert np.all(preds_tw > 0), "Log-link Tweedie predictions must be > 0"
    tw_dev = mean_tweedie_deviance(y_te_t, preds_tw, power=1.5)
    ols_preds = np.clip(
        make_pipeline(StandardScaler(), Ridge()).fit(X_tr_t, y_tr_t).predict(X_te_t),
        1e-3,
        None,
    )
    ols_dev = mean_tweedie_deviance(y_te_t, ols_preds, power=1.5)
    assert tw_dev < ols_dev, f"Tweedie deviance ({tw_dev:.3f}) must beat OLS ({ols_dev:.3f})"
    print(
        f"[PASS] Test 3: TweedieRegressor Deviance ({tw_dev:.3f}) < Clipped OLS Deviance ({ols_dev:.3f})."
    )
    print("\nAll Lesson 03.3 solution assertions passed successfully!")


if __name__ == "__main__":
    run_verification()
