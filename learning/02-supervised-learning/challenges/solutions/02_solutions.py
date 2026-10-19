"""Solutions to the two challenges of Folder 02 · Notebook 02 (linear and logistic regression from scratch).

Run from `learning/`:

    uv run python 02-supervised-learning/challenges/solutions/02_solutions.py

Challenge 1 — elastic-net coordinate descent with parity against `ElasticNet`.
Challenge 2 — Newton/IRLS logistic regression: machine precision within a dozen iterations (quadratic convergence),
parity with `LogisticRegression(C=1.0)`.
"""

import learnkit  # noqa: I001  (import learnkit first: it points every cache at learning/.cache)

import numpy as np
from sklearn.datasets import fetch_california_housing, load_breast_cancer
from sklearn.linear_model import ElasticNet, Lasso, LogisticRegression
from sklearn.metrics import log_loss
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler


def add_intercept(X: np.ndarray) -> np.ndarray:
    """Prepend a column of ones: A = [1, X]."""
    return np.hstack([np.ones((len(X), 1)), X])


def soft_threshold(rho: float, gamma: float) -> float:
    """argmin_w ½(w − ρ)² + γ|w|."""
    return float(np.sign(rho) * max(abs(rho) - gamma, 0.0))


def elastic_net_cd(X: np.ndarray, y: np.ndarray, alpha: float, l1_ratio: float, max_sweeps: int = 100_000,
                   tol: float = 1e-12) -> tuple[float, np.ndarray, int]:
    """Coordinate descent for (1/2n)‖y − b − Xw‖² + α·ρ‖w‖₁ + ½·α·(1 − ρ)‖w‖²; returns (b, w, sweeps).

    One-coordinate solution: w_j = S(x_jᵀ r₋ⱼ / n, α·ρ) / (‖x_j‖²/n + α·(1 − ρ)) — the L2 part only adds
    curvature to the denominator, the L1 part still snaps small coefficients to exactly 0.
    """
    n, d = X.shape
    x_mean, y_mean = X.mean(axis=0), y.mean()
    Xc, r = X - x_mean, y - y_mean
    z = (Xc**2).sum(axis=0) / n + alpha * (1.0 - l1_ratio)
    w, sweeps = np.zeros(d), 0
    while sweeps < max_sweeps:
        sweeps += 1
        w_old = w.copy()
        for j in range(d):
            r += Xc[:, j] * w[j]
            w[j] = soft_threshold(Xc[:, j] @ r / n, alpha * l1_ratio) / z[j]
            r -= Xc[:, j] * w[j]
        if np.max(np.abs(w - w_old)) < tol:
            break
    return y_mean - x_mean @ w, w, sweeps


def logistic_newton(A: np.ndarray, y: np.ndarray, lam: float, max_iter: int = 50,
                    tol: float = 1e-10) -> tuple[np.ndarray, list[float]]:
    """Newton/IRLS for mean log-loss + (λ/2)‖w‖² (intercept unpenalized); returns θ and the step sizes."""
    n, d = A.shape
    P = lam * np.eye(d)
    P[0, 0] = 0.0
    theta, steps = np.zeros(d), []
    for _ in range(max_iter):
        p = 0.5 * (1.0 + np.tanh(0.5 * (A @ theta)))  # sigmoid
        grad = A.T @ (p - y) / n + P @ theta
        hess = (A * (p * (1.0 - p))[:, None]).T @ A / n + P  # Aᵀ diag(p(1 − p)) A / n + λ·diag(0, 1, …, 1)
        step = np.linalg.solve(hess, grad)
        theta -= step
        steps.append(float(np.max(np.abs(step))))
        if steps[-1] < tol:
            break
    return theta, steps


