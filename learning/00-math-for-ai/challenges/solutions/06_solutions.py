"""Solutions to the challenges of 06_numerics_and_precision.ipynb.

Run from learning/: uv run --offline python 00-math-for-ai/challenges/solutions/06_solutions.py
"""

from __future__ import annotations

import learnkit  # noqa: I001
import matplotlib

matplotlib.use("Agg")  # headless (repo rule 04 & Q13)

import matplotlib.pyplot as plt  # noqa: E402, I001
import numpy as np  # noqa: E402, I001
import scipy.special  # noqa: E402, I001
import torch  # noqa: E402, I001

# --------------------------------------------------------------------------------------------
# Challenge 1 — Stochastic Rounding for Low-Precision Quantization
# --------------------------------------------------------------------------------------------
def stochastic_round(x: np.ndarray, epsilon: float = 0.01, seed: int = 42) -> np.ndarray:
    """Perform unbiased stochastic rounding to multiples of epsilon.

    Formula:
        q0 = floor(x / epsilon) * epsilon
        p = (x - q0) / epsilon
        return q0 + epsilon with prob p, else q0
    """
    local_rng = np.random.default_rng(seed)
    x_arr = np.asarray(x, dtype=float)
    scaled = x_arr / epsilon
    floor_scaled = np.floor(scaled)
    prob_up = scaled - floor_scaled

    random_draws = local_rng.uniform(0.0, 1.0, size=x_arr.shape)
    round_up = (random_draws < prob_up).astype(float)
    return (floor_scaled + round_up) * epsilon


def challenge_1() -> None:
    """Verify unbiasedness of stochastic rounding and its prevention of gradient swamping."""
    print("--- Running Challenge 1: Stochastic Rounding ---")
    val = 1.347
    eps = 0.05
    n_samples = 20_000

    # 1. Unbiasedness proof
    repeated_vals = np.full(n_samples, val)
    stochastic_results = stochastic_round(repeated_vals, epsilon=eps, seed=42)
    empirical_mean = float(np.mean(stochastic_results))

    print(f"True value: {val} | Multiples of {eps}: [{np.floor(val/eps)*eps:.2f}, {np.ceil(val/eps)*eps:.2f}]")
    print(f"Stochastic rounding mean over {n_samples:,} draws: {empirical_mean:.5f}")
    learnkit.assert_close(empirical_mean, val, atol=0.002, name="Stochastic rounding expected value is unbiased")

    # 2. Accumulation swamping test
    # Suppose gradient step is 0.003, but minimum quantizer resolution is epsilon = 0.01
    delta = 0.003
    n_steps = 5000
    expected_acc = n_steps * delta

    # Deterministic round-to-nearest: round(0.003 / 0.01) = 0 -> totally lost!
    det_acc = 0.0
    for _ in range(n_steps):
        det_acc += np.round(delta / eps) * eps

    # Stochastic rounding accumulation
    local_rng = np.random.default_rng(42)
    stoch_acc = float(np.sum(local_rng.binomial(n=1, p=delta / eps, size=n_steps)) * eps)

    print(f"Expected accumulation:      {expected_acc:.3f}")
    print(f"Deterministic accumulation: {det_acc:.3f} (Totally swamped to 0!)")
    print(f"Stochastic accumulation:    {stoch_acc:.3f} (Unbiased preservation)")

    assert det_acc == 0.0, "Deterministic rounding should round small delta to 0"
    learnkit.assert_close(stoch_acc, expected_acc, rtol=0.15, name="Stochastic accumulation preserves progress")
    print("✅ Challenge 1 solved: Stochastic rounding verified as unbiased")


