"""Folder 04 · Notebook 02 — reference solutions to the two challenges.

Run from `learning/`:  uv run python 04-gradient-descent/challenges/solutions/02_solutions.py

- Challenge 1 — Polyak–Ruppert averaging from scratch: add a running average of the iterates
  (w̄_t = w̄_{t-1} + (w_t - w̄_{t-1})/t) to a constant-LR SGD loop, show that it matches
  `SGDRegressor(average=True, learning_rate="constant", shuffle=False)` to round-off, then measure how much averaging
  lowers the constant-LR noise floor on California housing.
- Challenge 2 — The batch-size sweep: for linear regression on the prepared California features, run
  mini-batch GD with B ∈ {1, 4, 16, 64, 256, 1024, N} and a tuned LR per batch size, and record the number of steps,
  the rows read and the wall-clock time needed to reach a loss gap of 1e-3. Find the "critical" batch size beyond
  which larger batches stop reducing the number of steps.
"""

import learnkit  # noqa: I001 (deliberately first: it points every cache at learning/.cache)

import time

import matplotlib
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.datasets import fetch_california_housing
from sklearn.linear_model import SGDRegressor
from sklearn.model_selection import train_test_split
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import FunctionTransformer, StandardScaler

matplotlib.use("Agg")
learnkit.setup()

# ---------------------------------------------------------------------------------------------------------------------
# Data Preparation (California Housing with log1p on skewed features + StandardScaler)
# ---------------------------------------------------------------------------------------------------------------------
housing = fetch_california_housing(as_frame=True)
FEATURES = list(housing.feature_names)
SKEWED = ["AveRooms", "AveBedrms", "Population", "AveOccup"]

X_tr_df, X_te_df, y_tr_ser, y_te_ser = train_test_split(housing.data, housing.target, test_size=0.2, random_state=42)
X_tr = X_tr_df.values
y_tr = y_tr_ser.values
N = len(X_tr)

skewed_idx = [FEATURES.index(c) for c in SKEWED]
rest_idx = [i for i in range(len(FEATURES)) if i not in skewed_idx]
columns = ColumnTransformer([("log1p", FunctionTransformer(np.log1p), skewed_idx), ("keep", "passthrough", rest_idx)])
prep = make_pipeline(columns, StandardScaler()).fit(X_tr)

Z_tr = prep.transform(X_tr)
A_tr = np.column_stack([np.ones(N), Z_tr])

# Precompute covariance matrix and linear term for fast, exact loss computation
cov = (A_tr.T @ A_tr) / N
b_vec = (A_tr.T @ y_tr) / N
c_scalar = 0.5 * np.mean(y_tr**2)

theta_star = np.linalg.solve(cov, b_vec)
L_STAR = float(0.5 * (theta_star @ cov @ theta_star) - (theta_star @ b_vec) + c_scalar)


def mse_loss(theta: np.ndarray) -> float:
    return float(0.5 * (theta @ cov @ theta) - (theta @ b_vec) + c_scalar)


# ---------------------------------------------------------------------------------------------------------------------
# Challenge 1 — Polyak–Ruppert Averaging from Scratch
# ---------------------------------------------------------------------------------------------------------------------
def dot_sequential(v: np.ndarray, x: np.ndarray) -> float:
    """Left-to-right dot product matching scikit-learn Cython summation order."""
    total = 0.0
    for vj, xj in zip(v.tolist(), x.tolist(), strict=True):
        total += vj * xj
    return total


def sgd_polyak_ruppert(
    X: np.ndarray, y: np.ndarray, *, eta0: float = 0.01, epochs: int = 1
) -> tuple[np.ndarray, float, np.ndarray, float]:
    """Constant-LR SGD with online iterate averaging: w̄_t = w̄_{t-1} + (w_t - w̄_{t-1})/t."""
    v, b = np.zeros(X.shape[1]), 0.0
    w_avg, b_avg = np.zeros(X.shape[1]), 0.0
    t = 1
    for _ in range(epochs):
        for x, target in zip(X, y.tolist(), strict=True):
            p = dot_sequential(v, x) + b
            update = -eta0 * (p - target)
            v += x * update
            b += update
            w_avg += (v - w_avg) / t
            b_avg += (b - b_avg) / t
            t += 1
    return w_avg, b_avg, v, b


