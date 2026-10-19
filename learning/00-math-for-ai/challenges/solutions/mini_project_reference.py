"""Reference solution for Folder 00 Mini-Project: Unified Mathematical Foundations & Evaluation Engine.

Ties together all 6 notebooks:
1. Automatic Differentiation & Computational Graph (Notebook 01)
2. Bayesian Probability & Maximum Likelihood (Notebook 02)
3. Information Theory & KL Divergence (Notebook 03)
4. Paired Bootstrap & False Discovery Rate Control (Notebook 04)
5. SVD Low-Rank Adaptation & Subspace Geometry (Notebook 05)
6. Stable LogSumExp & Mixed-Precision Accumulation (Notebook 06)

Run from learning/: uv run --offline python 00-math-for-ai/challenges/solutions/mini_project_reference.py
"""

from __future__ import annotations

import learnkit  # noqa: I001
import matplotlib

matplotlib.use("Agg")  # headless (repo rule 04 & Q13)

import matplotlib.pyplot as plt  # noqa: E402, I001
import numpy as np  # noqa: E402, I001

# ============================================================================================
# Component 1: Tiny AutoDiff Scalar (Notebook 01)
# ============================================================================================
class Value:
    """Scalar value with backpropagation computational graph."""

    def __init__(self, data: float, _children: tuple[Value, ...] = (), _op: str = "") -> None:
        self.data = float(data)
        self.grad = 0.0
        self._backward = lambda: None
        self._prev = set(_children)
        self._op = _op

    def __repr__(self) -> str:
        return f"Value(data={self.data:.4f}, grad={self.grad:.4f})"

    def __add__(self, other: Value | float) -> Value:
        other = other if isinstance(other, Value) else Value(other)
        out = Value(self.data + other.data, (self, other), "+")

        def _backward():
            self.grad += 1.0 * out.grad
            other.grad += 1.0 * out.grad

        out._backward = _backward
        return out

    def __mul__(self, other: Value | float) -> Value:
        other = other if isinstance(other, Value) else Value(other)
        out = Value(self.data * other.data, (self, other), "*")

        def _backward():
            self.grad += other.data * out.grad
            other.grad += self.data * out.grad

        out._backward = _backward
        return out

    def __pow__(self, other: float) -> Value:
        out = Value(self.data**other, (self,), f"**{other}")

        def _backward():
            self.grad += (other * (self.data ** (other - 1))) * out.grad

        out._backward = _backward
        return out

    def backward(self) -> None:
        """Topological sort backpropagation."""
        topo: list[Value] = []
        visited: set[Value] = set()

        def build_topo(v: Value):
            if v not in visited:
                visited.add(v)
                for child in v._prev:
                    build_topo(child)
                topo.append(v)

        build_topo(self)
        self.grad = 1.0
        for node in reversed(topo):
            node._backward()


# ============================================================================================
# Component 2: Information-Theoretic Metrics (Notebook 03)
# ============================================================================================
def shannon_entropy(p: np.ndarray) -> float:
    """Compute Shannon entropy in bits for probability vector p."""
    p_norm = p / np.sum(p)
    p_safe = p_norm[p_norm > 0]
    return float(-np.sum(p_safe * np.log2(p_safe)))


def kl_divergence(p: np.ndarray, q: np.ndarray) -> float:
    """Compute Kullback-Leibler divergence D_KL(P || Q) in bits."""
    p_norm = p / np.sum(p)
    q_norm = q / np.sum(q)
    mask = p_norm > 0
    if np.any(q_norm[mask] == 0):
        return float("inf")
    return float(np.sum(p_norm[mask] * np.log2(p_norm[mask] / q_norm[mask])))


# ============================================================================================
# Component 3: Statistical Evaluation & FDR Engine (Notebook 04)
# ============================================================================================
def paired_bootstrap_ci(
    base: np.ndarray,
    cand: np.ndarray,
    n_boot: int = 1000,
    alpha: float = 0.05,
    seed: int = 42,
) -> tuple[float, float, float]:
    """Paired bootstrap confidence interval for (cand - base)."""
    n = len(base)
    local_rng = np.random.default_rng(seed)
    deltas = cand - base
    point_est = float(np.mean(deltas))

    indices = local_rng.integers(0, n, size=(n_boot, n))
    reps = np.mean(deltas[indices], axis=1)

    ci_low = float(np.percentile(reps, 100.0 * (alpha / 2.0)))
    ci_high = float(np.percentile(reps, 100.0 * (1.0 - alpha / 2.0)))
    return point_est, ci_low, ci_high


