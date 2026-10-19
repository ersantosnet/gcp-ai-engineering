"""Solutions to the challenges of 01_vectors_matrices_and_shapes.ipynb.

Run from learning/:
    uv run --offline python 00-math-for-ai/challenges/solutions/01_solutions.py

Covers:
- Challenge 1: Batched pairwise cosine similarity between X (M, D) and Y (N, D) in a single vectorized expression.
- Challenge 2: Multi-head scaled dot-product attention with causal masking from scratch.
- Challenge 3: Tensor broadcastability checker following NumPy / PyTorch broadcasting rules.
"""

from __future__ import annotations

import learnkit  # noqa: I001
import numpy as np

rng = learnkit.setup(42)


# ============================================================================================
# Challenge 1: Batched Pairwise Cosine Similarity
# ============================================================================================
def batched_cosine_similarity(X: np.ndarray, Y: np.ndarray, eps: float = 1e-12) -> np.ndarray:
    """Compute all-pairs cosine similarity matrix S of shape (M, N) between X (M, D) and Y (N, D).

    S[i, j] = (X[i] . Y[j]) / (||X[i]|| * ||Y[j]||).
    Single vectorized expression using L2 normalization and matrix multiplication.
    """
    if X.ndim != 2 or Y.ndim != 2:
        msg = f"Expected 2D matrices, got X {X.shape} and Y {Y.shape}"
        raise ValueError(msg)
    if X.shape[1] != Y.shape[1]:
        msg = f"Feature dimension mismatch: X {X.shape[1]} != Y {Y.shape[1]}"
        raise ValueError(msg)

    # Normalize rows to unit L2 norm
    X_norm = X / np.maximum(np.linalg.norm(X, axis=1, keepdims=True), eps)
    Y_norm = Y / np.maximum(np.linalg.norm(Y, axis=1, keepdims=True), eps)

    # Matrix multiplication computes all M x N dot products of unit vectors
    return X_norm @ Y_norm.T


def test_challenge_1() -> None:
    print("Testing Challenge 1: Batched Cosine Similarity...")
    M, N, D = 10, 15, 32
    X = rng.standard_normal((M, D))
    Y = rng.standard_normal((N, D))

    S = batched_cosine_similarity(X, Y)
    assert S.shape == (M, N)

    # Verify against loop baseline
    for i in range(M):
        for j in range(N):
            expected = np.dot(X[i], Y[j]) / (np.linalg.norm(X[i]) * np.linalg.norm(Y[j]))
            learnkit.assert_close(S[i, j], expected, atol=1e-12, name=f"Cosine pair ({i},{j})")
    print("✅ Challenge 1 passed: All pairs match scalar cosine similarity.")


# ============================================================================================
# Challenge 2: Multi-Head Scaled Dot-Product Attention with Causal Mask
# ============================================================================================
def causal_multi_head_attention(
    Q: np.ndarray, K: np.ndarray, V: np.ndarray
) -> np.ndarray:
    """Compute causal multi-head self-attention.

    Q, K, V: shape (B, S, H, D)
    Returns: output of shape (B, S, H, D)
    """
    B, S, H, D = Q.shape
    scale = 1.0 / np.sqrt(D)

    # Compute raw attention scores: (B, H, S, S)
    # b: batch, h: heads, q: query_pos, k: key_pos, d: head_dim
    scores = np.einsum("bqhd,bkhd->bhqk", Q, K) * scale

    # Causal mask: key position k must not exceed query position q (k <= q)
    # Create lower-triangular mask of shape (S, S)
    causal_mask = np.tril(np.ones((S, S), dtype=bool))  # True where allowed

    # Apply mask: where mask is False, fill score with -1e9
    scores_masked = np.where(causal_mask[None, None, :, :], scores, -1e9)

    # Numerically stable softmax across key dimension
    max_scores = np.max(scores_masked, axis=-1, keepdims=True)
    exp_scores = np.exp(scores_masked - max_scores)
    attn_weights = exp_scores / np.sum(exp_scores, axis=-1, keepdims=True)

    # Weighted sum of values V: (B, S, H, D)
    # attn_weights: (B, H, q, k), V: (B, k, H, d) -> Output: (B, q, H, d)
    output = np.einsum("bhqk,bkhd->bqhd", attn_weights, V)
    return output