# --------------------------------------------------------------------------------------------
# Challenge 2 — Numerically Stable Multi-Class Cross-Entropy with Label Smoothing
# --------------------------------------------------------------------------------------------
def stable_cross_entropy_smooth(
    logits: np.ndarray,
    targets: np.ndarray,
    smoothing: float = 0.1,
) -> float:
    """Numerically stable cross-entropy with label smoothing using LogSumExp.

    Args:
        logits: (batch_size, num_classes) array of unnormalized logits
        targets: (batch_size,) integer class labels in {0, ..., num_classes - 1}
        smoothing: label smoothing factor alpha in [0, 1]

    Returns:
        Average scalar cross-entropy loss
    """
    z = np.asarray(logits, dtype=float)
    y = np.asarray(targets, dtype=int)
    n_batch, n_classes = z.shape

    # Stable log-softmax: log_p = z - logsumexp(z)
    lse = scipy.special.logsumexp(z, axis=-1, keepdims=True)
    log_probs = z - lse

    # Negative log likelihood of the true class
    nll = -log_probs[np.arange(n_batch), y]

    # Mean negative log likelihood across all classes
    smooth_loss = -np.mean(log_probs, axis=-1)

    # Combined smoothed loss: (1 - alpha) * nll + alpha * smooth_loss
    total_loss = (1.0 - smoothing) * nll + smoothing * smooth_loss
    return float(np.mean(total_loss))


def challenge_2() -> None:
    """Verify stable smoothed cross-entropy against PyTorch's native implementation."""
    print("--- Running Challenge 2: Stable Smoothed Cross-Entropy ---")
    local_rng = np.random.default_rng(77)

    # Generate logits including large positive and negative values
    batch_size = 20
    n_classes = 5
    logits = local_rng.normal(loc=10.0, scale=40.0, size=(batch_size, n_classes))
    targets = local_rng.integers(0, n_classes, size=batch_size)
    smoothing = 0.15

    scratch_loss = stable_cross_entropy_smooth(logits, targets, smoothing=smoothing)

    # Cross-verify against torch.nn.CrossEntropyLoss(label_smoothing=alpha)
    t_logits = torch.tensor(logits, dtype=torch.float32)
    t_targets = torch.tensor(targets, dtype=torch.long)
    torch_loss_fn = torch.nn.CrossEntropyLoss(label_smoothing=smoothing)
    torch_loss = float(torch_loss_fn(t_logits, t_targets).item())

    print(f"Scratch stable smoothed CE loss: {scratch_loss:.6f}")
    print(f"PyTorch native smoothed CE loss: {torch_loss:.6f}")

    learnkit.assert_close(scratch_loss, torch_loss, atol=1e-5, name="Smoothed CE loss matches PyTorch")
    assert np.isfinite(scratch_loss), "Loss must be finite even on extreme logits!"

    # Visualize loss curves with and without label smoothing
    fig, ax = plt.subplots(figsize=(7, 4.5))
    logit_diffs = np.linspace(-5, 10, 100)
    # Binary case: z = [0, diff], target = 1
    two_class_logits = np.column_stack([np.zeros_like(logit_diffs), logit_diffs])
    two_class_targets = np.ones(len(logit_diffs), dtype=int)

    loss_hard = [stable_cross_entropy_smooth(two_class_logits[i : i + 1], two_class_targets[i : i + 1], smoothing=0.0) for i in range(len(logit_diffs))]
    loss_smooth = [stable_cross_entropy_smooth(two_class_logits[i : i + 1], two_class_targets[i : i + 1], smoothing=0.2) for i in range(len(logit_diffs))]

    ax.plot(logit_diffs, loss_hard, label="Hard Targets (smoothing = 0.0)", color=learnkit.plots.PALETTE[3], lw=2)
    ax.plot(logit_diffs, loss_smooth, label="Smoothed Targets (smoothing = 0.2)", color=learnkit.plots.PALETTE[2], lw=2)
    ax.set_xlabel("Logit Advantage for True Class ($z_1 - z_0$)")
    ax.set_ylabel("Cross-Entropy Loss")
    ax.set_title("Label Smoothing Prevents Overconfident Overfitting")
    ax.legend()
    ax.grid(True, alpha=0.3)

    out_path = learnkit.artifact_path("00", "06_label_smoothing_loss.png")
    fig.savefig(out_path, dpi=100)
    plt.close(fig)

    print(f"✅ Challenge 2 solved: Stable smoothed cross-entropy verified and saved to {out_path}")


if __name__ == "__main__":
    learnkit.setup()
    challenge_1()
    challenge_2()
    print("🎉 All 06 challenges completed successfully!")
