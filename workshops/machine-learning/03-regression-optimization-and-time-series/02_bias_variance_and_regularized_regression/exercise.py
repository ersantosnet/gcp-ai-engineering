"""Lesson 03.2 Exercise: Bias-Variance & Regularized Regression.

Complete the TODO sections to:
1. Implement the closed-form Ridge ($L_2$) analytical solver in NumPy:
   w = (X^T X + alpha * I)^(-1) X^T (y - mean(y)).
2. Implement the coordinate-wise Lasso ($L_1$) soft-thresholding operator S_alpha(z).
3. Build an `ElasticNetCV` pipeline that simultaneously prunes irrelevant noise features
   while retaining grouped collinear signal features.
"""

import numpy as np
from sklearn.linear_model import ElasticNetCV, LinearRegression
from sklearn.metrics import root_mean_squared_error
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline, make_pipeline
from sklearn.preprocessing import StandardScaler


def closed_form_ridge(
    X_scaled: np.ndarray, y: np.ndarray, alpha: float
) -> tuple[np.ndarray, float]:
    """Solves Ridge Regression analytically on centered/scaled features X_scaled.

    Recall:
        intercept = mean(y)
        y_centered = y - intercept
        w = (X_scaled^T @ X_scaled + alpha * I_d)^(-1) @ (X_scaled^T @ y_centered)
    Use `np.linalg.solve` for numerical stability instead of explicit matrix inversion.
    """
    # TODO: Compute `intercept` and `w` using `np.linalg.solve`
    raise NotImplementedError("Complete closed_form_ridge()")


def soft_threshold(z: np.ndarray, alpha: float) -> np.ndarray:
    """Applies the L1 Soft-Thresholding operator S_alpha(z) = sign(z) * max(0, |z| - alpha)."""
    # TODO: Implement element-wise soft thresholding
    raise NotImplementedError("Complete soft_threshold()")


def build_elasticnet_pipeline(
    X_train: np.ndarray, y_train: np.ndarray
) -> Pipeline:
    """Fits a StandardScaler + ElasticNetCV pipeline."""
    # TODO: Create and fit a Pipeline with StandardScaler() and ElasticNetCV(
    #     l1_ratio=[0.1, 0.5, 0.7, 0.9, 0.95],
    #     alphas=np.logspace(-2, 1, 30),
    #     cv=5,
    #     max_iter=5000,
    #     random_state=42
    # )
    raise NotImplementedError("Complete build_elasticnet_pipeline()")


def run_verification() -> None:
    rng = np.random.default_rng(77)
    n_samples, n_features = 200, 50
    X = rng.normal(size=(n_samples, n_features))
    # Inject collinear group in columns 0, 1, 2
    latent = rng.normal(size=n_samples)
    for c in [0, 1, 2]:
        X[:, c] = latent + rng.normal(0, 0.05, size=n_samples)

    true_w = np.zeros(n_features)
    true_w[[0, 1, 2]] = 3.5
    true_w[3] = -4.0
    y = 12.0 + X @ true_w + rng.normal(0, 1.5, size=n_samples)

    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.3, random_state=42
    )

    # Test 1: Closed-form Ridge matches sklearn.linear_model.Ridge
    from sklearn.linear_model import Ridge

    scaler = StandardScaler()
    X_tr_s = scaler.fit_transform(X_train)
    w_np, b_np = closed_form_ridge(X_tr_s, y_train, alpha=10.0)
    sk_ridge = Ridge(alpha=10.0).fit(X_tr_s, y_train)
    assert np.allclose(w_np, sk_ridge.coef_, atol=1e-6), "Ridge weights mismatch!"
    assert np.isclose(b_np, sk_ridge.intercept_, atol=1e-6), "Ridge intercept mismatch!"
    print("[PASS] Test 1: Closed-form Ridge matches Scikit-Learn Ridge to 1e-6.")

    # Test 2: Soft-thresholding operator check
    z_test = np.array([-3.5, -0.8, 0.0, 0.9, 4.2])
    st_out = soft_threshold(z_test, alpha=1.0)
    expected_st = np.array([-2.5, 0.0, 0.0, 0.0, 3.2])
    assert np.allclose(st_out, expected_st), f"Expected {expected_st}, got {st_out}"
    print("[PASS] Test 2: L1 Soft-Thresholding operator S_alpha(z) verified.")

    # Test 3: ElasticNetCV beats OLS and zeroes out majority of the 46 noise features
    ols_pipe = make_pipeline(StandardScaler(), LinearRegression()).fit(X_train, y_train)
    enet_pipe = build_elasticnet_pipeline(X_train, y_train)
    rmse_ols = root_mean_squared_error(y_test, ols_pipe.predict(X_test))
    rmse_enet = root_mean_squared_error(y_test, enet_pipe.predict(X_test))
    enet_coef = enet_pipe[-1].coef_
    n_zero_noise = int(np.sum(np.abs(enet_coef[4:]) < 1e-4))
    assert rmse_enet < 0.85 * rmse_ols, (
        f"ElasticNet RMSE ({rmse_enet:.3f}) should beat OLS RMSE ({rmse_ols:.3f})"
    )
    assert n_zero_noise >= 30, (
        f"ElasticNet should zero out at least 30 of 46 noise features, zeroed {n_zero_noise}"
    )
    assert np.all(np.abs(enet_coef[:3]) > 0.5), (
        "ElasticNet should retain all 3 collinear group features!"
    )
    print(
        f"[PASS] Test 3: ElasticNetCV RMSE ({rmse_enet:.3f}) < OLS RMSE ({rmse_ols:.3f}); "
        f"pruned {n_zero_noise}/46 noise features while keeping all 3 collinear signal features."
    )
    print("\nAll Lesson 03.2 exercise assertions passed successfully!")


if __name__ == "__main__":
    run_verification()
