"""Lesson 03.3 Demo: Generalized Linear Models (GLMs) & Target Transformations.

Demonstrates:
1. Count modeling with `PoissonRegressor` vs OLS (preventing impossible negative count predictions).
2. Strictly positive right-skewed cloud spend modeling with `GammaRegressor` vs
   `TransformedTargetRegressor` (quantifying Jensen's Inequality under-prediction bias).
3. Zero-inflated compound customer revenue (65% zeros + skewed spend) with `TweedieRegressor(power=1.5)`.
"""

from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.compose import TransformedTargetRegressor
from sklearn.linear_model import (
    GammaRegressor,
    LinearRegression,
    PoissonRegressor,
    QuantileRegressor,
    Ridge,
    TweedieRegressor,
)
from sklearn.metrics import (
    d2_pinball_score,
    d2_tweedie_score,
    mean_absolute_error,
    mean_gamma_deviance,
    mean_poisson_deviance,
    mean_tweedie_deviance,
)
from sklearn.model_selection import train_test_split
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler


def demo_poisson_counts(rng: np.random.Generator) -> None:
    """Compares OLS vs PoissonRegressor on incident count data."""
    n = 1000
    X = rng.normal(0.0, 1.0, size=(n, 3))
    eta = 0.4 + 0.85 * X[:, 0] - 0.55 * X[:, 1] + 0.30 * X[:, 2]
    lam = np.exp(eta)
    y_counts = rng.poisson(lam)

    X_train, X_test, y_train, y_test = train_test_split(
        X, y_counts, test_size=0.3, random_state=42
    )

    ols = make_pipeline(StandardScaler(), LinearRegression()).fit(X_train, y_train)
    pois = make_pipeline(StandardScaler(), PoissonRegressor(alpha=0.05)).fit(
        X_train, y_train
    )

    pred_ols = ols.predict(X_test)
    pred_pois = pois.predict(X_test)
    n_neg_ols = int(np.sum(pred_ols <= 0.0))

    # Clip OLS predictions to 1e-6 solely so Poisson deviance can be computed
    dev_ols = mean_poisson_deviance(y_test, np.clip(pred_ols, 1e-4, None))
    dev_pois = mean_poisson_deviance(y_test, pred_pois)
    d2_pois = d2_tweedie_score(y_test, pred_pois, power=1)

    print("\n[1] Count Regression (`PoissonRegressor` vs `OLS`):")
    print(f"    OLS Negative Count Predictions on Test Set : {n_neg_ols}/{len(y_test)} ({n_neg_ols/len(y_test):.1%})")
    print(f"    PoissonRegressor Negative Predictions      : 0/{len(y_test)} (0.0%)")
    print(f"    OLS Test Mean Poisson Deviance (clipped)   : {dev_ols:.4f}")
    print(f"    PoissonRegressor Test Mean Poisson Deviance: {dev_pois:.4f} (D2 Tweedie Score p=1: {d2_pois:.4f})")


