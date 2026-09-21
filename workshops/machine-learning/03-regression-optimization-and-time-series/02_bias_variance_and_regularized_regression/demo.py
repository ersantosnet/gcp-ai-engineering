"""Lesson 03.2 Demo: Bias-Variance Decomposition & Regularized Regression.

Demonstrates:
1. Empirical Monte Carlo Bias² + Variance decomposition across polynomial degrees.
2. Multicollinearity conditioning (condition number kappa(X^T X)) and weight stability.
3. Head-to-head comparison of OLS, RidgeCV, LassoCV, and ElasticNetCV on a high-dimensional
   sparse + collinear dataset.
4. Saving LearningCurveDisplay and ValidationCurveDisplay diagnostics.
"""

from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.linear_model import ElasticNetCV, LassoCV, LinearRegression, Ridge, RidgeCV
from sklearn.metrics import mean_squared_error, r2_score, root_mean_squared_error
from sklearn.model_selection import (
    LearningCurveDisplay,
    ValidationCurveDisplay,
    train_test_split,
)
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import PolynomialFeatures, StandardScaler


def monte_carlo_bias_variance(
    n_trials: int = 120, n_train: int = 45, random_state: int = 42
) -> pd.DataFrame:
    """Empirically estimates Bias², Variance, and Total MSE across Ridge alpha values."""
    rng = np.random.default_rng(random_state)
    x_eval = np.linspace(-1.0, 1.0, 100).reshape(-1, 1)
    f_true = np.sin(np.pi * x_eval[:, 0]) + 0.3 * x_eval[:, 0] ** 2
    noise_sigma = 0.35

    alphas = [1e-6, 1e-3, 1e-1, 1.0, 25.0]
    results = []

    for alpha in alphas:
        preds_matrix = np.zeros((n_trials, len(x_eval)))
        for t in range(n_trials):
            x_tr = rng.uniform(-1.0, 1.0, size=(n_train, 1))
            y_tr = (
                np.sin(np.pi * x_tr[:, 0])
                + 0.3 * x_tr[:, 0] ** 2
                + rng.normal(0.0, noise_sigma, size=n_train)
            )
            pipe = make_pipeline(
                PolynomialFeatures(degree=10, include_bias=False),
                StandardScaler(),
                Ridge(alpha=alpha),
            )
            pipe.fit(x_tr, y_tr)
            preds_matrix[t] = pipe.predict(x_eval)

        mean_pred = np.mean(preds_matrix, axis=0)
        bias_sq = float(np.mean((mean_pred - f_true) ** 2))
        variance = float(np.mean(np.var(preds_matrix, axis=0)))
        irr_noise = noise_sigma**2
        total_mse = bias_sq + variance + irr_noise
        results.append(
            {
                "Ridge Alpha (Degree=10)": alpha,
                "Bias^2": bias_sq,
                "Variance": variance,
                "Noise (sigma^2)": irr_noise,
                "Expected Total MSE": total_mse,
            }
        )

    return pd.DataFrame(results)


def generate_collinear_sparse_data(
    n_samples: int = 240, n_features: int = 60, random_state: int = 42
):
    """Generates a 60-feature dataset with 6 true correlated drivers and 54 noise features."""
    rng = np.random.default_rng(random_state)
    X = rng.normal(0.0, 1.0, size=(n_samples, n_features))

    # Create two collinear clusters among the first 6 informative features:
    # Cluster A: x0, x1, x2 (all driven by latent factor zA)
    # Cluster B: x3, x4, x5 (all driven by latent factor zB)
    z_a = rng.normal(0.0, 1.0, size=n_samples)
    z_b = rng.normal(0.0, 1.0, size=n_samples)
    for j in [0, 1, 2]:
        X[:, j] = z_a + rng.normal(0.0, 0.08, size=n_samples)
    for j in [3, 4, 5]:
        X[:, j] = z_b + rng.normal(0.0, 0.08, size=n_samples)

    true_w = np.zeros(n_features)
    true_w[[0, 1, 2]] = 4.0  # Combined effect of Cluster A = 12.0
    true_w[[3, 4, 5]] = -3.0  # Combined effect of Cluster B = -9.0

    y = 25.0 + X @ true_w + rng.normal(0.0, 2.0, size=n_samples)
    return X, y, true_w


