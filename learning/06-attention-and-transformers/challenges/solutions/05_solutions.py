"""Folder 06 · Notebook 05 — reference solutions to the two challenges.

Run from `learning/`:  uv run python 06-attention-and-transformers/challenges/solutions/05_solutions.py

- Challenge 1 — Online Safe Softmax & Tiled FlashAttention in NumPy:
  implement the 1-pass online safe softmax (Milakov & Gimelshein 2018) matching `torch.softmax` within 1e-6,
  and implement block-tiled FlashAttention (Dao et al. 2022) in NumPy matching standard attention within 1e-5
  without ever allocating the quadratic s × s score matrix.
- Challenge 2 — GQA Parity & KV-Cache Byte Audit across Modern LLM Architectures:
  verify that `F.scaled_dot_product_attention(..., enable_gqa=True)` matches explicitly repeated MHA bit-for-bit,
  and audit per-token KV cache memory across SmolLM2-135M, Qwen2.5-0.5B, and DeepSeek-V3 MLA.
"""

import learnkit  # noqa: I001 (deliberately first: it points every cache at learning/.cache)

import matplotlib
import numpy as np
import torch
import torch.nn.functional as F
from learnkit import calculators as calc

matplotlib.use("Agg")
learnkit.seed_everything(42)


# ---------------------------------------------------------------------------------------------------------------------
# Challenge 1: Online Safe Softmax & Tiled FlashAttention Forward Pass
# ---------------------------------------------------------------------------------------------------------------------
def online_softmax(x: np.ndarray) -> np.ndarray:
    """Compute softmax in a single streaming pass using the online normalizer update rule."""
    n = len(x)
    m = -np.inf
    d = 0.0

    # Pass 1: Streaming max and denominator computation
    for val in x:
        m_prev = m
        m = max(m, float(val))
        d = d * np.exp(m_prev - m) + np.exp(val - m)

    # Pass 2: Output generation scaled by final normalizers
    out = np.empty(n, dtype=np.float64)
    for i in range(n):
        out[i] = np.exp(x[i] - m) / d
    return out


def tiled_flash_attention(
    q: np.ndarray,
    k: np.ndarray,
    v: np.ndarray,
    b_r: int = 16,
    b_c: int = 16,
) -> np.ndarray:
    """NumPy implementation of FlashAttention tiled forward pass.

    Computes O = softmax(Q @ K.T / sqrt(d)) @ V in blocks of size B_r and B_c
    without materializing the s × s attention score matrix.
    """
    s, d = q.shape
    _, d_v = v.shape
    scale = 1.0 / np.sqrt(d)
    out = np.zeros((s, d_v), dtype=np.float64)

    t_r = (s + b_r - 1) // b_r
    t_c = (s + b_c - 1) // b_c

    for i in range(t_r):
        q_start, q_end = i * b_r, min((i + 1) * b_r, s)
        q_i = q[q_start:q_end]
        curr_b_r = q_end - q_start

        # Initialize online normalizers for this query block
        m_i = np.full((curr_b_r, 1), -np.inf)
        l_i = np.zeros((curr_b_r, 1))
        o_i = np.zeros((curr_b_r, d_v), dtype=np.float64)

        for j in range(t_c):
            k_start, k_end = j * b_c, min((j + 1) * b_c, s)
            k_j = k[k_start:k_end]
            v_j = v[k_start:k_end]

            # Compute local block dot products: (B_r, B_c)
            s_ij = scale * (q_i @ k_j.T)
            m_block = np.max(s_ij, axis=-1, keepdims=True)
            p_ij = np.exp(s_ij - m_block)
            l_block = np.sum(p_ij, axis=-1, keepdims=True)

            # Online update of running max and denominator
            m_new = np.maximum(m_i, m_block)
            alpha = np.exp(m_i - m_new)
            beta = np.exp(m_block - m_new)
            l_new = alpha * l_i + beta * l_block

            # Update accumulated block output
            o_i = (o_i * (alpha * l_i) + beta * (p_ij @ v_j)) / l_new
            m_i = m_new
            l_i = l_new

        out[q_start:q_end] = o_i

    return out


