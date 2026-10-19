"""Solutions to the challenges of 02_calculus_for_learning.ipynb.

Run from learning/:
    uv run --offline python 00-math-for-ai/challenges/solutions/02_solutions.py

Covers:
- Challenge 1: Directional derivative D_v f(x) and verification that D_v f(x) == grad(f) . v.
- Challenge 2: Numerical Jacobian calculator for vector-valued functions F: R^n -> R^m.
- Challenge 3: Production relative error gradient check function.
"""

from __future__ import annotations

from collections.abc import Callable

import learnkit  # noqa: I001
import numpy as np

rng = learnkit.setup(42)


# ============================================================================================
# Challenge 1: Directional Derivative & Gradient Dot Product
# ============================================================================================
def directional_derivative(
    f: Callable[[np.ndarray], float],
    x: np.ndarray,
    v: np.ndarray,
    h: float = 1e-6,
) -> float:
    """Compute directional derivative of f at x in direction v using central difference."""
    v_unit = v / np.linalg.norm(v)
    return (f(x + h * v_unit) - f(x - h * v_unit)) / (2.0 * h)


def gradient_central(
    f: Callable[[np.ndarray], float],
    x: np.ndarray,
    h: float = 1e-6,
) -> np.ndarray:
    """Compute gradient vector via central differences."""
    grad = np.zeros_like(x, dtype=np.float64)
    for idx in np.ndindex(x.shape):
        old = x[idx]
        x[idx] = old + h
        f_plus = f(x)
        x[idx] = old - h
        f_minus = f(x)
        x[idx] = old
        grad[idx] = (f_plus - f_minus) / (2.0 * h)
    return grad


def test_challenge_1() -> None:
    print("Testing Challenge 1: Directional Derivative...")

    def surface(pt: np.ndarray) -> float:
        return float(pt[0] ** 2 + 3.0 * pt[0] * pt[1] + np.sin(pt[1]))

    x0 = np.array([1.5, 0.8])
    grad_x0 = gradient_central(surface, x0)

    # Test along 10 random unit directions
    for k in range(10):
        v_rand = rng.standard_normal(2)
        v_unit = v_rand / np.linalg.norm(v_rand)

        d_num = directional_derivative(surface, x0, v_unit)
        d_grad = float(np.dot(grad_x0, v_unit))

        learnkit.assert_close(
            d_num,
            d_grad,
            atol=1e-6,
            name=f"Directional derivative along vector {k}",
        )
    print("✅ Challenge 1 passed: Directional derivative matches grad(f) . v for all directions.")


# ============================================================================================
# Challenge 2: Numerical Jacobian Matrix Calculator
# ============================================================================================
def numerical_jacobian(
    F: Callable[[np.ndarray], np.ndarray],
    x: np.ndarray,
    h: float = 1e-6,
) -> np.ndarray:
    """Compute m x n Jacobian matrix J_ij = d F_i / d x_j using central differences."""
    f0 = F(x)
    m = f0.size
    n = x.size
    J = np.zeros((m, n), dtype=np.float64)

    x_work = x.copy().astype(np.float64)
    for j in range(n):
        old = x_work[j]
        x_work[j] = old + h
        f_plus = F(x_work)
        x_work[j] = old - h
        f_minus = F(x_work)
        x_work[j] = old

        J[:, j] = (f_plus - f_minus) / (2.0 * h)

    return J


def test_challenge_2() -> None:
    print("Testing Challenge 2: Numerical Jacobian...")
    # Test on linear transformation: F(x) = A @ x -> Jacobian is A!
    A_mat = np.array([[2.0, -1.0, 3.0], [0.5, 4.0, -2.0]])  # shape (2, 3)

    def linear_fn(x_in: np.ndarray) -> np.ndarray:
        return A_mat @ x_in

    x_test = np.array([1.0, 2.0, -1.0])
    J_num = numerical_jacobian(linear_fn, x_test)

    learnkit.assert_close(
        J_num,
        A_mat,
        atol=1e-7,
        name="Linear map Jacobian vs matrix A",
    )
    print("✅ Challenge 2 passed: Numerical Jacobian reproduces transformation matrix exactly.")


# ============================================================================================
# Challenge 3: Industrial Relative Error Gradient Check
# ============================================================================================
def relative_gradient_error(g_analytical: np.ndarray, g_numerical: np.ndarray) -> float:
    """Compute production relative error metric:

    ||g_analytical - g_numerical||_2 / max(||g_analytical||_2 + ||g_numerical||_2, 1e-8)
    """
    diff_norm = float(np.linalg.norm(g_analytical - g_numerical))
    denom = max(
        float(np.linalg.norm(g_analytical) + np.linalg.norm(g_numerical)),
        1e-8,
    )
    return diff_norm / denom


def test_challenge_3() -> None:
    print("Testing Challenge 3: Production Relative Gradient Check...")
    # Setup simple linear regression loss: L(w) = 0.5 * ||X w - y||^2
    N, D = 20, 5
    X = rng.standard_normal((N, D))
    y = rng.standard_normal(N)
    w = rng.standard_normal(D)

    def loss_fn(w_in: np.ndarray) -> float:
        res = X @ w_in - y
        return 0.5 * float(np.dot(res, res))

    # Analytical gradient: X^T (X w - y)
    analytical_grad = X.T @ (X @ w - y)
    numerical_grad = gradient_central(loss_fn, w, h=1e-6)

    rel_err = relative_gradient_error(analytical_grad, numerical_grad)
    print(f"Computed relative gradient error: {rel_err:.2e}")
    assert rel_err < 1e-7, f"Relative gradient error {rel_err} exceeds 1e-7!"

    print("✅ Challenge 3 passed: Relative gradient check achieves < 1e-7 tolerance.")


def main() -> None:
    print("=== Running 00-math-for-ai / 02_solutions.py ===")
    test_challenge_1()
    test_challenge_2()
    test_challenge_3()
    print("=== All 02 challenges passed successfully! ===")


if __name__ == "__main__":
    main()