def main() -> None:
    print("=" * 78)
    print("LESSON 03.2 DEMO: BIAS-VARIANCE DECOMPOSITION & REGULARIZED REGRESSION")
    print("=" * 78)

    # 1. Empirical Bias-Variance Trade-off Table
    df_bv = monte_carlo_bias_variance()
    print("\n[1] Monte Carlo Bias-Variance Decomposition (Degree-10 Polynomial + Ridge):")
    print(df_bv.to_string(index=False, float_format=lambda x: f"{x:8.4f}"))

    # 2. High-Dimensional Collinear + Sparse Benchmark
    X, y, true_w = generate_collinear_sparse_data()
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.35, random_state=42
    )

    s_diag = StandardScaler().fit_transform(X_train)
    cond_num = float(np.linalg.cond(s_diag.T @ s_diag))
    print(f"\n[2] Collinearity Conditioning Check (d={X.shape[1]} features, n_train={len(X_train)}):")
    print(f"    Condition Number kappa(X^T X) = {cond_num:,.1f} (Severe Collinearity!)")

    models = {
        "OLS (LinearRegression)": make_pipeline(StandardScaler(), LinearRegression()),
        "RidgeCV (L2 Shrinkage)": make_pipeline(
            StandardScaler(),
            RidgeCV(alphas=np.logspace(-2, 3, 50)),
        ),
        "LassoCV (L1 Sparse)": make_pipeline(
            StandardScaler(),
            LassoCV(alphas=np.logspace(-2, 1, 50), cv=5, max_iter=8000, random_state=42),
        ),
        "ElasticNetCV (L1 + L2)": make_pipeline(
            StandardScaler(),
            ElasticNetCV(
                l1_ratio=[0.1, 0.5, 0.7, 0.9, 0.95],
                alphas=np.logspace(-2, 1, 40),
                cv=5,
                max_iter=8000,
                random_state=42,
            ),
        ),
    }

    rows = []
    for name, pipe in models.items():
        pipe.fit(X_train, y_train)
        y_pred_tr = pipe.predict(X_train)
        y_pred_te = pipe.predict(X_test)
        est = pipe[-1]
        coef = est.coef_
        non_zero = int(np.sum(np.abs(coef) > 1e-4))
        active_signal_retained = int(np.sum(np.abs(coef[:6]) > 0.1))
        rows.append(
            {
                "Estimator": name,
                "Train RMSE": root_mean_squared_error(y_train, y_pred_tr),
                "Test RMSE": root_mean_squared_error(y_test, y_pred_te),
                "Test R^2": r2_score(y_test, y_pred_te),
                "||w||_2 Norm": float(np.linalg.norm(coef)),
                "Non-Zero Coefs (/60)": non_zero,
                "Signal Group (/6)": active_signal_retained,
            }
        )

    df_comp = pd.DataFrame(rows)
    print("\n[3] Regularization Tournament on 60 Features (6 Collinear Signal + 54 Pure Noise):")
    print(df_comp.to_string(index=False, float_format=lambda x: f"{x:8.3f}"))

    # 3. Generate LearningCurveDisplay and ValidationCurveDisplay plots
    out_dir = Path(__file__).resolve().parent
    fig, axes = plt.subplots(1, 2, figsize=(13, 5))

    ValidationCurveDisplay.from_estimator(
        make_pipeline(StandardScaler(), Ridge()),
        X_train,
        y_train,
        param_name="ridge__alpha",
        param_range=np.logspace(-3, 3, 15),
        cv=5,
        scoring="neg_root_mean_squared_error",
        negate_score=True,
        ax=axes[0],
    )
    axes[0].set_title("ValidationCurveDisplay: Ridge Alpha vs RMSE")
    axes[0].set_ylabel("Root Mean Squared Error (Lower is Better)")
    axes[0].grid(True, alpha=0.3)

    LearningCurveDisplay.from_estimator(
        models["ElasticNetCV (L1 + L2)"],
        X,
        y,
        cv=5,
        train_sizes=np.linspace(0.25, 1.0, 5),
        scoring="neg_root_mean_squared_error",
        negate_score=True,
        ax=axes[1],
    )
    axes[1].set_title("LearningCurveDisplay: ElasticNetCV Sample Efficiency")
    axes[1].set_ylabel("Root Mean Squared Error (Lower is Better)")
    axes[1].grid(True, alpha=0.3)

    plt.tight_layout()
    plot_path = out_dir / "regularization_curves_demo.png"
    plt.savefig(plot_path, dpi=120)
    plt.close(fig)
    print(f"\nSaved diagnostic curves to: {plot_path}")


if __name__ == "__main__":
    main()