def challenge_1() -> None:
    """Verify online softmax and tiled FlashAttention forward pass."""
    print("--- Challenge 1: Online Softmax & Tiled FlashAttention ---")
    rng = np.random.default_rng(42)

    # 1. Online Softmax vs Standard PyTorch Softmax
    x = rng.standard_normal(32, dtype=np.float64)
    p_online = online_softmax(x)
    p_torch = torch.softmax(torch.tensor(x), dim=-1).numpy()
    diff_softmax = np.max(np.abs(p_online - p_torch))
    print(f"Online softmax max diff vs torch.softmax: {diff_softmax:.3e}")
    learnkit.check(diff_softmax < 1e-6, f"Online softmax diff {diff_softmax:.3e} must be < 1e-6")

    # 2. Tiled FlashAttention vs Naive Full Attention
    s, d, d_v = 64, 32, 32
    q = rng.standard_normal((s, d), dtype=np.float64)
    k = rng.standard_normal((s, d), dtype=np.float64)
    v = rng.standard_normal((s, d_v), dtype=np.float64)

    # Full attention with explicit s × s score matrix
    scores_full = (q @ k.T) / np.sqrt(d)
    scores_max = np.max(scores_full, axis=-1, keepdims=True)
    exp_scores = np.exp(scores_full - scores_max)
    attn_full = exp_scores / np.sum(exp_scores, axis=-1, keepdims=True)
    out_full = attn_full @ v

    # Tiled FlashAttention (B_r = 16, B_c = 16)
    out_tiled = tiled_flash_attention(q, k, v, b_r=16, b_c=16)

    diff_tiled = float(np.max(np.abs(out_full - out_tiled)))
    print(f"Tiled FlashAttention max diff vs full attention: {diff_tiled:.3e}")
    learnkit.check(diff_tiled < 1e-5, f"Tiled attention diff ({diff_tiled:.3e}) must be < 1e-5")


# ---------------------------------------------------------------------------------------------------------------------
# Challenge 2: GQA Exact Parity & KV-Cache Byte Audit
# ---------------------------------------------------------------------------------------------------------------------
def challenge_2() -> None:
    """Verify GQA enable_gqa=True parity and conduct KV cache byte audit."""
    print("\n--- Challenge 2: GQA Parity & KV Cache Audit ---")
    b, s, d_head = 2, 16, 64
    n_head = 8
    n_kv_head = 2
    group_size = n_head // n_kv_head

    q = torch.randn(b, n_head, s, d_head)
    k = torch.randn(b, n_kv_head, s, d_head)
    v = torch.randn(b, n_kv_head, s, d_head)

    # 1. Native SDPA with enable_gqa=True
    out_gqa = F.scaled_dot_product_attention(q, k, v, is_causal=True, enable_gqa=True)

    # 2. Standard MHA with explicit repeat_interleave
    k_repeated = k.repeat_interleave(group_size, dim=1)
    v_repeated = v.repeat_interleave(group_size, dim=1)
    out_mha_rep = F.scaled_dot_product_attention(q, k_repeated, v_repeated, is_causal=True)

    diff_gqa = (out_gqa - out_mha_rep).abs().max().item()
    print(f"SDPA enable_gqa=True vs repeated MHA max diff: {diff_gqa:.3e}")
    learnkit.check(diff_gqa == 0.0, "SDPA enable_gqa=True matches repeated MHA bit-for-bit (0.0 diff)")

    # 3. KV Cache Byte Audit (bf16: 2 bytes per element)
    print("\nKV Cache Memory Audit across Published Architectures (bf16):")

    # SmolLM2-135M: L=30, n_kv=3, d_head=64
    smol_bytes = calc.kv_cache_bytes(n_layer=30, n_kv_head=3, head_dim=64, seq_len=1, bytes_per_value=2)
    print(f"- SmolLM2-135M: {smol_bytes:,} B/token (expected 23,040 B/token)")
    learnkit.check(smol_bytes == 23_040, f"SmolLM2-135M KV cache bytes ({smol_bytes}) must be 23,040")

    # Qwen2.5-0.5B: L=24, n_kv=2, d_head=64 (from d_model=896, n_head=14 -> head_dim=64)
    qwen_bytes = calc.kv_cache_bytes(n_layer=24, n_kv_head=2, head_dim=64, seq_len=1, bytes_per_value=2)
    print(f"- Qwen2.5-0.5B: {qwen_bytes:,} B/token (expected 12,288 B/token)")
    learnkit.check(qwen_bytes == 12_288, f"Qwen2.5-0.5B KV cache bytes ({qwen_bytes}) must be 12,288")

    # DeepSeek-V3 Multi-Head Latent Attention (MLA):
    # Compresses KV cache to kv_lora_rank (512) + qk_rope_head_dim (64) = 576 elements per layer
    d_v3_layers = 61
    mla_elements_per_layer = 512 + 64  # 576
    mla_bytes_per_token = d_v3_layers * mla_elements_per_layer * 2  # 2 bytes per bf16 element
    # Equivalent uncompressed MHA: L=61, n_head=128, d_head=128
    mha_equiv_bytes = 2 * d_v3_layers * 128 * 128 * 2  # 2 (K and V) * L * H * D * 2 bytes

    compression_ratio = mha_equiv_bytes / mla_bytes_per_token
    print(f"- DeepSeek-V3 MLA: {mla_bytes_per_token:,} B/token (vs MHA equivalent {mha_equiv_bytes:,} B/token)")
    print(f"  MLA KV Cache Compression Ratio: {compression_ratio:.1f}x")
    learnkit.check(mla_bytes_per_token == 70_272, f"DeepSeek-V3 MLA bytes ({mla_bytes_per_token}) must be 70,272")
    learnkit.check(compression_ratio > 50.0, f"MLA compression ratio ({compression_ratio:.1f}x) must exceed 50x")


if __name__ == "__main__":
    challenge_1()
    challenge_2()
    print("✅ Notebook 05 challenge solutions passed")