def demo_gamma_and_jensens_inequality(rng: np.random.Generator) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Compares OLS, TransformedTargetRegressor(log), and GammaRegressor on positive skewed spend."""
    n = 1200
    X = rng.normal(0.0, 1.0, size=(n, 4))
    true_mu = np.exp(4.2 + 0.7 * X[:, 0] - 0.5 * X[:, 1] + 0.35 * X[:, 2] + 0.2 * X[:, 3])
    # Gamma distribution with shape k=2.0, scale theta = mu / k -> Var(Y) = mu^2 / 2
    shape_k = 2.0
    y_spend = rng.gamma(shape=shape_k, scale=true_mu / shape_k)

    X_train, X_test, y_train, y_test = train_test_split(
        X, y_spend, test_size=0.3, random_state=42
    )

    ols = make_pipeline(StandardScaler(), Ridge(alpha=1.0)).fit(X_train, y_train)
    ttr_log = TransformedTargetRegressor(
        regressor=make_pipeline(StandardScaler(), Ridge(alpha=1.0)),
        func=np.log,
        inverse_func=np.exp,
    ).fit(X_train, y_train)
    gamma_glm = make_pipeline(StandardScaler(), GammaRegressor(alpha=0.02, max_iter=500)).fit(
        X_train, y_train
    )

    actual_total = float(np.sum(y_test))
    rows = []
    for name, model in [
        ("Linear Ridge (OLS L2)", ols),
        ("TransformedTargetRegressor (log/exp)", ttr_log),
        ("GammaRegressor (Log-Link GLM)", gamma_glm),
    ]:
        preds = model.predict(X_test)
        preds_pos = np.clip(preds, 1e-3, None)
        pred_total = float(np.sum(preds))
        rows.append(
            {
                "Estimator": name,
                "Test MAE ($)": mean_absolute_error(y_test, preds),
                "Gamma Deviance": mean_gamma_deviance(y_test, preds_pos),
                "D2 Tweedie (p=2)": d2_tweedie_score(y_test, preds_pos, power=2),
                "Predicted Total ($)": pred_total,
                "Sum Bias vs Actual (%)": 100.0 * (pred_total - actual_total) / actual_total,
            }
        )

    print(f"\n[2] Skewed Positive Spend (`GammaRegressor` vs `TransformedTargetRegressor` | Actual Test Sum = ${actual_total:,.0f}):")
    print(pd.DataFrame(rows).to_string(index=False, float_format=lambda v: f"{v:10.3f}"))
    return y_test, ttr_log.predict(X_test), gamma_glm.predict(X_test)


def demo_tweedie_zero_inflated(rng: np.random.Generator) -> None:
    """Models zero-inflated compound Poisson-Gamma customer LTV with TweedieRegressor & QuantileRegressor."""
    n = 1500
    X = rng.normal(0.0, 1.0, size=(n, 3))
    # Compound Poisson-Gamma: N_events ~ Poisson(lambda), each event ~ Gamma(shape, scale)
    lam = np.exp(-0.5 + 0.65 * X[:, 0] - 0.45 * X[:, 1])
    n_events = rng.poisson(lam)
    mean_severity = np.exp(3.8 + 0.50 * X[:, 0] + 0.40 * X[:, 2])
    y_ltv = np.zeros(n)
    for i in range(n):
        if n_events[i] > 0:
            y_ltv[i] = float(
                np.sum(rng.gamma(shape=2.5, scale=mean_severity[i] / 2.5, size=n_events[i]))
            )

    X_train, X_test, y_train, y_test = train_test_split(
        X, y_ltv, test_size=0.3, random_state=42
    )
    zero_frac = float(np.mean(y_test == 0.0))

    ols = make_pipeline(StandardScaler(), Ridge(alpha=1.0)).fit(X_train, y_train)
    tweedie = make_pipeline(
        StandardScaler(), TweedieRegressor(power=1.5, link="log", alpha=0.05, max_iter=500)
    ).fit(X_train, y_train)

    p_ols = np.clip(ols.predict(X_test), 1e-3, None)
    p_tw = tweedie.predict(X_test)

    dev_ols = mean_tweedie_deviance(y_test, p_ols, power=1.5)
    dev_tw = mean_tweedie_deviance(y_test, p_tw, power=1.5)
    d2_tw = d2_tweedie_score(y_test, p_tw, power=1.5)
    actual_sum = float(np.sum(y_test))
    tw_sum = float(np.sum(p_tw))

    print(f"\n[3] Zero-Inflated Customer LTV (`TweedieRegressor(power=1.5)` | Exact Zeros = {zero_frac:.1%}):")
    print(f"    OLS Test Tweedie Deviance (p=1.5)     : {dev_ols:.4f}")
    print(f"    TweedieRegressor Test Deviance (p=1.5): {dev_tw:.4f} (D2 Tweedie Score: {d2_tw:.4f})")
    print(f"    Actual Test Portfolio LTV Sum         : ${actual_sum:,.1f}")
    print(f"    TweedieRegressor Predicted LTV Sum    : ${tw_sum:,.1f} (Bias: {100*(tw_sum-actual_sum)/actual_sum:+.2f}%)")

    # 4. NotebookLM P4 Grounding — QuantileRegressor & d2_pinball_score
    qr_90 = make_pipeline(StandardScaler(), QuantileRegressor(quantile=0.90, alpha=0.02)).fit(X_train, y_train)
    p_q90 = qr_90.predict(X_test)
    d2_q90 = d2_pinball_score(y_test, p_q90, alpha=0.90)
    print(f"    QuantileRegressor (tau=0.90) Test D2 Pinball Score: {d2_q90:.4f}")


def main() -> None:
    print("=" * 82)
    print("LESSON 03.3 DEMO: GENERALIZED LINEAR MODELS (GLMs) & NON-NORMAL TARGETS")
    print("=" * 82)

    rng = np.random.default_rng(42)
    demo_poisson_counts(rng)
    y_test, pred_ttr, pred_gamma = demo_gamma_and_jensens_inequality(rng)
    demo_tweedie_zero_inflated(rng)

    out_dir = Path(__file__).resolve().parent
    fig, ax = plt.subplots(figsize=(8, 4.5))
    ax.hist(y_test, bins=40, alpha=0.45, label="Actual Spend Y (Right-Skewed Gamma)", density=True)
    ax.hist(pred_ttr, bins=40, alpha=0.55, label="TransformedTarget (log/exp - Underpredicts Mean)", density=True)
    ax.hist(pred_gamma, bins=40, alpha=0.55, label="GammaRegressor (Unbiased Log-Link GLM)", density=True)
    ax.set_xlim(0, np.percentile(y_test, 97))
    ax.set_title("GammaRegressor vs TransformedTargetRegressor Distribution")
    ax.set_xlabel("Cloud Spend ($)")
    ax.set_ylabel("Density")
    ax.legend()
    ax.grid(True, alpha=0.3)

    plt.tight_layout()
    plot_path = out_dir / "glm_target_distributions_demo.png"
    plt.savefig(plot_path, dpi=120)
    plt.close(fig)
    print(f"\nSaved diagnostic distribution plot to: {plot_path}")


if __name__ == "__main__":
    main()
