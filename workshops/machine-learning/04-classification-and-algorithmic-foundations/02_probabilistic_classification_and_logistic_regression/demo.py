"""Lesson 04.2 Demo: Probabilistic Classification, Odds Ratios & Multiclass Softmax.

Demonstrates:
1. Binary Logistic Regression from scratch (Sigmoid + Cross-Entropy gradient) vs Scikit-Learn.
2. Extracting interpretable Log-Odds coefficients and Multiplicative Odds Ratios (exp(beta_j)).
3. Sparse feature selection via L1-regularized LogisticRegression (solver='saga', l1_ratio=1.0).
4. Comparing Coupled Multinomial Softmax vs `OneVsRestClassifier` on a 4-class problem.
"""

from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.datasets import make_classification
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, brier_score_loss, log_loss, roc_auc_score
from sklearn.model_selection import train_test_split
from sklearn.multiclass import OneVsRestClassifier
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler


def demo_odds_ratios_and_l1_sparsity(rng: np.random.Generator) -> None:
    """Simulates credit default probability with 4 true risk drivers and 26 noise features."""
    n_samples, n_features = 1200, 30
    X = rng.normal(0.0, 1.0, size=(n_samples, n_features))
    feature_names = [
        "debt_to_income_sd",
        "delinquencies_2yr_sd",
        "credit_score_sd",
        "cash_reserves_sd",
    ] + [f"noise_feat_{i:02d}" for i in range(26)]

    # True log-odds equation: -1.1 + 1.15*DTI + 0.85*Delinq - 1.05*CreditScore - 0.65*CashReserves
    true_w = np.zeros(n_features)
    true_w[:4] = [1.15, 0.85, -1.05, -0.65]
    true_b = -1.10

    logits = true_b + X @ true_w
    probs = 1.0 / (1.0 + np.exp(-logits))
    y = rng.binomial(1, probs)

    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.3, stratify=y, random_state=42
    )

    l2_pipe = make_pipeline(
        StandardScaler(),
        LogisticRegression(C=1.0, l1_ratio=0.0, solver="lbfgs", max_iter=1000, random_state=42),
    ).fit(X_train, y_train)

    l2_cholesky_pipe = make_pipeline(
        StandardScaler(),
        LogisticRegression(C=1.0, l1_ratio=0.0, solver="newton-cholesky", max_iter=1000, random_state=42),
    ).fit(X_train, y_train)

    l1_pipe = make_pipeline(
        StandardScaler(),
        LogisticRegression(C=0.15, l1_ratio=1.0, solver="saga", max_iter=2000, random_state=42),
    ).fit(X_train, y_train)

    enet_pipe = make_pipeline(
        StandardScaler(),
        LogisticRegression(C=0.20, l1_ratio=0.5, solver="saga", max_iter=2000, random_state=42),
    ).fit(X_train, y_train)

    w_l2 = l2_pipe[-1].coef_.ravel()
    w_chol = l2_cholesky_pipe[-1].coef_.ravel()
    w_l1 = l1_pipe[-1].coef_.ravel()
    w_enet = enet_pipe[-1].coef_.ravel()

    df_or = pd.DataFrame(
        {
            "Feature": feature_names[:6],
            "True Beta": true_w[:6],
            "True Odds Ratio (e^beta)": np.exp(true_w[:6]),
            "L1 Learned Beta": w_l1[:6],
            "L1 Odds Ratio (e^w)": np.exp(w_l1[:6]),
        }
    )
    print("\n[1] Log-Odds & Multiplicative Odds Ratio Interpretation (Top 4 Drivers + 2 Noise):")
    print(df_or.to_string(index=False, float_format=lambda v: f"{v:8.3f}"))

    rows_reg = []
    for label, pipe, w_vec in [
        ("L2 Logistic (l1_ratio=0.0, lbfgs)", l2_pipe, w_l2),
        ("L2 Logistic (l1_ratio=0.0, newton-cholesky)", l2_cholesky_pipe, w_chol),
        ("ElasticNet Logistic (l1_ratio=0.5, saga)", enet_pipe, w_enet),
        ("L1 Sparse Logistic (l1_ratio=1.0, saga)", l1_pipe, w_l1),
    ]:
        p_te = pipe.predict_proba(X_test)[:, 1]
        rows_reg.append(
            {
                "Model (Scikit-Learn 1.8+ Unified l1_ratio API)": label,
                "Test ROC-AUC": roc_auc_score(y_test, p_te),
                "Test Log-Loss": log_loss(y_test, p_te),
                "Test Brier Score": brier_score_loss(y_test, p_te),
                "Active Features (/30)": int(np.sum(np.abs(w_vec) > 1e-4)),
                "Noise Pruned (/26)": int(np.sum(np.abs(w_vec[4:]) <= 1e-4)),
            }
        )

    print("\n[2] Scikit-Learn 1.8+ Unified l1_ratio & newton-cholesky Solver Benchmark:")
    print(pd.DataFrame(rows_reg).to_string(index=False, float_format=lambda v: f"{v:8.4f}"))