def challenge_1() -> None:
    """Elastic net by coordinate descent on standardized California Housing vs scikit-learn's ElasticNet."""
    housing = fetch_california_housing()
    X_tr, _, y_tr, _ = train_test_split(housing.data, housing.target, test_size=0.2, random_state=42)
    Xs = StandardScaler().fit_transform(X_tr)
    n, alpha = len(y_tr), 0.1
    for l1_ratio in (0.2, 0.5, 0.8):
        b, w, sweeps = elastic_net_cd(Xs, y_tr, alpha, l1_ratio)
        ref = ElasticNet(alpha=alpha, l1_ratio=l1_ratio, tol=1e-10, max_iter=100_000).fit(Xs, y_tr)
        learnkit.assert_close(w, ref.coef_, rtol=0, atol=1e-4, name=f"l1_ratio={l1_ratio}: coefficients vs ElasticNet")
        learnkit.assert_close(b, ref.intercept_, rtol=0, atol=1e-4, name=f"l1_ratio={l1_ratio}: intercept vs ElasticNet")
        learnkit.assert_equal(w == 0, ref.coef_ == 0, name=f"l1_ratio={l1_ratio}: zero pattern ({np.sum(w == 0)} of 8 exactly 0, {sweeps} sweeps)")

    # The two ends of the family: l1_ratio = 1 is the lasso, l1_ratio = 0 is ridge with α_ridge = n·α.
    _, w_l1, _ = elastic_net_cd(Xs, y_tr, alpha, 1.0)
    learnkit.assert_close(w_l1, Lasso(alpha=alpha, tol=1e-10, max_iter=100_000).fit(Xs, y_tr).coef_, rtol=0, atol=1e-6,
                          name="l1_ratio = 1 is the lasso")
    _, w_l2, _ = elastic_net_cd(Xs, y_tr, alpha, 0.0)
    Ac = Xs - Xs.mean(axis=0)
    w_ridge = np.linalg.solve(Ac.T @ Ac + n * alpha * np.eye(Xs.shape[1]), Ac.T @ (y_tr - y_tr.mean()))
    learnkit.assert_close(w_l2, w_ridge, rtol=0, atol=1e-6, name="l1_ratio = 0 is ridge with α_ridge = n·α")


def challenge_2() -> None:
    """Newton/IRLS logistic regression on the notebook's breast-cancer split vs LogisticRegression(C=1)."""
    X, y = load_breast_cancer(return_X_y=True)
    X_tr, X_te, y_tr, y_te = train_test_split(X, y, test_size=0.2, random_state=42, stratify=y)
    scaler = StandardScaler().fit(X_tr)
    A_tr, A_te = add_intercept(scaler.transform(X_tr)), add_intercept(scaler.transform(X_te))
    C = 1.0
    theta, steps = logistic_newton(A_tr, y_tr, lam=1.0 / (C * len(y_tr)))  # λ = 1/(C·n)
    print("   Newton step sizes:", " ".join(f"{s:.1e}" for s in steps))
    learnkit.check(len(steps) <= 12, f"Newton reached a step below 1e-10 after {len(steps)} iterations "
                   "(the notebook's gradient descent ran 5 000 and was still 9.5e-3 away)")
    learnkit.check(all(s1 <= 10 * s0**2 for s0, s1 in zip(steps[-4:-1], steps[-3:], strict=True)),
                   "quadratic convergence: each of the last three steps is at most 10 × the square of the previous one")

    ref = LogisticRegression(C=C, tol=1e-10, max_iter=10_000).fit(A_tr[:, 1:], y_tr)
    for split, A_, y_ in (("train", A_tr, y_tr), ("test", A_te, y_te)):
        ours = log_loss(y_, 0.5 * (1.0 + np.tanh(0.5 * (A_ @ theta))))
        learnkit.assert_close(ours, log_loss(y_, ref.predict_proba(A_[:, 1:])[:, 1]), rtol=0, atol=1e-6,
                              name=f"{split} log-loss vs LogisticRegression(C=1)")
    learnkit.assert_close(theta, np.r_[ref.intercept_, ref.coef_[0]], rtol=0, atol=1e-4, name="coefficients and intercept")


if __name__ == "__main__":
    learnkit.setup()
    challenge_1()
    challenge_2()
    print("✅ Notebook 02 challenge solutions passed")
