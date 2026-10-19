"""Folder 04 · Notebook 01 — reference solutions to the two challenges.

Run from `learning/`:  uv run python 04-gradient-descent/challenges/solutions/01_solutions.py

- Challenge 1 — Heavy-ball momentum: with Polyak's tuned η and μ, the steps needed to shrink ‖θ − θ*‖ by 10⁶ on
  quadratic bowls grow like √κ, against κ for plain gradient descent at its best fixed learning rate.
- Challenge 2 — Newton's method: one step solves any quadratic bowl exactly; on the Rosenbrock function Newton needs a
  handful of steps where gradient descent with a fixed learning rate needs tens of thousands.
"""

import learnkit  # noqa: I001 (deliberately first: it points every cache at learning/.cache)
import numpy as np

learnkit.setup()
THETA0, THETA_STAR = np.array([-2.0, -1.0]), np.array([1.0, 2.0])  # same start and minimum as the notebook


def make_bowl(kappa: float, angle_deg: float = 30.0):
    """Hessian A (eigenvalues 1 and κ, rotated) and gradient of ½(θ − θ*)ᵀA(θ − θ*), as in the notebook."""
    a = np.deg2rad(angle_deg)
    rot = np.array([[np.cos(a), -np.sin(a)], [np.sin(a), np.cos(a)]])
    A = rot @ np.diag([1.0, float(kappa)]) @ rot.T

    def grad(theta):
        return A @ (theta - THETA_STAR)

    return A, grad


def steps_to_shrink(update, theta0, target_ratio: float = 1e-6, max_steps: int = 100_000) -> int:
    """Number of calls to `update(theta, theta_prev)` until ‖θ − θ*‖ < target_ratio · ‖θ₀ − θ*‖."""
    e0 = np.linalg.norm(theta0 - THETA_STAR)
    theta_prev, theta = theta0.copy(), theta0.copy()
    for k in range(1, max_steps + 1):
        theta_prev, theta = theta, update(theta, theta_prev)
        if np.linalg.norm(theta - THETA_STAR) < target_ratio * e0:
            return k
    raise RuntimeError("did not converge")


def challenge_1() -> None:
    """Heavy-ball momentum vs plain gradient descent on bowls with κ = 10, 100, 1 000."""
    print("Challenge 1 — heavy-ball momentum (Polyak) vs plain gradient descent")
    kappas = np.array([10, 100, 1000])
    gd_steps, hb_steps = [], []
    for kappa in kappas:
        _, grad = make_bowl(kappa)
        lam_min, lam_max = 1.0, float(kappa)
        eta_gd = 2 / (lam_min + lam_max)
        eta_hb = 4 / (np.sqrt(lam_max) + np.sqrt(lam_min)) ** 2
        mu = ((np.sqrt(kappa) - 1) / (np.sqrt(kappa) + 1)) ** 2

        def gd(theta, theta_prev, eta=eta_gd, grad=grad):
            return theta - eta * grad(theta)

        def heavy_ball(theta, theta_prev, eta=eta_hb, mu=mu, grad=grad):
            return theta - eta * grad(theta) + mu * (theta - theta_prev)

        gd_steps.append(steps_to_shrink(gd, THETA0))
        hb_steps.append(steps_to_shrink(heavy_ball, THETA0))
        print(f"  κ = {kappa:>5}: GD (η* = {eta_gd:.4f}) {gd_steps[-1]:>5} steps · heavy ball (η = {eta_hb:.4f}, "
              f"μ = {mu:.4f}) {hb_steps[-1]:>4} steps · speed-up ×{gd_steps[-1] / hb_steps[-1]:.1f}")
    slope_gd = np.polyfit(np.log(kappas), np.log(gd_steps), 1)[0]
    slope_hb = np.polyfit(np.log(kappas), np.log(hb_steps), 1)[0]
    print(f"  log–log slope of steps vs κ: GD {slope_gd:.2f} (theory 1), heavy ball {slope_hb:.2f} (theory 0.5)")
    learnkit.assert_close(slope_gd, 1.0, atol=0.05, name="plain GD needs O(κ) steps")
    learnkit.assert_close(slope_hb, 0.5, atol=0.1, name="heavy-ball momentum needs O(√κ) steps")
    learnkit.check(gd_steps[-1] > 10 * hb_steps[-1], "κ = 1 000: momentum is more than 10× faster than plain GD")


def rosenbrock(theta: np.ndarray) -> float:
    x, y = theta
    return float((1 - x) ** 2 + 100 * (y - x**2) ** 2)