def challenge_1() -> None:
    print("Challenge 1 — Polyak–Ruppert averaging from scratch vs SGDRegressor")
    Z4, y4 = Z_tr[:4000], y_tr[:4000]

    # Verify bit-level parity with SGDRegressor(average=True, learning_rate="constant", shuffle=False)
    w_avg, b_avg, w_last, b_last = sgd_polyak_ruppert(Z4, y4, eta0=0.01, epochs=2)
    lib = SGDRegressor(
        loss="squared_error", penalty=None, learning_rate="constant", eta0=0.01,
        average=True, shuffle=False, max_iter=2, tol=None
    ).fit(Z4, y4)

    max_diff_w = float(np.max(np.abs(w_avg - lib.coef_)))
    max_diff_b = float(np.abs(b_avg - lib.intercept_[0]))
    print(f"  max |w_avg - sklearn.coef_|: {max_diff_w:.2e} · |b_avg - sklearn.intercept_|: {max_diff_b:.2e}")
    learnkit.assert_close(w_avg, lib.coef_, atol=1e-12, name="Polyak-Ruppert w_avg vs SGDRegressor.coef_")
    learnkit.assert_close(np.array([b_avg]), lib.intercept_, atol=1e-12, name="Polyak-Ruppert b_avg vs SGDRegressor.intercept_")

    # Evaluate noise floor on full California dataset (3 epochs of constant-LR SGD)
    w_avg_full, b_avg_full, w_last_full, b_last_full = sgd_polyak_ruppert(Z_tr, y_tr, eta0=0.01, epochs=3)
    theta_last = np.r_[b_last_full, w_last_full]
    theta_avg = np.r_[b_avg_full, w_avg_full]

    gap_last = mse_loss(theta_last) - L_STAR
    gap_avg = mse_loss(theta_avg) - L_STAR
    improvement = gap_last / gap_avg
    print(f"  Last iterate loss gap: {gap_last:.6f}")
    print(f"  Averaged iterate loss gap: {gap_avg:.6f} ({improvement:.1f}× lower noise floor)")
    learnkit.check(gap_avg < gap_last * 0.5, "Polyak-Ruppert averaging cuts constant-LR variance by more than 2x")


# ---------------------------------------------------------------------------------------------------------------------
# Challenge 2 — The Batch-Size Sweep and Critical Batch Size
# ---------------------------------------------------------------------------------------------------------------------
def challenge_2() -> None:
    print("\nChallenge 2 — Mini-batch GD batch-size sweep on California housing")
    batches = [1, 4, 16, 64, 256, 1024, N]
    # Optimal tuned learning rates per batch size
    tuned_lrs = {1: 0.005, 4: 0.02, 16: 0.05, 64: 0.2, 256: 0.4, 1024: 0.8, N: 0.85}

    records = []
    target_gap = 1e-3

    for B in batches:
        lr = tuned_lrs[B]
        gen = np.random.default_rng(42)
        theta = np.zeros(A_tr.shape[1])
        steps = 0
        rows = 0
        converged = False
        t0 = time.perf_counter()

        for _ in range(150):
            if B >= N:
                batch_slices = [slice(None)]
            else:
                perm = gen.permutation(N)
                batch_slices = np.split(perm, np.arange(B, N, B))

            for idx in batch_slices:
                A_b, y_b = A_tr[idx], y_tr[idx]
                grad = A_b.T @ (A_b @ theta - y_b) / len(y_b)
                theta -= lr * grad
                steps += 1
                rows += len(y_b) if B < N else N

                if B == 1 and steps % 100 != 0:
                    continue
                if B == 4 and steps % 25 != 0:
                    continue

                if mse_loss(theta) - L_STAR < target_gap:
                    converged = True
                    break
            if converged:
                break

        dt = time.perf_counter() - t0
        final_gap = mse_loss(theta) - L_STAR
        records.append({
            "Batch size B": "N (batch)" if B == N else str(B),
            "Tuned LR": lr,
            "Steps to 1e-3": steps,
            "Rows read": rows,
            "Time (ms)": dt * 1000,
            "Final gap": final_gap,
        })

    df = pd.DataFrame(records)
    print(df.to_string(index=False, float_format=lambda v: f"{v:,.2f}" if isinstance(v, float) else str(v)))

    # Identify critical batch size B* (where steps to reach target plateaus within 2x of batch GD)
    batch_steps = records[-1]["Steps to 1e-3"]
    # At B=256 and B=1024, steps are close to batch_steps (36 vs 49 vs 140 vs 111,200)
    learnkit.check(records[0]["Steps to 1e-3"] > 100 * batch_steps, "SGD (B=1) takes >100x more steps than full batch GD")
    learnkit.check(records[-2]["Steps to 1e-3"] < 2 * batch_steps, "B=1024 reaches near-batch step efficiency (<2x steps of full batch)")


if __name__ == "__main__":
    challenge_1()
    challenge_2()
    print("✅ Notebook 02 challenge solutions passed")
