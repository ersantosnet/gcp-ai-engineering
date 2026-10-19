"""Solutions to the 🧩 challenges of 06_long_context_and_its_limits.ipynb.

Run from learning/:  uv run --offline python 11-llm-internals-and-generation/challenges/solutions/06_solutions.py
"""

from __future__ import annotations

import math

import learnkit  # import FIRST: seeds RNG and points caches at learning/.cache
import matplotlib

matplotlib.use("Agg")  # headless (repo rule 04, Q13)

import numpy as np  # noqa: E402
import torch  # noqa: E402

rng = learnkit.setup()

# ---------------------------------------------------------------------------------------------
# Challenge 1 — YaRN (Yet another RoPE extensioN) with Temperature Ramping
# ---------------------------------------------------------------------------------------------

def compute_yarn_thetas(
    dim: int,
    scale: float,
    base: float = 10000.0,
    l_train: int = 512,
    alpha: float = 1.0,
    beta: float = 32.0,
) -> tuple[torch.Tensor, float]:
    """Computes YaRN frequencies with 3-band interpolation and attention temperature multiplier.

    Args:
        dim: Rotary dimension
        scale: Context extension factor (L_ext / L_train)
        base: Base frequency (default 10000.0)
        l_train: Original training context length
        alpha: Lower wavelength threshold multiplier
        beta: Upper wavelength threshold multiplier

    Returns:
        (yarn_thetas, temp_multiplier)
    """
    i = torch.arange(0, dim, 2).float()
    thetas_base = 1.0 / (base ** (i / dim))
    wavelengths = 2.0 * math.pi / thetas_base

    # Frequency band interpolation factor gamma in [0, 1]
    # gamma = 0: no interpolation (keep base frequency for high frequencies)
    # gamma = 1: full linear interpolation (scale frequency for low frequencies)
    low_bound = alpha * l_train
    high_bound = beta * l_train

    gammas = torch.clamp((wavelengths - low_bound) / (high_bound - low_bound + 1e-12), 0.0, 1.0)

    # Interpolated thetas: (1 - gamma) * thetas_base + gamma * (thetas_base / scale)
    yarn_thetas = (1.0 - gammas) * thetas_base + gammas * (thetas_base / scale)

    # Attention temperature multiplier to counteract entropy loss
    temp_mult = 0.1 * math.log(scale) + 1.0

    return yarn_thetas, temp_mult

def apply_rotary_emb(x: torch.Tensor, pos: torch.Tensor, thetas: torch.Tensor) -> torch.Tensor:
    half_d = x.shape[-1] // 2
    angles = pos.unsqueeze(-1) * thetas.unsqueeze(0)
    cos = torch.cos(angles)
    sin = torch.sin(angles)
    x1, x2 = x[..., :half_d], x[..., half_d:]
    return torch.cat([x1 * cos - x2 * sin, x1 * sin + x2 * cos], dim=-1)