def rosenbrock_grad(theta: np.ndarray) -> np.ndarray:
    x, y = theta
    return np.array([-2 * (1 - x) - 400 * x * (y - x**2), 200 * (y - x**2)])


def rosenbrock_hessian(theta: np.ndarray) -> np.ndarray:
    x, y = theta
    return np.array([[2 - 400 * y + 1200 * x**2, -400 * x], [-400 * x, 200.0]])


def challenge_2() -> None:
    """Newton's method: exact on quadratics, a few steps on Rosenbrock; gradient descent needs tens of thousands."""
    print("Challenge 2 — Newton's method vs gradient descent")
    for kappa in (10, 1000):  # (a) one Newton step solves any quadratic bowl
        A, grad = make_bowl(kappa)
        theta1 = THETA0 - np.linalg.solve(A, grad(THETA0))
        learnkit.assert_close(theta1, THETA_STAR, atol=1e-12, name=f"κ = {kappa}: one Newton step lands on θ*")

    # (b) check the hand-written Rosenbrock derivatives with central finite differences
    for point in (np.array([-1.2, 1.0]), np.array([0.3, -0.7])):
        g_num = learnkit.checks.numerical_gradient(rosenbrock, point.copy())
        rel_g = learnkit.checks.relative_error(rosenbrock_grad(point), g_num)
        h_num = np.column_stack([(rosenbrock_grad(point + 1e-6 * e) - rosenbrock_grad(point - 1e-6 * e)) / 2e-6
                                 for e in np.eye(2)])
        rel_h = learnkit.checks.relative_error(rosenbrock_hessian(point), h_num)
        learnkit.check(rel_g < 1e-7 and rel_h < 1e-7,
                       f"Rosenbrock gradient and Hessian at {point} pass the check (rel. errors {rel_g:.1e}, {rel_h:.1e})")

    # (c) pure Newton steps from the classic start (−1.2, 1)
    minimum = np.array([1.0, 1.0])
    theta, errors = np.array([-1.2, 1.0]), [np.linalg.norm(np.array([-1.2, 1.0]) - minimum)]
    while errors[-1] >= 1e-6:
        theta = theta - np.linalg.solve(rosenbrock_hessian(theta), rosenbrock_grad(theta))
        errors.append(np.linalg.norm(theta - minimum))
        if len(errors) > 50:
            raise RuntimeError("Newton did not converge")
    newton_steps = len(errors) - 1
    print(f"  Newton: {newton_steps} steps; distance to (1, 1) per step: " + ", ".join(f"{e:.1e}" for e in errors))
    learnkit.check(errors[-1] < 1e-2 * errors[-2] ** 1.5, "Newton's final step: the error is roughly squared (quadratic convergence)")

    # (d) gradient descent with the largest fixed LR (from a small grid) that converges
    lam_at_min = np.linalg.eigvalsh(rosenbrock_hessian(minimum))
    print(f"  Hessian eigenvalues at the minimum: {lam_at_min.round(4)} → κ = {lam_at_min[1] / lam_at_min[0]:,.0f}, "
          f"2/λ_max = {2 / lam_at_min[1]:.5f}")
    gd_result = None
    for lr in (2.0e-3, 1.5e-3, 1.0e-3):  # try the largest first
        theta = np.array([-1.2, 1.0])
        with np.errstate(over="ignore", invalid="ignore"):
            for k in range(1, 200_001):
                theta = theta - lr * rosenbrock_grad(theta)
                if not np.all(np.isfinite(theta)) or np.linalg.norm(theta) > 1e6:
                    print(f"  GD with η = {lr:g}: diverged after {k} steps")
                    break
                if np.linalg.norm(theta - minimum) < 1e-6:
                    gd_result = (lr, k)
                    break
            else:
                print(f"  GD with η = {lr:g}: still {np.linalg.norm(theta - minimum):.2e} away from (1, 1) after 200,000 steps "
                      f"(η > 2/λ_max at the minimum, so it never settles)")
        if gd_result is not None:
            break
    assert gd_result is not None, "GD did not converge for any LR in the grid"
    lr, gd_steps = gd_result
    print(f"  GD with η = {lr:g}: {gd_steps:,} steps to get within 1e-6 of (1, 1) — {gd_steps / newton_steps:,.0f}× more than Newton")
    learnkit.check(gd_steps > 1_000 * newton_steps, "Newton needs over 1 000× fewer steps than fixed-LR gradient descent")


if __name__ == "__main__":
    challenge_1()
    challenge_2()
    print("✅ Notebook 01 challenge solutions passed")
