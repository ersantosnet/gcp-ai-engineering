"""Lesson 03.1 Demo: Loss Surfaces, Gradient Descent & Robust Regression.

Demonstrates:
1. Analytical gradients for L2 (MSE), L1 (MAE), Huber, and Pinball losses.
2. Custom Mini-Batch Gradient Descent (NumPy) vs Scikit-Learn estimators.
3. Robustness comparison of OLS, SGDRegressor, HuberRegressor, and QuantileRegressor
   under severe outlier contamination and heteroscedastic noise.
"""

from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.linear_model import (
    HuberRegressor,
    LinearRegression,
    QuantileRegressor,
    SGDRegressor,
)
from sklearn.metrics import mean_absolute_error, mean_pinball_loss, root_mean_squared_error
from sklearn.model_selection import train_test_split
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler


def numpy_huber_gd(
    X: np.ndarray,
    y: np.ndarray,
    epsilon: float = 1.35,
    lr: float = 0.05,
    epochs: int = 400,
    l2_alpha: float = 1e-3,
) -> tuple[np.ndarray, float, list[float]]:
    """Trains a linear regressor using full-batch Gradient Descent on Huber Loss."""
    n_samples, n_features = X.shape
    weights = np.zeros(n_features, dtype=np.float64)
    bias = float(np.median(y))
    loss_history: list[float] = []

    for _ in range(epochs):
        y_pred = X @ weights + bias
        residual = y - y_pred
        abs_res = np.abs(residual)

        # Huber loss value
        quad_mask = abs_res <= epsilon
        loss_vals = np.where(
            quad_mask,
            0.5 * residual**2,
            epsilon * (abs_res - 0.5 * epsilon),
        )
        total_loss = float(np.mean(loss_vals) + 0.5 * l2_alpha * np.sum(weights**2))
        loss_history.append(total_loss)

        # Analytical gradient dL/dy_pred = -residual (if |r|<=eps) else -eps*sign(r)
        dL_dpred = np.where(quad_mask, -residual, -epsilon * np.sign(residual))
        grad_w = (X.T @ dL_dpred) / n_samples + l2_alpha * weights
        grad_b = float(np.mean(dL_dpred))

        weights -= lr * grad_w
        bias -= lr * grad_b

    return weights, bias, loss_history


def generate_telemetry_data(n_samples: int = 800, random_state: int = 42):
    """Generates server latency data with 7% severe spike outliers on training set."""
    rng = np.random.default_rng(random_state)
    X = rng.uniform(0.5, 10.0, size=(n_samples, 3))
    # True underlying latency equation: 15.0 + 8.5*x0 - 3.2*x1 + 1.8*x2
    true_weights = np.array([8.5, -3.2, 1.8])
    true_intercept = 15.0

    # Heteroscedastic base noise (scales slightly with load x0)
    clean_noise = rng.normal(0.0, 1.2 + 0.25 * X[:, 0])
    y_clean = true_intercept + X @ true_weights + clean_noise

    X_train, X_test, y_train_clean, y_test_clean = train_test_split(
        X, y_clean, test_size=0.25, random_state=random_state
    )

    # Inject 7% extreme GC pause outliers into the training targets ONLY
    y_train_corrupted = y_train_clean.copy()
    n_outliers = int(0.07 * len(y_train_corrupted))
    outlier_idx = rng.choice(len(y_train_corrupted), size=n_outliers, replace=False)
    y_train_corrupted[outlier_idx] += rng.uniform(70.0, 140.0, size=n_outliers)

    return (
        X_train,
        X_test,
        y_train_corrupted,
        y_test_clean,
        true_weights,
        true_intercept,
    )