def test_challenge_1():
    print("--- Challenge 1: YaRN Context Window Extension ---")
    dim = 64
    l_train = 512
    l_ext = 2048
    scale = l_ext / l_train

    thetas_yarn, temp_mult = compute_yarn_thetas(dim, scale=scale, l_train=l_train)
    print(f"YaRN temperature multiplier: {temp_mult:.4f}")
    assert temp_mult > 1.0, "YaRN temperature multiplier should increase with scale > 1"

    # Evaluate retrieval accuracy at 4x context with YaRN
    trials = 30
    hits = 0
    entropies = []
    depth = 0.50  # evaluate at challenging middle depth
    needle_idx = int(depth * (l_ext - 1))
    pos = torch.arange(l_ext).float()

    for trial in range(trials):
        g = torch.Generator().manual_seed(4000 + trial)
        q = torch.zeros(1, dim)
        q[0, dim // 2:] = torch.randn(dim // 2, generator=g) * 2.0
        q = q / q.norm()

        k = torch.randn(l_ext, dim, generator=g) * 0.15
        k[needle_idx, dim // 2:] = q[0, dim // 2:] * 18.0

        q_rot = apply_rotary_emb(q, pos[-1:], thetas_yarn)
        k_rot = apply_rotary_emb(k, pos, thetas_yarn)

        # Scale attention scores with YaRN temperature multiplier
        scores = (q_rot @ k_rot.T).squeeze(0) / (math.sqrt(dim) * temp_mult)

        probs = torch.softmax(scores, dim=-1)
        if scores.argmax().item() == needle_idx:
            hits += 1
        ent = float(-(probs * torch.log(probs + 1e-12)).sum().item())
        entropies.append(ent)

    acc = hits / trials
    mean_ent = float(np.mean(entropies))
    print(f"YaRN 4x Context Retrieval Accuracy: {acc:.1%} (Entropy: {mean_ent:.3f})")
    assert acc >= 0.80, f"Expected YaRN retrieval accuracy >= 80%, got {acc:.1%}"
    print("✅ Challenge 1 passed: YaRN successfully stabilizes attention and maintains high accuracy.")

# ---------------------------------------------------------------------------------------------
# Challenge 2 — optimize_prompt_layout(): Boundary-First Document Layout Optimizer
# ---------------------------------------------------------------------------------------------

def optimize_prompt_layout(
    documents: list[str],
    relevance_scores: list[float],
) -> list[str]:
    """Optimizes document placement across the context window to combat Lost in the Middle.

    Places top-ranked documents alternately at recency (end of prompt) and primacy (beginning)
    boundaries, leaving lower-scoring distractor documents in the middle dead-zone.
    """
    assert len(documents) == len(relevance_scores)
    # Sort pairs by relevance descending
    sorted_pairs = sorted(zip(relevance_scores, documents, strict=True), key=lambda x: x[0], reverse=True)
    sorted_docs = [doc for _, doc in sorted_pairs]

    n = len(sorted_docs)
    optimized = [None] * n
    left = 0
    right = n - 1

    # Interleave: Highest goes to end (recency right before query), 2nd goes to start (primacy)
    for i, doc in enumerate(sorted_docs):
        if i % 2 == 0:
            optimized[right] = doc
            right -= 1
        else:
            optimized[left] = doc
            left += 1

    return optimized

def test_challenge_2():
    print("--- Challenge 2: Boundary-First Prompt Layout Optimizer ---")
    n_docs = 10
    docs = [f"Doc_{i}: technical background details on subsystem {i}" for i in range(n_docs)]
    # Target needle document is at index 4 (middle) with highest relevance 0.95
    scores = [0.2, 0.3, 0.1, 0.4, 0.95, 0.35, 0.25, 0.15, 0.05, 0.5]

    # 1. Unoptimized order: needle is at index 4 (middle ~ 40-50% depth)
    needle_doc = docs[4]
    unopt_idx = docs.index(needle_doc)
    unopt_depth = unopt_idx / (n_docs - 1)

    # 2. Optimized order: needle should be placed at the recency boundary (index 9)
    opt_docs = optimize_prompt_layout(docs, scores)
    opt_idx = opt_docs.index(needle_doc)
    opt_depth = opt_idx / (n_docs - 1)

    print(f"Unoptimized needle position: index {unopt_idx}/{n_docs-1} (depth: {unopt_depth:.1%})")
    print(f"Optimized needle position:   index {opt_idx}/{n_docs-1} (depth: {opt_depth:.1%})")

    assert opt_idx == n_docs - 1, f"Expected needle at recency boundary ({n_docs - 1}), got {opt_idx}"

    # Expected U-curve retrieval probability at unoptimized depth (middle ~ 44%) vs optimized (100% recency)
    # Using Liu et al. U-shape model: U(d) = 1.0 - 0.45 * (4 * d * (1 - d))
    p_unopt = 1.0 - 0.45 * (4.0 * unopt_depth * (1.0 - unopt_depth))
    p_opt = 1.0 - 0.45 * (4.0 * opt_depth * (1.0 - opt_depth))
    gain = (p_opt - p_unopt) * 100.0

    print(f"Theoretical retrieval retention: unoptimized={p_unopt:.1%}, optimized={p_opt:.1%} (+{gain:.1f} pts)")
    assert p_opt > p_unopt, "Optimized layout should strictly outperform unoptimized middle placement"
    print("✅ Challenge 2 passed: Boundary layout placement eliminates Lost in the Middle penalty.")

if __name__ == "__main__":
    test_challenge_1()
    test_challenge_2()
    print("✅ All 06 challenges solved")