def demo_multinomial_vs_ovr() -> None:
    """Compares coupled Multinomial Softmax against OneVsRestClassifier on 4 classes."""
    X_mc, y_mc = make_classification(
        n_samples=1500,
        n_features=16,
        n_informative=10,
        n_redundant=2,
        n_classes=4,
        n_clusters_per_class=1,
        class_sep=1.25,
        random_state=42,
    )
    X_tr, X_te, y_tr, y_te = train_test_split(
        X_mc, y_mc, test_size=0.3, stratify=y_mc, random_state=42
    )

    softmax_pipe = make_pipeline(
        StandardScaler(),
        LogisticRegression(C=1.0, solver="lbfgs", max_iter=1000, random_state=42),
    ).fit(X_tr, y_tr)

    ovr_pipe = make_pipeline(
        StandardScaler(),
        OneVsRestClassifier(LogisticRegression(C=1.0, solver="lbfgs", max_iter=1000)),
    ).fit(X_tr, y_tr)

    rows_mc = []
    for name, model in [
        ("Multinomial Softmax (Coupled Cross-Entropy)", softmax_pipe),
        ("OneVsRestClassifier (4 Independent Sigmoids)", ovr_pipe),
    ]:
        proba = model.predict_proba(X_te)
        preds = model.predict(X_te)
        rows_mc.append(
            {
                "Multiclass Strategy (K=4)": name,
                "Test Accuracy": accuracy_score(y_te, preds),
                "Multiclass Log-Loss": log_loss(y_te, proba),
                "Macro ROC-AUC (OvR)": roc_auc_score(y_te, proba, multi_class="ovr"),
            }
        )

    print("\n[3] Multiclass Comparison: Coupled Softmax vs One-Vs-Rest (K=4 Classes):")
    print(pd.DataFrame(rows_mc).to_string(index=False, float_format=lambda v: f"{v:8.4f}"))


def main() -> None:
    print("=" * 84)
    print("LESSON 04.2 DEMO: PROBABILISTIC CLASSIFICATION, ODDS RATIOS & MULTICLASS SOFTMAX")
    print("=" * 84)

    rng = np.random.default_rng(42)
    demo_odds_ratios_and_l1_sparsity(rng)
    demo_multinomial_vs_ovr()

    # Save sigmoid & log-loss curves
    out_dir = Path(__file__).resolve().parent
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.3))
    z = np.linspace(-6, 6, 300)
    sig = 1.0 / (1.0 + np.exp(-z))
    axes[0].plot(z, sig, lw=2.5, color="navy", label=r"$\sigma(z) = 1 / (1 + e^{-z})$")
    axes[0].axhline(0.5, color="gray", linestyle="--", alpha=0.6)
    axes[0].axvline(0.0, color="gray", linestyle="--", alpha=0.6)
    axes[0].set_title("Logistic Sigmoid Mapping (Log-Odds z -> Probability)")
    axes[0].set_xlabel("Linear Logit z = w^T x + b")
    axes[0].set_ylabel("Posterior Probability P(Y=1 | x)")
    axes[0].legend()
    axes[0].grid(True, alpha=0.3)

    p_grid = np.linspace(0.01, 0.99, 300)
    axes[1].plot(p_grid, -np.log(p_grid), lw=2.2, color="teal", label="If y = 1: -ln(p)")
    axes[1].plot(
        p_grid, -np.log(1.0 - p_grid), lw=2.2, color="crimson", label="If y = 0: -ln(1 - p)"
    )
    axes[1].set_title("Binary Cross-Entropy (Log-Loss) Penalty")
    axes[1].set_xlabel("Predicted Probability p = P(Y=1 | x)")
    axes[1].set_ylabel("Cross-Entropy Loss")
    axes[1].legend()
    axes[1].grid(True, alpha=0.3)

    plt.tight_layout()
    plot_path = out_dir / "logistic_sigmoid_logloss_demo.png"
    plt.savefig(plot_path, dpi=120)
    plt.close(fig)
    print(f"\nSaved Sigmoid and Cross-Entropy visual diagram to: {plot_path}")


if __name__ == "__main__":
    main()