def main() -> None:
    print("=" * 78)
    print("LESSON 03.1 DEMO: LOSS SURFACES, GRADIENT DESCENT & ROBUST REGRESSION")
    print("=" * 78)

    (
        X_train,
        X_test,
        y_train_corrupted,
        y_test_clean,
        true_weights,
        true_intercept,
    ) = generate_telemetry_data()

    scaler = StandardScaler()
    X_train_scaled = scaler.fit_transform(X_train)
    X_test_scaled = scaler.transform(X_test)

    # 1. Custom NumPy Huber Gradient Descent
    w_gd, b_gd, loss_hist = numpy_huber_gd(
        X_train_scaled, y_train_corrupted, epsilon=1.35, lr=0.08, epochs=500
    )
    # Recover unscaled coefficients for direct comparison with true weights
    w_gd_unscaled = w_gd / scaler.scale_
    b_gd_unscaled = b_gd - float(np.sum(w_gd * scaler.mean_ / scaler.scale_))

    print("\n[1] Custom NumPy Huber Gradient Descent Convergence:")
    print(f"    Initial Huber Loss (Epoch 1)   : {loss_hist[0]:.4f}")
    print(f"    Final Huber Loss   (Epoch 500) : {loss_hist[-1]:.4f}")

    # 2. Fit Scikit-Learn Regressors on Outlier-Contaminated Training Data
    models = {
        "OLS (LinearRegression - L2)": make_pipeline(
            StandardScaler(), LinearRegression()
        ),
        "SGDRegressor (Huber Loss)": make_pipeline(
            StandardScaler(),
            SGDRegressor(
                loss="huber", epsilon=1.35, max_iter=2000, tol=1e-4, random_state=42
            ),
        ),
        "HuberRegressor (L-BFGS)": make_pipeline(
            StandardScaler(), HuberRegressor(epsilon=1.35, max_iter=500)
        ),
        "QuantileRegressor (P50 / L1)": make_pipeline(
            StandardScaler(),
            QuantileRegressor(quantile=0.50, alpha=0.002, solver="highs"),
        ),
    }

    rows = []
    # Evaluate Custom NumPy GD first
    y_pred_gd = X_test_scaled @ w_gd + b_gd
    rows.append(
        {
            "Model": "Custom NumPy Huber GD",
            "Clean Test MAE": mean_absolute_error(y_test_clean, y_pred_gd),
            "Clean Test RMSE": root_mean_squared_error(y_test_clean, y_pred_gd),
            "w0 (True=8.50)": w_gd_unscaled[0],
            "w1 (True=-3.20)": w_gd_unscaled[1],
            "Intercept (True=15.0)": b_gd_unscaled,
        }
    )

    for name, pipe in models.items():
        pipe.fit(X_train, y_train_corrupted)
        y_pred = pipe.predict(X_test)
        s = pipe.named_steps["standardscaler"]
        est = pipe[-1]
        w_unscaled = est.coef_ / s.scale_
        b_unscaled = float(np.asarray(est.intercept_).item()) - float(
            np.sum(est.coef_ * s.mean_ / s.scale_)
        )
        rows.append(
            {
                "Model": name,
                "Clean Test MAE": mean_absolute_error(y_test_clean, y_pred),
                "Clean Test RMSE": root_mean_squared_error(y_test_clean, y_pred),
                "w0 (True=8.50)": w_unscaled[0],
                "w1 (True=-3.20)": w_unscaled[1],
                "Intercept (True=15.0)": b_unscaled,
            }
        )

    df_results = pd.DataFrame(rows)
    print("\n[2] Robustness Benchmark (Trained with 7% Spike Outliers -> Evaluated on Clean Test):")
    print(df_results.to_string(index=False, float_format=lambda x: f"{x:8.3f}"))

    # 3. Quantile Regression for Non-Parametric Prediction Intervals (P10, P50, P90)
    print("\n[3] Pinball Loss & Conditional Quantile Intervals (P10, P50, P90):")
    quantiles = [0.10, 0.50, 0.90]
    q_preds = {}
    for q in quantiles:
        q_pipe = make_pipeline(
            StandardScaler(),
            QuantileRegressor(quantile=q, alpha=0.002, solver="highs"),
        )
        q_pipe.fit(X_train, y_train_corrupted)
        q_preds[q] = q_pipe.predict(X_test)
        pb_loss = mean_pinball_loss(y_test_clean, q_preds[q], alpha=q)
        empirical_cov = float(np.mean(y_test_clean <= q_preds[q]))
        print(
            f"    Quantile tau={q:.2f} | Test Pinball Loss: {pb_loss:.4f} | "
            f"Empirical P(Y <= Q_tau): {empirical_cov:.1%} (Target: {q:.0%})"
        )

    interval_coverage = float(
        np.mean((y_test_clean >= q_preds[0.10]) & (y_test_clean <= q_preds[0.90]))
    )
    print(f"    --> 80% Prediction Interval [P10, P90] Clean Test Coverage: {interval_coverage:.1%}")

    # 4. Save diagnostic plot
    out_dir = Path(__file__).resolve().parent
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.5))

    r_grid = np.linspace(-4.0, 4.0, 400)
    axes[0].plot(r_grid, 0.5 * r_grid**2, label="L2 (MSE)", lw=2)
    axes[0].plot(r_grid, np.abs(r_grid), label="L1 (MAE)", lw=2)
    huber_curve = np.where(
        np.abs(r_grid) <= 1.35,
        0.5 * r_grid**2,
        1.35 * (np.abs(r_grid) - 0.5 * 1.35),
    )
    axes[0].plot(r_grid, huber_curve, label="Huber (eps=1.35)", lw=2, linestyle="--")
    pinball_90 = np.maximum(0.9 * r_grid, -0.1 * r_grid)
    axes[0].plot(r_grid, pinball_90, label="Pinball (tau=0.90)", lw=2, linestyle=":")
    axes[0].set_title("Regression Loss Geometries L(r)")
    axes[0].set_xlabel("Residual r = y - y_hat")
    axes[0].set_ylabel("Loss Value")
    axes[0].legend()
    axes[0].grid(True, alpha=0.3)

    axes[1].plot(loss_hist, color="teal", lw=2)
    axes[1].set_title("Custom NumPy Huber Gradient Descent Convergence")
    axes[1].set_xlabel("Epoch")
    axes[1].set_ylabel("Mean Huber Loss")
    axes[1].grid(True, alpha=0.3)

    plt.tight_layout()
    plot_path = out_dir / "loss_surfaces_demo.png"
    plt.savefig(plot_path, dpi=120)
    plt.close(fig)
    print(f"\nSaved diagnostic visualization to: {plot_path}")


if __name__ == "__main__":
    main()