def benjamini_hochberg_fdr(p_values: np.ndarray, q_fdr: float = 0.05) -> np.ndarray:
    """Benjamini-Hochberg false discovery rate control mask."""
    p_vals = np.asarray(p_values, dtype=float)
    m = len(p_vals)
    sorted_idx = np.argsort(p_vals)
    sorted_p = p_vals[sorted_idx]
    thresholds = (np.arange(1, m + 1) / m) * q_fdr

    below = sorted_p <= thresholds
    rejected = np.zeros(m, dtype=bool)
    if np.any(below):
        k = np.max(np.where(below)[0])
        rejected[sorted_idx[: k + 1]] = True
    return rejected


# ============================================================================================
# Component 4: Low-Rank Adapter Factorization (Notebook 05)
# ============================================================================================
def lora_decompose(weight: np.ndarray, rank: int) -> tuple[np.ndarray, np.ndarray, float]:
    """Truncated SVD factorization into LoRA adapters B (d_out, r) and A (r, d_in)."""
    U, s, Vt = np.linalg.svd(weight, full_matrices=False)
    r = min(rank, len(s))
    sqrt_s = np.sqrt(s[:r])
    B = U[:, :r] * sqrt_s[np.newaxis, :]
    A = sqrt_s[:, np.newaxis] * Vt[:r, :]

    total_energy = float(np.sum(s**2))
    retained_energy = float(np.sum(s[:r] ** 2))
    return B, A, retained_energy / (total_energy + 1e-12)


# ============================================================================================
# Component 5: Numerically Stable LogSumExp Softmax (Notebook 06)
# ============================================================================================
def stable_softmax(logits: np.ndarray, axis: int = -1) -> np.ndarray:
    """Safe softmax with logit shifting to prevent overflow/NaN."""
    m = np.max(logits, axis=axis, keepdims=True)
    exp_shifted = np.exp(logits - m)
    return exp_shifted / np.sum(exp_shifted, axis=axis, keepdims=True)


# ============================================================================================
# Mini-Project Integration Test Suite
# ============================================================================================
def test_autodiff() -> None:
    """Verify computational graph forward and backward pass."""
    x = Value(3.0)
    y = Value(4.0)
    z = (x * y) + (x**2.0)
    z.backward()
    # z = x*y + x^2 = 12 + 9 = 21
    # dz/dx = y + 2*x = 4 + 6 = 10
    # dz/dy = x = 3
    learnkit.assert_close(z.data, 21.0, atol=1e-5, name="AutoDiff forward pass matches")
    learnkit.assert_close(x.grad, 10.0, atol=1e-5, name="AutoDiff dz/dx matches")
    learnkit.assert_close(y.grad, 3.0, atol=1e-5, name="AutoDiff dz/dy matches")
    print("✅ AutoDiff Engine verified")


def test_information_theory() -> None:
    """Verify entropy and KL divergence properties."""
    p_uniform = np.array([0.25, 0.25, 0.25, 0.25])
    # H(uniform 4 states) = 2.0 bits
    learnkit.assert_close(shannon_entropy(p_uniform), 2.0, atol=1e-6, name="Uniform 4-state entropy == 2 bits")

    q_skewed = np.array([0.70, 0.10, 0.10, 0.10])
    kl = kl_divergence(p_uniform, q_skewed)
    assert kl > 0, "KL divergence must be strictly positive for non-identical distributions"
    learnkit.assert_close(kl_divergence(p_uniform, p_uniform), 0.0, atol=1e-6, name="D_KL(P || P) == 0")
    print("✅ Information Theory Engine verified")


