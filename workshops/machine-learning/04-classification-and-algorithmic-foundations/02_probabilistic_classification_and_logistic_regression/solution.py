"""Lesson 04.2 Reference Solution: Probabilistic Logistic Regression, Odds Ratios & Softmax."""

import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import log_loss, roc_auc_score
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline, make_pipeline
from sklearn.preprocessing import StandardScaler


def stable_softmax(logits: np.ndarray) -> np.ndarray:
    """Computes row-wise Softmax probabilities P(Y=k | x) for a 2D array `logits` of shape (N, K)."""
    shifted = logits - np.max(logits, axis=1, keepdims=True)
    exp_vals = np.exp(shifted)
    return exp_vals / np.sum(exp_vals, axis=1, keepdims=True)


def fit_sparse_l1_logistic(
    X_train: np.ndarray, y_train: np.ndarray, C: float = 0.15
) -> tuple[Pipeline, np.ndarray]:
    """Fits a StandardScaler + L1 LogisticRegression pipeline and returns `(pipe, odds_ratios)`."""
    pipe = make_pipeline(
        StandardScaler(),
        LogisticRegression(
            C=C, l1_ratio=1.0, solver="saga", max_iter=2000, random_state=42
        ),
    )
    pipe.fit(X_train, y_train)
    odds_ratios = np.exp(pipe[-1].coef_.ravel())
    return pipe, odds_ratios


def run_verification() -> None:
    # Test 1: Numerically stable softmax check (including extreme +1000 logits)
    extreme_logits = np.array([[1000.0, 1000.0, 1000.0], [2.0, 1.0, 0.1]])
    probs = stable_softmax(extreme_logits)
    assert probs.shape == (2, 3), f"Expected shape (2, 3), got {probs.shape}"
    assert np.allclose(probs[0], [1 / 3, 1 / 3, 1 / 3], atol=1e-6), (
        "Failed numerical stability check on logits=[1000, 1000, 1000]!"
    )
    assert np.allclose(np.sum(probs, axis=1), [1.0, 1.0], atol=1e-6), (
        "Row probabilities must sum to 1.0"
    )
    print("[PASS] Test 1: Numerically stable Softmax verified on extreme logits.")

    # Test 2: Sparse L1 Logistic Regression & Odds Ratios
    rng = np.random.default_rng(55)
    n_samples, n_features = 900, 25
    X = rng.normal(size=(n_samples, n_features))
    true_w = np.zeros(n_features)
    true_w[:3] = [1.3, -1.1, 0.8]
    y = rng.binomial(1, 1.0 / (1.0 + np.exp(-(-0.5 + X @ true_w))))

    X_tr, X_te, y_tr, y_te = train_test_split(
        X, y, test_size=0.3, stratify=y, random_state=42
    )
    pipe, odds_ratios = fit_sparse_l1_logistic(X_tr, y_tr, C=0.10)
    auc = roc_auc_score(y_te, pipe.predict_proba(X_te)[:, 1])
    coef = pipe[-1].coef_.ravel()
    n_zero_noise = int(np.sum(np.abs(coef[3:]) < 1e-4))

    assert auc > 0.82, f"Expected Test ROC-AUC > 0.82, got {auc:.4f}"
    assert odds_ratios[0] > 2.0, f"Feature 0 (w=1.3) should have Odds Ratio > 2.0, got {odds_ratios[0]:.2f}"
    assert odds_ratios[1] < 0.55, f"Feature 1 (w=-1.1) should have Odds Ratio < 0.55, got {odds_ratios[1]:.2f}"
    assert n_zero_noise >= 14, (
        f"L1 LogisticRegression should zero out >=14 of 22 noise features, zeroed {n_zero_noise}"
    )
    print(
        f"[PASS] Test 2: Sparse L1 Logistic ROC-AUC = {auc:.4f}, Odds Ratios = {np.round(odds_ratios[:3], 2)}, "
        f"pruned {n_zero_noise}/22 noise features."
    )
    print("\nAll Lesson 04.2 solution assertions passed successfully!")


if __name__ == "__main__":
    run_verification()
