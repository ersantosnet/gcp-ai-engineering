"""Folder 06 · Notebook 01 — reference solutions to the two challenges.

Run from `learning/`:  uv run python 06-attention-and-transformers/challenges/solutions/01_solutions.py

- Challenge 1 — NumPy Scaled Dot-Product Attention Backward Pass: derive and implement analytical gradients
  (∂L/∂Q, ∂L/∂K, ∂L/∂V) for scaled dot-product attention, verifying each against central finite differences
  (`learnkit.checks.numerical_gradient` with relative error < 1e-6) and PyTorch autograd.
- Challenge 2 — Softmax Jacobian Norm Collapse: demonstrate how omitting the 1/√d_k scaling factor causes
  logit variance to scale linearly with d_k, saturating the softmax (max weight → 1.0) and collapsing the
  Frobenius norm of the softmax Jacobian to zero (vanishing gradients), while 1/√d_k scaling maintains a
  healthy gradient flow.
"""

import learnkit  # noqa: I001 (deliberately first: it points every cache at learning/.cache)

import matplotlib
import numpy as np
import torch
import torch.nn.functional as F

matplotlib.use("Agg")
learnkit.seed_everything(42)


# ---------------------------------------------------------------------------------------------------------------------
# Challenge 1: Analytical Backward Pass for Scaled Dot-Product Attention in NumPy
# ---------------------------------------------------------------------------------------------------------------------
def attention_forward(
    q: np.ndarray,
    k: np.ndarray,
    v: np.ndarray,
    scale: float | None = None,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """NumPy scaled dot-product attention forward pass.

    Args:
        q: Query matrix of shape (seq_len, d_k).
        k: Key matrix of shape (seq_len, d_k).
        v: Value matrix of shape (seq_len, d_v).
        scale: Optional scale factor; defaults to 1 / sqrt(d_k).

    Returns:
        Tuple of (output O, attention weights A, raw scaled scores S).
    """
    seq_len, d_k = q.shape
    if scale is None:
        scale = 1.0 / np.sqrt(d_k)
    scores = scale * (q @ k.T)
    # Numerically safe softmax along the last axis
    scores_max = np.max(scores, axis=-1, keepdims=True)
    exp_scores = np.exp(scores - scores_max)
    attn_weights = exp_scores / np.sum(exp_scores, axis=-1, keepdims=True)
    out = attn_weights @ v
    return out, attn_weights, scores


def attention_backward(
    d_out: np.ndarray,
    q: np.ndarray,
    k: np.ndarray,
    v: np.ndarray,
    attn_weights: np.ndarray,
    scale: float | None = None,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """NumPy analytical backward pass for scaled dot-product attention.

    Computes ∂L/∂Q, ∂L/∂K, and ∂L/∂V given upstream gradient ∂L/∂O.
    """
    seq_len, d_k = q.shape
    if scale is None:
        scale = 1.0 / np.sqrt(d_k)

    # 1. Gradient with respect to Values: O = A @ V  =>  ∂L/∂V = A.T @ ∂L/∂O
    d_v = attn_weights.T @ d_out

    # 2. Gradient with respect to Attention matrix: ∂L/∂A = ∂L/∂O @ V.T
    d_a = d_out @ v.T

    # 3. Gradient through row-wise Softmax:
    #    ∂L/∂S_{i,j} = A_{i,j} * (∂L/∂A_{i,j} - sum_k(∂L/∂A_{i,k} * A_{i,k}))
    sum_da_a = np.sum(d_a * attn_weights, axis=-1, keepdims=True)
    d_scores = attn_weights * (d_a - sum_da_a)

    # 4. Gradient with respect to Queries and Keys: S = scale * (Q @ K.T)
    #    ∂L/∂Q = scale * (∂L/∂S @ K)
    #    ∂L/∂K = scale * (∂L/∂S.T @ Q)
    d_q = scale * (d_scores @ k)
    d_k_grad = scale * (d_scores.T @ q)

    return d_q, d_k_grad, d_v


def challenge_1() -> None:
    """Verify analytical gradients against finite differences and PyTorch autograd."""
    print("--- Challenge 1: Analytical SDPA Backward Pass ---")
    seq_len, d_k, d_v = 4, 8, 6
    rng = np.random.default_rng(42)
    q = rng.standard_normal((seq_len, d_k), dtype=np.float64)
    k = rng.standard_normal((seq_len, d_k), dtype=np.float64)
    v = rng.standard_normal((seq_len, d_v), dtype=np.float64)
    d_out = rng.standard_normal((seq_len, d_v), dtype=np.float64)

    # Forward & Analytical Backward
    out, attn, scores = attention_forward(q, k, v)
    dq_ana, dk_ana, dv_ana = attention_backward(d_out, q, k, v, attn)

    # Numerical gradient check using central differences
    def loss_q(q_var: np.ndarray) -> float:
        o, _, _ = attention_forward(q_var, k, v)
        return float(np.sum(o * d_out))

    def loss_k(k_var: np.ndarray) -> float:
        o, _, _ = attention_forward(q, k_var, v)
        return float(np.sum(o * d_out))

    def loss_v(v_var: np.ndarray) -> float:
        o, _, _ = attention_forward(q, k, v_var)
        return float(np.sum(o * d_out))

    dq_num = learnkit.checks.numerical_gradient(loss_q, q, eps=1e-7)
    dk_num = learnkit.checks.numerical_gradient(loss_k, k, eps=1e-7)
    dv_num = learnkit.checks.numerical_gradient(loss_v, v, eps=1e-7)

    err_q = learnkit.checks.relative_error(dq_ana, dq_num)
    err_k = learnkit.checks.relative_error(dk_ana, dk_num)
    err_v = learnkit.checks.relative_error(dv_ana, dv_num)

    print(f"Numerical relative error ∂L/∂Q: {err_q:.3e}")
    print(f"Numerical relative error ∂L/∂K: {err_k:.3e}")
    print(f"Numerical relative error ∂L/∂V: {err_v:.3e}")

    learnkit.check(err_q < 1e-6, f"∂L/∂Q relative error {err_q:.3e} must be < 1e-6")
    learnkit.check(err_k < 1e-6, f"∂L/∂K relative error {err_k:.3e} must be < 1e-6")
    learnkit.check(err_v < 1e-6, f"∂L/∂V relative error {err_v:.3e} must be < 1e-6")

    # Double check parity against PyTorch Autograd
    t_q = torch.tensor(q, requires_grad=True)
    t_k = torch.tensor(k, requires_grad=True)
    t_v = torch.tensor(v, requires_grad=True)
    t_dout = torch.tensor(d_out)

    t_out = F.scaled_dot_product_attention(t_q.unsqueeze(0), t_k.unsqueeze(0), t_v.unsqueeze(0)).squeeze(0)
    loss = (t_out * t_dout).sum()
    loss.backward()

    torch_err_q = float(np.max(np.abs(dq_ana - t_q.grad.numpy())))
    torch_err_k = float(np.max(np.abs(dk_ana - t_k.grad.numpy())))
    torch_err_v = float(np.max(np.abs(dv_ana - t_v.grad.numpy())))

    print(f"Max absolute diff vs PyTorch autograd: Q={torch_err_q:.3e}, K={torch_err_k:.3e}, V={torch_err_v:.3e}")
    learnkit.check(torch_err_q < 1e-12, "NumPy ∂L/∂Q matches PyTorch autograd to float64 precision")
    learnkit.check(torch_err_k < 1e-12, "NumPy ∂L/∂K matches PyTorch autograd to float64 precision")
    learnkit.check(torch_err_v < 1e-12, "NumPy ∂L/∂V matches PyTorch autograd to float64 precision")


# ---------------------------------------------------------------------------------------------------------------------
# Challenge 2: Softmax Jacobian Norm Collapse when Omitting 1/√d_k
# ---------------------------------------------------------------------------------------------------------------------
def softmax_1d(x: np.ndarray) -> np.ndarray:
    """Numerically stable softmax for a 1D vector."""
    shift_x = x - np.max(x)
    exps = np.exp(shift_x)
    return exps / np.sum(exps)


def softmax_jacobian(p: np.ndarray) -> np.ndarray:
    """Compute the Jacobian matrix of softmax: J_{ij} = p_i * (delta_{ij} - p_j)."""
    return np.diag(p) - np.outer(p, p)


def challenge_2() -> None:
    """Demonstrate softmax saturation and Jacobian norm collapse without 1/√d_k."""
    print("\n--- Challenge 2: Softmax Jacobian Norm Collapse Without 1/√d_k ---")
    seq_len = 10
    dims = [16, 64, 256, 1024, 4096]
    rng = np.random.default_rng(42)

    print(f"{'d_k':>6} | {'Max W (unscaled)':>18} | {'Max W (scaled)':>16} | {'||J||_F (unscaled)':>20} | {'||J||_F (scaled)':>18}")
    print("-" * 88)

    unscaled_norms = []
    scaled_norms = []

    for d in dims:
        # Standard normal random vectors
        q = rng.standard_normal((1, d))
        k = rng.standard_normal((seq_len, d))

        logits_unscaled = (q @ k.T).squeeze(0)
        logits_scaled = logits_unscaled / np.sqrt(d)

        p_unscaled = softmax_1d(logits_unscaled)
        p_scaled = softmax_1d(logits_scaled)

        j_unscaled = softmax_jacobian(p_unscaled)
        j_scaled = softmax_jacobian(p_scaled)

        norm_unscaled = float(np.linalg.norm(j_unscaled, ord="fro"))
        norm_scaled = float(np.linalg.norm(j_scaled, ord="fro"))

        unscaled_norms.append(norm_unscaled)
        scaled_norms.append(norm_scaled)

        print(
            f"{d:6d} | {np.max(p_unscaled):18.4f} | {np.max(p_scaled):16.4f} | "
            f"{norm_unscaled:20.6e} | {norm_scaled:18.6f}"
        )

    # Assertions
    # At d_k=4096, unscaled Jacobian collapses to near 0 (< 1e-6), causing severe vanishing gradients
    learnkit.check(unscaled_norms[-1] < 1e-6, f"Unscaled Jacobian norm at d=4096 ({unscaled_norms[-1]:.3e}) must collapse < 1e-6")
    # Scaled Jacobian norm stays healthy and bounded (>= 0.2)
    learnkit.check(scaled_norms[-1] >= 0.2, f"Scaled Jacobian norm at d=4096 ({scaled_norms[-1]:.3f}) must remain >= 0.2")
    # Ratio of scaled to unscaled Jacobian norm is enormous (> 1e4)
    ratio = scaled_norms[-1] / max(unscaled_norms[-1], 1e-50)
    learnkit.check(ratio > 1e4, f"Jacobian norm ratio ({ratio:.3e}) must exceed 1e4")


if __name__ == "__main__":
    challenge_1()
    challenge_2()
    print("✅ Notebook 01 challenge solutions passed")