def test_evaluation_and_fdr() -> None:
    """Verify paired bootstrap CI and FDR control on candidate prompt suites."""
    local_rng = np.random.default_rng(42)
    n_items = 200
    base_scores = local_rng.binomial(1, 0.65, size=n_items)
    # Candidate prompt has real +4% gain
    cand_scores = np.clip(base_scores + local_rng.choice([0, 1], p=[0.85, 0.15], size=n_items), 0, 1)

    delta, ci_low, ci_high = paired_bootstrap_ci(base_scores, cand_scores, n_boot=1000)
    print(f"Paired evaluation: Δ = {delta:+.3f} (95% CI [{ci_low:+.3f}, {ci_high:+.3f}])")
    assert ci_low > 0.0, "Candidate prompt should be statistically significantly better"

    # Multi-testing FDR test
    p_values = np.array([0.001, 0.008, 0.025, 0.080, 0.350, 0.780])
    rejected = benjamini_hochberg_fdr(p_values, q_fdr=0.05)
    # At q=0.05, tests with p <= 0.008 should be rejected
    assert rejected[0] and rejected[1], "Top 2 tests should be rejected under FDR"
    assert not rejected[-1], "Null tests must not be rejected"
    print("✅ Statistical Evaluation & FDR Engine verified")


def test_lora_and_numerics() -> None:
    """Verify LoRA rank-r factorization and safe softmax numerics."""
    local_rng = np.random.default_rng(42)
    W = local_rng.standard_normal((128, 64))
    B, A, energy = lora_decompose(W, rank=8)

    W_rec = B @ A
    assert W_rec.shape == W.shape, "Reconstructed matrix matches original shape"
    assert B.shape == (128, 8) and A.shape == (8, 64), "LoRA adapter shapes match rank"
    print(f"LoRA rank-8 energy retention: {energy * 100:.1f}%")

    # Safe softmax on extreme logits
    extreme_z = np.array([1500.0, 1502.0, 1504.0])
    probs = stable_softmax(extreme_z)
    assert np.all(np.isfinite(probs)), "Safe softmax must never produce NaNs"
    learnkit.assert_close(float(np.sum(probs)), 1.0, atol=1e-6, name="Safe softmax sums to 1.0")
    print("✅ LoRA Factorization & Numerics Engine verified")


def run_all() -> None:
    """Execute unified math foundations pipeline."""
    print("==================================================================")
    print("Folder 00 Mini-Project: Unified Mathematical Foundations for AI")
    print("==================================================================")
    test_autodiff()
    test_information_theory()
    test_evaluation_and_fdr()
    test_lora_and_numerics()

    # Generate summary visualization
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.5))
    palette = learnkit.plots.PALETTE

    # Subplot 1: Softmax probability distribution under extreme logits
    extreme_logits = np.array([1000.0, 1001.5, 1003.0])
    p_safe = stable_softmax(extreme_logits)
    axes[0].bar(["Logit 1000.0", "Logit 1001.5", "Logit 1003.0"], p_safe, color=palette[0])
    axes[0].set_ylabel("Softmax Probability")
    axes[0].set_title("Numerically Stable Softmax Output")
    axes[0].grid(True, alpha=0.3)

    # Subplot 2: LoRA Compression Energy Retention
    ranks_sweep = np.array([2, 4, 8, 16, 32])
    energies = []
    local_rng = np.random.default_rng(123)
    W_sweep = local_rng.standard_normal((64, 64))
    for r in ranks_sweep:
        _, _, en = lora_decompose(W_sweep, rank=r)
        energies.append(en * 100.0)

    axes[1].plot(ranks_sweep, energies, "o-", color=palette[2], lw=2)
    axes[1].set_xlabel("LoRA Rank $r$")
    axes[1].set_ylabel("Frobenius Energy Retained (%)")
    axes[1].set_title("LoRA Subspace Energy Retention")
    axes[1].grid(True, alpha=0.3)

    plt.tight_layout()
    out_path = learnkit.artifact_path("00", "mini_project_math_summary.png")
    fig.savefig(out_path, dpi=100)
    plt.close(fig)

    print(f"Summary artifact saved to {out_path}")
    print("🎉 Mini-Project Reference Solution Completed Successfully!")


if __name__ == "__main__":
    learnkit.setup()
    run_all()