def test_challenge_2() -> None:
    print("Testing Challenge 2: Causal Multi-Head Attention...")
    B, S, H, D = 2, 8, 4, 16
    Q = rng.standard_normal((B, S, H, D))
    K = rng.standard_normal((B, S, H, D))
    V = rng.standard_normal((B, S, H, D))

    out = causal_multi_head_attention(Q, K, V)
    assert out.shape == (B, S, H, D)

    # Verify causality: modifying future keys/values (k > 0) must NOT change prediction at position q=0!
    K_modified = K.copy()
    V_modified = V.copy()
    K_modified[:, 1:, :, :] += 10.0  # modify positions 1 through S-1
    V_modified[:, 1:, :, :] += 10.0

    out_modified = causal_multi_head_attention(Q, K_modified, V_modified)

    # Token at index 0 should be completely identical!
    learnkit.assert_close(
        out[:, 0, :, :],
        out_modified[:, 0, :, :],
        atol=1e-12,
        name="Causal invariance at query pos 0",
    )
    print("✅ Challenge 2 passed: Causal multi-head attention strictly preserves autoregressive masking.")


# ============================================================================================
# Challenge 3: Tensor Broadcastability Checker
# ============================================================================================
def assert_broadcastable(shape_a: tuple[int, ...], shape_b: tuple[int, ...]) -> tuple[int, ...]:
    """Check if two shapes are broadcast-compatible under NumPy/PyTorch rules.

    Returns the broadcasted shape or raises ValueError if incompatible.
    Rules:
    1. Align shape tuples from right to left (trailing dimensions).
    2. Missing leading dimensions are treated as 1.
    3. Two dimensions are compatible if they are equal or if one of them is 1.
    """
    rank_a = len(shape_a)
    rank_b = len(shape_b)
    max_rank = max(rank_a, rank_b)

    # Left-pad with 1s
    padded_a = (1,) * (max_rank - rank_a) + shape_a
    padded_b = (1,) * (max_rank - rank_b) + shape_b

    result_shape = []
    for dim_a, dim_b in zip(padded_a, padded_b, strict=True):
        if dim_a == dim_b:
            result_shape.append(dim_a)
        elif dim_a == 1:
            result_shape.append(dim_b)
        elif dim_b == 1:
            result_shape.append(dim_a)
        else:
            msg = (
                f"Shapes {shape_a} and {shape_b} are not broadcastable: "
                f"mismatched dimensions {dim_a} and {dim_b}."
            )
            raise ValueError(msg)

    return tuple(result_shape)


def test_challenge_3() -> None:
    print("Testing Challenge 3: Broadcastability Checker...")
    # Compatible cases
    assert assert_broadcastable((8, 1), (8,)) == (8, 8)  # The classic silent bug shape!
    assert assert_broadcastable((256, 256, 3), (3,)) == (256, 256, 3)
    assert assert_broadcastable((4, 1, 16), (8, 16)) == (4, 8, 16)
    assert assert_broadcastable((), (5, 5)) == (5, 5)

    # Incompatible cases
    incompatible_pairs = [
        ((3,), (4,)),
        ((2, 3), (2, 4)),
        ((8, 16, 32), (8, 15, 32)),
    ]
    for sa, sb in incompatible_pairs:
        failed = False
        try:
            assert_broadcastable(sa, sb)
        except ValueError:
            failed = True
        assert failed, f"Expected {sa} and {sb} to be incompatible!"

    print("✅ Challenge 3 passed: Broadcasting rules correctly verified.")


def main() -> None:
    print("=== Running 00-math-for-ai / 01_solutions.py ===")
    test_challenge_1()
    test_challenge_2()
    test_challenge_3()
    print("=== All 01 challenges passed successfully! ===")


if __name__ == "__main__":
    main()
